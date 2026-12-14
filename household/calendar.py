# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The family calendar: repeating dates, the agenda for any stretch of days, and .ics files as plain
files with no calendar account. All dates and times are the family's local time.
"""

import calendar as months
import os
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

REPEATS = ("none", "daily", "weekly", "monthly", "yearly")
FREQ = {"daily": "DAILY", "weekly": "WEEKLY", "monthly": "MONTHLY", "yearly": "YEARLY"}


def step(start: date, repeat: str, n: int) -> date:
    """The nth repeat of a date. The 31st repeats on the last day of a shorter month."""
    if repeat == "daily":
        return start + timedelta(days=n)
    if repeat == "weekly":
        return start + timedelta(weeks=n)
    if repeat == "monthly":
        index = start.year * 12 + start.month - 1 + n
        year, month = index // 12, index % 12 + 1
        return date(year, month, min(start.day, months.monthrange(year, month)[1]))
    year = start.year + n  # yearly: 29 February falls on the 28th in other years
    return date(year, start.month, min(start.day, months.monthrange(year, start.month)[1]))


def next_due(due: date, repeat: str) -> date:
    return step(due, repeat, 1)


def occurrences(start: date, repeat: str, until: date | None, first: date, last: date) -> list[date]:
    """Every date of an event between first and last, inclusive."""
    if repeat == "none":
        return [start] if first <= start <= last else []
    found = []
    if repeat == "daily":
        n = max((first - start).days, 0)
    elif repeat == "weekly":
        n = max((first - start).days // 7, 0)
    elif repeat == "monthly":
        n = max((first.year - start.year) * 12 + first.month - start.month - 1, 0)
    else:
        n = max(first.year - start.year - 1, 0)
    while True:
        when = step(start, repeat, n)
        if when > last or (until and when > until):
            return found
        if when >= first:
            found.append(when)
        n += 1


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _unescape(text: str) -> str:
    return re.sub(r"\\([\;,nN])", lambda m: "\n" if m[1] in "nN" else m[1], text)


def _fold(line: str) -> str:
    """Lines longer than 75 bytes continue on the next line, starting with a space."""
    data, parts = line.encode(), []
    while len(data) > 73:
        cut = 73
        while (data[cut] & 0xC0) == 0x80:  # never split a letter like ü
            cut -= 1
        parts.append(data[:cut].decode())
        data = data[cut:]
    parts.append(data.decode())
    return "\r\n ".join(parts)


def to_ics(events: list[dict]) -> str:
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Yusri//Household//EN", "CALSCALE:GREGORIAN"]
    for e in events:
        day = e["starts_on"].replace("-", "")
        lines += ["BEGIN:VEVENT", f"UID:{e['uid']}", f"DTSTAMP:{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"]
        if e["start_time"]:
            lines.append(f"DTSTART:{day}T{e['start_time'].replace(':', '')}00")
            if e["end_time"]:
                lines.append(f"DTEND:{day}T{e['end_time'].replace(':', '')}00")
        else:
            lines.append(f"DTSTART;VALUE=DATE:{day}")
        lines.append(f"SUMMARY:{_escape(e['title'])}")
        if e["location"]:
            lines.append(f"LOCATION:{_escape(e['location'])}")
        if e["note"]:
            lines.append(f"DESCRIPTION:{_escape(e['note'])}")
        if e["repeat"] != "none":
            until = f";UNTIL={e['until'].replace('-', '')}" if e["until"] else ""
            lines.append(f"RRULE:FREQ={FREQ[e['repeat']]}{until}")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


# Windows calendars (Outlook) name time zones their own way. The ones a family here is likely to meet.
WINDOWS_ZONES = {
    "W. Europe Standard Time": "Europe/Berlin", "Central Europe Standard Time": "Europe/Budapest",
    "Central European Standard Time": "Europe/Warsaw", "Romance Standard Time": "Europe/Paris",
    "GMT Standard Time": "Europe/London", "E. Europe Standard Time": "Europe/Chisinau", "FLE Standard Time": "Europe/Kiev",
    "GTB Standard Time": "Europe/Bucharest", "Turkey Standard Time": "Europe/Istanbul", "Russian Standard Time": "Europe/Moscow",
    "Arab Standard Time": "Asia/Riyadh", "Arabic Standard Time": "Asia/Baghdad", "Syria Standard Time": "Asia/Damascus",
    "Jordan Standard Time": "Asia/Amman", "Middle East Standard Time": "Asia/Beirut", "Egypt Standard Time": "Africa/Cairo",
    "Arabian Standard Time": "Asia/Dubai", "Eastern Standard Time": "America/New_York", "Pacific Standard Time": "America/Los_Angeles",
    "UTC": "UTC", "Coordinated Universal Time": "UTC",
}
WEEKDAYS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
AHEAD, BEHIND, MOST = 366, 30, 400  # a rule the app can't keep becomes dates: from a month ago to a year ahead, at most 400


def _local():
    """The family's time zone: TZ when set (a container has no other way to know it), else the computer's own."""
    try:
        return ZoneInfo(os.environ["TZ"].lstrip(":")) if os.environ.get("TZ") else None
    except (ZoneInfoNotFoundError, ValueError):
        return None


def _zone(tzid: str | None):
    if not tzid:
        return None
    name = tzid.strip().strip('"').lstrip("/")
    name = WINDOWS_ZONES.get(name, name)
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return None  # a zone nobody knows: read as the family's own time


def _params(key: str) -> dict:
    return {k.upper(): v for k, _, v in (p.partition("=") for p in key.split(";")[1:])}


def _when(key: str, value: str) -> tuple[str, str | None] | None:
    """A date, or a date and time in the family's local time. UTC (Z) and named zones (TZID) are turned into local time;
    a time with neither is already local."""
    m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2})\d{2}(Z?))?", value.strip())
    if not m:
        return None
    try:
        if not m[4]:
            return date(int(m[1]), int(m[2]), int(m[3])).isoformat(), None
        moment = datetime(int(m[1]), int(m[2]), int(m[3]), int(m[4]), int(m[5]))
    except ValueError:
        return None
    zone = timezone.utc if m[6] else _zone(_params(key).get("TZID"))
    if zone:
        moment = moment.replace(tzinfo=zone).astimezone(_local()).replace(tzinfo=None)
    return moment.date().isoformat(), moment.strftime("%H:%M")


def _duration(text: str) -> timedelta | None:
    m = re.fullmatch(r"([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", text.strip())
    if not m or m[1] == "-":
        return None
    w, d, h, mi, s = (int(x or 0) for x in m.groups()[1:])
    return timedelta(weeks=w, days=d, hours=h, minutes=mi, seconds=s)


def _components(text: str) -> list[dict]:
    """Each VEVENT as {NAME: [(key, value), ...]}. Lines inside an alarm or other part of an event are not the event's."""
    text = re.sub(r"\r?\n[ \t]", "", text)
    found, current, depth = [], None, 0
    for line in text.splitlines():
        upper = line.strip().upper()
        if upper == "BEGIN:VEVENT":
            current, depth = {}, 0
        elif current is None:
            continue
        elif upper == "END:VEVENT":
            found.append(current)
            current = None
        elif upper.startswith("BEGIN:"):
            depth += 1
        elif upper.startswith("END:"):
            depth = max(depth - 1, 0)
        elif depth == 0 and ":" in line:
            key, value = line.split(":", 1)
            current.setdefault(key.split(";")[0].upper(), []).append((key, value))
    return found


