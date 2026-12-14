# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Import a plan from a document (F3): a PDF with text, a scanned PDF or a photo, such as a KITA year, a school's
holiday list, a club plan or a letter with dates.

Code reads the text and finds every date, range and time itself. The AI then gets one page at a time with those dates
and turns the page into rows in the shape of `imports.row()`. Code checks every row it returns: its dates must be among
the ones code found on that page, else the row is flagged `not_in_file` and preset to Skip, and a weekday printed beside
a date that doesn't match it is flagged `wrong_weekday`. A date code found that no row of the AI uses comes as its own
row, flagged `only_code`. Where code found a range starting on a row's date, code's end date wins and the row is
flagged `end_from_code`: the model reads a printed range as its first day alone. An end the model gave that stands
nowhere on the page still counts as `not_in_file`, so mending the date cannot switch that warning off. Without any AI a PDF with text still gives one row per date found, with its line as the title.
A scan or a photo is read by the AI alone, with the same date check against the line it says it read, and flagged
`photo` so the review shows it needs a closer look. Nothing is fetched and nothing is kept.
"""

import re
from datetime import date, timedelta

import pypdfium2

from . import imports

PROMPT_VERSION = 1  # raise it when PROMPT, PHOTO_PROMPT or SCHEMA changes, so bench results stay comparable
PAGES_MOST = 40  # a season plan or a KITA year is a few pages
PAGE_TEXT = 3500  # characters of one page the AI gets: a page of a plan is far shorter

MONTH_WORDS = {name: n for n, names in enumerate((
    "jan januar january jänner", "feb februar february", "mär mar maerz märz mrz march", "apr april", "mai may", "jun juni june",
    "jul juli july", "aug august", "sep sept september", "okt oct oktober october", "nov november", "dez dec dezember december"), 1)
    for name in names.split()}
WEEKDAY_WORDS = {name: n for n, names in enumerate((
    "mo mon montag monday", "di die tue tues dienstag tuesday", "mi mit wed mittwoch wednesday", "do don thu thur thurs donnerstag thursday",
    "fr fre fri freitag friday", "sa sam sat samstag sonnabend saturday", "so son sun sonntag sunday"))
    for name in names.split()}
_MONTH = "|".join(sorted(MONTH_WORDS, key=len, reverse=True))
_WEEKDAY = "|".join(sorted(WEEKDAY_WORDS, key=len, reverse=True))
_DASH = r"\s*(?:[-–—]|bis|to|until|till)\s*"

# One date each, with the parts it wrote. A month in figures needs two digits or a dot after it, so 1.5 km is no date.
ATOMS = [
    re.compile(r"(?<![\d.])(?P<y>\d{4})-(?P<m>\d{2})-(?P<d>\d{2})(?!\d)"),
    re.compile(r"(?<![\d.:])(?P<d>\d{1,2})\.(?P<m>\d{2}|\d(?=\.))(?:\.(?P<y>\d{4}|\d{2}(?!\d))?)?(?![\d:]|\s*(?:uhr|h)\b)", re.I),
    re.compile(r"(?<![\d/])(?P<d>\d{1,2})/(?P<m>\d{1,2})/(?P<y>\d{4})(?!\d)"),
    re.compile(rf"(?<![\d.])(?P<d>\d{{1,2}})\.?\s*(?P<mw>{_MONTH})\b\.?(?:\s*(?P<y>\d{{4}}))?", re.I),
    re.compile(rf"\b(?P<mw>{_MONTH})\.?\s+(?P<d>\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s*(?P<y>\d{{4}}))?", re.I),
]
DAY_ONLY = re.compile(rf"(?<![\d.])(?P<d>\d{{1,2}})\.?(?={_DASH}(?:(?:{_WEEKDAY})\.?,?\s*)?\d)", re.I)
WEEK = re.compile(r"\b(?:kw|kalenderwoche|week)\s*\.?\s*(\d{1,2})\b", re.I)
TIME_SPAN = re.compile(r"(?<![\d.:])(\d{1,2})(?:[:.](\d{2}))?\s*[-–]\s*(\d{1,2})(?:[:.](\d{2}))?\s*(?:uhr|h)\b", re.I)  # 15–18 Uhr
TIME = re.compile(r"(?<![\d.:])(\d{1,2})(?:[:.](\d{2}))?\s*(uhr|h\b)?(?![\d])", re.I)
WEEKDAY_BEFORE = re.compile(rf"\b({_WEEKDAY})\.?,?\s*$", re.I)
SCHOOL_YEAR = re.compile(r"\b(20\d\d)\s*/\s*(20\d\d|\d\d)\b")
SCHOOL_WORDS = re.compile(r"schuljahr|kitajahr|kita-jahr|kindergartenjahr|school year|academic year", re.I)


class Years:
    """Which year a date without one belongs to. A printed year wins; a school or KITA year runs August to July;
    else the date is the next one from about two months ago."""

    def __init__(self, text: str, today: date):
        self.today, self.school, self.only = today, None, None
        if m := SCHOOL_YEAR.search(text):
            first, second = int(m[1]), int(m[2]) if len(m[2]) == 4 else 2000 + int(m[2])
            if second == first + 1:
                self.school = first
        printed = {int(y) for y in re.findall(r"(?<!\d)(20\d\d)(?!\d)", text)}
        if self.school is None and printed and max(printed) - min(printed) == 1:
            self.school = min(printed)  # "2026" on one page and "2027" on another: one school year
        elif self.school is None and len(printed) == 1:
            self.only = printed.pop()
        elif self.school is None and SCHOOL_WORDS.search(text):
            self.school = today.year if today.month >= 6 else today.year - 1  # from June on, the coming school year

    def year(self, month: int, day: int) -> int:
        if self.school is not None:
            return self.school if month >= 8 else self.school + 1
        if self.only is not None:
            return self.only
        try:
            this = date(self.today.year, month, day)
        except ValueError:
            return self.today.year + 1 if (month, day) == (2, 29) else self.today.year
        return self.today.year if this >= self.today - timedelta(days=60) else self.today.year + 1

    def week(self, number: int) -> date | None:
        """The Monday of a calendar week (KW), in the year the plan means."""
        if self.school is not None:
            year = self.school if number >= 32 else self.school + 1
        elif self.only is not None:
            year = self.only
        else:
            year = self.today.year
            try:
                if date.fromisocalendar(year, number, 1) < self.today - timedelta(days=60):
                    year += 1
            except ValueError:
                return None
        try:
            return date.fromisocalendar(year, number, 1)
        except ValueError:
            return None


def _atoms(line: str) -> list[dict]:
    """Every date written on a line, left to right, with where it stands."""
    found, taken = [], []
    for pattern in ATOMS:
        for m in pattern.finditer(line):
            if any(m.start() < b and a < m.end() for a, b in taken):
                continue
            parts = m.groupdict()
            month = MONTH_WORDS.get((parts.get("mw") or "").casefold().rstrip(".")) or int(parts.get("m") or 0)
            if not (1 <= month <= 12 and 1 <= int(parts["d"]) <= 31):
                continue  # 9.30 or 11.00 is a time, not a date
            year = parts.get("y")
            found.append({"start": m.start(), "end": m.end(), "d": int(parts["d"]), "m": month,
                          "y": (int(year) + (2000 if len(year) == 2 else 0)) if year else None})
            taken.append((m.start(), m.end()))
    for m in DAY_ONLY.finditer(line):  # "14.–18.10.": the 14th takes its month from the date after it
        if not any(m.start() < b and a < m.end() for a, b in taken):
            found.append({"start": m.start(), "end": m.end(), "d": int(m["d"]), "m": None, "y": None})
            taken.append((m.start(), m.end()))
    found.sort(key=lambda a: a["start"])
    found = [a for i, a in enumerate(found) if a["m"] is not None or (  # a day alone needs a whole date right after it
        i + 1 < len(found) and found[i + 1]["m"] is not None and re.fullmatch(_DASH, line[a["end"]:found[i + 1]["start"]], re.I))]
    for a in found:
        if (w := WEEKDAY_BEFORE.search(line[:a["start"]])):
            a["weekday"], a["start"] = WEEKDAY_WORDS[w[1].casefold()], w.start()
    return found


def _times(line: str, dates: list[tuple[int, int]]) -> tuple[str | None, str | None]:
    """The first time on a line and, after a dash or "bis", its end. A number counts as a time with a colon or a
    dot and minutes, or with "Uhr"."""
    for m in TIME_SPAN.finditer(line):
        if not any(a <= m.start() < b for a, b in dates) and int(m[1]) < 24 and int(m[3]) < 24:
            return f"{int(m[1]):02d}:{m[2] or '00'}", f"{int(m[3]):02d}:{m[4] or '00'}"
    times = []
    for m in TIME.finditer(line):
        if any(a <= m.start() < b for a, b in dates) or not (m[2] or m[3]) or int(m[1]) > 23:
            continue
        times.append((m.start(), m.end(), f"{int(m[1]):02d}:{m[2] or '00'}"))
    if not times:
        return None, None
    end = times[1][2] if len(times) > 1 and re.fullmatch(_DASH, line[times[0][1]:times[1][0]], re.I) else None
    return times[0][2], end


def find_dates(line: str, years: Years) -> list[dict]:
    """The dates on one line: each a start, maybe an end, times, and a flag when a printed weekday doesn't match."""
    atoms, out, i = _atoms(line), [], 0
    spans = [(a["start"], a["end"]) for a in atoms]
    start_time, end_time = _times(line, spans)

    def resolve(a, month=None, year=None):
        month = a["m"] or month
        if not month:
            return None
        try:
            return date(a["y"] or year or years.year(month, a["d"]), month, a["d"])
        except ValueError:
            return None
    while i < len(atoms):
        a = atoms[i]
        joined = i + 1 < len(atoms) and re.fullmatch(_DASH, line[a["end"]:atoms[i + 1]["start"]], re.I)
        b = atoms[i + 1] if joined else None
        end_day = resolve(b) if b else None
        if end_day and not a["m"]:  # "14.–18.10.": the month and year of the end
            first = resolve(a, end_day.month, end_day.year)
        elif end_day and not a["y"] and b["y"]:  # "23.12.–02.01.2027": the start is in the end's year or the one before
            first = resolve(a, year=end_day.year if a["m"] <= end_day.month else end_day.year - 1)
        else:
            first = resolve(a)
        if first and end_day and end_day < first and not (b["y"]):
            end_day = end_day.replace(year=end_day.year + 1) if not (end_day.month == 2 and end_day.day == 29) else None
        if first:
            flags = [f for x, day in ((a, first), (b, end_day)) if x and day and "weekday" in x and x["weekday"] != day.weekday()
                     for f in ["wrong_weekday"]][:1]
            out.append({"start": first.isoformat(), "end": end_day.isoformat() if end_day and end_day > first else None,
                        "start_time": start_time, "end_time": end_time, "flags": flags, "span": (a["start"], (b or a)["end"])})
        i += 2 if b else 1
    for m in WEEK.finditer(line):  # KW 42: Monday to Friday of that week
        if (monday := years.week(int(m[1]))) and not any(s <= m.start() < e for s, e in spans):
            out.append({"start": monday.isoformat(), "end": (monday + timedelta(days=4)).isoformat(), "start_time": None,
                        "end_time": None, "flags": [], "span": (m.start(), m.end())})
    return out


