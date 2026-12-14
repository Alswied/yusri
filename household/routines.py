# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Things a person does regularly, such as the gym, and how often they really did them.

The plan is stored as a rhythm, and each day a person ticks is stored as a row, so every figure can be worked out
again. Pure calculation in code: no AI, and nothing here guesses. A day only counts as done if a person ticked it.
"""

import calendar
import base64
import binascii
import json
import pathlib
from datetime import date, timedelta

from fastapi import HTTPException

from . import db, routine_icons


def monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def in_week(routine, day: date) -> bool:
    """`all` is every week, `other` every second week counted from the first day, and `1,3` the weeks of the month."""
    weeks = routine["weeks"]
    if weeks == "all":
        return True
    if weeks == "other":
        return (monday_of(day) - monday_of(date.fromisoformat(routine["starts_on"]))).days % 14 == 0
    return str((day.day - 1) // 7 + 1) in weeks.split(",")


def is_due(routine, day: date) -> bool:
    iso = day.isoformat()
    if iso < routine["starts_on"] or (routine["ends_on"] and iso > routine["ends_on"]):
        return False
    return str(day.weekday()) in routine["days"].split(",") and in_week(routine, day)


def month_days(month: str) -> list[date]:
    year, number = int(month[:4]), int(month[5:7])
    return [date(year, number, n) for n in range(1, calendar.monthrange(year, number)[1] + 1)]


def slots_of(routine) -> list[dict]:
    """The times in a day. A routine with none named happens once, under the empty name."""
    named = json.loads(routine["slots"]) if routine["slots"] else []
    return named or [{"name": "", "time": routine["start_time"]}]


def ticked(conn, routine_id: int) -> dict[str, set[str]]:
    days: dict[str, set[str]] = {}
    for r in conn.execute("SELECT on_date, slot FROM routine_ticks WHERE routine_id = ? AND done = 1", (routine_id,)):
        days.setdefault(r["on_date"], set()).add(r["slot"])
    return days


def done_on(routine, ticks: dict[str, set[str]], day: date) -> int:
    return len({s["name"] for s in slots_of(routine)} & ticks.get(day.isoformat(), set()))


def day_view(conn, routine, day: date) -> dict:
    """One routine on one date: each time and whether it's ticked."""
    ticks = ticked(conn, routine["id"]).get(day.isoformat(), set())
    slots = [s | {"done": s["name"] in ticks} for s in slots_of(routine)]
    return {"slots": slots, "total": len(slots), "done_count": sum(s["done"] for s in slots)}


def streak(routine, ticks: dict[str, set[str]], today: date) -> int:
    """Planned days in a row done in full. Today doesn't break it, because today isn't over."""
    count, day = 0, today
    start, total = date.fromisoformat(routine["starts_on"]), len(slots_of(routine))
    while day >= start:
        if is_due(routine, day):
            if done_on(routine, ticks, day) == total:
                count += 1
            elif day != today:
                break
        day -= timedelta(days=1)
    return count


def between(conn, routine, first: date, last: date, today: date) -> dict:
    """Any stretch of days, such as last week."""
    days = [first + timedelta(days=n) for n in range((last - first).days + 1)]
    return counted(routine, ticked(conn, routine["id"]), days, today)


def progress(conn, routine, month: str, today: date) -> dict:
    """One month: planned so far, done, extra, and the time spent. Counted per time, so 3 of 5 times is 3."""
    return counted(routine, ticked(conn, routine["id"]), month_days(month), today) | {"month": month}


def counted(routine, ticks: dict[str, set[str]], days: list[date], today: date) -> dict:
    total = len(slots_of(routine))
    planned = [d for d in days if is_due(routine, d)]
    so_far = [d for d in planned if d <= today]
    hit = sum(done_on(routine, ticks, d) for d in so_far)
    extra = sum(len(ticks.get(d.isoformat(), set())) for d in days if not is_due(routine, d))
    return {"planned": len(planned) * total, "planned_so_far": len(so_far) * total, "done": hit, "extra": extra, "times_a_day": total,
            "percent": round(hit / (len(so_far) * total) * 100) if so_far else None, "streak": streak(routine, ticks, today),
            "minutes": (hit + extra) * (routine["duration_minutes"] or 0),
            "days": [{"date": d.isoformat(), "due": is_due(routine, d), "done_count": done_on(routine, ticks, d), "total": total,
                      "done": done_on(routine, ticks, d) == total, "extra": bool(ticks.get(d.isoformat())) and not is_due(routine, d)} for d in days]}


