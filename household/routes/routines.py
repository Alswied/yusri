# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Routines: ticks by day, progress, and the routines file. Registered by create_app in household/server.py; see household/routes/__init__.py."""

import csv
import io
import json
import re
import sqlite3
from datetime import date

import logging
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from .. import db, pin, routine_icons, routines, stars
from ..schemas import FamilyRoutineEditIn, FamilyRoutineIn, RewardEditIn, RewardIn, RoutineDay, RoutineIn, RoutineOrderIn
from ..server import MAX_UPLOAD


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    data_dir = ctx.data_dir

    def routines_for(c, person_id: int | None = None, subject_id: int | None = None):
        who, extra = db.scope(c, person_id, subject_id)
        return c.execute(f"SELECT r.*, (EXISTS(SELECT 1 FROM routine_custom_icons i WHERE i.routine_id=r.id) OR EXISTS(SELECT 1 FROM family_routines f WHERE f.id=r.family_routine_id AND f.image IS NOT NULL)) AS has_custom_icon "
                         f"FROM routines r WHERE r.removed_at IS NULL{who} ORDER BY r.start_time IS NULL, r.start_time, r.name COLLATE NOCASE",
                         extra).fetchall()

    def one_routine(c, rid: int):
        row = c.execute("SELECT r.*, (EXISTS(SELECT 1 FROM routine_custom_icons i WHERE i.routine_id=r.id) OR EXISTS(SELECT 1 FROM family_routines f WHERE f.id=r.family_routine_id AND f.image IS NOT NULL)) AS has_custom_icon "
                        "FROM routines r WHERE r.id = ? AND r.removed_at IS NULL", (rid,)).fetchone()
        if not row or not pin.plan_visible(c, row):
            raise HTTPException(404, "not_found")
        return row

    def routine_rights(c, body, old=None):
        me = pin.signed_in.get()
        if me and me["child"]:
            if not pin.plan_visible(c, {"person_id": body.person_id, "for_ids": None}):
                raise HTTPException(403, "child_not_allowed")
            expected = old["stars"] if old else 1
            if "stars" in body.model_fields_set and body.stars != expected:
                raise HTTPException(403, "child_not_allowed")
            body.stars = expected

    def keep_routines_file(c) -> None:
        """A failure here must never lose the tick itself, so it's logged rather than raised."""
        try:
            routines.save_file(c, data_dir / "exports", db.now())
        except OSError:
            logging.getLogger("yusri").exception("routines file not saved")

    @router.get("/api/export/routines.json")
    def export_routines(c: Db):
        """Every routine and its ticks as a JSON file to keep or restore."""
        return Response(json.dumps(routines.export_all(c, db.now()), ensure_ascii=False, indent=1), media_type="application/json",
                        headers={"content-disposition": 'attachment; filename="yusri-routines.json"'})

    @router.get("/api/export/routines.csv")
    def export_routines_csv(c: Db):
        """The routines' ticks as a CSV file, one row per time and day."""
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["date", "routine", "time_name", "time", "kind", "done", "duration_minutes", "ticked_by"])
        writer.writerows(routines.csv_rows(c, date.today()))
        return Response(out.getvalue(), media_type="text/csv", headers={"content-disposition": 'attachment; filename="yusri-routines.csv"'})

    @router.post("/api/import/routines")
    async def import_routines(c: Db, file: UploadFile = File(...)):
        """Restores a saved file into this app. It only adds, so a wrong file can't remove anything."""
        raw = await file.read(MAX_UPLOAD + 1)
        try:
            data = json.loads(raw.decode("utf-8"))
            if data.get("file") != "yusri-routines" or data.get("version") != routines.FILE_VERSION or not isinstance(data.get("routines"), list):
                raise ValueError
        except ValueError as exc:
            raise HTTPException(422, "bad_file") from exc
        try:
            with db.tx(c):
                result = routines.import_all(c, data, db.now())
        except (KeyError, TypeError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(422, "bad_file") from exc
        keep_routines_file(c)
        return result

    def family_routine(c, fid: int):
        row = c.execute("SELECT id, name, stars, image IS NOT NULL AS has_image, created_at FROM family_routines "
                        "WHERE id = ? AND removed_at IS NULL", (fid,)).fetchone()
        if not row:
            raise HTTPException(404, "not_found")
        return row

    def save_icon(c, image: bytes, replaces: int, write) -> None:
        """Keeps the family's routine pictures under one storage limit, own and family pictures together."""
        if routines.icon_storage_used(c) - replaces + len(image) > routine_icons.MAX_ICON_STORAGE:
            raise HTTPException(413, "routine_icon_storage_limit")
        write()

    async def read_icon(file: UploadFile) -> bytes:
        try:
            raw = await file.read(routine_icons.MAX_UPLOAD_BYTES + 1)
        finally:
            await file.close()
        return await run_in_threadpool(routine_icons.prepare, raw)

    @router.get("/api/routines/family")
    def list_family_routines(c: Db):
        """Family routines: kept once with their picture, ready to add to anyone."""
        return [dict(r) | {"has_image": bool(r["has_image"])} for r in c.execute(
            "SELECT id, name, stars, image IS NOT NULL AS has_image, created_at FROM family_routines "
            "WHERE removed_at IS NULL ORDER BY name COLLATE NOCASE")]

    @router.post("/api/routines/family", status_code=201)
    def add_family_routine(body: FamilyRoutineIn, c: Db):
        """Adds a family routine. Its picture is sent next, on its own."""
        if c.execute("SELECT 1 FROM family_routines WHERE removed_at IS NULL AND lower(name) = lower(?)", (body.name.strip(),)).fetchone():
            raise HTTPException(409, "family_routine_exists")
        me = pin.signed_in.get()
        fid = c.execute("INSERT INTO family_routines (name, stars, created_by, created_at) VALUES (?, ?, ?, ?)",
                        (body.name.strip(), 1 if me and me["child"] else body.stars, me["id"] if me else None, db.now())).lastrowid
        return {"id": fid}

    @router.post("/api/routines/family/{fid}/icon")
    async def upload_family_icon(fid: int, c: Db, file: UploadFile = File(...)):
        """The family routine's PNG, kept once for everyone who has the routine."""
        row = family_routine(c, fid)
        if routine_icons.is_everyday(row["name"]):
            raise HTTPException(409, "routine_icon_locked")
        image = await read_icon(file)
        with db.tx(c):
            old = c.execute("SELECT COALESCE(length(image),0) FROM family_routines WHERE id=?", (fid,)).fetchone()[0]
            save_icon(c, image, old, lambda: c.execute("UPDATE family_routines SET image=? WHERE id=?", (image, fid)))
        return {"ok": True, "has_image": True}

    @router.get("/api/routines/family/{fid}/icon")
    def family_icon(fid: int, c: Db):
        """Serves a family routine's picture."""
        row = c.execute("SELECT image FROM family_routines WHERE id=? AND image IS NOT NULL", (fid,)).fetchone()
        if not row:
            raise HTTPException(404, "not_found")
        return Response(bytes(row["image"]), media_type="image/png",
                        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})

    @router.patch("/api/routines/family/{fid}")
    def edit_family_routine(fid: int, body: FamilyRoutineEditIn, c: Db):
        """Changes a family routine's name and stars for everyone who has it; their days, times and order stay."""
        me = pin.signed_in.get()
        if me and me["child"]:
            raise HTTPException(403, "child_not_allowed")  # it changes other people's routines too
        old = family_routine(c, fid)
        name = body.name.strip()
        if c.execute("SELECT 1 FROM family_routines WHERE removed_at IS NULL AND id != ? AND lower(name) = lower(?)", (fid, name)).fetchone():
            raise HTTPException(409, "family_routine_exists")
        if old["has_image"] and name != old["name"] and routine_icons.is_everyday(name):
            raise HTTPException(409, "routine_icon_locked")
        with db.tx(c):
            c.execute("UPDATE family_routines SET name = ?, stars = ? WHERE id = ?", (name, body.stars, fid))
            # A routine someone renamed or gave other stars by hand keeps what they chose.
            c.execute("UPDATE routines SET name = ? WHERE family_routine_id = ? AND removed_at IS NULL AND name = ?", (name, fid, old["name"]))
            if old["stars"] != body.stars:
                ids = [r["id"] for r in c.execute("SELECT id FROM routines WHERE family_routine_id = ? AND removed_at IS NULL AND stars = ?",
                                                  (fid, old["stars"])).fetchall()]
                for rid in ids:
                    c.execute("UPDATE routines SET stars = ? WHERE id = ?", (body.stars, rid))
                    # As when one routine's stars change: stars already earned stay, open ticks take the new rate.
                    c.execute("UPDATE routine_ticks SET earned_stars=CASE WHEN earned_person_id IS NOT NULL THEN ? ELSE 0 END "
                              "WHERE routine_id=? AND done=0", (body.stars, rid))
        keep_routines_file(c)
        return {"id": fid, "name": name, "stars": body.stars}

    @router.delete("/api/routines/family/{fid}")
    def remove_family_routine(fid: int, c: Db):
        """Takes it off the family list. Routines already added from it keep their name, stars and picture."""
        family_routine(c, fid)
        c.execute("UPDATE family_routines SET removed_at = ? WHERE id = ?", (db.now(), fid))
        return {"ok": True}

    @router.get("/api/routines")
    def list_routines(c: Db, month: str | None = None, person_id: int | None = None):
        """Each routine with its progress for one month."""
        today = date.today()
        month = month or today.isoformat()[:7]
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
            raise HTTPException(422, "bad_period")
        return [dict(r) | {"has_custom_icon": bool(r["has_custom_icon"]), "progress": routines.progress(c, r, month, today)}
                for r in routines_for(c, *pin.viewing(person_id))]

    def routines_on(c, day: date, person_id: int | None):
        if not pin.child_sees("routines"):  # a child whose parent hid routines sees none on Home either
            return []
        viewer, subject = pin.viewing(person_id)
        return [dict(r) | routines.day_view(c, r, day) for r in routines_for(c, viewer, subject) if routines.is_due(r, day)]

    @router.get("/api/routines/today")
    def routines_today(c: Db, person_id: int | None = None):
        """Today's routines with the status of each time."""
        return routines_on(c, date.today(), person_id)

    @router.get("/api/routines/on/{day}")
    def routines_on_day(day: str, c: Db, person_id: int | None = None):
        """What's planned for one date, with the status of each time."""
        try:
            return routines_on(c, date.fromisoformat(day), person_id)
        except ValueError as exc:
            raise HTTPException(422, "bad_date") from exc

    @router.post("/api/routines", status_code=201)
    def add_routine(body: RoutineIn, c: Db):
        """Adds a routine: a name, weekdays, times and an optional start and end."""
        routine_rights(c, body)
        body.created_by = pin.actor(body.created_by)
        if body.family_routine_id is not None:
            family_routine(c, body.family_routine_id)
        rid = c.execute("INSERT INTO routines (name, person_id, days, slots, weeks, start_time, duration_minutes, starts_on, ends_on, note, created_by, created_at, stars, family_routine_id) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (body.name, body.person_id, ",".join(map(str, body.days)), body.slots_json(), body.weeks, body.start_time, body.duration_minutes,
                         body.starts_on or date.today().isoformat(), body.ends_on, body.note, body.created_by, db.now(), body.stars, body.family_routine_id)).lastrowid
        keep_routines_file(c)
        return {"id": rid}

    @router.post("/api/routines/order")
    def order_routines(body: RoutineOrderIn, c: Db):
        """Saves the order of one person's routines, the same on every device and on Home."""
        me = pin.signed_in.get()
        if me and me["child"] and not pin.plan_visible(c, {"person_id": body.person_id, "for_ids": None}):
            raise HTTPException(403, "child_not_allowed")
        with db.tx(c):
            theirs = {r["id"] for r in c.execute("SELECT id FROM routines WHERE person_id = ? AND removed_at IS NULL", (body.person_id,))}
            if len(set(body.ids)) != len(body.ids) or not set(body.ids) <= theirs:
                raise HTTPException(422, "not_theirs")
            for position, rid in enumerate(body.ids):
                c.execute("UPDATE routines SET position = ? WHERE id = ?", (position, rid))
        return {"ok": True}

    @router.put("/api/routines/{rid}")
    def edit_routine(rid: int, body: RoutineIn, c: Db):
        """Changes a routine. What was ticked stays."""
        old = one_routine(c, rid)
        routine_rights(c, body, old)
        with db.tx(c):
            c.execute("UPDATE routines SET name = ?, person_id = ?, days = ?, slots = ?, weeks = ?, start_time = ?, duration_minutes = ?, starts_on = ?, ends_on = ?, note = ?, stars = ? WHERE id = ?",
                      (body.name, body.person_id, ",".join(map(str, body.days)), body.slots_json(), body.weeks, body.start_time, body.duration_minutes,
                       body.starts_on or old["starts_on"], body.ends_on, body.note, body.stars, rid))
            if old["stars"] != body.stars:
                # Completed awards stay frozen; undone ticks adopt the new rate without changing their original owner/name.
                c.execute("UPDATE routine_ticks SET earned_stars=CASE WHEN earned_person_id IS NOT NULL THEN ? ELSE 0 END "
                          "WHERE routine_id=? AND done=0", (body.stars, rid))
            if old["has_custom_icon"] and body.name != old["name"] and routine_icons.is_everyday(body.name):
                c.execute("DELETE FROM routine_custom_icons WHERE routine_id=?", (rid,))
        keep_routines_file(c)
        return {"ok": True}

    @router.post("/api/routines/{rid}/icon")
    async def upload_routine_icon(rid: int, c: Db, file: UploadFile = File(...)):
        """Add or replace a small PNG for a custom routine; packaged everyday artwork cannot be changed."""
        routine = one_routine(c, rid)
        if routine_icons.is_everyday(routine["name"]):
            raise HTTPException(409, "routine_icon_locked")
        image = await read_icon(file)
        with db.tx(c):
            existing = c.execute("SELECT length(image) FROM routine_custom_icons WHERE routine_id=?", (rid,)).fetchone()
            save_icon(c, image, existing[0] if existing else 0, lambda: c.execute(
                "INSERT INTO routine_custom_icons(routine_id,image,created_at) VALUES (?,?,?) "
                "ON CONFLICT(routine_id) DO UPDATE SET image=excluded.image,created_at=excluded.created_at", (rid, image, db.now())))
        keep_routines_file(c)
        return {"ok": True, "has_custom_icon": True}

    @router.delete("/api/routines/{rid}/icon")
    def remove_routine_icon(rid: int, c: Db):
        """Remove a custom routine image and return it to its text or built-in illustration."""
        one_routine(c, rid)
        c.execute("DELETE FROM routine_custom_icons WHERE routine_id=?", (rid,))
        keep_routines_file(c)
        return {"ok": True, "has_custom_icon": False}

    @router.get("/api/routines/{rid}/icon")
    def routine_icon(rid: int, c: Db):
        """Serve one custom routine PNG to people allowed to see that routine."""
        routine = one_routine(c, rid)
        row = c.execute("SELECT image FROM routine_custom_icons WHERE routine_id=? UNION ALL SELECT image FROM family_routines "
                        "WHERE id=? AND image IS NOT NULL", (rid, routine["family_routine_id"])).fetchone()
        if not row:
            raise HTTPException(404, "not_found")
        return Response(bytes(row["image"]), media_type="image/png",
                        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})

    @router.delete("/api/routines/{rid}")
    def remove_routine(rid: int, c: Db):
        """It stops being planned. What was ticked stays in the record."""
        one_routine(c, rid)
        c.execute("UPDATE routines SET removed_at = ? WHERE id = ?", (db.now(), rid))
        keep_routines_file(c)
        return {"ok": True}

    @router.put("/api/routines/{rid}/days/{day}")
    def tick_routine(rid: int, day: str, body: RoutineDay, c: Db):
        """A person's word that it happened. A day that hasn't come yet can't be ticked."""
        routine = one_routine(c, rid)
        if body.slot not in [s["name"] for s in routines.slots_of(routine)]:
            raise HTTPException(422, "unknown_time")
        try:
            when = date.fromisoformat(day)
        except ValueError as exc:
            raise HTTPException(422, "bad_date") from exc
        if when > date.today():
            raise HTTPException(422, "future_day")
        key = (rid, when.isoformat(), body.slot)
        effect = None
        tick = "SELECT done, earned_person_id, earned_stars FROM routine_ticks WHERE routine_id=? AND on_date=? AND slot=?"
        with db.tx(c):
            before = c.execute(tick, key).fetchone()
            c.execute("INSERT INTO routine_ticks (routine_id, on_date, slot, done, person_id, at) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (routine_id, on_date, slot) "
                      "DO UPDATE SET done = excluded.done, person_id = excluded.person_id, at = excluded.at", (*key, body.done, pin.actor(body.person_id), db.now()))
            if not body.done and before and before["done"] and before["earned_stars"] != routine["stars"]:
                # Undo removes the old award. If its rate changed while it was complete, a later retick uses today's rate.
                c.execute("UPDATE routine_ticks SET earned_stars=CASE WHEN earned_person_id IS NOT NULL THEN ? ELSE 0 END "
                          "WHERE routine_id=? AND on_date=? AND slot=?", (routine["stars"], *key))
            if body.done and not (before and before["done"]):
                effect = stars.celebration(c, c.execute(tick, key).fetchone())
        keep_routines_file(c)
        return {"ok": True, "celebration": effect}

    # Stars and rewards (KR1): a child reads only their own; only a grown-up sets or gives a reward (pin refuses a child).
    def star_child(c, pid: int):
        me = pin.signed_in.get()
        if me and me["child"] and me["id"] != pid:
            raise HTTPException(404, "not_found")
        row = c.execute("SELECT id, nickname AS name FROM people WHERE id = ? AND born_on IS NOT NULL AND role != 'admin' AND removed_at IS NULL", (pid,)).fetchone()
        if not row:
            raise HTTPException(404, "not_found")
        return dict(row)

    @router.get("/api/stars")
    def star_cards(c: Db):
        """Each child's stars and next reward; a child gets only their own card."""
        if not pin.child_sees("routines"):
            return []
        me = pin.signed_in.get()
        return [stars.card(c, dict(p)) for p in stars.children(c) if not (me and me["child"] and me["id"] != p["id"])]

    @router.get("/api/stars/{pid}")
    def star_page(pid: int, c: Db):
        """One child's stars, rewards (each with whether it's reached) and what earned and spent them."""
        child = star_child(c, pid)
        have = stars.balance(c, pid)
        return stars.card(c, child) | {"rewards": [r | {"reached": r["stars"] <= have} for r in stars.rewards(c, pid)], "history": stars.history(c, pid), "since": stars.since(c)}

    @router.post("/api/stars/{pid}/rewards", status_code=201)
    def add_reward(pid: int, body: RewardIn, c: Db):
        """A reward for a child, set by a grown-up."""
        star_child(c, pid)
        return {"id": c.execute("INSERT INTO rewards (person_id, name, stars, effect, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                                (pid, body.name.strip(), body.stars, body.effect, pin.actor(body.created_by), db.now())).lastrowid}

    @router.patch("/api/rewards/{wid}")
    def edit_reward(wid: int, body: RewardEditIn, c: Db):
        """Changes a reward's name, stars or celebration. Rewards already given keep their name and stars in the history."""
        row = c.execute("SELECT id, person_id, name, stars, effect FROM rewards WHERE id = ? AND removed_at IS NULL", (wid,)).fetchone()
        if not row:
            raise HTTPException(404, "not_found")
        star_child(c, row["person_id"])
        name = row["name"] if body.name is None else body.name.strip()
        if not name:
            raise HTTPException(422, "empty_name")
        stars = body.stars or row["stars"]
        effect = body.effect or row["effect"]
        c.execute("UPDATE rewards SET name = ?, stars = ?, effect = ? WHERE id = ?", (name, stars, effect, wid))
        return {"id": wid, "name": name, "stars": stars, "effect": effect}

    @router.delete("/api/rewards/{wid}")
    def remove_reward(wid: int, c: Db):
        """A reward no longer offered. What it was given for stays in the history."""
        if not c.execute("UPDATE rewards SET removed_at = ? WHERE id = ? AND removed_at IS NULL", (db.now(), wid)).rowcount:
            raise HTTPException(404, "not_found")
        return {"ok": True}

    @router.post("/api/rewards/{wid}/redeem", status_code=201)
    def redeem_reward(wid: int, c: Db, person_id: int | None = None):
        """A grown-up's word that the reward was given: its stars come off. Refused without enough stars."""
        try:
            with db.tx(c):
                return {"id": stars.redeem(c, wid, pin.actor(person_id))}
        except KeyError as exc:
            raise HTTPException(404, "not_found") from exc
        except ValueError as exc:
            raise HTTPException(409, "not_enough_stars") from exc

    app.include_router(router)
    ctx.add_routine = add_routine  # the import flow saves routines through the same checks (F1)
    ctx.remove_routine = remove_routine
    # What the other routers call
    ctx.routines_for = routines_for