def page_texts(data: bytes) -> list[str]:
    """The text of each page of a PDF, in memory. A scanned page gives an empty text."""
    try:
        pdf = pypdfium2.PdfDocument(data)
    except pypdfium2.PdfiumError as exc:
        raise ValueError("unreadable_file") from exc
    try:
        if len(pdf) > PAGES_MOST:
            raise ValueError("too_many_pages")
        out = []
        for page in pdf:
            text = page.get_textpage()
            out.append(text.get_text_range().replace("\r\n", "\n").replace("\r", "\n"))
            text.close()
            page.close()
        return out
    finally:
        pdf.close()


def page_picture(data: bytes, number: int, largest: int = 1600) -> bytes:
    """One page of a PDF drawn as a PNG for the AI, in memory only."""
    import io
    try:
        pdf = pypdfium2.PdfDocument(data)
    except pypdfium2.PdfiumError as exc:
        raise ValueError("unreadable_file") from exc
    try:
        if not 0 <= number < len(pdf):
            raise ValueError("no_such_page")
        page = pdf[number]
        image = page.render(scale=largest / max(page.get_size())).to_pil().convert("RGB")
        out = io.BytesIO()
        image.save(out, "PNG")
        return out.getvalue()
    finally:
        pdf.close()


def is_pdf(data: bytes, filename: str = "") -> bool:
    return data[:5] == b"%PDF-" or (filename or "").casefold().endswith(".pdf")


