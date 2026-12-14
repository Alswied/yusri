# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Import a plan (F1): a file the family brings (a club's season plan, a KITA year, a phone calendar export) becomes
rows, every row is shown for a decision, and only then is it saved as events, tasks, reminders or routines.

Every reader returns rows in one shape (`row()`). This part has the code readers: CSV or TSV, and .ics. Nothing here
calls the AI, and nothing is fetched: the family brings the file.
"""

import csv
import hashlib
import io
import re
import zipfile
from datetime import date, timedelta

from . import calendar as cal

KINDS = ("closed", "appointment", "event", "bring", "deadline", "repeat", "other")
CHOICES = ("event", "task", "reminder", "routine", "both", "skip")

# What each kind becomes unless the family changed it for this source. `lead` is days before, for a reminder.
DEFAULT_PRESETS = {
    "closed": {"choice": "both", "lead": 14},       # an event, and a reminder two weeks before to arrange care
    "appointment": {"choice": "event", "lead": 1},
    "event": {"choice": "event", "lead": 1},
    "bring": {"choice": "reminder", "lead": 1},      # the evening before
    "deadline": {"choice": "task", "lead": 0},       # a task due that day
    "repeat": {"choice": "routine", "lead": 1},
    "other": {"choice": "event", "lead": 1},
}

# Words that say what kind a row is, in English and German. The first kind that matches wins.
KIND_WORDS = [
    ("closed", r"geschlossen|schlie(ß|ss)tag|ferien|feiertag|br(ü|ue)ckentag|kita zu|schulfrei|closed|holiday|no school|inset day"),
    ("bring", r"mitbring|bitte mit|mitgeben|bring\b|bring along|please bring"),
    ("deadline", r"frist|deadline|anmeld|abgabe|r(ü|ue)ckmeld|einsenden|\bdue\b|bis zum|sign up by|last day to"),
    ("appointment", r"termin|arzt|(ä|ae)rztin|untersuchung|sprechstunde|elterngespr(ä|ae)ch|appointment|doctor|check-?up"),
    ("repeat", r"jede[nrs]? |w(ö|oe)chentlich|every |weekly"),
]

REMINDER_TITLE = {
    "en": {"closed": "Arrange care: {t}", "bring": "Bring: {t}", "default": "Reminder: {t}"},
    "de": {"closed": "Betreuung organisieren: {t}", "bring": "Mitbringen: {t}", "default": "Erinnerung: {t}"},
    "fr": {"closed": "Organiser la garde : {t}", "bring": "Apporter : {t}", "default": "Rappel : {t}"},
    "es": {"closed": "Organizar el cuidado: {t}", "bring": "Llevar: {t}", "default": "Recordatorio: {t}"},
    "ar": {"closed": "رتّب رعاية الطفل: {t}", "bring": "أحضر: {t}", "default": "تذكير: {t}"},
}


def row(title: str, starts_on: str | None, *, ends_on: str | None = None, start_time: str | None = None,
        end_time: str | None = None, place: str | None = None, note: str | None = None, source_text: str = "",
        kind: str | None = None, uid: str | None = None, repeat: str = "none", until: str | None = None,
        flags: list | None = None, calendar: str | None = None) -> dict:
    """One entry in the shape every reader returns. A row without a readable date is kept, flagged, for a person."""
    title = re.sub(r"\s+", " ", title or "").strip()[:200]
    flags = list(flags or [])
    if not starts_on:
        flags.append("no_date")
    if ends_on and starts_on and ends_on < starts_on:
        ends_on, flags = None, flags + ["end_before_start"]
    # only a daily or weekly repeat is a routine's kind; a yearly birthday or a monthly meeting stays an event
    guessed = kind or ("repeat" if repeat in ("daily", "weekly") else guess_kind(f"{title} {note or ''}"))
    return {"title": title, "starts_on": starts_on, "ends_on": ends_on if ends_on != starts_on else None,
            "start_time": start_time, "end_time": end_time, "place": place, "note": note,
            "source_text": source_text.strip()[:500], "kind": guessed, "flags": flags, "uid": uid,
            "repeat": repeat, "until": until, "calendar": calendar}


def guess_kind(text: str) -> str:
    low = text.casefold()
    for kind, words in KIND_WORDS:
        if re.search(words, low):
            return kind
    return "event"


def fingerprint(r: dict) -> str:
    """What the row said in the file: its title, dates and times. A changed date gives a new fingerprint."""
    key = "|".join(str(r.get(k) or "") for k in ("title", "starts_on", "ends_on", "start_time", "end_time", "place"))
    return hashlib.sha256(key.casefold().encode()).hexdigest()[:32]


# ---- Dates as families write them --------------------------------------------------------------------------------

def read_date(text: str, today: date | None = None) -> str | None:
    """2026-03-14, 14.03.2026, 14.3.26, 14/03/2026 or 14.03. (this year, or next if already past). Else None."""
    text = (text or "").strip()
    today = today or date.today()
    try:
        if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text):
            return date(int(m[1]), int(m[2]), int(m[3])).isoformat()
        if m := re.fullmatch(r"(\d{1,2})[./](\d{1,2})[./](\d{2,4})", text):
            year = int(m[3]) + (2000 if len(m[3]) == 2 else 0)
            return date(year, int(m[2]), int(m[1])).isoformat()
        if m := re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.?", text):
            day = date(today.year, int(m[2]), int(m[1]))
            return (day if day >= today - timedelta(days=60) else day.replace(year=today.year + 1)).isoformat()
    except ValueError:
        return None
    return None


def read_time(text: str) -> str | None:
    m = re.fullmatch(r"(\d{1,2})[:.](\d{2})(?:\s*uhr)?", (text or "").strip().casefold())
    if m and int(m[1]) < 24 and int(m[2]) < 60:
        return f"{int(m[1]):02d}:{m[2]}"
    return None


# ---- CSV and TSV ---------------------------------------------------------------------------------------------------

COLUMNS = {  # header words per field, English and German, as clubs and rotas write them
    "title": ("title", "titel", "event", "termin", "was", "veranstaltung", "spiel", "subject", "summary", "name", "betreff"),
    "date": ("date", "datum", "start date", "startdatum", "von", "from", "tag", "day", "beginn"),
    "end": ("end", "end date", "enddatum", "bis", "to", "until", "ende"),
    "time": ("time", "uhrzeit", "zeit", "start time", "anstoß", "anstoss", "beginn uhrzeit"),
    "end_time": ("end time", "endzeit", "bis uhrzeit"),
    "place": ("place", "location", "ort", "wo", "where", "platz", "adresse", "address"),
    "note": ("note", "notes", "notiz", "info", "beschreibung", "description", "hinweis", "bemerkung"),
}


def map_columns(header: list[str]) -> dict:
    """Which column is which, by its header. A column is used once; the more specific words win."""
    found, used = {}, set()
    names = [h.strip().casefold() for h in header]
    for field in ("end_time", "time", "end", "date", "title", "place", "note"):
        for i, name in enumerate(names):
            if i not in used and name in COLUMNS[field]:
                found[field], used = i, used | {i}
                break
    return found


def read_csv(data: bytes, today: date | None = None) -> list[dict]:
    text = data.decode("utf-8-sig", errors="replace")
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel_tab if "\t" in sample else csv.excel
    table = [r for r in csv.reader(io.StringIO(text), dialect) if any(c.strip() for c in r)]
    if not table:
        return []
    cols = map_columns(table[0])
    if "date" not in cols:
        raise ValueError("no_date_column")
    rows = []
    for cells in table[1:]:
        get = lambda field: cells[cols[field]].strip() if field in cols and cols[field] < len(cells) else ""  # noqa: E731
        title = get("title") or get("note") or get("place")
        rows.append(row(title, read_date(get("date"), today), ends_on=read_date(get("end"), today),
                        start_time=read_time(get("time")), end_time=read_time(get("end_time")), place=get("place") or None,
                        note=get("note") or None if get("title") else None, source_text=" | ".join(c.strip() for c in cells if c.strip())))
    return rows


# ---- .ics ----------------------------------------------------------------------------------------------------------

ZIP_MOST, ZIP_FILES = 20 * 1024 * 1024, 100  # a calendar export as a .zip, such as Google's: one .ics per calendar


def label(filename: str) -> str:
    """A file's name without folders and ending, such as `Familie` for `Takeout/Familie.ics`."""
    return re.sub(r"\.[a-z0-9]{2,4}$", "", (filename or "").replace("\\", "/").rsplit("/", 1)[-1], flags=re.I)[:80] or "?"


