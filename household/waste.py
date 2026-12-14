# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Waste collection: the company's calendar read into one row per bin and day, and a task the evening before.

A calendar PDF like ALBA's draws each bin as a small coloured picture on its day's row and names no bins at all.
Code reads it exactly: month names head the columns, each day number starts a row, and each picture's colour is
matched to the family's bins. A photo is read by the local model instead, and the model can also look over what
code read. A person checks every row before anything is saved."""

import io
import json
import re
from datetime import date, timedelta

import pypdfium2
from PIL import Image

from .details import slot
from . import db


class WasteError(Exception):
    pass


GENERIC = [{"key": "rest", "name_de": "Restmüll", "name_en": "General waste", "color": "#3c3c3c"},
           {"key": "yellow", "name_de": "Gelbe Tonne", "name_en": "Yellow bin (packaging)", "color": "#ffcd00"},
           {"key": "bio", "name_de": "Biotonne", "name_en": "Organic waste", "color": "#8b5a2b"},
           {"key": "paper", "name_de": "Papier", "name_en": "Paper", "color": "#0072bc"}]
# The colours as the company draws them, measured from its own calendar.
PROVIDERS = {
    "alba": {"name": "ALBA", "bins": [
        {"key": "rest", "name_de": "Restmüll", "name_en": "General waste", "color": "#85959d"},
        {"key": "yellow", "name_de": "Gelbe Tonne", "name_en": "Yellow bin (packaging)", "color": "#ffcd00"},
        {"key": "bio", "name_de": "Biotonne", "name_en": "Organic waste", "color": "#3fa535"},
        {"key": "paper", "name_de": "Papier", "name_en": "Paper", "color": "#009fe3"}]},
    "other": {"name": "", "bins": GENERIC},
}
FAR = 90  # a picture further than this from every bin's colour is shown as unknown, for a person to name


def defaults(provider: str = "alba") -> dict:
    return {"provider": provider, "person_id": None, "person_ids": [], "alert": None, "bins": [b | {"on": True} for b in PROVIDERS[provider]["bins"]]}


def who(s: dict) -> list[int]:
    """Who puts the bins out: one or more people, none for the whole family. Older settings kept one person_id."""
    ids = s.get("person_ids") or ([s["person_id"]] if s.get("person_id") else [])
    return sorted(set(ids))


def whom(s: dict) -> tuple[int | None, str | None]:
    """The reminder task's person_id and for_ids, as the calendar keeps them: one person, or several (",1,2,")."""
    ids = who(s)
    return (None, "," + ",".join(map(str, ids)) + ",") if len(ids) > 1 else (ids[0] if ids else None, None)


def settings(conn) -> dict:
    row = conn.execute("SELECT value FROM settings WHERE key = 'waste'").fetchone()
    return json.loads(row["value"]) if row else defaults()


def save_settings(conn, value: dict) -> dict:
    conn.execute("INSERT INTO settings (key, value, updated_at) VALUES ('waste', ?, ?) ON CONFLICT (key) DO UPDATE "
                 "SET value = excluded.value, updated_at = excluded.updated_at", (json.dumps(value), db.now()))
    return value


def rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)


def hex_of(c) -> str:
    return "#{:02x}{:02x}{:02x}".format(*c[:3])


def nearest(color, bins: list[dict]) -> str | None:
    best = min(bins, key=lambda b: sum((x - y) ** 2 for x, y in zip(rgb(b["color"]), color)), default=None)
    if best is None or sum((x - y) ** 2 for x, y in zip(rgb(best["color"]), color)) ** 0.5 > FAR:
        return None
    return best["key"]


# Full names only: a column heading is the whole word, and short forms appear in other text too.
MONTHS = {}
for n, names in enumerate((("januar", "january", "jänner"), ("februar", "february"), ("märz", "maerz", "march"), ("april",), ("mai", "may"),
                           ("juni", "june"), ("juli", "july"), ("august",), ("september",), ("oktober", "october"), ("november",),
                           ("dezember", "december")), 1):
    for name in names:
        MONTHS[name] = n