def is_photo(data: bytes, filename: str = "") -> bool:
    name = (filename or "").casefold()
    return name.endswith((".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp")) or data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n"


def found_on_page(text: str, years: Years) -> list[dict]:
    """Every date on a page with the line it stands on."""
    out = []
    for line in (x.strip() for x in text.split("\n")):
        for f in find_dates(line, years) if line else ():
            out.append(f | {"line": line})
    return out


CONNECTORS = r"(?:am|um|ab|bis|von|vom|on|at|from|to|until|by)"


def title_of(line: str, span: tuple[int, int]) -> str:
    """A line without its date, times and the words around them, as a first title for a person to fix."""
    rest = line[:span[0]] + " " + line[span[1]:]
    rest = TIME_SPAN.sub(" ", rest)
    rest = TIME.sub(lambda m: " " if (m[2] or m[3]) else m[0], rest)
    rest = re.sub(rf"(?:^|\s)(?:{_WEEKDAY})\.?,?(?=\s|$)", " ", rest, flags=re.I)
    edge = r"[\s|,;:\-–—·•*()]"
    for _ in range(3):  # "Sommerfest am , 15" and "Laternenfest bis": the words that led to a date or time
        rest = re.sub(rf"(?:\s{CONNECTORS})+(?={edge}*$)|^{edge}*{CONNECTORS}\b", " ", rest, flags=re.I)
        rest = re.sub(rf"\s*[,;]\s*(?=[,;]|$)", "", rest)
        rest = re.sub(rf"^{edge}+|{edge}+$", "", re.sub(r"\s+", " ", rest))
    return rest or line