def read_ics(data: bytes, today: date | None = None, behind: int = cal.BEHIND, name: str = "") -> tuple[list[dict], int]:
    """Events from a calendar file, read exactly by code (see `calendar.from_ics`), and how many were left out because
    they ended more than `behind` days ago: a phone calendar holds years of past entries nobody wants to go through.
    Each row carries its calendar's name, so a person can be chosen per calendar."""
    today = today or date.today()
    oldest = (today - timedelta(days=behind)).isoformat()
    text = data.decode("utf-8-sig", errors="replace")
    which = cal.calendar_name(text) or label(name)
    out, past = [], 0
    for e in cal.from_ics(text, today, behind):
        last = (e.get("until") if e["repeat"] != "none" else e.get("ends_on") or e["starts_on"])
        if e["repeat"] != "none" and not e.get("until"):
            last = None  # repeats for ever
        if last and last < oldest:
            past += 1
            continue
        out.append(row(e["title"], e["starts_on"], ends_on=e.get("ends_on"), start_time=e.get("start_time"),
                       end_time=e.get("end_time"), place=e.get("location"), note=e.get("note"), uid=e.get("uid"),
                       repeat=e.get("repeat") or "none", until=e.get("until"), flags=e.get("flags"), calendar=which,
                       source_text=f"{e['title']} · {e['starts_on']}{' ' + e['start_time'] if e.get('start_time') else ''}"))
    return out, past