FILE_VERSION = 1


def icon_storage_used(conn) -> int:
    """Bytes of routine pictures kept: each routine's own and each family routine's, counted once."""
    return conn.execute("SELECT (SELECT COALESCE(sum(length(image)),0) FROM routine_custom_icons)"
                        " + (SELECT COALESCE(sum(length(image)),0) FROM family_routines)").fetchone()[0]


def export_all(conn, at: str) -> dict:
    """Every routine with its full plan and every tick, removed ones too. People appear by name, so the file still
    means the same on another computer, where their numbers differ."""
    who = {r["id"]: r["name"] for r in conn.execute("SELECT id, nickname AS name FROM people")}
    out = []
    for r in conn.execute("SELECT * FROM routines ORDER BY id").fetchall():
        ticks = conn.execute("SELECT * FROM routine_ticks WHERE routine_id = ? ORDER BY on_date, slot", (r["id"],))
        custom_icon = conn.execute("SELECT image FROM routine_custom_icons WHERE routine_id=? UNION ALL "
                                   "SELECT image FROM family_routines WHERE id=? AND image IS NOT NULL", (r["id"], r["family_routine_id"])).fetchone()
        out.append({"name": r["name"], "person": who.get(r["person_id"]), "days": r["days"], "weeks": r["weeks"], "times": json.loads(r["slots"]) if r["slots"] else [],
                    "start_time": r["start_time"], "duration_minutes": r["duration_minutes"], "starts_on": r["starts_on"], "ends_on": r["ends_on"], "note": r["note"],
                    "stars": r["stars"], "created_at": r["created_at"], "removed_at": r["removed_at"],
                    **({"custom_icon_png": base64.b64encode(custom_icon["image"]).decode("ascii")} if custom_icon else {}),
                    "ticks": [{"date": t["on_date"], "time": t["slot"], "done": bool(t["done"]), "person": who.get(t["person_id"]), "at": t["at"],
                               **({"award": {"person": who.get(t["earned_person_id"]), "stars": t["earned_stars"], "name": t["earned_name"]}}
                                  if t["earned_stars"] is not None else {})} for t in ticks]})
    return {"file": "yusri-routines", "version": FILE_VERSION, "saved_at": at, "routines": out}


def save_file(conn, folder: pathlib.Path, at: str) -> None:
    """Written beside the database after each change. Written to a side file first, so a crash can't leave half a file."""
    folder.mkdir(parents=True, exist_ok=True)
    side = folder / "routines.json.new"
    side.write_text(json.dumps(export_all(conn, at), ensure_ascii=False, indent=1), "utf-8")
    side.replace(folder / "routines.json")


def person_id(conn, name: str | None, at: str) -> int | None:
    if not name:
        return None
    row = conn.execute("SELECT id FROM people WHERE name = ?", (name,)).fetchone()
    return row["id"] if row else conn.execute("INSERT INTO people (name, nickname, created_at) VALUES (?, ?, ?)", (name, name.strip().split()[0][:8], at)).lastrowid