def code_rows(found: list[dict]) -> list[dict]:
    """One row per date code found: the no-AI reading, and what fills in dates the AI left out."""
    return [imports.row(title_of(f["line"], f["span"]), f["start"], ends_on=f["end"], start_time=f["start_time"],
                        end_time=f["end_time"], source_text=f["line"], flags=f["flags"]) for f in found]


def days_of(found: list[dict]) -> set[str]:
    """Every day code found, a range with all its days."""
    days = set()
    for f in found:
        first = date.fromisoformat(f["start"])
        last = date.fromisoformat(f["end"]) if f["end"] else first
        days |= {(first + timedelta(days=n)).isoformat() for n in range(min((last - first).days, 400) + 1)}
    return days


def checked(answer: dict, found: list[dict], photo: bool = False, years: Years | None = None) -> list[dict]:
    """The AI's rows for one page, each checked by code against the dates on that page. For a photo, the dates are
    those code finds in the line the AI says it read."""
    rows = []
    for r in (answer or {}).get("rows", [])[:200]:
        if not isinstance(r, dict) or not str(r.get("title") or "").strip():
            continue
        start, end = imports.read_date(str(r.get("starts_on") or "")), imports.read_date(str(r.get("ends_on") or ""))
        line = str(r.get("line") or "").strip()[:500]
        here = find_dates(line, years) if photo and years else found
        flags = ["photo"] if photo else []
        known = days_of(here)
        match = next((f for f in here if f["start"] == start), None)
        invented = bool(end) and end not in known  # an end the page doesn't have: say so even after mending it
        if match and match["end"] and end != match["end"]:
            # The model reads "12.10. - 16.10.2026" as the one day it starts on. On the made-up holiday list
            # (12 December 2026) code read all six ranges exactly and the model got one, so where code found a
            # range on this date, code's end wins and the row says so. The warning stays if the model's own end
            # stood nowhere on the page, or mending the date would quietly switch the check off.
            end = match["end"]
            flags.append("end_from_code")
        if not start or start not in known or invented or (end and end not in known):
            flags.append("not_in_file")
        if match:
            flags += [f for f in match["flags"] if f not in flags]
            line = line or match["line"]
        kind = r.get("kind") if r.get("kind") in imports.KINDS else None
        rows.append(imports.row(str(r["title"]), start, ends_on=end, start_time=imports.read_time(str(r.get("start_time") or "")),
                                end_time=imports.read_time(str(r.get("end_time") or "")), place=(str(r.get("place") or "").strip()[:200] or None),
                                note=(str(r.get("note") or "").strip()[:500] or None), source_text=line, kind=kind, flags=flags))
    if not photo:  # a date code found that no row uses: offered too, for a person to decide
        used = {r["starts_on"] for r in rows}
        rows += [r | {"flags": r["flags"] + ["only_code"]} for r in code_rows([f for f in found if f["start"] not in used])]
    return rows