WEEKDAYS = {"mo": 0, "di": 1, "mi": 2, "do": 3, "fr": 4, "sa": 5, "so": 6, "mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}


def words(page) -> list[tuple[str, tuple]]:
    """The page's words with their boxes (left, bottom, right, top), in PDF points."""
    text = page.get_textpage()
    out, cur, box = [], "", None
    for i in range(text.count_chars()):
        ch = text.get_text_range(i, 1)
        if not ch.strip():
            if cur:
                out.append((cur, box))
            cur, box = "", None
            continue
        c = text.get_charbox(i)
        box = c if box is None else (min(box[0], c[0]), min(box[1], c[1]), max(box[2], c[2]), max(box[3], c[3]))
        cur += ch
    if cur:
        out.append((cur, box))
    return out


def colour_of(image: Image.Image) -> tuple[int, int, int] | None:
    """The bin's own colour: the middle value of its coloured pixels, leaving out white and see-through ones."""
    image = image.convert("RGBA")
    image.thumbnail((40, 40))
    pixels = image.load()
    seen = [p[:3] for p in (pixels[x, y] for x in range(image.width) for y in range(image.height)) if p[3] > 128 and sum(p[:3]) < 690]
    if not seen:
        return None
    return tuple(sorted(c[i] for c in seen)[len(seen) // 2] for i in range(3))


def layout(page, found: list) -> tuple[list[dict], dict]:
    """The month columns of one page and, in each, the height of every day's row."""
    heads = sorted(({"month": MONTHS[w.casefold().strip(".:")], "left": b[0], "top": b[3]} for w, b in found
                    if w.casefold().strip(".:") in MONTHS), key=lambda h: h["left"])
    for n, h in enumerate(heads):  # a column ends where the next begins
        h["right"] = heads[n + 1]["left"] - 8 if n + 1 < len(heads) else page.get_size()[0]
    rows: dict[tuple[int, int], dict] = {}
    if not heads:
        return heads, rows
    for i, (w, b) in enumerate(found):
        if not (w.isdigit() and 1 <= int(w) <= 31):
            continue
        middle = (b[0] + b[2]) / 2
        column = next((h for h in heads if h["left"] - 8 <= middle < h["right"]), None)
        if not column or b[0] > column["left"] + 30 or b[3] > column["top"]:
            continue
        nxt = found[i + 1][0].casefold().strip(".") if i + 1 < len(found) else ""
        rows[(column["month"], int(w))] = {"y": (b[1] + b[3]) / 2, "weekday": WEEKDAYS.get(nxt)}
    return heads, rows


def read_pdf(data: bytes, bins: list[dict]) -> dict:
    """Every bin picture in a calendar PDF, on its day, matched to a bin by colour. Code only: no model."""
    try:
        pdf = pypdfium2.PdfDocument(data)
    except pypdfium2.PdfiumError as exc:
        raise WasteError("unreadable_image") from exc
    try:
        text = " ".join(pdf[i].get_textpage().get_text_range() for i in range(len(pdf)))
        years = re.findall(r"\b(20\d\d)\b", text)
        year = int(years[0]) if years else date.today().year
        found_rows, flags = {}, set()
        for i in range(len(pdf)):
            page = pdf[i]
            heads, rows = layout(page, words(page))
            if not rows:
                continue
            spacing = min((abs(a["y"] - b["y"]) for (m, d), a in rows.items() for (m2, d2), b in rows.items() if m == m2 and d2 == d + 1), default=15)
            for obj in page.get_objects(max_depth=4):
                if obj.type != pypdfium2.raw.FPDF_PAGEOBJ_IMAGE:
                    continue
                left, bottom, right, top = obj.get_bounds()
                x, y = (left + right) / 2, (bottom + top) / 2
                column = next((h for h in heads if h["left"] - 8 <= x < h["right"]), None)
                if not column:
                    continue
                day = min((d for (m, d) in rows if m == column["month"]), key=lambda d: abs(rows[(column["month"], d)]["y"] - y), default=None)
                if day is None or abs(rows[(column["month"], day)]["y"] - y) > spacing * 0.6:
                    continue
                try:
                    when = date(year, column["month"], day)
                    colour = colour_of(obj.get_bitmap(render=False).to_pil())
                except (ValueError, pypdfium2.PdfiumError):
                    continue
                if colour is None:
                    continue
                weekday = rows[(column["month"], day)]["weekday"]
                if weekday is not None and weekday != when.weekday():
                    flags.add(when.isoformat())
                key = nearest(colour, bins)
                found_rows[(when.isoformat(), key or hex_of(colour))] = {"day": when.isoformat(), "bin": key, "color": hex_of(colour)}
    finally:
        pdf.close()
    if not found_rows:
        raise WasteError("no_calendar")
    out = sorted(found_rows.values(), key=lambda r: (r["day"], r["bin"] or "~"))
    for r in out:
        r["flag"] = "weekday" if r["day"] in flags else ("unknown_colour" if r["bin"] is None else None)
    return {"year": year, "rows": out, "method": "pdf"}


def month_pictures(data: bytes, largest: int = 1400) -> list[tuple[int, int, bytes]]:
    """Each month column of a calendar PDF as its own picture, so the model looks at one month at a time."""
    pdf = pypdfium2.PdfDocument(data)
    try:
        text = " ".join(pdf[i].get_textpage().get_text_range() for i in range(len(pdf)))
        years = re.findall(r"\b(20\d\d)\b", text)
        year = int(years[0]) if years else date.today().year
        out = []
        for i in range(len(pdf)):
            page = pdf[i]
            heads, rows = layout(page, words(page))
            if not heads:
                continue
            width, height = page.get_size()
            scale = largest / height
            image = page.render(scale=scale).to_pil().convert("RGB")
            for n, h in enumerate(heads):
                right = heads[n + 1]["left"] if n + 1 < len(heads) else width
                low = min((r["y"] for (m, _), r in rows.items() if m == h["month"]), default=0) - 15
                box = (int((h["left"] - 6) * scale), int((height - h["top"] - 4) * scale), int((right - 4) * scale), int((height - low) * scale))
                part = image.crop(box)
                buffer = io.BytesIO()
                part.save(buffer, "PNG")
                out.append((year, h["month"], buffer.getvalue()))
    finally:
        pdf.close()
    return out


READ_PROMPT = """This is a waste collection calendar (Abfuhrkalender, Entsorgungskalender). Find every collection day.
Give month and year: the month name and year printed as the heading when the picture shows one month, else "".
For each day give:
- date: as printed, such as 15.01.2026, 15.01. or only the day number 15 when the picture shows one month.
- bins: each bin collected that day, by its printed name (Restmüll, Biotonne, Gelbe Tonne, Wertstoffe, Papier) or,
  when only a coloured bin picture is shown, by its colour: grey, black, yellow, green, blue, brown, red, orange.
List days in order. Leave out days with no bin."""
READ_SCHEMA = {"type": "object", "properties": {"month": {"type": "string"}, "year": {"type": "string"},
    "rows": {"type": "array", "items": {"type": "object", "properties": {
        "date": {"type": "string"}, "bins": {"type": "array", "items": {"type": "string"}}}, "required": ["date", "bins"]}}},
    "required": ["month", "year", "rows"]}
COLOUR_WORDS = {"grey": (133, 149, 157), "gray": (133, 149, 157), "grau": (133, 149, 157), "black": (50, 50, 50), "schwarz": (50, 50, 50),
                "yellow": (255, 205, 0), "gelb": (255, 205, 0), "green": (63, 165, 53), "grün": (63, 165, 53), "gruen": (63, 165, 53),
                "blue": (0, 140, 220), "blau": (0, 140, 220), "brown": (139, 90, 43), "braun": (139, 90, 43), "red": (220, 40, 40),
                "rot": (220, 40, 40), "orange": (240, 140, 0)}
NAME_WORDS = {"rest": ("rest", "haus"), "yellow": ("gelb", "wertstoff", "verpack", "plastik", "yellow", "packag"),
              "bio": ("bio", "kompost", "organic"), "paper": ("papier", "pappe", "ppk", "paper")}


def bin_for(word: str, bins: list[dict]) -> str | None:
    """A bin the model named or described by colour, as one of the family's bins."""
    w = word.casefold().strip()
    for b in bins:
        if b["name_de"].casefold() in w or b["name_en"].casefold() in w or w in (b["name_de"].casefold(), b["name_en"].casefold()):
            return b["key"]
    for key, stems in NAME_WORDS.items():
        if any(s in w for s in stems) and any(b["key"] == key for b in bins):
            return key
    colour = next((c for name, c in COLOUR_WORDS.items() if name in w), None)
    return nearest(colour, bins) if colour else None


COLOUR_ASKED = {"grau": "grey", "grey": "grey", "gray": "grey", "schwarz": "black", "black": "black", "gelb": "yellow", "yellow": "yellow",
                "grün": "green", "gruen": "green", "green": "green", "blau": "blue", "blue": "blue", "braun": "brown", "brown": "brown"}


# "paper and waste bins", "the rubbish bin", "die Mülltonne": waste with no other kind before it is the general waste.
PLAIN_WASTE = re.compile(r"(?<!organic )(?<!general )(?<!food )(?<!garden )(?<!green )(?<!paper )\b(?:waste|rubbish|trash|garbage) bins?\b|"
                         r"\b(?:and|und|&) (?:the )?(?:waste|rubbish|trash|garbage|müll)\b")


def bins_named(text: str, bins: list[dict]) -> list[str]:
    """The family's bins a question names, by their name, a usual word for them, or the colour: "die gelbe Tonne",
    "Biomüll", "paper". Whole words only, so "Brot" is no red bin and "Restaurant" no general waste."""
    t = text.casefold()
    found = []
    for b in bins:
        own = [b["name_de"].casefold(), b["name_en"].casefold()]
        stems = NAME_WORDS.get(b["key"], ())
        if any(re.search(rf"\b{re.escape(n)}", t) for n in own) or any(re.search(rf"\b{s}\w*", t) for s in stems if s != "rest") \
                or (b["key"] == "rest" and (re.search(r"\brest(?:müll|muell|abfall|tonne)?\b|\bhausmüll|\bmülltonne", t) or PLAIN_WASTE.search(t))):
            found.append(b["key"])
    for word, colour in COLOUR_ASKED.items():
        if re.search(rf"\b{word}(?:e|en|er|es)?\b", t):
            key = nearest(COLOUR_WORDS.get(colour, COLOUR_WORDS.get("grey")), bins)
            if key and key not in found:
                found.append(key)
    return found


def read_day(text: str, year: int, month: int | None) -> str | None:
    m = re.search(r"(\d{1,2})\s*[./-]\s*(\d{1,2})\s*[./-]?\s*(\d{2,4})?", text)
    try:
        if m:
            y = int(m.group(3)) if m.group(3) else year
            return date(y + 2000 if y < 100 else y, int(m.group(2)), int(m.group(1))).isoformat()
        d = re.search(r"\b(\d{1,2})\b", text)
        if d and month:
            return date(year, month, int(d.group(1))).isoformat()
    except ValueError:
        return None
    return None


def parse_reading(raw: dict, bins: list[dict], year: int, month: int | None = None) -> list[dict]:
    """What the model said, as rows like code's: a real date and one of the family's bins, or unknown. A date that is only
    a day number takes the month and year printed on the page, or the ones given."""
    printed = str(raw.get("month", "")).casefold().strip(" .")
    month = month or MONTHS.get(printed) or (int(printed) if printed.isdigit() and 1 <= int(printed) <= 12 else None)
    found_year = re.search(r"20\d\d", str(raw.get("year", "")))
    year = int(found_year.group()) if found_year else year
    out = {}
    for row in raw.get("rows", []) or []:
        day = read_day(str(row.get("date", "")), year, month)
        if not day or (month and int(day[5:7]) != month):
            continue
        for word in row.get("bins", []) or []:
            key = bin_for(str(word), bins)
            out[(day, key or str(word))] = {"day": day, "bin": key, "color": None, "said": str(word),
                                            "flag": None if key else "unknown_bin"}
    return sorted(out.values(), key=lambda r: (r["day"], r["bin"] or "~"))


def compare(code: list[dict], seen: list[dict]) -> dict:
    """Where the model agrees with code, and what each saw that the other didn't. A person decides."""
    have = {(r["day"], r["bin"]) for r in seen if r["bin"]}
    mine = {(r["day"], r["bin"]) for r in code if r["bin"]}
    return {"agree": sorted(f"{d}|{b}" for d, b in mine & have), "missed": sorted(f"{d}|{b}" for d, b in mine - have),
            "extra": [r for r in seen if r["bin"] and (r["day"], r["bin"]) not in mine]}


# Reminder tasks: one per collection day, due the day before, for the chosen bins only.
WEEKDAY_NAMES = {"de": ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"), "en": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
                 "fr": ("lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."), "es": ("lun", "mar", "mié", "jue", "vie", "sáb", "dom"),
                 "ar": ("الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد")}
# Each language's reminder: the sentence, the "and", and how the day is written. A language with no entry reads English.
TITLES = {"de": ("{j} rausstellen (Abholung {w})", " und ", "{d}.{m}."), "en": ("Put out {j} (collected {w})", " and ", "{d}/{m}"),
          "fr": ("Sortir {j} (collecte {w})", " et ", "{d}/{m}"), "es": ("Sacar {j} (recogida {w})", " y ", "{d}/{m}"),
          "ar": ("إخراج {j} (موعد الجمع {w})", " و ", "{d}/{m}")}
OPENINGS = {"Put out": "en", "Sortir": "fr", "Sacar": "es", "إخراج": "ar"}  # how a saved title shows the language it was made in; the rest is German


def title_language(title: str) -> str:
    return next((lang for start, lang in OPENINGS.items() if title.startswith(start)), "de")


def task_title(names: list[str], day: date, language: str) -> str:
    sentence, and_, shape = TITLES.get(language, TITLES["en"])
    joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + and_ + names[-1]
    when = f"{WEEKDAY_NAMES[language if language in TITLES else 'en'][day.weekday()]} " + shape.format(d=day.day, m=day.month)
    return sentence.format(j=joined, w=when)


def sync_tasks(conn, language: str = "de", today: date | None = None) -> None:
    """One open task for each coming collection day with a chosen bin, due the evening before, for the chosen people.
    A day whose bins are all unchosen or removed loses its task. A task someone ticked or removed stays closed. A
    reminder keeps its language and is only written on a real change."""
    with db.tx(conn):
        today = today or date.today()
        s = settings(conn)
        pid, fids = whom(s)
        language = language if language in TITLES else "en"
        names = {b["key"]: b["name_" + slot(language)] for b in s["bins"]}
        order = [b["key"] for b in s["bins"]]
        chosen = {b["key"] for b in s["bins"] if b.get("on")}
        rows = conn.execute("SELECT * FROM waste_pickups WHERE day > ? AND (removed_at IS NULL OR task_id IS NOT NULL) ORDER BY day",
                            (today.isoformat(),)).fetchall()
        days: dict[str, list] = {}
        for r in rows:
            days.setdefault(r["day"], []).append(r)
        for day, group in days.items():
            live = sorted({r["bin"] for r in group if r["removed_at"] is None and r["bin"] in chosen}, key=lambda k: order.index(k) if k in order else 99)
            ids = {r["task_id"] for r in group if r["task_id"]}
            state = {t["id"]: t for i in ids for t in [conn.execute("SELECT id, title, status, due_on FROM tasks WHERE id = ?", (i,)).fetchone()] if t}
            open_task = next((t for t in state.values() if t["status"] == "open"), None)
            if not live:
                if open_task:  # closed by Yusri, not a person, so choosing the bin again brings it back
                    conn.execute("UPDATE tasks SET status = 'removed', closed_at = ? WHERE id = ?", (db.now(), open_task["id"]))
                    conn.execute("UPDATE waste_pickups SET task_id = NULL WHERE day = ? AND task_id = ?", (day, open_task["id"]))
                continue
            if state and not open_task:
                continue  # ticked or removed by a person: stays closed
            when = date.fromisoformat(day)
            due = (when - timedelta(days=1)).isoformat()
            title = task_title([names.get(k, k) for k in live], when, language)
            if open_task:
                was = open_task["title"]
                made = title_language(was)
                if made != language:  # keeps the language it was made in
                    title = task_title([next((b["name_" + slot(made)] for b in s["bins"] if b["key"] == k), k) for k in live], when, made)
                conn.execute("UPDATE tasks SET title = ?, due_on = ?, person_id = ?, for_ids = ? WHERE id = ? AND "
                             "(title IS NOT ? OR due_on IS NOT ? OR person_id IS NOT ? OR for_ids IS NOT ?)",
                             (title, due, pid, fids, open_task["id"], title, due, pid, fids))
                task_id = open_task["id"]
            else:
                task_id = conn.execute("INSERT INTO tasks (title, person_id, for_ids, due_on, created_at) VALUES (?, ?, ?, ?, ?)",
                                       (title, pid, fids, due, db.now())).lastrowid
            conn.execute("UPDATE waste_pickups SET task_id = ? WHERE day = ? AND removed_at IS NULL AND task_id IS NOT ?", (task_id, day, task_id))


def add(conn, rows: list[dict], source: str, replace: bool) -> int:
    """Saves checked rows. With replace, the coming days in the same span are taken from this calendar instead."""
    with db.tx(conn):
        rows = [r for r in rows if r.get("day") and r.get("bin")]
        if not rows:
            return 0
        if replace:
            first, last = min(r["day"] for r in rows), max(r["day"] for r in rows)
            conn.execute("UPDATE waste_pickups SET removed_at = ? WHERE removed_at IS NULL AND day BETWEEN ? AND ? AND day > ?",
                         (db.now(), first, last, date.today().isoformat()))
        added = 0
        for r in rows:
            if conn.execute("SELECT 1 FROM waste_pickups WHERE day = ? AND bin = ? AND removed_at IS NULL", (r["day"], r["bin"])).fetchone():
                continue
            conn.execute("INSERT INTO waste_pickups (day, bin, source, created_at) VALUES (?, ?, ?, ?)", (r["day"], r["bin"], source, db.now()))
            added += 1
        return added
