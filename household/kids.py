# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check-ups, dental checks, vaccinations and own activities for each child, with a reminder to book them.

A child is a person with a birth date. When Yusri has a check-up pack for the home's country (household/checkups/
<code>.json, Germany so far), that country's schedule is filled in from the birth date and shown in full, so nothing
is hidden: every line can be changed or removed, and own lines can be added. With no pack for the country, nothing is
filled in: the lists start empty and the family adds its own lines, or confirms the ones a booklet photo proposes.
Guessing one country's schedule for another would put wrong dates on a child. The schedule says when an appointment is
usually due. It is not medical advice: the family's doctor decides.

An age is written as a number and a unit: "3d" days, "4w" weeks, "6m" months, "12y" years. A line has an
age window (from, until), or fixed dates for an own activity. Some lines repeat, such as the dental check every
6 months: each time it's done, the next window starts that many months later.

Reminders are calendar tasks, so they show in Today and the calendar like any other task, and "Booked" turns one
into the appointment. A task is due a number of days before the window opens: the family's default, 90 days
unless changed, or the line's own number.
"""

import calendar
import functools
import json
import pathlib
import re
from datetime import date, timedelta
from difflib import SequenceMatcher, get_close_matches

from .details import LANGS, slot
from . import db

KINDS = ("u", "dental", "vaccine", "own")
LEAD_DAYS = 90
AGE = re.compile(r"^(\d{1,3})([dwmy])$")

# A country's check-up pack (household/checkups/<code>.json): the schedule its booklets print, in lists. Yusri has a
# pack only for the countries whose schedule is known, Germany first. A home in any other country gets no schedule
# filled in at all: its children's lists start empty, and the family adds their own lines, or lets a booklet photo
# propose them. Adding a country is one more JSON file, never a change here.
PACKS = pathlib.Path(__file__).parent / "checkups"
ANY_CODE = re.compile(r"^.{1,40}$", re.S)  # without a pack, whatever the booklet prints is the line's name


@functools.lru_cache(maxsize=None)
def pack(country: str | None) -> dict | None:
    """The country's pack, or None when Yusri has none for it (then nothing is filled in)."""
    code = (country or "").strip().upper()
    if not re.fullmatch(r"[A-Z]{2}", code):
        return None
    file = PACKS / f"{code.lower()}.json"
    if not file.is_file():
        return None
    return json.loads(file.read_text("utf-8"))


def packs() -> list[str]:
    """Every country Yusri has a schedule for, so a page can say which."""
    return sorted(f.stem.upper() for f in PACKS.glob("*.json"))


def schedule(country: str | None) -> dict[str, list[tuple]]:
    """The country's lines per list, in the order its booklets print them. Empty without a pack."""
    found = pack(country)
    if not found:
        return {}
    return {kind: [(r["code"], r["en"], r["de"], r["from"], r["until"], r["every"]) for r in rows]
            for kind, rows in found["schedule"].items()}


def standard(country: str | None) -> dict[str, tuple]:
    """Each standard line of the country by its code: its list and its row."""
    return {row[0]: (kind, *row) for kind, rows in schedule(country).items() for row in rows}


def aliases(country: str | None) -> dict[str, str]:
    """Other names the country's booklets print for the same check."""
    return (pack(country) or {}).get("aliases", {})


def code_pattern(country: str | None) -> re.Pattern:
    """Which printed codes count as a check of this country. Without a pack every printed label counts, because
    Yusri doesn't know the country's codes and must not throw its lines away."""
    found = pack(country)
    return re.compile(found["code_pattern"]) if found else ANY_CODE


def country_of(conn, person_id: int) -> str | None:
    """The country whose schedule this child's lines came from, kept with the child so a family that moves keeps
    reading its own booklet. None: the child has no country's schedule."""
    row = conn.execute("SELECT checks_country FROM people WHERE id = ?", (person_id,)).fetchone()
    return row["checks_country"] if row else None


WHERE = {"u": {"en": "at the paediatrician", "de": "beim Kinderarzt", "fr": "chez le pédiatre", "es": "con el pediatra", "ar": "عند طبيب الأطفال"},
         "dental": {"en": "at the dentist", "de": "beim Zahnarzt", "fr": "chez le dentiste", "es": "con el dentista", "ar": "عند طبيب الأسنان"},
         "vaccine": {"en": "at the paediatrician", "de": "beim Kinderarzt", "fr": "chez le pédiatre", "es": "con el pediatra", "ar": "عند طبيب الأطفال"},
         "own": {"en": "", "de": "", "fr": "", "es": "", "ar": ""}}