PROMPT = """You turn one page of a family's plan (a KITA or school year, a holiday list, a club plan, a letter) into calendar rows.
Rules:
- One row per thing that happens on a date: title, starts_on, and ends_on only for something over several days.
- Use ONLY the dates listed under "Dates found on this page", written as YYYY-MM-DD exactly as listed. Never invent a date.
- title: what happens, short, in the language of the page, without the date.
- start_time and end_time as HH:MM only when the page gives a time.
- place and note only when the page says them.
- kind: closed (closed days, holidays, no school or KITA), bring (something to bring), deadline (sign up, hand in, pay by),
  appointment (doctor, parents' talk), repeat (every week), event (anything else).
- line: the line of the page the row comes from, copied as it is printed.
Return JSON only."""

PHOTO_PROMPT = """This picture is one page of a family's plan (a KITA or school year, a holiday list, a club plan, a letter).
Copy every dated entry into a row. Rules:
- line: the line as it is printed, with its date, copied exactly.
- title: what happens, short, in the language of the page, without the date.
- starts_on: the date as printed, as DD.MM.YYYY; ends_on only for a range. Leave a date empty if you can't read it.
- start_time and end_time as HH:MM only when printed.
- kind: closed, bring, deadline, appointment, repeat or event, as for a calendar.
Return JSON only."""

SCHEMA = {"type": "object", "properties": {"rows": {"type": "array", "items": {"type": "object", "properties": {
    "title": {"type": "string"}, "starts_on": {"type": "string"}, "ends_on": {"type": "string"},
    "start_time": {"type": "string"}, "end_time": {"type": "string"}, "place": {"type": "string"}, "note": {"type": "string"},
    "kind": {"type": "string", "enum": list(imports.KINDS)}, "line": {"type": "string"}},
    "required": ["title", "starts_on", "kind", "line"]}}}, "required": ["rows"]}


def page_prompt(text: str, found: list[dict]) -> str:
    """What the AI gets for one page: the page's text and the dates code found on it, each with its line."""
    listed = "\n".join(f"- {f['start']}{' to ' + f['end'] if f['end'] else ''}: {f['line'][:160]}" for f in found[:120])
    return f"Dates found on this page:\n{listed or '(none)'}\n\nThe page:\n{text[:PAGE_TEXT]}"