def read_zip(data: bytes, today: date | None = None, behind: int = cal.BEHIND) -> tuple[list[dict], dict]:
    """Every calendar or table file in a .zip. A file inside that can't be read is counted, not guessed."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ValueError("bad_zip") from exc
    inside = [m for m in archive.infolist() if not m.is_dir() and not m.filename.startswith("__MACOSX/")
              and m.filename.casefold().endswith((".ics", ".csv", ".tsv"))]
    if len(inside) > ZIP_FILES or sum(m.file_size for m in inside) > ZIP_MOST:
        raise ValueError("too_large")
    rows, info, total = [], {"past": 0, "files": 0, "unread": 0}, 0
    for m in inside:
        with archive.open(m) as f:
            part = f.read(ZIP_MOST + 1 - total)  # never more than the limit, whatever the archive claims
        total += len(part)
        if total > ZIP_MOST:
            raise ValueError("too_large")
        try:
            found, more = read(part, m.filename, today, behind)
        except ValueError:
            info["unread"] += 1
            continue
        rows += found
        info["past"] += more["past"]
        info["files"] += 1
    return rows, info


def read(data: bytes, filename: str, today: date | None = None, behind: int = cal.BEHIND) -> tuple[list[dict], dict]:
    """Rows from a file, by its kind, and what was left out. A kind with no reader yet is refused with a plain reason."""
    name = (filename or "").casefold()
    if name.endswith(".zip") or data[:4] == b"PK\x03\x04":
        return read_zip(data, today, behind)
    if name.endswith(".ics") or data.lstrip()[:15].upper() == b"BEGIN:VCALENDAR":
        rows, past = read_ics(data, today, behind, filename)
        return rows, {"past": past, "files": 1, "unread": 0}
    if name.endswith((".csv", ".tsv", ".txt")):
        rows = read_csv(data, today)
        for r in rows:
            r["calendar"] = label(filename)
        return rows, {"past": 0, "files": 1, "unread": 0}
    raise ValueError("unknown_file")


def read_files(files: list[tuple[str, bytes]], today: date | None = None, behind: int = cal.BEHIND) -> tuple[list[dict], dict]:
    """Several files at once, such as one .ics per calendar. An entry that comes twice (the same calendar UID) is
    kept once. `info.calendars` counts the rows of each calendar, in the order they came."""
    rows, info, seen = [], {"past": 0, "files": 0, "unread": 0, "twice": 0}, set()
    for name, data in files:
        found, more = read(data, name, today, behind)
        for k in ("past", "files", "unread"):
            info[k] += more[k]
        for r in found:
            if r["uid"] and r["uid"] in seen:
                info["twice"] += 1
                continue
            seen.add(r["uid"])
            rows.append(r)
    counts = {}
    for r in rows:
        counts[r["calendar"]] = counts.get(r["calendar"], 0) + 1
    info["calendars"] = [{"name": k, "rows": n} for k, n in counts.items()]
    return rows, info


FLAGS = ("no_date", "end_before_start", "repeat_unread", "repeat_dates", "not_in_file", "wrong_weekday", "only_code", "end_from_code", "photo")


def clean(r: dict) -> dict:
    """A row sent back by the page between reading and review, rebuilt in the one shape, so nothing else comes along."""
    text = lambda k, n: str(r.get(k) or "").strip()[:n] or None  # noqa: E731
    out = row(text("title", 200) or "", read_date(text("starts_on", 10) or ""), ends_on=read_date(text("ends_on", 10) or ""),
              start_time=read_time(text("start_time", 5) or ""), end_time=read_time(text("end_time", 5) or ""), place=text("place", 200),
              note=text("note", 500), source_text=text("source_text", 500) or "", kind=r.get("kind") if r.get("kind") in KINDS else None,
              uid=text("uid", 200), repeat=r.get("repeat") if r.get("repeat") in ("none", "daily", "weekly", "monthly", "yearly") else "none",
              until=read_date(text("until", 10) or ""), calendar=text("calendar", 80),
              flags=[f for f in (r.get("flags") or []) if f in FLAGS and f not in ("no_date", "end_before_start")])
    return out


# ---- Choices, and what is new since the last time ----------------------------------------------------------------

def presets_for(saved: dict | None) -> dict:
    """The family's presets for this source over the defaults."""
    out = {k: dict(v) for k, v in DEFAULT_PRESETS.items()}
    for kind, preset in (saved or {}).items():
        if kind in out and isinstance(preset, dict):
            if preset.get("choice") in CHOICES:
                out[kind]["choice"] = preset["choice"]
            if isinstance(preset.get("lead"), int) and 0 <= preset["lead"] <= 90:
                out[kind]["lead"] = preset["lead"]
    return out