def import_all(conn, data: dict, at: str) -> dict:
    """Adds what's missing and never deletes. A routine with the same name and start date is the same routine, and
    where one day has two different ticks, the newer one stands."""
    with db.tx(conn):
        added = merged = ticks = 0
        for r in data["routines"]:
            custom_icon = None
            if r.get("custom_icon_png"):
                if routine_icons.blocks_own_picture(r["name"]):
                    raise ValueError("bad_file")
                try:
                    custom_icon = routine_icons.prepare(base64.b64decode(r["custom_icon_png"], validate=True))
                except (binascii.Error, ValueError, TypeError, HTTPException) as exc:
                    raise ValueError("bad_file") from exc
            same = conn.execute("SELECT id FROM routines WHERE name = ? AND starts_on = ?", (r["name"], r["starts_on"])).fetchone()
            if same:
                rid = same["id"]
                merged += 1
            else:
                rid = conn.execute("INSERT INTO routines (name, person_id, days, slots, weeks, start_time, duration_minutes, starts_on, ends_on, note, created_at, removed_at, stars) "
                                   "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                   (r["name"], person_id(conn, r.get("person"), at), r["days"], json.dumps(r["times"], ensure_ascii=False) if r.get("times") else None, r.get("weeks") or "all",
                                    r.get("start_time"), r.get("duration_minutes"), r["starts_on"], r.get("ends_on"), r.get("note"), r.get("created_at") or at, r.get("removed_at"),
                                    min(max(int(r.get("stars", 1)), 0), 10))).lastrowid  # a file from before stars: 1
                added += 1
            if custom_icon and not conn.execute("SELECT 1 FROM routine_custom_icons WHERE routine_id=?", (rid,)).fetchone():
                used = icon_storage_used(conn)
                if used + len(custom_icon) > routine_icons.MAX_ICON_STORAGE:
                    raise ValueError("bad_file")
                conn.execute("INSERT INTO routine_custom_icons(routine_id,image,created_at) VALUES (?,?,?)", (rid, custom_icon, at))
            for t in r.get("ticks", []):
                award = t.get("award")
                if award is not None and (not isinstance(award, dict) or type(award.get("stars")) is not int or not 0 <= award["stars"] <= 10):
                    raise ValueError("bad_file")
                ticks += conn.execute("INSERT INTO routine_ticks (routine_id, on_date, slot, done, person_id, at, earned_person_id, earned_stars, earned_name) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
                                      "ON CONFLICT (routine_id, on_date, slot) DO UPDATE SET done = excluded.done, person_id = excluded.person_id, at = excluded.at, "
                                      "earned_person_id = CASE WHEN routine_ticks.earned_stars IS NULL THEN excluded.earned_person_id ELSE routine_ticks.earned_person_id END, "
                                      "earned_name = CASE WHEN routine_ticks.earned_stars IS NULL THEN excluded.earned_name ELSE routine_ticks.earned_name END, "
                                      "earned_stars = COALESCE(routine_ticks.earned_stars, excluded.earned_stars) "
                                      "WHERE excluded.at > routine_ticks.at",
                                      (rid, t["date"], t.get("time") or "", int(bool(t["done"])), person_id(conn, t.get("person"), at), t["at"],
                                       person_id(conn, award.get("person"), at) if award else None,
                                       award["stars"] if award else None, award.get("name") if award else None)).rowcount
        return {"added": added, "merged": merged, "ticks": ticks}


def csv_rows(conn, today: date) -> list[list]:
    """One row per planned time up to today, and one per extra tick, ready for a spreadsheet."""
    who = {r["id"]: r["name"] for r in conn.execute("SELECT id, nickname AS name FROM people")}
    rows = []
    for r in conn.execute("SELECT * FROM routines ORDER BY name COLLATE NOCASE, id").fetchall():
        done = {(t["on_date"], t["slot"]): t for t in conn.execute("SELECT * FROM routine_ticks WHERE routine_id = ? AND done = 1", (r["id"],))}
        day, last = date.fromisoformat(r["starts_on"]), min(today, date.fromisoformat(r["ends_on"])) if r["ends_on"] else today
        while day <= last:
            for slot in slots_of(r) if is_due(r, day) else []:
                tick = done.pop((day.isoformat(), slot["name"]), None)
                rows.append([day.isoformat(), r["name"], slot["name"], slot["time"] or "", "planned", "yes" if tick else "no", r["duration_minutes"] or "", who.get(tick["person_id"], "") if tick else ""])
            day += timedelta(days=1)
        rows += [[d, r["name"], slot, "", "extra", "yes", r["duration_minutes"] or "", who.get(t["person_id"], "")] for (d, slot), t in done.items()]
    return sorted(rows, key=lambda x: (x[0], x[1], x[3]))
