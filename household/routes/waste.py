# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bin collection: the calendar, read and checked by a person, and a reminder the evening before. Registered by create_app in household/server.py; see household/routes/__init__.py."""

from datetime import date

from fastapi import APIRouter, File, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from .. import db, waste
from ..receipts import ReaderError
from ..schemas import PickupIn, PickupsIn, WasteSettingsIn
from ..server import MAX_UPLOAD


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    path = ctx.path
    reader = ctx.reader
    with_ai = ctx.with_ai

    # Waste collection: the calendar, read and checked by a person, and a task the evening before each chosen bin.
    def waste_view(c, everything: bool):
        since = "0000" if everything else date.today().isoformat()
        rows = [dict(r) for r in c.execute("SELECT id, day, bin, source FROM waste_pickups WHERE removed_at IS NULL AND day >= ? ORDER BY day, id", (since,))]
        return {"settings": waste.settings(c), "providers": {k: v["name"] for k, v in waste.PROVIDERS.items()},
                "presets": {k: v["bins"] for k, v in waste.PROVIDERS.items()}, "pickups": rows}

    @router.get("/api/waste")
    def get_waste(c: Db, all: bool = False):  # noqa: A002
        """The bin settings and the collection dates to come (all=true: past ones too)."""
        return waste_view(c, all)

    @router.put("/api/settings/waste")
    def set_waste(body: WasteSettingsIn, c: Db, language: str = "de"):
        """The bin settings and the collection dates to come."""
        with db.tx(c):
            value = body.model_dump()
            value["person_ids"] = waste.who(value)
            value["person_id"] = None
            if any(not c.execute("SELECT 1 FROM people WHERE id = ? AND removed_at IS NULL", (i,)).fetchone() for i in value["person_ids"]):
                raise HTTPException(404, "not_found")
            value = waste.save_settings(c, value)
            waste.sync_tasks(c, language)
            return value

    def waste_bins(c) -> list[dict]:
        return waste.settings(c)["bins"]

    @router.post("/api/waste/read")
    async def read_waste(file: UploadFile = File(...)):
        """A calendar in, one row per bin and day out. A PDF drawn like ALBA's is read by code, exactly; a photo, or a
        PDF code can't follow, by the local model. Nothing is saved here, and the file isn't kept."""
        data = await file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "too_large")
        c = db.connect(path)
        try:
            bins = waste_bins(c)
        finally:
            c.close()
        is_pdf = data.startswith(b"%PDF")
        if is_pdf:
            try:
                return await run_in_threadpool(waste.read_pdf, data, bins)
            except waste.WasteError as exc:
                if str(exc) == "unreadable_image":
                    raise HTTPException(422, "unreadable_image") from exc
        try:
            raw, used = await run_in_threadpool(with_ai(reader.read_waste, data, file.filename or ""))
        except ReaderError as exc:
            raise HTTPException(422 if str(exc) == "unreadable_image" else 503, str(exc)) from exc
        del data
        year = date.today().year
        rows = waste.parse_reading(raw, bins, year)
        if not rows:
            raise HTTPException(422, "no_dates")
        return {"year": year, "rows": rows, "method": "photo", "ai": used}

    @router.post("/api/waste/check")
    async def check_waste(file: UploadFile = File(...)):
        """The model looks over a calendar PDF code has read, one month at a time. It only adds notes: code's rows stay
        ticked, a day only the model saw is offered unticked."""
        data = await file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD or not data.startswith(b"%PDF"):
            raise HTTPException(422, "pdf_only")
        c = db.connect(path)
        try:
            bins = waste_bins(c)
        finally:
            c.close()
        try:
            code = (await run_in_threadpool(waste.read_pdf, data, bins))["rows"]
            months = await run_in_threadpool(waste.month_pictures, data, 2000)
        except waste.WasteError as exc:
            raise HTTPException(422, str(exc)) from exc
        seen = []
        for year, month, picture in months:
            # No extra hint: telling it to go row by row made it miss more (measured). The month comes from code.
            try:
                raw, _ = await run_in_threadpool(with_ai(reader.read_waste, picture, "month.png"))  # in the line of AI jobs (Q3)
            except ReaderError as exc:
                raise HTTPException(503, str(exc)) from exc
            seen += waste.parse_reading(raw, bins, year, month)
        return waste.compare(code, seen)

    @router.post("/api/waste/pickups", status_code=201)
    def add_pickups(body: PickupsIn, c: Db):
        """Saves collection dates, typed or read from a bin calendar."""
        with db.tx(c):
            keys = {b["key"] for b in waste_bins(c)}
            if any(r.bin not in keys for r in body.rows):
                raise HTTPException(422, "unknown_bin")
            added = waste.add(c, [r.model_dump() for r in body.rows], body.source, body.replace)
            waste.sync_tasks(c, body.language)
            return {"added": added}

    def one_pickup(c, pid: int):
        row = c.execute("SELECT * FROM waste_pickups WHERE id = ? AND removed_at IS NULL", (pid,)).fetchone()
        if not row:
            raise HTTPException(404, "not_found")
        return row

    @router.put("/api/waste/pickups/{pid}")
    def edit_pickup(pid: int, body: PickupIn, c: Db, language: str = "de"):
        """A moved day leaves its old reminder, unless another bin still needs it."""
        with db.tx(c):
            row = one_pickup(c, pid)
            if body.bin not in {b["key"] for b in waste_bins(c)}:
                raise HTTPException(422, "unknown_bin")
            c.execute("UPDATE waste_pickups SET day = ?, bin = ?, task_id = NULL WHERE id = ?", (body.day, body.bin, pid))
            old = row["task_id"]
            if old and not c.execute("SELECT 1 FROM waste_pickups WHERE task_id = ? AND removed_at IS NULL", (old,)).fetchone():
                c.execute("UPDATE tasks SET status = 'removed', closed_at = ? WHERE id = ? AND status = 'open'", (db.now(), old))
            waste.sync_tasks(c, language)
            return {"ok": True}

    @router.delete("/api/waste/pickups/{pid}")
    def remove_pickup(pid: int, c: Db, language: str = "de"):
        """Removes one collection date and its reminder."""
        with db.tx(c):
            one_pickup(c, pid)
            c.execute("UPDATE waste_pickups SET removed_at = ? WHERE id = ?", (db.now(), pid))
            waste.sync_tasks(c, language)
            return {"ok": True}

    app.include_router(router)