def compare(rows: list[dict], earlier: list[dict]) -> tuple[list[dict], list[dict]]:
    """Mark each row new, same or changed against what was saved from this source before, and list what is gone.
    A row is the same one when its fingerprint matches, or its calendar UID, or (no UID) its title on a changed date."""
    by_print = {e["row_hash"]: e for e in earlier}
    by_uid = {e["uid"]: e for e in earlier if e.get("uid")}
    by_title = {}
    for e in earlier:
        by_title.setdefault(e["title"].casefold(), []).append(e)
    matched = set()
    for r in rows:
        print_ = fingerprint(r)
        r["row_hash"] = print_
        old = by_print.get(print_)
        if old and old["id"] not in matched:
            r["status"], r["was"] = "same", old["id"]
        else:
            old = by_uid.get(r.get("uid")) if r.get("uid") else None
            if not old:
                old = next((e for e in by_title.get(r["title"].casefold(), []) if e["id"] not in matched and e["row_hash"] not in
                            {x.get("row_hash") for x in rows}), None)
            r["status"], r["was"] = ("changed", old["id"]) if old else ("new", None)
        if r["was"]:
            matched.add(r["was"])
    gone = [e for e in earlier if e["id"] not in matched]
    return rows, gone


def reminder_title(kind: str, title: str, language: str) -> str:
    words = REMINDER_TITLE.get(language, REMINDER_TITLE["en"])
    return words.get(kind, words["default"]).format(t=title)[:200]


def due_before(day: str, lead: int) -> str:
    return (date.fromisoformat(day) - timedelta(days=max(0, lead))).isoformat()
