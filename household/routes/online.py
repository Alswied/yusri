# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Online extras (P4): every feature that needs the internet, each off until an admin switches it on here, and only
here. Registered by create_app in household/server.py; see household/routes/__init__.py. The list is household/online.py."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from .. import db, online


class OnlineIn(BaseModel):
    by: int
    on: bool


class CheckIn(BaseModel):
    by: int


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    checked = {"last": None}  # the last Check the internet, until the next one or a restart
    switched_off = []  # what each extra does when it goes off: Web Push forgets the phones (P3)

    def online_state(c) -> dict:
        return {"extras": [{"key": k, "needs_internet": True, **v} for k, v in online.state(c).items()], "internet": checked["last"]}

    @router.get("/api/online")
    def get_online(c: Db):
        """The connected features (the only ones that use the internet) and whether each is on."""
        return online_state(c)

    @router.put("/api/online/{key}")
    def switch(key: str, body: OnlineIn, c: Db):
        """Only an admin switches an extra on or off. Off undoes what it set up: Tailscale as the HTTPS way, the phones'
        push subscriptions."""
        if key not in online.EXTRAS:
            raise HTTPException(404, "not_found")
        with db.tx(c):
            ctx.admin_or_403(c, body.by)
            online.switch(c, key, body.on, body.by, db.now())
            if not body.on:
                for undo in switched_off:
                    undo(c, key)
        ctx.refresh_home_names()
        return online_state(c)

    @router.post("/api/online/check")
    async def check(body: CheckIn, c: Db):
        """One TCP handshake with a push service, only when an admin taps Check the internet. Nothing is sent."""
        ctx.admin_or_403(c, body.by)
        result = await run_in_threadpool(online.reach)
        checked["last"] = {**result, "at": db.now()}
        return checked["last"]

    ctx.online_switched_off = switched_off
    app.include_router(router)