# How a saved reminder shows the language it was made in; the rest is German.
OPENINGS = {"Book": "en", "Réserver": "fr", "Reservar": "es", "حجز": "ar"}


def add_months(day: date, months: int) -> date:
    month = day.month - 1 + months
    year, month = day.year + month // 12, month % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def at_age(born: date, age: str) -> date:
    number, unit = AGE.match(age).groups()
    n = int(number)
    if unit == "d":
        return born + timedelta(days=n)
    if unit == "w":
        return born + timedelta(weeks=n)
    return add_months(born, n * (12 if unit == "y" else 1))


def plain_code(code: str | None, country: str | None = None) -> str:
    """A printed code as Yusri stores it. With a pack it is squeezed to the country's own spelling ("U 7a" is U7A) and
    its aliases are applied. Without a pack it is left exactly as printed, because then it is not a code Yusri knows
    but the line's name, in the family's own language and alphabet: squeezing "2. ay muayenesi" would spoil it."""
    if not pack(country):
        return (code or "").strip()
    text = re.sub(r"[\s.\-]", "", (code or "").upper())
    return aliases(country).get(text, text)


def lead_days(conn) -> int:
    row = conn.execute("SELECT value FROM settings WHERE key = 'kids'").fetchone()
    return json.loads(row["value"]).get("lead_days", LEAD_DAYS) if row else LEAD_DAYS


def save_lead_days(conn, days: int) -> int:
    conn.execute("INSERT INTO settings (key, value, updated_at) VALUES ('kids', ?, ?) ON CONFLICT (key) DO UPDATE "
                 "SET value = excluded.value, updated_at = excluded.updated_at", (json.dumps({"lead_days": days}), db.now()))
    return days


