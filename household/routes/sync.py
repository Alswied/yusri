# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sync with the server as the only truth (MS1), for the phones. Registered by create_app in household/server.py;
see household/routes/__init__.py.

A phone sends what it changed and what it last saw; the server takes or refuses each change and answers with
everything that phone has not seen. The rule is in household/sync.py: a change is taken only when nobody else
changed that row first. What comes back is `db.may_see`'s answer and nothing wider, and a child's phone never
receives money — the same boundary the pages keep, so sync can never show a phone more than the app would.

What it is for (FN-14): phones that keep their own copy of a home beside the server. No phone keeps a second copy of
a server home now (one way per home, chosen at setup), and the iPhone's one call here, saving a receipt it read
itself, has its own route (`POST /api/receipts`). Kept for iPhone apps up to server 1.2.2 and a possible Android app;
docs/dev/API.md says the rest. Whether to close it is still to be decided: don't remove it before that.
"""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from .. import moving, pin, sync


class SyncOp(BaseModel):
    """One change a phone made: which table, which row, what kind, and what the phone last saw of it."""
    table: str = Field(max_length=40)
    uuid: str = Field(min_length=8, max_length=64)
    kind: str = Field(pattern="^(insert|update|delete)$")
    base: str | None = None
    row: dict | None = None


class SyncIn(BaseModel):
    """One sync from one phone: which phone, how far it had got, and what it changed since."""
    device: str = Field(min_length=1, max_length=64)
    since: int = Field(default=0, ge=0)
    ops: list[SyncOp] = Field(default_factory=list, max_length=500)


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db

    @router.get("/api/sync/tables")
    def which_tables(c: Db):
        """Which tables sync, and the one sentence that says how a clash is settled."""
        me = pin.signed_in.get()
        return {"tables": list(sync.tables_for(me)),
                "append_only": list(sync.APPEND_ONLY), "rule": sync.RULE}

    @router.post("/api/sync")
    def do_sync(body: SyncIn, c: Db):
        """Takes a phone's changes, refusing each one somebody else got to first, and answers with what that phone has not seen."""
        me = pin.signed_in.get()  # the who_guard middleware has already refused a device that isn't signed in
        ops = [op.model_dump() for op in body.ops]
        if ops and moving.moved_out(c):  # a moved home is read only (FN-12): it answers, and takes no change
            answer = sync.run(c, body.device, body.since, [], me)
            refused = [sync.refuse(op, "moved_away") for op in ops]
            return answer | {"results": refused, "taken": 0, "refused": len(refused)}
        return sync.run(c, body.device, body.since, ops, me)

    app.include_router(router)
    return {}
