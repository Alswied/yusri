# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Web Push (P3, D2), an online extra: phones subscribe, an admin picks what a message carries, and a minute's check
sends what's due. Registered by create_app in household/server.py; see household/routes/__init__.py. The sending and
encryption are household/push.py. Nothing here reaches the internet while the extra is off."""

import json
import logging
import threading
import time
from datetime import date, datetime, time as clock, timedelta

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from .. import db, feeds, online, pin, push, push_devices, waste
from ..details import slot
from ..server import agenda

WORDS = {
    "en": {"today": "Today: {l}", "more": "and {n} more", "at": "{h} {t}", "test": "Notifications from Yusri work on this device.",
           "out": "Yusri has a reminder. Sign in on this device to see it."},
    "de": {"today": "Heute: {l}", "more": "und {n} weitere", "at": "{h} {t}", "test": "Mitteilungen von Yusri funktionieren auf diesem Gerät.",
           "out": "Yusri hat eine Erinnerung. Melde dich auf diesem Gerät an, um sie zu sehen."},
    "fr": {"today": "Aujourd'hui : {l}", "more": "et {n} de plus", "at": "{h} {t}", "test": "Les notifications de Yusri fonctionnent sur cet appareil.",
           "out": "Yusri a un rappel. Connectez-vous sur cet appareil pour le voir."},
    "es": {"today": "Hoy: {l}", "more": "y {n} más", "at": "{h} {t}", "test": "Las notificaciones de Yusri funcionan en este dispositivo.",
           "out": "Yusri tiene un recordatorio. Inicia sesión en este dispositivo para verlo."},
    "ar": {"today": "اليوم: {l}", "more": "و{n} غيرها", "at": "{h} {t}", "test": "إشعارات يُسري تعمل على هذا الجهاز.",
           "out": "لدى يُسري تذكير. سجّل الدخول على هذا الجهاز لتراه."},
}
MORNING, EVENING = 7, 21  # the day's summary goes out between 7:00 and 21:00, once
KINDS = ("day", "tasks", "events", "bins")  # what may send a push; each phone keeps at least one
AHEAD = 8  # days looked ahead: an alert may ring up to 7 days before
LATE = timedelta(minutes=15)  # a minute's check that ran late still sends; later than this it's skipped


def ring_at(day: str, start: str | None, alert: str | None, fallback: int | None) -> datetime | None:
    """When an item's alert rings, the same rule as the calendar link (feeds.trigger): its own alert in minutes before
    the start (a whole day starts at midnight, so -480 is 08:00 that morning), 'none' for never, else the fallback."""
    if alert == "none":
        return None
    minutes = int(alert) if alert else fallback
    if minutes is None:
        return None
    starts = datetime.combine(date.fromisoformat(day), datetime.strptime(start, "%H:%M").time() if start else clock(0))
    return starts - timedelta(minutes=minutes)


class PushMode(BaseModel):
    by: int
    mode: str


class Subscribe(BaseModel):
    person_id: int
    endpoint: str = Field(max_length=1000)
    p256dh: str = Field(max_length=200)
    auth: str = Field(max_length=100)
    kinds: list[str] | None = Field(None, min_length=1, max_length=len(KINDS))  # what had been chosen, when a phone's reminders come back


class Phone(BaseModel):
    endpoint: str = Field(max_length=1000)
    person_id: int | None = None


class Kinds(BaseModel):
    endpoint: str = Field(max_length=1000)
    kinds: list[str] = Field(min_length=1, max_length=len(KINDS))


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    sender = {"post": push.http_post, "thread": None}  # tests swap the post for a fake one

    def settings(c) -> dict:
        row = c.execute("SELECT value FROM settings WHERE key = 'webpush'").fetchone()
        return {"mode": "plain"} | (json.loads(row[0]) if row else {})

    def save(c, value: dict) -> None:
        c.execute("INSERT INTO settings (key, value, updated_at) VALUES ('webpush', ?, ?) ON CONFLICT (key) DO UPDATE SET "
                  "value = excluded.value, updated_at = excluded.updated_at", (json.dumps(value), db.now()))

    def keys(c) -> dict:
        """This home's VAPID keys, made the first time they're needed after the extra is on."""
        value = settings(c)
        if "keys" not in value:
            value["keys"] = push.new_keys()
            save(c, value)
        return value["keys"]

    def must_be_on(c) -> None:
        if not online.is_on(c, "webpush"):
            raise HTTPException(409, "online_extra_off")

    @router.get("/api/push")
    def push_state(c: Db, person_id: int | None = None, endpoint: str | None = None, request: Request = None):
        """`this_phone`: whether Yusri still knows the phone asking. A phone keeps its own subscription after the extra
        was switched off (which forgets every phone), so the page must not trust the phone's word alone."""
        on = online.is_on(c, "webpush")
        with db.tx(c):
            key = keys(c)["public"] if on else None
        phones = c.execute("SELECT COUNT(*) FROM push_subscriptions WHERE person_id = ?", (person_id,)).fetchone()[0] if person_id else 0
        row = c.execute("SELECT kinds FROM push_subscriptions WHERE endpoint = ? AND person_id = ?",
                        (endpoint, person_id)).fetchone() if endpoint and person_id else None
        if row and request and (pin.signed_in.get() or {}).get("id") == person_id:  # asked each time Yusri opens here: this device is in
            with db.tx(c):
                push_devices.tie(c, endpoint, request.cookies.get(pin.COOKIE))
        # `since`: when an admin switched the feature on. A phone brings its reminders back by itself only within the same spell.
        return {"on": on, "since": online.state(c)["webpush"]["at"] if on else None, "mode": settings(c)["mode"], "key": key, "phones": phones, "this_phone": bool(row),
                "kinds": row["kinds"].split(",") if row else []}

    @router.put("/api/push/kinds")
    def set_kinds(body: Kinds, c: Db):
        """What sends this device a push. At least one: to stop them all, the phone uses Stop on this device."""
        if not set(body.kinds) <= set(KINDS):
            raise HTTPException(422, "bad_kind")
        with db.tx(c):
            row = c.execute("SELECT person_id FROM push_subscriptions WHERE endpoint = ?", (body.endpoint,)).fetchone()
            if not row:
                raise HTTPException(404, "not_found")
            c.execute("UPDATE push_subscriptions SET kinds = ? WHERE endpoint = ?", (",".join(k for k in KINDS if k in body.kinds), body.endpoint))
        return push_state(c, row["person_id"], body.endpoint)

    @router.put("/api/push/mode")
    def set_mode(body: PushMode, c: Db):
        """An admin chooses: messages with no content, or the reminder text encrypted for the phone."""
        with db.tx(c):
            ctx.admin_or_403(c, body.by)
            if body.mode not in push.MODES:
                raise HTTPException(422, "bad_mode")
            save(c, settings(c) | {"mode": body.mode})
        return push_state(c)

    @router.post("/api/push/subscribe", status_code=201)
    def subscribe(body: Subscribe, c: Db, request: Request):
        """This phone, for this person. Only a push service's address is taken."""
        with db.tx(c):
            must_be_on(c)
            if not push.service_ok(body.endpoint):
                raise HTTPException(422, "not_a_push_service")
            if not c.execute("SELECT 1 FROM people WHERE id = ? AND removed_at IS NULL", (body.person_id,)).fetchone():
                raise HTTPException(404, "not_found")
            me = pin.signed_in.get()
            if me and me["id"] != body.person_id:
                raise HTTPException(403, "not_you")  # on a shared device only the person who is in gets reminders
            if body.kinds is not None and not set(body.kinds) <= set(KINDS):
                raise HTTPException(422, "bad_kind")
            c.execute("INSERT INTO push_subscriptions (person_id, endpoint, p256dh, auth, created_at) VALUES (?, ?, ?, ?, ?) "
                      "ON CONFLICT (endpoint) DO UPDATE SET person_id = excluded.person_id, p256dh = excluded.p256dh, auth = excluded.auth",
                      (body.person_id, body.endpoint, body.p256dh, body.auth, db.now()))
            if body.kinds:
                c.execute("UPDATE push_subscriptions SET kinds = ? WHERE endpoint = ?", (",".join(k for k in KINDS if k in body.kinds), body.endpoint))
            if me:
                push_devices.tie(c, body.endpoint, request.cookies.get(pin.COOKIE))
        return {"ok": True}

    @router.post("/api/push/unsubscribe")
    def unsubscribe(body: Phone, c: Db):
        """Stops push notifications on this device."""
        c.execute("DELETE FROM push_subscriptions WHERE endpoint = ?", (body.endpoint,))
        return {"ok": True}

    @router.post("/api/push/test")
    def test_message(body: Phone, c: Db):
        """One message to this device now, so the family sees it works (and what it looks like)."""
        must_be_on(c)
        row = c.execute("SELECT s.*, p.language FROM push_subscriptions s JOIN people p ON p.id = s.person_id WHERE endpoint = ?",
                        (body.endpoint,)).fetchone()
        if not row:
            raise HTTPException(404, "not_found")
        with db.tx(c):
            key, mode = keys(c), settings(c)["mode"]
        result = deliver(c, row, key, WORDS.get(row["language"], WORDS["en"])["test"] if mode == "text" else None)
        if result == "gone":
            raise HTTPException(410, "push_gone")  # the phone said no (notifications off for Yusri): it's forgotten
        if result == "no_internet":
            raise HTTPException(502, "push_no_internet")
        if result != "ok":
            logging.getLogger(__name__).warning("push test failed: %s", result)
            raise HTTPException(502, "push_failed")
        return {"ok": True}

    def deliver(c, sub, key: dict, text: str | None) -> str:
        result = push.send(dict(sub), key, text, sender["post"])
        if result == "gone":
            c.execute("DELETE FROM push_subscriptions WHERE id = ?", (sub["id"],))
        else:
            c.execute("UPDATE push_subscriptions SET last_sent_at = CASE WHEN ? = 'ok' THEN ? ELSE last_sent_at END, last_error = ? WHERE id = ?",
                      (result, db.now(), None if result == "ok" else result, sub["id"]))
        return result

    def due(c, person: dict, now: datetime, kinds: set[str]) -> list[tuple[str, str]]:
        """What this person should hear about now, as (key, text), from what the phone chose: once a day the day's
        list; each task's and appointment's own alert (an appointment with a time and none: an hour before); the bin
        days at the bin settings' alert (none: 18:00 the evening before). Code decides; a key never goes out twice."""
        words, today = WORDS.get(person["language"], WORDS["en"]), now.date()
        span = agenda(c, today, today + timedelta(days=AHEAD), person["id"])
        first = span["days"][0]
        out = []
        if "day" in kinds and MORNING <= now.hour < EVENING:
            titles = [t["title"] for t in span["overdue"] + first["tasks"]] + [e["title"] for e in first["events"]]
            if titles:
                shown = ", ".join(titles[:3]) + (" " + words["more"].format(n=len(titles) - 3) if len(titles) > 3 else "")
                out.append((f"day-{today}", words["today"].format(l=shown)))

        def rings(at: datetime | None) -> bool:
            return at is not None and at <= now < at + LATE
        bin_tasks = {r[0] for r in c.execute("SELECT task_id FROM waste_pickups WHERE task_id IS NOT NULL")}
        for day in span["days"]:
            if "events" in kinds:
                for e in day["events"]:
                    at = ring_at(day["date"], e["start_time"], e["alert"], 60 if e["start_time"] else None)
                    if rings(at):  # the time is in the key: an alert moved later rings again
                        out.append((f"event-{e['id']}-{day['date']}-{at:%H%M}", words["at"].format(h=e["start_time"], t=e["title"]) if e["start_time"] else e["title"]))
            if "tasks" in kinds:
                for t in day["tasks"]:
                    if t.get("later"):  # a later date of a repeating task: it rings once it is the current one
                        continue
                    at = ring_at(day["date"], None, t["alert"], None)
                    if t["id"] not in bin_tasks and rings(at):
                        out.append((f"task-{t['id']}-{day['date']}-{at:%H%M}", t["title"]))
        if "bins" in kinds:
            ws = waste.settings(c)
            if not waste.who(ws) or person["id"] in waste.who(ws):
                lang = slot(person["language"])
                chosen = {b["key"]: b["name_" + lang] for b in ws["bins"] if b.get("on")}
                days: dict[str, list[str]] = {}
                for r in c.execute("SELECT day, bin FROM waste_pickups WHERE removed_at IS NULL AND day BETWEEN ? AND ? ORDER BY day, id",
                                   (today.isoformat(), (today + timedelta(days=AHEAD)).isoformat())):
                    if r["bin"] in chosen and chosen[r["bin"]] not in days.setdefault(r["day"], []):
                        days[r["day"]].append(chosen[r["bin"]])
                for day, names in days.items():
                    at = ring_at(day, None, ws.get("alert"), 360)
                    if names and rings(at):
                        out.append((f"bins-{day}-{at:%H%M}", feeds.WORDS.get(person["language"], feeds.WORDS["en"])["bins"].format(b=", ".join(names))))
        return out

    def tick(now: datetime | None = None) -> int:
        """The minute's check: sends what's due to every subscribed phone. Off, or nobody subscribed: nothing at all. A device whose
        sign-in ran out only hears that there is something, and after 30 days nothing (push_devices)."""
        c = db.connect(ctx.path)
        sent = 0
        try:
            if not online.is_on(c, "webpush"):
                return 0
            now = now or datetime.now()
            with db.tx(c):
                key, mode = keys(c), settings(c)["mode"]
            phones = c.execute("SELECT s.*, p.language FROM push_subscriptions s JOIN people p ON p.id = s.person_id "
                               "WHERE p.removed_at IS NULL ORDER BY s.id").fetchall()
            with db.tx(c):
                signed = push_devices.states(c, phones)
                c.executemany("DELETE FROM push_subscriptions WHERE id = ?", [(i,) for i, how in signed.items() if how == "silent"])
            for sub in phones:
                if signed[sub["id"]] == "silent":
                    continue
                person = {"id": sub["person_id"], "language": sub["language"]}
                only = WORDS.get(person["language"], WORDS["en"])["out"] if signed[sub["id"]] == "out" else None
                for mark, text in due(c, person, now, set(sub["kinds"].split(","))):
                    mark = f"{mark}-{sub['id']}"  # each phone hears each reminder once
                    if c.execute("SELECT 1 FROM push_sent WHERE key = ?", (mark,)).fetchone():
                        continue
                    result = deliver(c, sub, key, only or (text if mode == "text" else None))
                    if result == "no_internet":
                        return sent  # no internet: try again next minute; everything else in Yusri carries on
                    c.execute("INSERT OR IGNORE INTO push_sent (key, at) VALUES (?, ?)", (mark, db.now()))
                    sent += result == "ok"
            c.execute("DELETE FROM push_sent WHERE at < ?", ((datetime.now() - timedelta(days=3)).isoformat(),))
            return sent
        finally:
            c.close()

    def watch() -> None:
        while True:
            try:
                tick()
            except Exception:  # noqa: BLE001  the watcher must keep running
                logging.getLogger("yusri").exception("push check failed")
            time.sleep(60)

    def start_watching() -> None:
        """Only for the real app (its own reader): tests and benchmarks call tick() themselves, with a fake sender."""
        if ctx.own_reader and not sender["thread"]:
            sender["thread"] = threading.Thread(target=watch, daemon=True)
            sender["thread"].start()

    def forget_phones(c, key: str) -> None:
        if key == "webpush":  # switched off: no phone stays subscribed, nothing is kept for sending
            c.execute("DELETE FROM push_subscriptions")
            c.execute("DELETE FROM push_sent")

    ctx.online_switched_off.append(forget_phones)
    ctx.push_tick, ctx.push_sender = tick, sender
    start_watching()
    app.include_router(router)
