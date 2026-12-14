# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Import a plan (F1): read a file into rows, show them for a decision, and save only what a person chose, in one
transaction. Saving goes through the same routes as the screens, so an imported entry is checked like a typed one."""

import json
from datetime import date, timedelta

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field, ValidationError
from starlette.concurrency import run_in_threadpool

from .. import calendar as cal
from .. import db, imports, plans
from ..receipts import ReaderError
from ..schemas import EventIn, RoutineIn, TaskIn

MAX_FILE = 5 * 1024 * 1024  # a season plan or a phone calendar is far smaller
MAX_ALL, MAX_FILES = 20 * 1024 * 1024, 20  # several calendar files at once, or a .zip of them


class ImportRowIn(BaseModel):
    title: str = Field(max_length=200)
    starts_on: str | None = None
    ends_on: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    place: str | None = Field(None, max_length=200)
    note: str | None = Field(None, max_length=500)
    kind: str = Field("event", pattern="^(" + "|".join(imports.KINDS) + ")$")
    choice: str = Field(pattern="^(" + "|".join(imports.CHOICES) + ")$")
    lead: int = Field(1, ge=0, le=90)
    person_id: int | None = None
    person_ids: list[int] | None = Field(None, max_length=20)  # several people for this row; empty is everyone
    row_hash: str = Field(max_length=64)
    uid: str | None = Field(None, max_length=200)
    repeat: str = "none"
    until: str | None = None
    was: int | None = None  # the earlier imported row this one replaces (a changed row)


class ImportSaveIn(BaseModel):
    source: str = Field(min_length=1, max_length=80)
    person_id: int | None = None
    person_ids: list[int] | None = Field(None, max_length=20)  # several people for the whole plan; empty is everyone
    by: int | None = None
    language: str = Field("en", pattern="^(en|de|fr|es|ar)$")
    rows: list[ImportRowIn] = Field(default=[], max_length=2000)
    remove: list[int] = Field(default=[], max_length=2000)  # earlier rows the revised file no longer has
    presets: dict = Field(default={})


class ImportReviewIn(BaseModel):
    """Rows the page read page by page from a document (F3), sent back for the review."""
    source: str = Field("", max_length=80)
    rows: list[dict] = Field(default=[], max_length=2000)
    info: dict = Field(default={})


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    reader = ctx.reader
    with_ai = ctx.with_ai

    def source_row(c, name: str):
        return c.execute("SELECT * FROM import_sources WHERE name = ?", (name.strip(),)).fetchone()

    def earlier_rows(c, source_id: int) -> list[dict]:
        return [dict(r) for r in c.execute("SELECT * FROM imported_rows WHERE source_id = ? AND removed_at IS NULL ORDER BY id", (source_id,))]

    def still_ahead(c, old: dict) -> bool:
        """Whether an earlier imported entry is still to come, or within the last month: only those can be gone."""
        oldest = (date.today() - timedelta(days=cal.BEHIND)).isoformat()
        if not old["starts_on"] or old["starts_on"] >= oldest:
            return True
        running = old["event_id"] and c.execute(
            "SELECT 1 FROM events WHERE id = ? AND removed_at IS NULL AND repeat != 'none' AND (until IS NULL OR until >= ?)",
            (old["event_id"], oldest)).fetchone()
        running = running or old["routine_id"] and c.execute(
            "SELECT 1 FROM routines WHERE id = ? AND removed_at IS NULL AND (ends_on IS NULL OR ends_on >= ?)",
            (old["routine_id"], oldest)).fetchone()
        return bool(running)

    def undo(c, old: dict) -> None:
        """Take back what an imported row became: its event, its tasks and its routine."""
        if old["event_id"]:
            c.execute("UPDATE events SET removed_at = ? WHERE id = ? AND removed_at IS NULL", (db.now(), old["event_id"]))
        if old["task_id"]:
            c.execute("UPDATE tasks SET status = 'removed', closed_at = ? WHERE id = ? AND status = 'open'", (db.now(), old["task_id"]))
        if old["routine_id"]:
            c.execute("UPDATE routines SET removed_at = ? WHERE id = ? AND removed_at IS NULL", (db.now(), old["routine_id"]))
        c.execute("UPDATE imported_rows SET removed_at = ? WHERE id = ?", (db.now(), old["id"]))

    def source_ids(row) -> list[int]:
        """Who a plan is for: several people, one, or nobody chosen (everyone)."""
        if row["for_ids"]:
            return [int(i) for i in row["for_ids"].strip(",").split(",") if i]
        return [row["person_id"]] if row["person_id"] is not None else []

    def whom(ids: list[int] | None, one: int | None) -> list[int]:
        """The people a list or a single id names, once each; an empty list is everyone."""
        return sorted(set(ids)) if ids is not None else ([one] if one is not None else [])

    @router.get("/api/imports/sources")
    def import_sources(c: Db):
        """Plans imported before, with their people, to import again."""
        return [dict(r) | {"presets": json.loads(r["presets"]), "person_ids": source_ids(r)} for r in c.execute(
            "SELECT s.*, (SELECT COUNT(*) FROM imported_rows i WHERE i.source_id = s.id AND i.removed_at IS NULL) AS rows "
            "FROM import_sources s ORDER BY s.name")]

    @router.post("/api/imports/read")
    async def read_import(c: Db, file: list[UploadFile] = File(...), source: str = Form(""), past: str = Form("month")):
        """Rows from the file or files, each with its preset choice, marked new, changed or same against the last
        import from the same source, and what the file no longer has. Entries that ended more than a month ago are left
        out, or more than a year ago with `past=year`. Nothing is saved here."""
        if len(file) > MAX_FILES:
            raise HTTPException(413, "too_many_files")
        files, total = [], 0
        for f in file:
            data = await f.read(MAX_ALL + 1)
            total += len(data)
            if total > MAX_ALL or (len(data) > MAX_FILE and not (f.filename or "").casefold().endswith(".zip")):
                raise HTTPException(413, "too_large")
            files.append((f.filename or "", data))
        try:
            rows, info = imports.read_files(files, behind=365 if past == "year" else cal.BEHIND)
        except ValueError as exc:
            raise HTTPException(413 if str(exc) == "too_large" else 422, str(exc)) from exc
        if not rows:
            raise HTTPException(422, "no_entries_old" if info["past"] else "no_entries")
        return review(c, source, rows, info)

    def review(c, source: str, rows: list[dict], info: dict) -> dict:
        """Each row with its preset choice, marked new, changed or same against the last import from the same source,
        and what the file no longer has."""
        saved = source_row(c, source) if source.strip() else None
        presets = imports.presets_for(json.loads(saved["presets"]) if saved else None)
        rows, gone = imports.compare(rows, earlier_rows(c, saved["id"]) if saved else [])
        gone = [g for g in gone if still_ahead(c, g)]  # a past entry left out of the reading isn't gone from the plan
        for r in rows:
            preset = presets[r["kind"]]
            doubtful = {"no_date", "not_in_file", "only_code"} & set(r["flags"])  # a date code didn't find, or no AI row for it
            r["choice"] = "skip" if doubtful or r["status"] == "same" else preset["choice"]
            r["lead"] = preset["lead"]
        return {"rows": rows, "gone": gone, "presets": presets, "info": info,
                "source": {"id": saved["id"], "name": saved["name"], "person_id": saved["person_id"], "person_ids": source_ids(saved)} if saved else None}

    async def document(file: UploadFile) -> tuple[bytes, str]:
        data = await file.read(MAX_FILE + 1)
        if len(data) > MAX_FILE:
            raise HTTPException(413, "too_large")
        name = file.filename or ""
        if not (plans.is_pdf(data, name) or plans.is_photo(data, name)):
            raise HTTPException(422, "unknown_file")
        return data, name

    @router.post("/api/imports/pages")
    async def document_pages(file: UploadFile = File(...)):
        """How many pages a PDF or photo has, and which have text, so the page can read them one by one and show
        "page 2 of 4". Nothing is kept."""
        data, name = await document(file)
        if not plans.is_pdf(data, name):
            return {"pages": 1, "text": [False], "photo": True}
        try:
            texts = await run_in_threadpool(plans.page_texts, data)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"pages": len(texts), "text": [len(t.strip()) >= 20 for t in texts], "photo": False}

    @router.post("/api/imports/page")
    async def document_page(file: UploadFile = File(...), page: int = Form(0), ai: bool = Form(True)):
        """One page as rows. A page with text: code finds the dates and the AI turns the page into rows, each checked by
        code; without the AI, one row per date. A scanned page or a photo: the AI reads it, flagged as a photo. The
        year of a date without one comes from the whole document."""
        data, name = await document(file)
        today = date.today()
        if plans.is_pdf(data, name):
            try:
                texts = await run_in_threadpool(plans.page_texts, data)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            if not 0 <= page < len(texts):
                raise HTTPException(422, "no_such_page")
            years = plans.Years("\n".join(texts), today)
            text = texts[page]
            if len(text.strip()) >= 20:
                found = plans.found_on_page(text, years)
                if not found:
                    return {"rows": [], "method": "code", "ai": None}
                if ai and hasattr(reader, "read_plan") and reader.ready():
                    try:
                        answer, used = await run_in_threadpool(with_ai(reader.read_plan, plans.page_prompt(text, found)))
                        return {"rows": plans.checked(answer, found), "method": "ai", "ai": used}
                    except ReaderError:
                        pass  # the AI didn't answer: code's rows still give every date
                return {"rows": plans.code_rows(found), "method": "code", "ai": None}
            picture = await run_in_threadpool(plans.page_picture, data, page)
        else:
            picture, years = data, plans.Years("", today)
        if not (hasattr(reader, "read_plan_photo") and reader.ready()):
            raise HTTPException(503, "model_unavailable")
        try:
            answer, used = await run_in_threadpool(with_ai(reader.read_plan_photo, picture, "page.png" if plans.is_pdf(data, name) else name))
        except ReaderError as exc:
            raise HTTPException(422 if str(exc) == "unreadable_image" else 503, str(exc)) from exc
        return {"rows": plans.checked(answer, [], photo=True, years=years), "method": "photo", "ai": used}

    @router.post("/api/imports/review")
    def review_document(body: ImportReviewIn, c: Db):
        """The rows the page read from a document, rebuilt and checked, for the same review as a table or calendar."""
        rows = [imports.clean(r) for r in body.rows if isinstance(r, dict)]
        rows = [r for r in rows if r["title"]]
        if not rows:
            raise HTTPException(422, "no_entries")
        info = {k: int(v) for k, v in body.info.items() if k in ("pages", "photo_pages", "code_pages") and isinstance(v, int)}
        return review(c, body.source, rows, info | {"past": 0, "files": 1, "unread": 0, "twice": 0, "calendars": []})

    @router.post("/api/imports/save", status_code=201)
    def save_import(body: ImportSaveIn, c: Db):
        """Everything the person chose, or nothing: one transaction. Each row becomes what was chosen for the person
        chosen, a changed row replaces what its earlier version became, and removed rows take their entries along."""
        made = {"events": 0, "tasks": 0, "routines": 0, "removed": 0}
        with db.tx(c):
            at, name = db.now(), body.source.strip()
            saved = source_row(c, name)
            presets = imports.presets_for((json.loads(saved["presets"]) if saved else {}) | body.presets)
            plan = whom(body.person_ids, body.person_id)
            one = plan[0] if len(plan) == 1 else None
            several = "," + ",".join(map(str, plan)) + "," if len(plan) > 1 else None
            if saved:
                c.execute("UPDATE import_sources SET person_id = ?, for_ids = ?, presets = ?, updated_at = ? WHERE id = ?",
                          (one, several, json.dumps(presets), at, saved["id"]))
                sid = saved["id"]
            else:
                sid = c.execute("INSERT INTO import_sources (name, person_id, for_ids, presets, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                                (name, one, several, json.dumps(presets), at, at)).lastrowid
            mine = {r["id"]: r for r in earlier_rows(c, sid)}
            for rid in body.remove:
                if rid in mine:
                    undo(c, mine[rid])
                    made["removed"] += 1
            for i, r in enumerate(body.rows):
                if r.was is not None and r.was in mine and r.was not in body.remove:
                    undo(c, mine[r.was])  # the file changed this row: its old entries go, the new ones come
                if r.choice == "skip":
                    continue
                if not r.starts_on:
                    raise HTTPException(422, f"row_{i}_no_date")
                ids = whom(r.person_ids, r.person_id) if (r.person_ids is not None or r.person_id is not None) else plan
                event_id = task_id = routine_id = None
                try:
                    if r.choice in ("event", "both"):
                        until = r.until
                        repeat = r.repeat if r.repeat in ("none", "daily", "weekly", "monthly", "yearly") else "none"
                        if r.ends_on and r.ends_on > r.starts_on and repeat == "none":
                            repeat, until = "daily", r.ends_on  # several days, such as a holiday: one entry each day
                        event_id = ctx.add_event(EventIn(created_by=body.by, title=r.title, starts_on=r.starts_on, start_time=r.start_time,
                                                         end_time=r.end_time, person_ids=ids, location=r.place, note=r.note,
                                                         repeat=repeat, until=until), c)["id"]
                        made["events"] += 1
                    if r.choice in ("reminder", "both"):
                        task_id = ctx.add_task(TaskIn(created_by=body.by, title=imports.reminder_title(r.kind, r.title, body.language),
                                                      person_ids=ids, due_on=imports.due_before(r.starts_on, r.lead), note=r.note), c)["id"]
                        made["tasks"] += 1
                    if r.choice == "task":
                        task_id = ctx.add_task(TaskIn(created_by=body.by, title=r.title, person_ids=ids, due_on=r.starts_on, note=r.note), c)["id"]
                        made["tasks"] += 1
                    if r.choice == "routine":
                        if r.repeat in ("monthly", "yearly"):
                            raise HTTPException(422, f"row_{i}_routine_weekly")  # a routine comes back each week or each day
                        if len(ids) > 1:
                            raise HTTPException(422, f"row_{i}_routine_people")  # a routine is one person's, or everyone's
                        days = list(range(7)) if r.repeat == "daily" else [date.fromisoformat(r.starts_on).weekday()]
                        routine_id = ctx.add_routine(RoutineIn(created_by=body.by, name=r.title, person_id=ids[0] if ids else None, days=days,
                                                               start_time=r.start_time, starts_on=r.starts_on,
                                                               ends_on=r.until or r.ends_on, note=r.note), c)["id"]
                        made["routines"] += 1
                except ValidationError as exc:
                    raise HTTPException(422, f"row_{i}_" + str(exc.errors()[0].get("msg", "bad")).replace(" ", "_")[:60]) from exc
                c.execute("INSERT INTO imported_rows (source_id, row_hash, uid, title, starts_on, kind, choice, event_id, task_id, routine_id, created_at) "
                          "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                          (sid, r.row_hash, r.uid, r.title, r.starts_on, r.kind, r.choice, event_id, task_id, routine_id, at))
        return {"source_id": sid, **made}

    app.include_router(router)
