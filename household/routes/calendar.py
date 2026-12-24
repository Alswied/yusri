# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Calendar and tasks: the agenda, events, tasks, the calendar file, today and Home's cards. Registered by create_app in household/server.py; see household/routes/__init__.py."""

import uuid
from datetime import date, timedelta

from fastapi import APIRouter, File, Form, HTTPException, Response as ApiResponse, UploadFile
from fastapi.responses import Response

from .. import calendar as cal, db, insights, pin, schedule, waste
from ..schemas import BookedIn, DoneIn, EventIn, TaskIn
from ..server import agenda, find_entries, lots_left, MAX_UPLOAD, shopping_settings
from ..shopping import plan


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db

    @router.get("/api/next-up")
    def get_next_up(c: Db, response: ApiResponse, person_id: int | None = None):
        """The next permitted timed event in the household timezone, with owners; signed-in calendar readers only."""
        if not pin.signed_in.get():
            raise HTTPException(401, "who_needed")
        response.headers["Cache-Control"] = "no-store"
        viewer, subject = pin.viewing(person_id)
        return schedule.next_up(c, viewer, subject_id=subject)

    @router.get("/api/agenda")
    def get_agenda(c: Db, first: str, last: str, person_id: int | None = None, source_id: int | None = None):
        """Events, tasks and ticks between two dates (at most 62 days), for everyone or one person, plus overdue and undated tasks. A repeating task's later dates carry `later`."""
        try:
            start, end = date.fromisoformat(first), date.fromisoformat(last)
        except ValueError as exc:
            raise HTTPException(422, "bad_date") from exc
        if end < start or (end - start).days > 62:
            raise HTTPException(422, "bad_range")
        viewer, subject = pin.viewing(person_id)
        found = agenda(c, start, end, viewer, subject)
        if source_id is not None:  # only what came from one imported plan (F1)
            rows = c.execute("SELECT event_id, task_id FROM imported_rows WHERE source_id = ? AND removed_at IS NULL", (source_id,)).fetchall()
            events, tasks = {r["event_id"] for r in rows} - {None}, {r["task_id"] for r in rows} - {None}
            for day in found["days"]:
                day["events"] = [e for e in day["events"] if e["id"] in events]
                day["tasks"] = [t for t in day["tasks"] if t["id"] in tasks]
            found["overdue"] = [t for t in found["overdue"] if t["id"] in tasks]
            found["undated"] = [t for t in found["undated"] if t["id"] in tasks]
        return found

    @router.get("/api/agenda/search")
    def search_agenda(c: Db, q: str = "", person_id: int | None = None):
        """Events and tasks whose title, place, note or person holds every typed word, from any date. A family member's name also finds what is for the whole family."""
        viewer, subject = pin.viewing(person_id)
        return find_entries(c, q[:100], viewer, date.today(), subject)

    def whom(c, body) -> tuple[int | None, str | None]:
        """Who an entry is for: everyone, one person, or several (",1,2,"), such as both parents but not the child."""
        me = pin.signed_in.get()
        if me and me["child"] and any(pid != me["id"] for pid in (body.person_ids if body.person_ids is not None else [body.person_id]) if pid is not None):
            raise HTTPException(403, "child_not_allowed")
        if body.person_ids is None:
            return body.person_id, None
        ids = sorted({i for i in body.person_ids if c.execute("SELECT 1 FROM people WHERE id = ? AND removed_at IS NULL", (i,)).fetchone()})
        if len(ids) > 1:
            return None, "," + ",".join(map(str, ids)) + ","
        return (ids[0] if ids else None), None

    def entry(c, table, eid):
        row = c.execute(f"SELECT * FROM {table} WHERE id = ?", (eid,)).fetchone()
        if not row or not pin.plan_visible(c, row):
            raise HTTPException(404, "not_found")
        return row

    @router.post("/api/events", status_code=201)
    def add_event(body: EventIn, c: Db):
        """Adds an event: a title and a date, with optional times, place, repeat, people, priority and phone alert."""
        one, several = whom(c, body)
        body.created_by = pin.actor(body.created_by)
        eid = c.execute("INSERT INTO events (uid, title, starts_on, start_time, end_time, person_id, for_ids, location, note, repeat, until, "
                        "priority, alert, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (f"{uuid.uuid4()}@yusri", body.title, body.starts_on, body.start_time, body.end_time, one, several,
                         body.location, body.note, body.repeat, body.until, body.priority, body.alert, body.created_by, db.now())).lastrowid
        return {"id": eid}

    @router.put("/api/events/{eid}")
    def edit_event(eid: int, body: EventIn, c: Db):
        """Changes an event; for a repeating one, every date of the series."""
        entry(c, "events", eid)
        one, several = whom(c, body)
        done = c.execute("UPDATE events SET title = ?, starts_on = ?, start_time = ?, end_time = ?, person_id = ?, for_ids = ?, location = ?, "
                         "note = ?, repeat = ?, until = ?, priority = ?, alert = ? WHERE id = ? AND removed_at IS NULL",
                         (body.title, body.starts_on, body.start_time, body.end_time, one, several, body.location, body.note,
                          body.repeat, body.until, body.priority, body.alert, eid)).rowcount
        if not done:
            raise HTTPException(404, "not_found")
        return {"ok": True}

    @router.delete("/api/events/{eid}")
    def remove_event(eid: int, c: Db):
        """Removes an event, with every date of its series."""
        entry(c, "events", eid)
        if not c.execute("UPDATE events SET removed_at = ? WHERE id = ? AND removed_at IS NULL", (db.now(), eid)).rowcount:
            raise HTTPException(404, "not_found")
        return {"ok": True}

    @router.post("/api/tasks", status_code=201)
    def add_task(body: TaskIn, c: Db):
        """Adds a task, with or without a due date. A repeating task needs one."""
        one, several = whom(c, body)
        body.created_by = pin.actor(body.created_by)
        tid = c.execute("INSERT INTO tasks (title, person_id, for_ids, due_on, start_time, note, repeat, priority, alert, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (body.title, one, several, body.due_on, body.start_time, body.note, body.repeat, body.priority, body.alert, body.created_by, db.now())).lastrowid
        return {"id": tid}

    @router.put("/api/tasks/{tid}")
    def edit_task(tid: int, body: TaskIn, c: Db):
        """Changes an open task."""
        entry(c, "tasks", tid)
        one, several = whom(c, body)
        done = c.execute("UPDATE tasks SET title = ?, person_id = ?, for_ids = ?, due_on = ?, start_time = ?, note = ?, repeat = ?, priority = ?, alert = ? WHERE id = ? AND status = 'open'",
                         (body.title, one, several, body.due_on, body.start_time, body.note, body.repeat, body.priority, body.alert, tid)).rowcount
        if not done:
            raise HTTPException(404, "not_found")
        return {"ok": True}

    def finish_task(c, tid: int, person_id: int | None, at: str) -> dict:
        with db.tx(c):
            entry(c, "tasks", tid)
            task = c.execute("SELECT * FROM tasks WHERE id = ? AND status = 'open'", (tid,)).fetchone()
            if not task:
                raise HTTPException(404, "not_found")
            c.execute("INSERT INTO task_completions (task_id, due_on, person_id, at) VALUES (?, ?, ?, ?)", (tid, task["due_on"], pin.actor(person_id), at))
            if task["repeat"] == "none":
                c.execute("UPDATE tasks SET status = 'done', closed_at = ? WHERE id = ?", (at, tid))
            else:  # a repeating job comes back on its next date, after today if it fell behind. Ticked early (Wednesday's
                # on Tuesday), that date is done too: it moves on at least once.
                due = cal.next_due(date.fromisoformat(task["due_on"]), task["repeat"])
                while due <= date.today():
                    due = cal.next_due(due, task["repeat"])
                c.execute("UPDATE tasks SET due_on = ? WHERE id = ?", (due.isoformat(), tid))
            return dict(task)

    @router.get("/api/tasks/{tid}")
    def one_task(tid: int, c: Db):
        """One task, for the Open in Yusri link in a phone's calendar entry (D2): it opens to be ticked off with one tap."""
        entry(c, "tasks", tid)
        row = c.execute("SELECT id, title, due_on, note, person_id, status FROM tasks WHERE id = ?", (tid,)).fetchone()
        if not row:
            raise HTTPException(404, "not_found")
        return dict(row)

    @router.post("/api/tasks/{tid}/done")
    def task_done(tid: int, body: DoneIn, c: Db):
        """Ticks a task done. A repeating task moves to its next date."""
        finish_task(c, tid, body.person_id, db.now())
        return {"ok": True}

    @router.post("/api/tasks/{tid}/undo")
    def task_undo(tid: int, body: DoneIn, c: Db):
        """Takes back the last tick of a task, ticked by mistake: it is open again on the day it was due."""
        with db.tx(c):
            entry(c, "tasks", tid)
            task = c.execute("SELECT * FROM tasks WHERE id = ? AND status != 'removed'", (tid,)).fetchone()
            last = c.execute("SELECT * FROM task_completions WHERE task_id = ? AND id NOT IN (SELECT completion_id FROM task_undos) "
                             "ORDER BY id DESC LIMIT 1", (tid,)).fetchone()
            if not task or not last:
                raise HTTPException(404, "not_found")
            c.execute("INSERT INTO task_undos (completion_id, person_id, at) VALUES (?, ?, ?)", (last["id"], pin.actor(body.person_id), db.now()))
            c.execute("UPDATE tasks SET status = 'open', closed_at = NULL, due_on = ? WHERE id = ?", (last["due_on"], tid))
        return {"ok": True}

    @router.delete("/api/tasks/{tid}")
    def remove_task(tid: int, c: Db):
        """Removes a task, and a repeating task's whole series."""
        entry(c, "tasks", tid)
        if not c.execute("UPDATE tasks SET status = 'removed', closed_at = ? WHERE id = ? AND status IN ('open', 'done')", (db.now(), tid)).rowcount:
            raise HTTPException(404, "not_found")
        return {"ok": True}

    @router.post("/api/tasks/{tid}/booked", status_code=201)
    def task_booked(tid: int, body: BookedIn, c: Db):
        """Yusri can't phone the dentist. Once a person has booked, the task becomes the appointment."""
        at = db.now()
        with db.tx(c):
            task = finish_task(c, tid, body.person_id, at)
            eid = c.execute("INSERT INTO events (uid, title, starts_on, start_time, person_id, for_ids, location, note, task_id, priority, created_by, created_at) "
                            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (f"{uuid.uuid4()}@yusri", task["title"], body.starts_on, body.start_time, task["person_id"], task["for_ids"], body.location,
                             task["note"], tid, task["priority"], pin.actor(body.person_id), at)).lastrowid
        return {"id": eid}

    @router.get("/api/calendar.ics")
    def export_calendar(c: Db):
        """The whole calendar as an .ics file to download."""
        rows = c.execute("SELECT * FROM events WHERE removed_at IS NULL ORDER BY starts_on").fetchall()
        return Response(cal.to_ics([dict(r) for r in rows]), media_type="text/calendar",
                        headers={"content-disposition": 'attachment; filename="yusri-calendar.ics"'})

    @router.post("/api/calendar/import")
    async def import_calendar(c: Db, file: UploadFile = File(...), person_id: int | None = Form(None)):
        """The one-step import of a calendar file, kept for a page opened before the update. The page now sends every
        calendar file through Import a plan (routes/imports.py), where each entry is seen before it is saved."""
        data = await file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "too_large")
        found = cal.from_ics(data.decode("utf-8-sig", "replace"))
        with db.tx(c):
            added = skipped = 0
            for e in found:
                e["uid"] = e["uid"] or f"{uuid.uuid4()}@import"
                if c.execute("SELECT 1 FROM events WHERE uid = ?", (e["uid"],)).fetchone():
                    skipped += 1  # importing the same file twice adds nothing
                    continue
                c.execute("INSERT INTO events (uid, title, starts_on, start_time, end_time, person_id, location, note, repeat, until, created_at) "
                          "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                          (e["uid"], e["title"], e["starts_on"], e["start_time"], e["end_time"], person_id, e["location"], e["note"],
                           e["repeat"], e["until"], db.now()))
                added += 1
            return {"added": added, "skipped": skipped}

    @router.get("/api/today")
    def today_list(c: Db, person_id: int | None = None):
        """The first screen: what's on today and tomorrow, and what's overdue."""
        today = date.today()
        if not pin.child_sees("calendar"):  # a child whose parent hid the calendar sees no plans on Home either
            empty = lambda d: {"date": d.isoformat(), "events": [], "tasks": []}  # noqa: E731
            return {"today": empty(today), "tomorrow": empty(today + timedelta(days=1)), "overdue": []}
        viewer, subject = pin.viewing(person_id)
        plan_ = agenda(c, today, today + timedelta(days=1), viewer, subject)
        return {"today": plan_["days"][0], "tomorrow": plan_["days"][1], "overdue": plan_["overdue"]}

    @router.get("/api/home")
    def home_cards(c: Db):
        """Home's cards for today, counted by code: the next bin collection after today, and what is running out."""
        today = date.today()
        chosen = {b["key"]: b for b in waste.settings(c)["bins"] if b.get("on")}
        rows = [r for r in c.execute("SELECT day, bin FROM waste_pickups WHERE removed_at IS NULL AND day > ? ORDER BY day, id",
                                     (today.isoformat(),)) if r["bin"] in chosen]
        bins = None
        if rows:
            day = rows[0]["day"]
            keys = list(dict.fromkeys(r["bin"] for r in rows if r["day"] == day))
            bins = {"day": day, "tonight": day == (today + timedelta(days=1)).isoformat(),
                    "bins": [{k: chosen[key][k] for k in ("name_en", "name_de", "color")} for key in keys]}
        settings = shopping_settings(c)
        running = plan(c, today, settings["days"], settings["buffer_days"], lots_left, settings["method"])["items"]
        on_list = c.execute("SELECT COUNT(*) FROM shopping_items WHERE status = 'open'").fetchone()[0]
        return {"bins": bins, "running_out": len(running), "on_list": on_list, "standing_out": insights.findings(c, today)["new"] if pin.child_sees_money() else 0}

    app.include_router(router)
    # What the other routers call
    ctx.add_event = add_event
    ctx.add_task = add_task
    ctx.remove_event = remove_event  # the import flow removes what a revised file no longer has (F1)
    ctx.remove_task = remove_task
