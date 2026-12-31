# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The family calendar on the phones (F4): one private link per person, `/cal/<token>.ics`, that the phone's own
calendar app subscribes to. One way only: the phone reads, nothing comes back.

A feed holds what that person sees in Yusri (`db.for_person`): their own entries, the family's and, for a parent,
the children's. Bin days and imported plans can be left out. Alerts are written into each entry, so the phone rings by
itself: an entry's own alert, else the link's. Yusri itself never rings them. The link works on the home network only: Google Calendar's "From URL" fetches from Google's servers, which
can't reach a home and would send the family's calendar out, so the page says to use the phone's own subscription.
"""

import secrets
from datetime import date, datetime, timedelta, timezone

from . import calendar as cal
from . import contracts as deals
from . import db, waste
from .details import slot

BACK = 365  # how far back a feed reaches: a phone needn't hold years of past entries
WORDS = {
    "en": {"task": "To do: {t}", "bins": "Bin collection: {b}", "name": "Yusri · {n}", "family": "Yusri", "open": "Open in Yusri: {u}",
           "cancel": "Last day to cancel: {n}", "expires": "{n} expires on {d}"},
    "de": {"task": "Zu tun: {t}", "bins": "Müllabfuhr: {b}", "name": "Yusri · {n}", "family": "Yusri", "open": "In Yusri öffnen: {u}",
           "cancel": "Letzter Tag zum Kündigen: {n}", "expires": "{n} läuft am {d} ab"},
    "fr": {"task": "À faire : {t}", "bins": "Collecte des poubelles : {b}", "name": "Yusri · {n}", "family": "Yusri", "open": "Ouvrir dans Yusri : {u}",
           "cancel": "Dernier jour pour résilier : {n}", "expires": "{n} expire le {d}"},
    "es": {"task": "Por hacer: {t}", "bins": "Recogida de los contenedores: {b}", "name": "Yusri · {n}", "family": "Yusri", "open": "Abrir en Yusri: {u}",
           "cancel": "Último día para cancelar: {n}", "expires": "{n} caduca el {d}"},
    "ar": {"task": "للتنفيذ: {t}", "bins": "جمع الحاويات: {b}", "name": "يُسري · {n}", "family": "يُسري", "open": "افتح في يُسري: {u}",
           "cancel": "آخر يوم للإلغاء: {n}", "expires": "تنتهي صلاحية {n} في {d}"},
}


def new_token() -> str:
    return secrets.token_urlsafe(24)


def _day(text: str) -> str:
    return text.replace("-", "")


def _alarm(trigger: str, title: str) -> list[str]:
    return ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{cal._escape(title)}", f"TRIGGER:{trigger}", "END:VALARM"]


def trigger(alert: str | None, timed: bool, link_alerts: bool) -> str | None:
    """When the phone rings for one entry. Its own alert wins: minutes before the start (a whole day starts at
    midnight, so -480 is 08:00 that morning), or 'none'. Without one, the link's choice: an hour before a time, the
    evening before (18:00) a whole day."""
    if alert == "none":
        return None
    if alert:
        minutes = int(alert)
        return f"-PT{minutes}M" if minutes > 0 else f"PT{-minutes}M" if minutes < 0 else "PT0M"
    if not link_alerts:
        return None
    return "-PT1H" if timed else "-PT6H"


def _entry(uid: str, title: str, day: str, *, start: str | None = None, end: str | None = None, place: str | None = None,
           note: str | None = None, repeat: str = "none", until: str | None = None, alerts: bool = True, alert: str | None = None, stamp: str = "",
           link: str | None = None, open_words: str = "{u}") -> list[str]:
    lines = ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{stamp}"]
    if start:  # the family's local time, written without a zone, as the phone shows it
        lines.append(f"DTSTART:{_day(day)}T{start.replace(':', '')}00")
        if end and end > start:
            lines.append(f"DTEND:{_day(day)}T{end.replace(':', '')}00")
    else:
        lines += [f"DTSTART;VALUE=DATE:{_day(day)}", f"DTEND;VALUE=DATE:{_day((date.fromisoformat(day) + timedelta(days=1)).isoformat())}"]
    lines.append(f"SUMMARY:{cal._escape(title)}")
    if place:
        lines.append(f"LOCATION:{cal._escape(place)}")
    if note or link:  # the link opens Yusri at that entry, where it's ticked off with one tap (D2): the feed stays one-way
        text = "\n\n".join(x for x in (note, open_words.format(u=link) if link else None) if x)
        lines.append(f"DESCRIPTION:{cal._escape(text)}")
    if link:
        lines.append(f"URL:{link}")
    if repeat in cal.FREQ:
        stop = f";UNTIL={_day(until)}{'T235959' if start else ''}" if until else ""
        lines.append(f"RRULE:FREQ={cal.FREQ[repeat]}{stop}")
    when = trigger(alert, bool(start), alerts)
    if when:
        lines += _alarm(when, title)
    return lines + ["END:VEVENT"]


def build(conn, person_id: int | None, *, language: str = "en", bins: bool = True, plans: bool = True, alerts: bool = True,
          entries: bool = True, name: str | None = None, today: date | None = None, base: str | None = None, contracts: bool = False) -> str:
    """The .ics text of one feed, made fresh each time a phone asks."""
    today, words = today or date.today(), WORDS.get(language, WORDS["en"])
    oldest = (today - timedelta(days=BACK)).isoformat()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    who, extra = db.scope(conn, person_id)
    imported = {"events": set(), "tasks": set()}
    if not plans:
        for r in conn.execute("SELECT event_id, task_id FROM imported_rows WHERE removed_at IS NULL"):
            imported["events"].add(r["event_id"])
            imported["tasks"].add(r["task_id"])
    bin_tasks = set() if bins else {r[0] for r in conn.execute("SELECT task_id FROM waste_pickups WHERE task_id IS NOT NULL")}
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Yusri//Household//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
             f"X-WR-CALNAME:{cal._escape(words['name'].format(n=name) if name else words['family'])}",
             "REFRESH-INTERVAL;VALUE=DURATION:PT1H", "X-PUBLISHED-TTL:PT1H"]
    keep = "" if entries else " AND 0"  # a child whose Calendar a parent hid gets only the bin days
    for e in conn.execute(f"SELECT * FROM events WHERE removed_at IS NULL{keep} AND (starts_on >= ? OR (repeat != 'none' AND "
                          f"(until IS NULL OR until >= ?))){who} ORDER BY starts_on, id", (oldest, oldest, *extra)):
        if e["id"] in imported["events"]:
            continue
        lines += _entry(e["uid"], e["title"], e["starts_on"], start=e["start_time"], end=e["end_time"], place=e["location"],
                        note=e["note"], repeat=e["repeat"], until=e["until"], alerts=alerts, alert=e["alert"], stamp=stamp,
                        link=base and f"{base}/?open=event-{e['id']}", open_words=words["open"])
    for t in conn.execute(f"SELECT * FROM tasks WHERE status = 'open'{keep} AND due_on >= ?{who} ORDER BY due_on, id", (oldest, *extra)):
        if t["id"] in imported["tasks"] or t["id"] in bin_tasks:
            continue
        lines += _entry(f"task-{t['id']}@yusri", words["task"].format(t=t["title"]), t["due_on"], note=t["note"],
                        alerts=alerts, alert=t["alert"], stamp=stamp, link=base and f"{base}/?open=task-{t['id']}", open_words=words["open"])
    ws = waste.settings(conn)
    if bins and (person_id is None or not waste.who(ws) or person_id in waste.who(ws)):  # the people who put them out, or all
        chosen = {b["key"]: b["name_" + slot(language)] for b in ws["bins"] if b.get("on")}
        days: dict[str, list[str]] = {}
        for r in conn.execute("SELECT day, bin FROM waste_pickups WHERE removed_at IS NULL AND day >= ? ORDER BY day, id",
                              ((today - timedelta(days=7)).isoformat(),)):
            if r["bin"] in chosen and chosen[r["bin"]] not in days.setdefault(r["day"], []):
                days[r["day"]].append(chosen[r["bin"]])
        for day, names in days.items():
            if names:
                lines += _entry(f"bins-{day}@yusri", words["bins"].format(b=", ".join(names)), day, alerts=alerts, alert=ws.get("alert"), stamp=stamp,
                                link=base and f"{base}/?open=waste", open_words=words["open"])
    if contracts:  # a grown-up's link only (C1, C6, C7): the family's, their own, and the children's
        kids = {r[0] for r in conn.execute("SELECT id FROM people WHERE born_on IS NOT NULL")}
        for item in deals.listing(conn, today)["items"]:
            if not (item["person_id"] is None or item["person_id"] == person_id or item["person_id"] in kids):
                continue
            if item["kind"] == "contract" and item["cancel_by"] and not item["passed"]:
                lines += _entry(f"contract-{item['id']}-{item['cancel_by']}@yusri", words["cancel"].format(n=item["name"]), item["cancel_by"],
                                alerts=alerts, stamp=stamp, link=base and f"{base}/?open=contract-{item['id']}", open_words=words["open"])
            elif item["remind_on"] and item["status"] == "running" and item["expires_on"] >= today.isoformat():
                shown = date.fromisoformat(item["expires_on"]).strftime({"de": "%d.%m.%Y", "fr": "%d/%m/%Y", "es": "%d/%m/%Y", "ar": "%d/%m/%Y"}.get(language, "%d %b %Y"))
                lines += _entry(f"{item['kind']}-{item['id']}-{item['remind_on']}@yusri", words["expires"].format(n=item["name"], d=shown), item["remind_on"],
                                alerts=alerts, stamp=stamp, link=base and f"{base}/?open=contract-{item['id']}", open_words=words["open"])
    lines.append("END:VCALENDAR")
    return "\r\n".join(cal._fold(line) for line in lines) + "\r\n"