def add_schedule(conn, person_id: int, kinds: list[str], country: str | None = None) -> int:
    """The country's standard lines for these kinds. A line already there, even removed, isn't added twice. With no
    pack for the country nothing is added: a child's lists stay empty until the family fills them."""
    rows = schedule(country)
    if not rows:
        return 0
    conn.execute("UPDATE people SET checks_country = ? WHERE id = ? AND checks_country IS NULL", (pack(country)["code"], person_id))
    have = {r["code"] for r in conn.execute("SELECT code FROM child_checks WHERE person_id = ? AND code IS NOT NULL", (person_id,))}
    added = 0
    for kind in kinds:
        for code, en, de, start, end, every in rows.get(kind, []):
            if code in have:
                continue
            conn.execute("INSERT INTO child_checks (person_id, kind, code, name_en, name_de, from_age, until_age, every_months, created_at) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (person_id, kind, code, en, de, start, end, every, db.now()))
            added += 1
    return added


def restore_line(conn, person_id: int, code: str, country: str | None = None) -> int | None:
    """The standard line with this code back on a child's list: a removed one comes back with what it had, a line
    never added (its list not chosen) is added from the schedule. A line already there is kept as it is."""
    country = country or country_of(conn, person_id)
    lines = standard(country)
    code = plain_code(code, country)
    if code not in lines:
        return None
    rows = conn.execute("SELECT id, removed_at FROM child_checks WHERE person_id = ? AND code = ? ORDER BY removed_at IS NOT NULL, id DESC",
                        (person_id, code)).fetchall()
    if rows and rows[0]["removed_at"] is None:
        return rows[0]["id"]
    if rows:
        conn.execute("UPDATE child_checks SET removed_at = NULL, task_id = NULL WHERE id = ?", (rows[0]["id"],))
        return rows[0]["id"]
    kind, code, en, de, start, end, every = lines[code]
    return conn.execute("INSERT INTO child_checks (person_id, kind, code, name_en, name_de, from_age, until_age, every_months, created_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (person_id, kind, code, en, de, start, end, every, db.now())).lastrowid


def set_planned(conn, item_id: int, skip: bool, note: str | None) -> None:
    """Not planned: the line stays on the list, with an optional note, and its reminder goes once nothing else waits on
    it. Planned again: it gets its reminder back (a closed one is left closed, and sync_tasks opens a new one)."""
    if skip:
        conn.execute("UPDATE child_checks SET skipped_at = ?, skip_note = ? WHERE id = ?", (db.now(), (note or "").strip() or None, item_id))
        return
    conn.execute("UPDATE child_checks SET skipped_at = NULL, skip_note = NULL WHERE id = ?", (item_id,))
    conn.execute("UPDATE child_checks SET task_id = NULL WHERE id = ? AND task_id IN (SELECT id FROM tasks WHERE status <> 'open')", (item_id,))


def bring_back(code: str, country: str | None = None) -> dict:
    """A standard line not on the list, offered back by a read page."""
    kind, code, en, de, *_ = standard(country)[code]
    return {"restore": code, "restore_en": en.split(" (")[0], "restore_de": de.split(" (")[0]}


def window(row, born: date | None) -> tuple[date | None, date | None]:
    """When this line is due: from its fixed dates, or from the child's age. A repeating line, once done, starts again
    `every_months` after the last time."""
    start = date.fromisoformat(row["from_on"]) if row["from_on"] else at_age(born, row["from_age"]) if born and row["from_age"] else None
    end = date.fromisoformat(row["until_on"]) if row["until_on"] else at_age(born, row["until_age"]) if born and row["until_age"] else None
    if row["every_months"] and row["last_done_on"]:
        span = (end - start) if start and end else timedelta(days=60)
        start = add_months(date.fromisoformat(row["last_done_on"]), row["every_months"])
        end = start + span
    if start and end and end < start:
        end = start
    return start, end


def status(row, start: date | None, end: date | None, today: date) -> str:
    if row["done_on"]:
        return "done"
    if row["skipped_at"]:
        return "skipped"
    if not start:
        return "no_date"
    if end and end < today:
        return "missed"
    if start <= today:
        return "due"
    return "later"


def item_view(row, born: date | None, lead: int, today: date) -> dict:
    start, end = window(row, born)
    days = row["remind_days"] if row["remind_days"] is not None else lead
    remind = start - timedelta(days=days) if start else None
    state = status(row, start, end, today)
    if state == "later" and remind and remind <= today:
        state = "book"
    return dict(row) | {"from": start and start.isoformat(), "until": end and end.isoformat(), "remind_on": remind and remind.isoformat(),
                        "lead_days": days, "status": state}


def child_view(conn, person_id: int, today: date) -> dict | None:
    person = conn.execute("SELECT id, nickname AS name, language, born_on FROM people WHERE id = ? AND born_on IS NOT NULL", (person_id,)).fetchone()
    if not person:
        return None
    born, lead = date.fromisoformat(person["born_on"]), lead_days(conn)
    rows = conn.execute("SELECT * FROM child_checks WHERE person_id = ? AND removed_at IS NULL ORDER BY id", (person_id,)).fetchall()
    items = sorted((item_view(r, born, lead, today) for r in rows), key=lambda i: (i["from"] or "9999", i["id"]))
    # Removed lines, to bring back by hand: the newest of each standard line not on the list again, and every own line.
    on_list, removed = {i["code"] for i in items if i["code"]}, []
    for r in conn.execute("SELECT id, kind, code, name_en, name_de, done_on, last_done_on FROM child_checks WHERE person_id = ? "
                          "AND removed_at IS NOT NULL ORDER BY removed_at DESC, id DESC", (person_id,)):
        if r["code"] and r["code"] in on_list:
            continue
        if r["code"]:
            on_list.add(r["code"])
        removed.append(dict(r))
    return dict(person) | {"items": items, "removed": removed, "lead_days": lead}


def short(item: dict, language: str) -> str:
    return item["name_" + slot(language)].split(" (")[0]


def title_language(title: str) -> str:
    return next((lang for start, lang in OPENINGS.items() if title.startswith(start)), "de")


def task_title(items: list[dict], child: str, language: str) -> str:
    first = items[0]
    if first["kind"] == "vaccine":
        names = ", ".join(short(i, language) for i in items)
        return {"de": f"Impfung für {child} beim Kinderarzt buchen: {names}",
                "fr": f"Réserver la vaccination de {child} chez le pédiatre : {names}",
                "es": f"Reservar la vacuna de {child} con el pediatra: {names}",
                "ar": f"حجز تطعيم {child} عند طبيب الأطفال: {names}"}.get(language, f"Book vaccination for {child} at the paediatrician: {names}")
    name = first["name_" + slot(language)]
    if first["kind"] == "own":  # the family's own words, such as "Schwimmkurs anmelden"
        return f"{name} ({child})"
    where = WHERE[first["kind"]].get(language, WHERE[first["kind"]]["en"])
    return {"de": f"{name} für {child} {where} buchen", "fr": f"Réserver {name} pour {child} {where}",
            "es": f"Reservar {name} para {child} {where}", "ar": f"حجز {name} لـ {child} {where}"}.get(language, f"Book {name} for {child} {where}")


def sync_tasks(conn, person_id: int, language: str = "de", today: date | None = None) -> None:
    """One open task for each line still to book, due on its reminder date. Vaccine doses due at the same visit share
    one task. A task someone ticked or removed stays closed. A line done or removed leaves its task once nothing
    else waits on it."""
    with db.tx(conn):
        today = today or date.today()
        child = child_view(conn, person_id, today)
        if not child:
            return
        live = {i["task_id"] for i in child["items"] if i["task_id"]}
        for row in conn.execute("SELECT task_id FROM child_checks WHERE person_id = ? AND removed_at IS NOT NULL AND task_id IS NOT NULL", (person_id,)).fetchall():
            if row["task_id"] not in live:
                conn.execute("UPDATE tasks SET status = 'removed', closed_at = ? WHERE id = ? AND status = 'open'", (db.now(), row["task_id"]))
        groups: dict[tuple, list[dict]] = {}
        for item in child["items"]:
            key = ("visit", item["from"]) if item["kind"] == "vaccine" and item["from"] else ("line", item["id"])
            groups.setdefault(key, []).append(item)
        for items in groups.values():
            state = {r["id"]: r["status"] for tid in {i["task_id"] for i in items if i["task_id"]}
                     for r in [conn.execute("SELECT id, status FROM tasks WHERE id = ?", (tid,)).fetchone()] if r}
            waiting = [i for i in items if i["status"] in ("book", "due", "later") and i["remind_on"]]
            open_id = next((tid for tid, st in state.items() if st == "open"), None)
            on_it = [i for i in waiting if i["task_id"] == open_id] if open_id else []
            new = [i for i in waiting if not i["task_id"]]
            if open_id and not on_it and not new:  # everything on it is done or gone
                done = all(i["status"] == "done" for i in items if i["task_id"] == open_id)
                conn.execute("UPDATE tasks SET status = ?, closed_at = ? WHERE id = ?", ("done" if done else "removed", db.now(), open_id))
                continue
            mine = on_it + new
            if not mine:
                continue
            # Due on the reminder date. One already past is due today, and stays on that day, so it shows as overdue later.
            remind = min(date.fromisoformat(i["remind_on"]) for i in mine)
            due = max(remind, today).isoformat()
            title = task_title(mine, child["name"], language)
            if open_id is not None:  # a reminder keeps its language, so two phones in two languages don't rewrite it in turns
                was = conn.execute("SELECT title FROM tasks WHERE id = ?", (open_id,)).fetchone()["title"]
                same = any(was == task_title(mine, child["name"], made) for made in LANGS)
                title = was if same else task_title(mine, child["name"], title_language(was))
            if open_id is None:
                open_id = conn.execute("INSERT INTO tasks (title, person_id, due_on, note, created_at) VALUES (?, ?, ?, ?, ?)",
                                       (title, person_id, due, mine[0]["note"], db.now())).lastrowid
            else:
                conn.execute("UPDATE tasks SET title = ? WHERE id = ? AND title IS NOT ?", (title, open_id, title))  # only a real change counts
                if remind > today:  # a changed date or lead moves a reminder still to come
                    conn.execute("UPDATE tasks SET due_on = ? WHERE id = ? AND due_on IS NOT ?", (due, open_id, due))
            for i in new:
                conn.execute("UPDATE child_checks SET task_id = ? WHERE id = ?", (open_id, i["id"]))


def mark_done(conn, item_id: int, done_on: str | None, person_id: int | None, replace: bool = False) -> None:
    """A repeating line keeps going: its date is kept as the last time, and the next window opens from it, with a
    new reminder task. A one-off line is done. With replace, a date already saved is corrected instead: a repeating
    line's last time changes (or goes, when empty) and no new time is counted."""
    with db.tx(conn):
        row = conn.execute("SELECT * FROM child_checks WHERE id = ? AND removed_at IS NULL", (item_id,)).fetchone()
        if done_on:
            conn.execute("UPDATE child_checks SET skipped_at = NULL, skip_note = NULL WHERE id = ?", (item_id,))
            conn.execute("INSERT INTO child_check_log (check_id, done_on, person_id, at) VALUES (?, ?, ?, ?)", (item_id, done_on, person_id, db.now()))
        if row["every_months"] and replace:
            conn.execute("UPDATE child_checks SET last_done_on = ? WHERE id = ?", (done_on, item_id))
        elif row["every_months"] and done_on:
            if row["task_id"]:
                conn.execute("UPDATE tasks SET status = 'done', closed_at = ? WHERE id = ? AND status = 'open'", (db.now(), row["task_id"]))
            conn.execute("UPDATE child_checks SET last_done_on = ?, task_id = NULL WHERE id = ?", (done_on, item_id))
        else:
            conn.execute("UPDATE child_checks SET done_on = ? WHERE id = ?", (done_on, item_id))
            if not done_on and row["task_id"]:  # undone: a closed reminder may be needed again
                closed = conn.execute("SELECT 1 FROM tasks WHERE id = ? AND status <> 'open'", (row["task_id"],)).fetchone()
                if closed:
                    conn.execute("UPDATE child_checks SET task_id = NULL WHERE id = ?", (item_id,))


# The German booklet, measured with the real model (proof/bench_booklets.py). A country with its own pack names the
# prompt that fits its booklets in the pack's "booklet" field.
BOOKLET_PROMPT = """This photo shows pages of a German child's health booklet: the Kinderuntersuchungsheft (a printed label, or
the Teilnahmekarte with U2 to U9), the Zahnärztliches Kinderuntersuchungsheft (UZ1 to UZ6), or the Impfpass (vaccinations).
Give:
- child_name: the child's first name (Vorname) as written, or "". It may be on a printed sticker without labels (surname,
  first name, birth date), or handwritten after "von" on a cover.
- born_on: the birth date as written (Geburtsdatum, Geboren am, Geburtstag, or on that sticker), or "".
- rows: one for each check-up or vaccination line that has a date in it, top to bottom. For each:
  - code: the check's name, such as U3, U7a, J1, UZ2. "" for a vaccination line.
  - window_from, window_until: planned dates printed for the check, such as "17.04.2022 bis 25.04.2022", else "".
  - done_on: the date handwritten in its Termin box, or in the Datum column of a vaccination line, else "".
  - vaccines: for a vaccination line, every vaccine name on its stickers or written in it, such as Hexyon, Vaxneuvance, Rotarix, Bexsero.
    An Impfpass line runs across both open pages: a sticker on the right-hand page, such as Rotarix, belongs to the same line.
  - marks: letters handwritten in the line's columns, such as B or ACWY, else "".
Skip a printed table of planned vaccinations with G1, G2 and A1, and any line with no date at all.
Copy dates exactly as written. Never guess."""
BOOKLET_SCHEMA = {"type": "object", "properties": {
    "child_name": {"type": "string"}, "born_on": {"type": "string"},
    "rows": {"type": "array", "items": {"type": "object", "properties": {
        "code": {"type": "string"}, "window_from": {"type": "string"}, "window_until": {"type": "string"}, "done_on": {"type": "string"},
        "vaccines": {"type": "array", "items": {"type": "string"}}, "marks": {"type": "string"}},
        "required": ["code", "window_from", "window_until", "done_on", "vaccines", "marks"]}}},
    "required": ["child_name", "born_on", "rows"]}
# Vaccine names on stickers, and what each protects against, as the series in the schedule. Longer names first, so
# Priorix-Tetra isn't taken for Priorix.
VACCINES = [("priorix-tetra", ("MMR", "VZ")), ("priorix tetra", ("MMR", "VZ")), ("proquad", ("MMR", "VZ")), ("mmrv", ("MMR", "VZ")),
            ("hexyon", ("6F",)), ("infanrix hexa", ("6F",)), ("hexa", ("6F",)), ("vaxelis", ("6F",)), ("6-fach", ("6F",)),
            ("prevenar", ("PN",)), ("vaxneuvance", ("PN",)), ("synflorix", ("PN",)), ("pneumo", ("PN",)),
            ("rotarix", ("RV",)), ("rotateq", ("RV",)), ("rota", ("RV",)),
            ("bexsero", ("MB",)), ("trumenba", ("MB",)),
            ("menquadfi", ("MC",)), ("nimenrix", ("MC",)), ("menveo", ("MC",)), ("menjugate", ("MC",)), ("neisvac", ("MC",)),
            ("priorix", ("MMR",)), ("m-m-rvaxpro", ("MMR",)), ("mmr", ("MMR",)), ("masern", ("MMR",)),
            ("varilrix", ("VZ",)), ("varivax", ("VZ",)), ("varizellen", ("VZ",)), ("windpocken", ("VZ",)),
            ("boostrix", ("TD",)), ("repevax", ("TD",)), ("covaxis", ("TD",)), ("tdap", ("TD",)),
            ("gardasil", ("HPV",)), ("cervarix", ("HPV",)), ("hpv", ("HPV",))]
MARKS = {"B": ("MB",), "ACWY": ("MC",), "C": ("MC",)}
# A close second read of an Impfpass page (issue #7): the left-hand page alone, cut from the photo, so the stickers
# are larger. It found the Hexyon stickers the full read skipped. Its batch numbers show one sticker read in two lines.
# The right-hand page alone was tried too: it found Rotarix on two booklets but made up stickers on a third (measured).
# Every other country: Yusri knows neither the booklet's layout nor its codes, so the model only copies what each
# dated line prints and the family says on the review screen which line it is. Not measured: no booklet from another
# country has been read here yet (the proof test).
ANY_BOOKLET_PROMPT = """This photo shows pages of a child's health or vaccination record, in any country and any language.
Give:
- child_name: the child's first name as written, or "".
- born_on: the birth date as written, or "".
- rows: one for each line that has a date in it, top to bottom. For each:
  - code: the name or code printed for that line, exactly as printed, such as "6-week check", "1. Lebensjahr", "BCG". "" if the line has none.
  - window_from, window_until: planned dates printed for that line, else "".
  - done_on: the date written in for when it was done, else "".
  - vaccines: every vaccine name printed or written in that line, on a sticker or by hand, else an empty list.
  - marks: other letters written in that line's columns, else "".
Skip a printed table of planned dates with no date filled in, and any line with no date at all.
Copy names and dates exactly as written, in their own language and alphabet. Never translate and never guess."""

BOOKLET_PROMPTS = {"de": BOOKLET_PROMPT}


def booklet_prompt(country: str | None) -> str:
    """How to read this country's booklet: its own prompt when its pack names one, else the plain one above."""
    return BOOKLET_PROMPTS.get((pack(country) or {}).get("booklet", ""), ANY_BOOKLET_PROMPT)


LEFT_SIDE = (0.0, 0.0, 0.55, 1.0)
LEFT_PROMPT = """This is the left-hand page of a German Impfpass (vaccination booklet). Each line starts with a handwritten date in the Datum column, followed by vaccine stickers (Vignetten).
Give one row per line that has a date, top to bottom: done_on (the date exactly as written) and stickers: every sticker in that line, with name (the vaccine name printed on it, such as Hexyon, Prevenar 13, Vaxneuvance, Rotarix, Bexsero, Priorix, Varilrix) and batch (the Ch.-B. number on it, or ""). A line often has two stickers side by side: give both. Never guess."""
LEFT_SCHEMA = {"type": "object", "properties": {"rows": {"type": "array", "items": {"type": "object", "properties": {
    "done_on": {"type": "string"},
    "stickers": {"type": "array", "items": {"type": "object", "properties": {"name": {"type": "string"}, "batch": {"type": "string"}},
                                             "required": ["name", "batch"]}}},
    "required": ["done_on", "stickers"]}}}, "required": ["rows"]}


def clean_date(text: str) -> str | None:
    """A date as written in a booklet: 24.9.25, 14-7-26, 05.03 2025 or 2025-03-05. Anything else is no date."""
    text = re.sub(r"\s+", " ", (text or "").strip().lstrip("*").strip())
    iso = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
    german = None if iso else re.search(r"(?<!\d)(\d{1,2})[.\-/ ]\s?(\d{1,2})[.\-/ ]\s?(\d{4}|\d{2})(?!\d)", text)  # "19.08.2025 um: 00:06 Uhr" is a date
    text = iso.group(1) if iso else text
    if german:
        d, mo, y = german.groups()
        text = f"{'20' + y if len(y) == 2 else y}-{int(mo):02d}-{int(d):02d}"
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        return None


def vaccine(name: str) -> tuple[str, ...]:
    """What a sticker's name covers. A name read with one letter wrong, such as Varilix for Varilrix, still counts."""
    low = (name or "").lower()
    hit = next((s for word, s in VACCINES if word in low), None)
    if hit is None:
        brands = {word: s for word, s in VACCINES if len(word) >= 6}
        close = [m for w in re.findall(r"[a-z][a-z\-]{4,}", low) for m in get_close_matches(w, list(brands), 1, 0.85)]
        hit = brands[close[0]] if close else ()
    return hit


def series_of(vaccines: list[str], marks: str) -> list[str]:
    found: list[str] = []
    for name in vaccines or []:
        found += vaccine(name)
    if not found:
        for mark in re.findall(r"[A-Za-z]+", (marks or "").upper()):
            found += MARKS.get(mark, ())
    return sorted(set(found))


def first_name(text: str) -> str:
    """'Muster, Mila' is Mila: the given name comes after the comma."""
    text = (text or "").strip()
    return (text.split(",")[-1] if "," in text else text).strip()[:40]


def has_vaccines(raw: dict) -> bool:
    """Whether a first read found vaccination lines, so the page is worth the closer second read."""
    return any(series_of(r.get("vaccines", []), r.get("marks", "")) for r in raw.get("rows", []))


def names_of(names: list[str]) -> list[str]:
    seen: dict[str, str] = {}
    for n in names:
        n = (n or "").strip()[:40]
        if n and n.lower() not in seen:
            seen[n.lower()] = n
    return list(seen.values())[:6]


def shots_of(raw: dict) -> list[dict]:
    """Vaccination lines: the full read's, or, after a second read of the left-hand page, both merged line by line.
    A sticker either read saw counts. When the two reads give a line different dates, the closer read's date is
    offered with the other beside it, marked to check. A sticker whose batch number stands in two lines was read twice:
    both lines are marked to check, because code can't tell which line it belongs to."""
    full = [r for r in raw.get("rows", []) if series_of(r.get("vaccines", []), r.get("marks", ""))]
    left = [r for r in (raw.get("left") or {}).get("rows", []) if any((s.get("name") or "").strip() for s in r.get("stickers", []))]
    if not left:
        shots = []
        for r in full:
            done = clean_date(r.get("done_on", ""))
            if done:
                shots.append({"done_on": done, "series": series_of(r.get("vaccines", []), r.get("marks", "")), "names": names_of(r.get("vaccines", []))})
        return shots
    pairs: list[tuple[dict | None, dict | None]] = []
    if len(full) == len(left):
        pairs = list(zip(left, full))
    else:
        unused = list(full)
        for r in left:
            twin = next((f for f in unused if clean_date(f.get("done_on", "")) == clean_date(r.get("done_on", ""))), None)
            if twin:
                unused.remove(twin)
            pairs.append((r, twin))
        pairs += [(None, f) for f in unused]
    batches: dict[tuple[str, str], int] = {}
    for r in left:
        for s in r.get("stickers", []):
            batch = re.sub(r"[^A-Z0-9]", "", (s.get("batch") or "").upper())
            if len(batch) >= 4:
                key = ((s.get("name") or "").strip().lower(), batch)
                batches[key] = batches.get(key, 0) + 1
    shots = []
    for near, whole in pairs:
        names = names_of([s.get("name", "") for s in (near or {}).get("stickers", [])] + list((whole or {}).get("vaccines", [])))
        series = series_of(names, (whole or {}).get("marks", ""))
        mine, other = clean_date((near or {}).get("done_on", "")), clean_date((whole or {}).get("done_on", ""))
        done = mine or other
        if not (series and done):
            continue
        shot = {"done_on": done, "series": series, "names": names}
        twice = any(batches.get(((s.get("name") or "").strip().lower(), re.sub(r"[^A-Z0-9]", "", (s.get("batch") or "").upper())), 0) > 1
                    for s in (near or {}).get("stickers", []))
        if mine and other and mine != other:
            shot |= {"check": "reads_differ", "other_on": other}
        elif twice:
            shot["check"] = "same_sticker"
        shots.append(shot)
    return shots


def parse_page(raw: dict, country: str | None = None) -> dict:
    """What a booklet page says, cleaned by code: the child, the birth date, printed windows, done check-ups and
    vaccinations with the series they count for. With a pack only the country's own codes count, so a misread word
    can't become a check. Without one, Yusri knows no codes, so every printed label with a date is kept as it
    stands and the family says on the review screen which line it is, or makes a new one."""
    known = pack(country)
    allowed = code_pattern(country)
    # The vaccine stickers are matched to dose series by their brand names, which are the country's own. Without a
    # pack there are no dose lines to match them to, so the names printed on the line stay the line's name instead.
    out = {"child": first_name(raw.get("child_name", "")) or None, "born_on": clean_date(raw.get("born_on", "")), "windows": {}, "done": {},
           "shots": shots_of(raw) if known else []}
    for r in raw.get("rows", []):
        code, done = plain_code(r.get("code"), country), clean_date(r.get("done_on", ""))
        series = series_of(r.get("vaccines", []), r.get("marks", ""))
        if series and known:
            continue  # a vaccination line: its doses come from the stickers (shots_of), not from a code
        if not code and not known:
            code = ", ".join(r.get("vaccines", []) or [])[:40]  # no code printed: the vaccine names name the line
        if not allowed.match(code or ""):
            continue
        start, end = clean_date(r.get("window_from", "")), clean_date(r.get("window_until", ""))
        both = re.split(r"\s*(?:bis|–|-{1,2}|to)\s+", r.get("window_from", "") or "")
        if len(both) == 2 and not end:  # "17.04.2022 bis 25.04.2022" in one box
            start, end = clean_date(both[0]), clean_date(both[1])
        if start and end and start <= end:
            out["windows"][code] = (start, end)
        if done and done != start:  # a printed window's first date isn't a done date
            out["done"][code] = done
    return out


def odd_date(day: str, born: str | None, today: date) -> str | None:
    if born and day < born:
        return "before_birth"
    if day > today.isoformat():
        return "in_future"
    return None


def match_page(page: dict, child: dict, today: date, country: str | None = None) -> dict:
    """What a read page would change for this child, line by line. Only proposals: a person checks each one, and
    nothing is saved until they do. A dose goes to the first open dose of its series, in date order, and a dose
    already saved with that date isn't offered again. A date for a standard line no longer on the list (removed, or
    its list not chosen) offers to bring that line back, in its own list."""
    items = child["items"]
    by_code = {i["code"]: i for i in items if i["code"]}
    rows = []
    lines = standard(country)
    for code, (start, end) in page.get("windows", {}).items():
        item = by_code.get(plain_code(code, country))
        if item and (item["from"], item["until"]) != (start, end):
            rows.append({"type": "window", "code": code, "from": start, "until": end, "item_id": item["id"]})
    for code, day in page.get("done", {}).items():
        item = by_code.get(plain_code(code, country))
        if item and item["done_on"] == day:
            continue
        row = {"type": "done", "code": code, "names": [], "done_on": day, "item_id": item["id"] if item else None,
               "flag": odd_date(day, child["born_on"], today)}
        if not item and plain_code(code, country) in lines:
            row |= bring_back(plain_code(code, country), country)
        rows.append(row)
    taken: set[int] = set()
    back: set[str] = set()
    for shot in sorted(page.get("shots", []), key=lambda x: x["done_on"]):
        for series in shot["series"]:
            doses = sorted((i for i in items if i["kind"] == "vaccine" and re.match(rf"^{series}\d$", i["code"] or "")), key=lambda x: x["code"])
            if any(i["done_on"] == shot["done_on"] for i in doses):
                continue
            item = next((i for i in doses if not i["done_on"] and i["id"] not in taken), None)
            if item:
                taken.add(item["id"])
            row = {"type": "done", "code": series, "names": shot.get("names", []), "done_on": shot["done_on"],
                   "item_id": item["id"] if item else None, "flag": odd_date(shot["done_on"], child["born_on"], today) or shot.get("check"),
                   "other_on": shot.get("other_on")}
            gone = sorted(c for c in lines if re.match(rf"^{series}\d$", c) and c not in by_code and c not in back)
            if not item and gone:  # the next dose of the series that isn't on the list
                back.add(gone[0])
                row |= bring_back(gone[0], country)
            rows.append(row)
    return {"child": page.get("child"), "born_on": page.get("born_on"), "other_child": other_child(page, child), "rows": rows}


def other_child(page: dict, child: dict) -> bool:
    """A birth date decides. Without one, a name decides, allowing a misread letter: handwritten "Lena" is read as "Lona"."""
    if page.get("born_on"):
        return page["born_on"] != child["born_on"]
    name = (page.get("child") or "").lower()
    return bool(name) and SequenceMatcher(None, name, child["name"].lower()).ratio() < 0.6
