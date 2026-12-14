# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Extras at home (H1–H5): each off until an admin switches it on under More → Extras, and the app works the same
without it. Registered by create_app in household/server.py; see household/routes/__init__.py. The list is household/extras.py."""

import os
import time

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .. import extras, names, pin
from ..receipts import ReaderError
from ..server import date, db, due_reminders, home_currency, own_address


class ExtraIn(BaseModel):
    by: int
    on: bool


class ByIn(BaseModel):
    by: int


class IdeasIn(BaseModel):
    language: str = Field("en", pattern="^(en|de|fr|es|ar)$")


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    reader = ctx.reader
    last_saved: dict = {}

    def off_404(c, key: str) -> None:
        if not extras.is_on(c, key):
            raise HTTPException(404, "extra_off")

    def on_list(c) -> int:
        return c.execute("SELECT COUNT(*) FROM shopping_items WHERE status = 'open'").fetchone()[0]

    def view(c, by: int | None = None) -> dict:
        admin = by is not None and bool(c.execute("SELECT 1 FROM people WHERE id = ? AND role = 'admin' AND removed_at IS NULL", (by,)).fetchone())
        out = {"extras": extras.state(c)}
        if extras.is_on(c, "ha"):
            link = extras.link(c)
            out["ha"] = {"read": link.get("read"), "made": link.get("made"), "token": link.get("token") if admin else None,
                         # what HA reads: plain HTTP on the home address, never localhost (HA in Docker is its own localhost) or
                         # Caddy's HTTPS (its local certificate is one HA doesn't trust)
                         "url": f"http://{own_address()}:{os.environ.get('HOUSEHOLD_PORT', '8080')}/api/ha/summary"}
        return out

    @router.get("/api/extras")
    def get_extras(c: Db, by: int | None = None):
        """Every extra and whether it's on. The Home Assistant token only for an admin."""
        return view(c, by)

    @router.put("/api/extras/{key}")
    def switch(key: str, body: ExtraIn, c: Db):
        """Switches one home extra on or off."""
        if key not in extras.EXTRAS:
            raise HTTPException(404, "not_found")
        with db.tx(c):
            ctx.admin_or_403(c, body.by)
            extras.switch(c, key, body.on, body.by, db.now())
        return view(c, body.by)

    @router.post("/api/extras/ha/token")
    def new_token(body: ByIn, c: Db):
        """A new token: the old one stops working at once."""
        off_404(c, "ha")
        with db.tx(c):
            ctx.admin_or_403(c, body.by)
            extras.new_token(c, db.now())
        return view(c, body.by)

    @router.get("/api/ha/summary")
    def ha_summary(c: Db, authorization: str | None = Header(None)):
        """For Home Assistant's RESTful sensor. Off → 404, a wrong token → 401. Yusri never calls HA."""
        off_404(c, "ha")
        given = authorization.removeprefix("Bearer ").strip() if authorization else None
        if not extras.token_ok(c, given):
            raise HTTPException(401, "bad_token")
        today = date.today()
        out = extras.summary(c, today, due_reminders(c, today), on_list(c))
        extras.mark_read(c, db.now(), time.monotonic(), last_saved)
        return out

    @router.get("/api/use-first")
    def use_first(c: Db, language: str = "en"):
        """What to use first: food expiring within 3 days, picked by code."""
        off_404(c, "use_first")
        items = extras.use_first_items(due_reminders(c, date.today()))
        return {"items": [i | {"name": names.shown(c, i["name"], language) or i["name"]} for i in items]}

    @router.post("/api/use-first/ideas")
    async def use_first_ideas(body: IdeasIn, c: Db):
        """Two dishes from the AI for those items. Nothing is saved; a number the items don't hold stops the answer."""
        off_404(c, "use_first")
        items = [i | {"name": names.shown(c, i["name"], body.language) or i["name"]} for i in extras.use_first_items(due_reminders(c, date.today()))]
        if not items:
            return {"text": None, "unsure": False}
        try:
            text = await run_in_threadpool(extras.use_first_ideas, reader.write, items, body.language)
        except ReaderError as exc:
            raise HTTPException(503, str(exc)) from exc
        return {"text": text, "unsure": text is None}

    @router.get("/api/cheapest")
    def cheapest(c: Db, language: str = "en"):
        """Which shop would have been cheapest for the usual basket, counted by code."""
        off_404(c, "cheapest")
        return extras.cheapest(c, date.today(), lambda name: names.shown(c, name, language) or name) | {"currency": home_currency(c)}

    @router.get("/api/digest")
    def digest(c: Db):
        """The Sunday digest. Home shows it on Sundays; it can be read any day."""
        off_404(c, "digest")
        today = date.today()
        return extras.digest(c, today) | {"sunday": today.weekday() == 6, "currency": home_currency(c)}

    @router.get("/api/kids-view")
    def kids_view(c: Db, person_id: int):
        """A child's Home when the kids' view is on: routines as stickers with a streak, nothing about money or medicine."""
        person_id = pin.own(person_id)
        child = c.execute("SELECT born_on FROM people WHERE id = ? AND removed_at IS NULL", (person_id,)).fetchone()
        if not extras.is_on(c, "kids_view") or not child or not child["born_on"]:
            return {"on": False}
        return {"on": True, "routines": extras.stickers(c, ctx.routines_for(c, person_id), date.today())}

    app.include_router(router)
