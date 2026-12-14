# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Children: check-ups, dental checks, vaccinations, own activities and booklet photos. Registered by create_app in household/server.py; see household/routes/__init__.py."""

import time
from datetime import date

import asyncio
from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .. import db, erase, identity, kids
from ..receipts import ReaderError
from ..schemas import ChildCheckIn, ChildDoneIn, ChildIn, PageIn, RestoreIn, SkipIn, WindowIn
from ..server import home_country, job_owner, job_ticket, MAX_UPLOAD


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    reader = ctx.reader
    with_ai = ctx.with_ai
    other_admins = lambda *a, **k: ctx.other_admins(*a, **k)  # noqa: E731

    # ---- Children: profiles keep a private full name and an 8-character app-wide nickname; each check-up, dentist,
    # vaccination and own activity can have a reminder task.
    def child_or_404(c, pid: int, language: str = "de") -> dict:
        kids.sync_tasks(c, pid, language)
        child = kids.child_view(c, pid, date.today())
        if not child:
            raise HTTPException(404, "not_found")
        # Whether Yusri has a schedule for this child's country: the page offers the lists only where there is one.
        return child | {"schedule": bool(kids.pack(kids.country_of(c, pid) or home_country(c)))}

    def check_owner(c, iid: int) -> int:
        row = c.execute("SELECT person_id FROM child_checks WHERE id = ? AND removed_at IS NULL", (iid,)).fetchone()
        if not row:
            raise HTTPException(404, "not_found")
        return row["person_id"]

    @router.get("/api/kids")
    def children(c: Db, language: str = "de"):
        """Each child with what is to book or due, what was missed and the next line."""
        today = date.today()
        out = []
        for p in c.execute("SELECT id FROM people WHERE born_on IS NOT NULL ORDER BY born_on"):
            kids.sync_tasks(c, p["id"], language)
            child = kids.child_view(c, p["id"], today)
            count = lambda *states: sum(i["status"] in states for i in child["items"])  # noqa: E731
            upcoming = next((i for i in child["items"] if i["status"] in ("due", "book", "later")), None)
            out.append({k: child[k] for k in ("id", "name", "born_on")} | {"waiting": count("due", "book"), "missed": count("missed"), "next": upcoming})
        return out

    @router.post("/api/kids", status_code=201)
    def add_child(body: ChildIn, c: Db):
        """Adds a child by name and birth date. The lists chosen are filled in from the home country's schedule
        (household/checkups/), and stay empty in a country Yusri has no schedule for."""
        with db.tx(c):
            if body.person_id:
                known = c.execute("SELECT role FROM people WHERE id = ? AND removed_at IS NULL", (body.person_id,)).fetchone()
                if not known:
                    raise HTTPException(404, "not_found")
                pid = body.person_id
                if known["role"] == "admin":  # a child isn't an admin, and the family keeps one
                    if not other_admins(c, pid):
                        raise HTTPException(409, "last_admin")
                    c.execute("UPDATE people SET role = 'member' WHERE id = ?", (pid,))
            else:
                name = (body.name or "").strip()
                if not name:
                    raise HTTPException(422, "empty_name")
                nickname = (body.nickname or name.split()[0][:8]).strip()
                if not nickname or len(nickname) > 8:
                    raise HTTPException(422, "nickname_length")
                # As on People: a name in use is a person (not a product), and a removed profile comes back.
                same = next((r for r in c.execute("SELECT id, name, nickname, removed_at, role, born_on FROM people") if identity.identity_key(r["name"]) == identity.identity_key(name)), None)
                if same and not same["removed_at"] and (same["born_on"] or same["role"] == "admin"):
                    raise HTTPException(409, "kid_taken")  # already a child, or a parent who looks after the family
                if same and not same["removed_at"]:  # a family member added before, under People: now the child
                    pid = same["id"]
                elif same:
                    c.execute("UPDATE people SET removed_at = NULL, role = 'member', language = ?, nickname = ? WHERE id = ?", (body.language, nickname, same["id"]))
                    pid = same["id"]
                else:
                    pid = c.execute("INSERT INTO people (name, nickname, language, created_at) VALUES (?, ?, ?, ?)", (name, nickname, body.language, db.now())).lastrowid
                actual_nickname = nickname if body.nickname or not same or same["removed_at"] else same["nickname"]
                if any(identity.identity_key(r["nickname"]) == identity.identity_key(actual_nickname) for r in c.execute(
                        "SELECT nickname FROM people WHERE id <> ? AND removed_at IS NULL", (pid,))):
                    raise HTTPException(409, "nickname_taken")
                if body.nickname:
                    c.execute("UPDATE people SET nickname = ? WHERE id = ?", (nickname, pid))
            c.execute("UPDATE people SET born_on = ? WHERE id = ?", (body.born_on, pid))
            # A child added again gets back the lines removed with them, done dates included (add_schedule skips a
            # removed line, so without this the lists would stay empty).
            if body.kinds:
                c.execute(f"UPDATE child_checks SET removed_at = NULL WHERE person_id = ? AND removed_at IS NOT NULL AND kind IN ({','.join('?' * len(body.kinds))})",
                          (pid, *body.kinds))
            kids.add_schedule(c, pid, body.kinds, home_country(c))
            kids.sync_tasks(c, pid, body.language)
        return {"id": pid}

    @router.get("/api/kids/{pid}")
    def child(pid: int, c: Db, language: str = "de"):
        """One child with every check-up, dentist and vaccination line and its status."""
        return child_or_404(c, pid, language)

    @router.put("/api/kids/{pid}")
    def edit_child(pid: int, body: ChildIn, c: Db):
        """A new birth date moves every line counted from it, and their reminders. Kinds not there yet are added."""
        with db.tx(c):
            if not c.execute("UPDATE people SET born_on = ? WHERE id = ? AND born_on IS NOT NULL", (body.born_on, pid)).rowcount:
                raise HTTPException(404, "not_found")
            kids.add_schedule(c, pid, body.kinds, kids.country_of(c, pid) or home_country(c))
            return child_or_404(c, pid, body.language)

    class EraseIn(BaseModel):
        by: int
        name: str = Field(max_length=40)

    def child_to_erase(c, pid: int) -> dict:
        row = c.execute("SELECT id, nickname AS name FROM people WHERE id = ? AND born_on IS NOT NULL", (pid,)).fetchone()
        if not row:
            raise HTTPException(404, "not_found")
        return dict(row)

    @router.get("/api/kids/{pid}/erase")
    def erase_preview(pid: int, c: Db):
        """What Delete child completely would remove, counted for the confirm screen. Admin only (pin.ADMIN)."""
        return child_to_erase(c, pid) | erase.preview(c, pid)

    @router.post("/api/kids/{pid}/erase")
    def erase_child(pid: int, body: EraseIn, c: Db):
        """The child and everything theirs alone, for good (household/erase.py). The admin types the child's name."""
        with db.tx(c):
            ctx.admin_or_403(c, body.by)
            child = child_to_erase(c, pid)
            if body.name.strip().casefold() != child["name"].casefold():
                raise HTTPException(422, "erase_name")
            erase.erase_child(c, pid)
        return {"ok": True}

    @router.delete("/api/kids/{pid}")
    def remove_child(pid: int, c: Db):
        """The person stays; only the child's list goes, with its open reminders. What was done stays in the log."""
        with db.tx(c):
            if not c.execute("UPDATE people SET born_on = NULL WHERE id = ? AND born_on IS NOT NULL", (pid,)).rowcount:
                raise HTTPException(404, "not_found")
            at = db.now()
            for r in c.execute("SELECT id, task_id FROM child_checks WHERE person_id = ? AND removed_at IS NULL", (pid,)).fetchall():
                c.execute("UPDATE child_checks SET removed_at = ? WHERE id = ?", (at, r["id"]))
                if r["task_id"]:
                    c.execute("UPDATE tasks SET status = 'removed', closed_at = ? WHERE id = ? AND status = 'open'", (at, r["task_id"]))
            return {"ok": True}

    def check_values(body: ChildCheckIn) -> tuple:
        name_en, name_de = (body.name, body.other_name or body.name) if body.language == "en" else (body.other_name or body.name, body.name)
        return (body.kind, name_en.strip(), name_de.strip(), body.from_age, body.until_age, body.from_on, body.until_on,
                body.every_months, body.remind_days, (body.note or "").strip() or None)

    @router.post("/api/kids/{pid}/items", status_code=201)
    def add_check(pid: int, body: ChildCheckIn, c: Db):
        """Adds a line to a child's list: a check-up, dentist check, vaccination or own activity."""
        with db.tx(c):
            if not c.execute("SELECT 1 FROM people WHERE id = ? AND born_on IS NOT NULL", (pid,)).fetchone():
                raise HTTPException(404, "not_found")
            iid = c.execute("INSERT INTO child_checks (person_id, kind, name_en, name_de, from_age, until_age, from_on, until_on, every_months, "
                            "remind_days, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (pid, *check_values(body), db.now())).lastrowid
            kids.sync_tasks(c, pid, body.language)
            return {"id": iid}

    @router.put("/api/kids/items/{iid}")
    def edit_check(iid: int, body: ChildCheckIn, c: Db):
        """Changes a line on a child's list."""
        with db.tx(c):
            pid = check_owner(c, iid)
            c.execute("UPDATE child_checks SET kind = ?, name_en = ?, name_de = ?, from_age = ?, until_age = ?, from_on = ?, until_on = ?, "
                      "every_months = ?, remind_days = ?, note = ? WHERE id = ?", (*check_values(body), iid))
            kids.sync_tasks(c, pid, body.language)
            return {"ok": True}

    @router.delete("/api/kids/items/{iid}")
    def remove_check(iid: int, c: Db, language: str = "de"):
        """Removes a line from a child's list."""
        with db.tx(c):
            pid = check_owner(c, iid)
            c.execute("UPDATE child_checks SET removed_at = ? WHERE id = ?", (db.now(), iid))
            kids.sync_tasks(c, pid, language)
            return {"ok": True}

    @router.post("/api/kids/items/{iid}/done")
    def check_done(iid: int, body: ChildDoneIn, c: Db, language: str = "de"):
        """Saves or corrects a line's done date; a repeating line opens again."""
        with db.tx(c):
            pid = check_owner(c, iid)
            kids.mark_done(c, iid, body.done_on, body.person_id, body.replace)
            kids.sync_tasks(c, pid, language)
            return {"ok": True}

    # How each booklet reading ended, by the page's ticket, like receipts: a phone that switched to another app or page
    # loses the answer, but Yusri reads on and keeps what it read here, in memory only, until the page asks for it.
    # Nothing is saved: the read page is only offered, row by row. Newest 10, each for two hours at most.
    read_pages: dict[tuple, dict] = {}
    reading: set = set()  # held, so a reading whose page went away isn't collected before it finishes

    def keep_page(ticket: str | None, result: dict) -> None:
        if not ticket:
            return
        read_pages[(job_owner.get(), ticket)] = result | {"at": time.monotonic()}
        for old in [k for k, v in read_pages.items() if time.monotonic() - v["at"] > 7200]:
            read_pages.pop(old, None)
        while len(read_pages) > 10:
            read_pages.pop(next(iter(read_pages)))

    @router.get("/api/kids/read/result")
    def booklet_result(job: str):
        """Where a booklet reading is: reading (with how many jobs are ahead), done with the page, failed, or gone.
        A done page is handed out once and then forgotten."""
        key = (job_owner.get(), job)
        found = read_pages.get(key)
        if not found or time.monotonic() - found["at"] > 7200:
            return {"state": "gone"}
        if found["state"] == "done":
            read_pages.pop(key, None)
            return {"state": "done", "page": found["page"]}
        if found["state"] == "failed":
            return {"state": "failed", "code": found["code"]}
        return {"state": "reading", "ahead": ctx.ai_line(job)["ahead"] or 0}

    @router.post("/api/kids/read")
    async def read_booklet(c: Db, file: UploadFile = File(...)):
        """A booklet page in, what it says out: the child, the birth date, windows, done check-ups and vaccinations.
        The photo isn't written anywhere and is gone when the reading ends. Nothing is saved here. The reading goes on
        if the phone drops the connection; the page then fetches it from /api/kids/read/result."""
        data = await file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "too_large")
        ticket = job_ticket.get()
        country = home_country(c)  # read now: the reading goes on after the request's connection is gone
        keep_page(ticket, {"state": "reading"})
        task = asyncio.ensure_future(read_on(ticket, data, file.filename or "", country))
        reading.add(task)
        task.add_done_callback(reading.discard)
        page = await asyncio.shield(task)
        read_pages.pop((job_owner.get(), ticket), None)  # the page got its answer: nothing is kept
        return page

    async def read_on(ticket, data, filename, country=None):
        try:
            try:
                raw, used = await run_in_threadpool(with_ai(lambda d, f: reader.read_booklet(d, f, country=country), data, filename))
            except ReaderError as exc:
                raise HTTPException(422 if str(exc) == "unreadable_image" else 503, str(exc)) from exc
            finally:
                del data
            page = kids.parse_page(raw, country)
            if not (page["child"] or page["born_on"] or page["windows"] or page["done"] or page["shots"]):
                raise HTTPException(422, "nothing_found")
        except HTTPException as exc:
            keep_page(ticket, {"state": "failed", "code": exc.detail})
            raise
        except Exception:
            keep_page(ticket, {"state": "failed", "code": "other"})
            raise
        page |= {"ai": used}
        keep_page(ticket, {"state": "done", "page": page})
        return page

    @router.post("/api/kids/{pid}/match")
    def match_booklet(pid: int, body: PageIn, c: Db):
        """What a read page would change for this child. Only proposals: a person confirms each one."""
        child = kids.child_view(c, pid, date.today())
        if not child:
            raise HTTPException(404, "not_found")
        page = body.model_dump()
        page["windows"] = {k: v for k, v in page["windows"].items() if v[0] <= v[1]}
        return kids.match_page(page, child, date.today(), kids.country_of(c, pid))

    @router.post("/api/kids/items/{iid}/skip")
    def skip_check(iid: int, body: SkipIn, c: Db, language: str = "de"):
        """Sets a line as not planned (it stays, with a note, and has no reminder), or plans it again."""
        with db.tx(c):
            pid = check_owner(c, iid)
            kids.set_planned(c, iid, body.skip, body.note)
            kids.sync_tasks(c, pid, language)
            return {"ok": True}

    @router.post("/api/kids/items/{iid}/erase")
    def erase_check(iid: int, c: Db):
        """Deletes a removed line for good, with its done dates. Only a line already removed: one on the list is
        removed first, so nothing goes by one tap."""
        with db.tx(c):
            if not c.execute("SELECT 1 FROM child_checks WHERE id = ? AND removed_at IS NOT NULL", (iid,)).fetchone():
                raise HTTPException(404, "not_found")
            erase.erase_line(c, iid)
            return {"ok": True}

    @router.post("/api/kids/items/{iid}/restore")
    def bring_back_check(iid: int, c: Db, language: str = "de"):
        """Brings a removed line back to its child's list, with its dates, and its reminder if it's still to book."""
        with db.tx(c):
            row = c.execute("SELECT k.person_id, k.code FROM child_checks k JOIN people p ON p.id = k.person_id "
                            "WHERE k.id = ? AND k.removed_at IS NOT NULL AND p.removed_at IS NULL AND p.born_on IS NOT NULL", (iid,)).fetchone()
            if not row:
                raise HTTPException(404, "not_found")
            if row["code"] and c.execute("SELECT 1 FROM child_checks WHERE person_id = ? AND code = ? AND removed_at IS NULL",
                                         (row["person_id"], row["code"])).fetchone():
                raise HTTPException(409, "already_listed")
            c.execute("UPDATE child_checks SET removed_at = NULL, task_id = NULL WHERE id = ?", (iid,))
            kids.sync_tasks(c, row["person_id"], language)
            return {"id": iid}

    @router.post("/api/kids/{pid}/restore")
    def restore_check(pid: int, body: RestoreIn, c: Db, language: str = "de"):
        """Brings a standard line back to a child's list, for a date read from a booklet: a removed line returns, a
        line of a list not chosen is added."""
        with db.tx(c):
            if not c.execute("SELECT 1 FROM people WHERE id = ? AND born_on IS NOT NULL AND removed_at IS NULL", (pid,)).fetchone():
                raise HTTPException(404, "not_found")
            iid = kids.restore_line(c, pid, body.code, kids.country_of(c, pid))
            if not iid:
                raise HTTPException(422, "bad_kind")
            kids.sync_tasks(c, pid, language)
            return {"id": iid}

    @router.post("/api/kids/items/{iid}/window")
    def set_window(iid: int, body: WindowIn, c: Db, language: str = "de"):
        """The doctor's own dates for a line, such as those printed on the booklet's label."""
        with db.tx(c):
            if body.until_on < body.from_on:
                raise HTTPException(422, "bad_dates")
            pid = check_owner(c, iid)
            c.execute("UPDATE child_checks SET from_on = ?, until_on = ? WHERE id = ?", (body.from_on, body.until_on, iid))
            kids.sync_tasks(c, pid, language)
            return {"ok": True}

    @router.get("/api/settings/kids")
    def get_kids_settings(c: Db):
        """How many days before a check-up's window the reminder comes, and whether Yusri has a check-up schedule
        for the home's country (without one a child's lists start empty)."""
        country = home_country(c)
        return {"lead_days": kids.lead_days(c), "country": country, "schedule": bool(kids.pack(country))}

    @router.put("/api/settings/kids")
    def set_kids_settings(body: dict[str, int], c: Db, language: str = "de"):
        """Changes how many days before a check-up's window the reminder comes."""
        with db.tx(c):
            days = body.get("lead_days")
            if days is None or not 0 <= days <= 730:
                raise HTTPException(422, "bad_days")
            kids.save_lead_days(c, days)
            for p in c.execute("SELECT id FROM people WHERE born_on IS NOT NULL").fetchall():
                kids.sync_tasks(c, p["id"], language)
            return {"lead_days": days}

    app.include_router(router)
    # What the other routers call
    ctx.remove_child = remove_child