def _nth_weekday(year: int, month: int, weekday: int, nth: int) -> date | None:
    days = [d for d in range(1, months.monthrange(year, month)[1] + 1) if date(year, month, d).weekday() == weekday]
    if nth == 0:
        return None
    try:
        return date(year, month, days[nth - 1 if nth > 0 else nth])
    except IndexError:
        return None


def _month_days(year: int, month: int, start: date, by_day: list, by_month_day: list) -> list[date]:
    last = months.monthrange(year, month)[1]
    if by_month_day:
        return [date(year, month, d if d > 0 else last + 1 + d) for d in by_month_day if 1 <= (d if d > 0 else last + 1 + d) <= last]
    if by_day:
        out = []
        for nth, wd in by_day:
            if nth:
                if (day := _nth_weekday(year, month, wd, nth)):
                    out.append(day)
            else:
                out += [date(year, month, d) for d in range(1, last + 1) if date(year, month, d).weekday() == wd]
        return out
    return [date(year, month, start.day)] if start.day <= last else []  # a 31st skips shorter months, as calendars do


def expand(start: date, rule: dict, horizon: date) -> list[date] | None:
    """Every date of a repeat rule from start up to horizon, UNTIL or COUNT. None when the rule asks for something this
    reader doesn't know, so it is never guessed."""
    freq = rule.get("FREQ")
    if freq not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY") or set(rule) - {"FREQ", "INTERVAL", "COUNT", "UNTIL", "BYDAY", "BYMONTHDAY", "BYMONTH", "WKST"}:
        return None
    try:
        interval = max(int(rule.get("INTERVAL", 1)), 1)
        count = int(rule["COUNT"]) if "COUNT" in rule else None
        by_month_day = [int(x) for x in rule["BYMONTHDAY"].split(",")] if "BYMONTHDAY" in rule else []
        by_month = [int(x) for x in rule["BYMONTH"].split(",")] if "BYMONTH" in rule else []
        by_day = parse_days(rule["BYDAY"]) if "BYDAY" in rule else []
        if "BYDAY" in rule and len(by_day) != len(rule["BYDAY"].split(",")):
            return None
    except ValueError:
        return None
    if (by_day and any(n for n, _ in by_day) and freq not in ("MONTHLY", "YEARLY")) or (freq == "YEARLY" and by_day and not by_month):
        return None
    until = _when("UNTIL", rule["UNTIL"]) if "UNTIL" in rule else None
    until = date.fromisoformat(until[0]) if until else None
    out, n = [], 0
    for period in range(20000):
        if freq == "DAILY":
            day = start + timedelta(days=period * interval)
            found = [day] if (not by_day or day.weekday() in {w for _, w in by_day}) and (not by_month_day or day.day in by_month_day) else []
        elif freq == "WEEKLY":
            monday = start - timedelta(days=start.weekday()) + timedelta(weeks=period * interval)
            found = [monday + timedelta(days=w) for w in sorted({w for _, w in by_day} or {start.weekday()})]
        elif freq == "MONTHLY":
            index = start.year * 12 + start.month - 1 + period * interval
            found = _month_days(index // 12, index % 12 + 1, start, by_day, by_month_day)
        else:
            year = start.year + period * interval
            found = [d for m in (by_month or [start.month]) for d in _month_days(year, m, start, by_day, by_month_day)]
        if by_month and freq != "YEARLY":
            found = [d for d in found if d.month in by_month]
        for day in sorted(found):
            if day < start:
                continue
            if (until and day > until) or (count is not None and n >= count) or day > horizon:
                return out
            out.append(day)
            n += 1
    return out


def calendar_name(text: str) -> str | None:
    """The calendar's own name, as Google, Apple and Outlook write it (X-WR-CALNAME)."""
    m = re.search(r"^X-WR-CALNAME(?:;[^:\r\n]*)?:(.+?)\r?$", re.sub(r"\r?\n[ \t]", "", text), re.M)
    return _unescape(m[1]).strip()[:80] or None if m else None


def from_ics(text: str, today: date | None = None, behind: int = BEHIND) -> list[dict]:
    """The events in an .ics file, as phones and calendar programs write them. Anything it can't read is skipped, not
    guessed. A repeat the app keeps exactly stays one repeating event; one it can't keep (every second week, the first
    Monday, with dates left out) becomes its single dates from a month ago to a year ahead. A rule it doesn't know at all
    keeps its first date and says so (`repeat_unread`); the dates of an expanded rule say so too (`repeat_dates`).
    `behind` is how many days back the dates of an expanded rule start."""
    today = today or date.today()
    back = {v: k for k, v in FREQ.items()}
    events, moved = [], {}
    for comp in _components(text):
        one = lambda name: comp.get(name, [(None, None)])[0]  # noqa: E731
        key, value = one("DTSTART")
        when = _when(key, value) if key else None
        title = _unescape(one("SUMMARY")[1] or "").strip()[:200]
        uid = (one("UID")[1] or "").strip()[:200] or None
        if one("RECURRENCE-ID")[0]:  # one date of a series, moved or changed: the series leaves that date out
            if (was := _when(*one("RECURRENCE-ID"))) and uid:
                moved.setdefault(uid, set()).add(was[0])
                uid = f"{uid}#{was[0]}"
        if not when or not title or (one("STATUS")[1] or "").strip().upper() == "CANCELLED":
            continue
        e = {"title": title, "uid": uid, "starts_on": when[0], "start_time": when[1], "end_time": None, "ends_on": None,
             "location": _unescape(one("LOCATION")[1] or "")[:200] or None, "note": _unescape(one("DESCRIPTION")[1] or "")[:500] or None,
             "repeat": "none", "until": None, "flags": []}
        start = date.fromisoformat(when[0])
        end = _when(*one("DTEND")) if one("DTEND")[0] else None
        if not end and one("DURATION")[0] and (length := _duration(one("DURATION")[1])):
            moment = datetime.fromisoformat(f"{when[0]}T{when[1] or '00:00'}") + length
            end = (moment.date().isoformat(), moment.strftime("%H:%M") if when[1] else None)
        if end:
            last = date.fromisoformat(end[0])
            if when[1] is None:  # an all-day event ends the day before its DTEND
                last -= timedelta(days=1)
            else:
                e["end_time"] = end[1]
            if last > start and (when[1] is None or last - start >= timedelta(days=1)):
                e["ends_on"] = last.isoformat()
        skip = set()
        for k, v in comp.get("EXDATE", []):
            for part in v.split(","):
                if (gone := _when(k, part)):
                    skip.add(gone[0])
        e["_skip"] = skip
        if (rule_text := one("RRULE")[1]):
            e["_rule"] = {k.upper(): v for k, _, v in (p.partition("=") for p in rule_text.strip().split(";")) if v}
        events.append(e)
    out = []
    for e in events:
        rule, skip = e.pop("_rule", None), e.pop("_skip") | moved.get(e["uid"], set())
        if not rule:
            out.append(e)
            continue
        start = date.fromisoformat(e["starts_on"])
        freq = rule.get("FREQ")
        if kept_as_repeat(rule, start, skip):  # one repeating event, or one per weekday for "every Monday and Wednesday"
            days = {w for _, w in parse_days(rule.get("BYDAY", ""))}
            all_days = expand(start, rule, date(9000, 1, 1)) if "COUNT" in rule else None
            until = all_days[-1].isoformat() if all_days else ((_when("UNTIL", rule["UNTIL"]) or (None,))[0] if "UNTIL" in rule else None)
            for i, wd in enumerate(sorted(days or {start.weekday()}, key=lambda w: (w - start.weekday()) % 7)):
                first = start + timedelta(days=(wd - start.weekday()) % 7)
                if until and first.isoformat() > until:
                    continue
                out.append(e | {"starts_on": first.isoformat(), "repeat": back[freq], "until": until,
                                "uid": e["uid"] if i == 0 or not e["uid"] else f"{e['uid']}#{WEEKDAYS[wd]}",
                                "ends_on": e["ends_on"] if i == 0 else None})
            continue
        dates = expand(start, rule, today + timedelta(days=AHEAD))
        if dates is None:
            out.append(e | {"flags": ["repeat_unread"]})
            continue
        length = (date.fromisoformat(e["ends_on"]) - start) if e["ends_on"] else None
        kept = [d for d in dates if d.isoformat() not in skip and d >= today - timedelta(days=behind)][:MOST]
        for d in kept:
            out.append(e | {"starts_on": d.isoformat(), "uid": f"{e['uid']}#{d.isoformat()}" if e["uid"] else None, "flags": ["repeat_dates"],
                            "ends_on": (d + length).isoformat() if length else None})
    return out


def kept_as_repeat(rule: dict, start: date, skip: set) -> bool:
    """Whether the app's own repeats (every day, week, month or year, until a date) show this rule exactly."""
    if skip or rule.get("FREQ") not in FREQ.values() or rule.get("INTERVAL", "1") != "1":
        return False
    if set(rule) - {"FREQ", "UNTIL", "COUNT", "WKST", "INTERVAL", "BYDAY", "BYMONTHDAY", "BYMONTH"}:
        return False
    if "BYDAY" in rule:
        days = parse_days(rule["BYDAY"])
        if rule["FREQ"] != "WEEKLY" or not days or len(days) != len(rule["BYDAY"].split(",")) or any(n for n, _ in days):
            return False
    if "BYMONTHDAY" in rule and (rule["FREQ"] not in ("MONTHLY", "YEARLY") or rule["BYMONTHDAY"] != str(start.day)):
        return False
    if "BYMONTH" in rule and (rule["FREQ"] != "YEARLY" or rule["BYMONTH"] != str(start.month)):
        return False
    # the app moves a 31st to the end of a short month and 29 February to the 28th; calendars skip those months
    return not ((rule["FREQ"] == "MONTHLY" and start.day > 28) or (rule["FREQ"] == "YEARLY" and (start.month, start.day) == (2, 29)))


def parse_days(text: str) -> list[tuple[int, int]]:
    out = []
    for part in text.split(","):
        m = re.fullmatch(r"([+-]?\d{1,2})?(MO|TU|WE|TH|FR|SA|SU)", part.strip().upper())
        if m:
            out.append((int(m[1] or 0), WEEKDAYS.index(m[2])))
    return out
