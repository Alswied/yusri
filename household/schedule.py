# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Next timed event in the household clock, computed from the existing permission-filtered calendar."""
from datetime import date, datetime, time, timezone

from . import calendar, db


def _dates(start: date, repeat: str, today: date, until: date | None):
    if repeat == "none":
        if start >= today and (not until or start <= until):
            yield start
        return
    if repeat == "daily":
        index = max((today - start).days, 0)
    elif repeat == "weekly":
        index = max((today - start).days // 7, 0)
    elif repeat == "monthly":
        index = max((today.year - start.year) * 12 + today.month - start.month - 1, 0)
    else:
        index = max(today.year - start.year - 1, 0)
    while True:
        try:
            day = calendar.step(start, repeat, index)
        except (ValueError, OverflowError):
            return
        if until and day > until:
            return
        if day >= today:
            yield day
        index += 1


def next_up(conn, person_id: int | None, now: datetime | None = None, subject_id: int | None = None) -> dict:
    """No invented times: all-day entries are excluded; DST gaps are skipped, and folds use the next real instant."""
    zone = now.tzinfo if now is not None else calendar._local()
    moment = now if now is not None else datetime.now(zone).astimezone(zone)
    who, args = db.scope(conn, person_id, subject_id)
    chosen, earliest = None, None
    for row in conn.execute("SELECT * FROM events WHERE removed_at IS NULL AND start_time IS NOT NULL AND start_time != ''" + who, args):
        start, clock = date.fromisoformat(row["starts_on"]), time.fromisoformat(row["start_time"])
        until = date.fromisoformat(row["until"]) if row["until"] else None
        for day in _dates(start, row["repeat"], moment.date(), until):
            wall = datetime.combine(day, clock)
            instants = []
            for fold in (0, 1):
                local = wall.replace(tzinfo=zone, fold=fold) if zone else wall.replace(fold=fold).astimezone()
                back = local.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None)
                if back != wall or local.timestamp() < moment.timestamp():
                    continue
                instants.append(local)
            if not instants:
                continue
            at = min(instants, key=lambda x: x.timestamp())
            order = (at.timestamp(), row["id"])
            if earliest is None or order < earliest:
                earliest = order
                chosen = {key: row[key] for key in ("id", "title", "starts_on", "start_time", "end_time", "location", "note", "person_id", "for_ids", "repeat", "until", "priority", "alert")}
                chosen.update(on=day.isoformat(), at=at.isoformat())
            break
    if chosen is not None:
        ids = [int(v) for v in chosen["for_ids"].split(",") if v] if chosen["for_ids"] else ([chosen["person_id"]] if chosen["person_id"] else [])
        chosen["owners"] = [dict(row) for pid in ids if (row := conn.execute("SELECT id,nickname AS name FROM people WHERE id=? AND removed_at IS NULL", (pid,)).fetchone())]
        chosen["everyone"] = not ids
    return {"now": moment.isoformat(), "today": moment.date().isoformat(), "event": chosen}
