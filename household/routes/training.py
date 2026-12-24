# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Training data (ML8): the switch, what was collected, deleting it, and Ask's ✓ / ✗. Off until an admin switches it
on under More → Settings → Data and backup → Training data. Registered by create_app in household/server.py; see
household/routes/__init__.py. The rules are in household/training.py."""

from fastapi import APIRouter, HTTPException

from .. import db, pin, training
from ..schemas import AskCheckIn, ByIn, TrainingIn


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    held = ctx.held

    def view(c) -> dict:
        return training.state(c) | {"counts": training.counts(c, ctx.data_dir), "choices": training.CHOICES}

    @router.get("/api/training")
    def get_training(c: Db, by: int):
        """Whether training data is collected, whether receipt photos are kept, and how much there is so far."""
        ctx.admin_or_403(c, by)
        return view(c)

    @router.put("/api/training")
    def set_training(body: TrainingIn, c: Db):
        """Switches collecting training data, and keeping receipt photos for it, on or off."""
        with db.tx(c):
            ctx.admin_or_403(c, body.by)
            training.switch(c, body.on, body.photos, body.by, db.now())
        if not training.keeps_photos(c):
            held.clear()
        return view(c)

    @router.post("/api/training/delete")
    def delete_training(body: ByIn, c: Db):
        """Deletes every ✓ / ✗ and every kept receipt photo with its answer file. The questions themselves stay."""
        with db.tx(c):
            ctx.admin_or_403(c, body.by)
            gone = training.delete_all(c, ctx.data_dir, held)
        return view(c) | {"deleted": gone}

    @router.post("/api/ask/check")
    def check_answer(body: AskCheckIn, c: Db):
        """✓ or ✗ under one of your own answers, kept for training. Never for a child, and only while collecting is on."""
        if not training.is_on(c):
            raise HTTPException(404, "training_off")
        me = pin.signed_in.get()
        if me is not None and me["id"] != body.person_id:
            raise HTTPException(403, "not_you")
        if me is None and pin.has_pin(c, body.person_id):
            raise HTTPException(401, "who_needed")
        if (me and me["child"]) or training.is_child(c, body.person_id):
            raise HTTPException(403, "child_not_allowed")
        row = c.execute("SELECT person_id, action FROM requests WHERE id = ?", (body.request_id,)).fetchone()
        if not row or row["person_id"] != body.person_id:
            raise HTTPException(404, "not_found")  # only your own questions, and nobody learns whether another exists
        if not row["action"]:
            raise HTTPException(422, "nothing_to_check")
        if not body.right and body.meant is not None and body.meant not in training.CHOICES:
            raise HTTPException(422, "bad_choice")
        c.execute("UPDATE requests SET checked = ?, meant = ?, checked_at = ? WHERE id = ?",
                  ("right" if body.right else "wrong", None if body.right else body.meant, db.now(), body.request_id))
        return {"ok": True, "checked": "right" if body.right else "wrong", "meant": None if body.right else body.meant}

    app.include_router(router)
