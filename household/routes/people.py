# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""People and the admin: adding, editing and removing family members. Registered by create_app in household/server.py; see household/routes/__init__.py."""

import json
from datetime import date

from fastapi import APIRouter, HTTPException, Request

from .. import board_colors, db, identity, kids as kids_data, pin
from ..schemas import PersonEdit, PersonIn
from ..server import home_country


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    remove_child = lambda *a, **k: ctx.remove_child(*a, **k)  # noqa: E731

    @router.get("/api/people")
    def people(c: Db, request: Request):
        """Everyone in the family, without removed profiles. Birth dates only for an admin (or a home with no PIN)."""
        # The sign-in page reads this without signing in, so any phone on the Wi-Fi could: it gets only whether someone
        # is a child, never the date (security review, trade-off 3).
        me = pin.who(c, request.cookies.get(pin.COOKIE))
        dates = me["role"] == "admin" if me else not pin.any_pin(c)
        full_names = bool(me and me["role"] == "admin")
        colors = board_colors.assignments(c)
        everyone_color = board_colors.everyone_color(c)
        return [{"id": r["id"], "name": r["nickname"], "nickname": r["nickname"], **({"full_name": r["name"]} if full_names else {}), "language": r["language"], "child": r["born_on"] is not None,
                 **({"born_on": r["born_on"], "devices": pin.devices(c, r["id"])} if dates else {}), "role": r["role"],
                 "board_color": colors.get(r["id"]), "everyone_board_color": everyone_color,
                 "has_pin": r["pin"] is not None, "icon": r["icon"], "theme": r["theme"], "routine_icon_set": r["routine_icon_set"],
                 **({"may": pin.levels(json.loads(r["may"]) if r["may"] else None, child=bool(r["born_on"]))} if r["role"] != "admin" else {}),
                 # Whose data this account may see, for the access card's people icons. Only an admin is told, because
                 # it describes who reaches whom; a signed-out phone reading this list gets nothing of it.
                 **({"may_see": sorted(db.may_see(c, r["id"]))} if full_names and r["role"] != "admin" else {})}
                for r in c.execute("SELECT id, name, nickname, language, born_on, role, pin, may, icon, theme, routine_icon_set FROM people WHERE removed_at IS NULL ORDER BY nickname COLLATE NOCASE, id")]

    @router.post("/api/people", status_code=201)
    def add_person(body: PersonIn, c: Db):
        """Adds a person with a private full name and an app-wide nickname. A birth date creates the child's standard check-up schedule."""
        with db.tx(c):
            requested_name = body.name.strip()
            if not requested_name:
                raise HTTPException(422, "empty_name")
            name = requested_name
            same = next((r for r in c.execute("SELECT id, name, nickname, removed_at, born_on FROM people") if identity.identity_key(r["name"]) == identity.identity_key(name)), None)
            if same and not same["removed_at"]:
                raise HTTPException(409, "person_taken")  # Keep full names unique so a removed profile can be restored.
            if same:  # a removed profile comes back as it was saved: its own spelling and, unless a new one is given, its nickname
                name = same["name"]
            nickname = (body.nickname or (same["nickname"] if same else "") or name.split()[0][:8]).strip()
            if not nickname or len(nickname) > 8:
                raise HTTPException(422, "nickname_length")
            nickname_used = any(identity.identity_key(r["nickname"]) == identity.identity_key(nickname) for r in c.execute(
                "SELECT nickname FROM people WHERE id <> ? AND removed_at IS NULL", (same["id"] if same else -1,)))
            if nickname_used:
                raise HTTPException(409, "nickname_taken")
            has_admin = bool(c.execute("SELECT 1 FROM people WHERE role = 'admin' AND removed_at IS NULL").fetchone())
            if body.born_on and not has_admin:
                raise HTTPException(409, "parent_required")
            if same:  # a removed profile comes back, with everything it saved
                role = "member"
                born_on = body.born_on or same["born_on"]
                c.execute("UPDATE people SET removed_at = NULL, role = ?, language = ?, nickname = ?, born_on = ? WHERE id = ?",
                          (role, body.language, nickname, born_on, same["id"]))
                pid = same["id"]
            else:
                role = "member" if has_admin else "admin"  # the first adult profile looks after the family
                pid = c.execute("INSERT INTO people (name, nickname, language, role, born_on, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                                (name, nickname, body.language, role, body.born_on, db.now())).lastrowid
            if body.born_on or (same and same["born_on"]):
                kinds = ["u", "dental", "vaccine"]
                kids_data.add_schedule(c, pid, kinds, home_country(c))
                kids_data.sync_tasks(c, pid, body.language)
            return {"id": pid, "name": nickname, "nickname": nickname, "full_name": name, "language": body.language,
                    "born_on": body.born_on or (same["born_on"] if same else None), "role": role}

    def admin_or_403(c, by: int) -> None:
        """The acting admin. A signed-in device acts only as its own person, and a person with a PIN only from a device
        signed in as them (P1), so typing someone else's id in a request doesn't make anyone an admin."""
        me = pin.signed_in.get()
        if me is not None and by != me["id"]:
            raise HTTPException(403, "not_you")
        if me is None and pin.has_pin(c, by):
            raise HTTPException(401, "who_needed")
        if not c.execute("SELECT 1 FROM people WHERE id = ? AND role = 'admin' AND removed_at IS NULL", (by,)).fetchone():
            raise HTTPException(403, "admin_only")

    def other_admins(c, pid: int) -> int:
        return c.execute("SELECT COUNT(*) FROM people WHERE role = 'admin' AND removed_at IS NULL AND id <> ?", (pid,)).fetchone()[0]

    @router.put("/api/people/{pid}")
    def edit_person(pid: int, body: PersonEdit, c: Db):
        """Renames a person or changes their role."""
        with db.tx(c):
            admin_or_403(c, body.by)
            row = c.execute("SELECT id, name, nickname, role, born_on FROM people WHERE id = ? AND removed_at IS NULL", (pid,)).fetchone()
            if not row:
                raise HTTPException(404, "not_found")
            if body.name is not None:
                name = body.name.strip()
                if not name:
                    raise HTTPException(422, "empty_name")
                if any(identity.identity_key(r["name"]) == identity.identity_key(name) for r in c.execute("SELECT name FROM people WHERE id <> ?", (pid,))):
                    raise HTTPException(409, "person_taken")
                c.execute("UPDATE people SET name = ? WHERE id = ?", (name, pid))
            if body.nickname is not None:
                nickname = body.nickname.strip()
                if not nickname or len(nickname) > 8:
                    raise HTTPException(422, "nickname_length")
                if any(identity.identity_key(r["nickname"]) == identity.identity_key(nickname) for r in c.execute(
                        "SELECT nickname FROM people WHERE id <> ? AND removed_at IS NULL", (pid,))):
                    raise HTTPException(409, "nickname_taken")
                c.execute("UPDATE people SET nickname = ? WHERE id = ?", (nickname, pid))
            if body.language:
                c.execute("UPDATE people SET language = ? WHERE id = ?", (body.language, pid))
            if body.role and body.role != row["role"]:
                if body.role == "admin" and row["born_on"]:
                    raise HTTPException(422, "child_admin")
                if body.role == "member" and not other_admins(c, pid):
                    raise HTTPException(409, "last_admin")  # somebody must still be able to change people
                c.execute("UPDATE people SET role = ? WHERE id = ?", (body.role, pid))
            saved = dict(c.execute("SELECT id, name, nickname, language, born_on, role FROM people WHERE id = ?", (pid,)).fetchone())
            saved["full_name"] = saved.pop("name")
            saved["name"] = saved["nickname"]
            return saved

    @router.delete("/api/people/{pid}")
    def remove_person(pid: int, by: int, c: Db):
        """The profile leaves the sign-in page and every list. What it saved stays. Its open tasks, coming appointments and
        routines go to the whole family, so nothing is left where nobody sees it."""
        with db.tx(c):
            admin_or_403(c, by)
            row = c.execute("SELECT role, born_on FROM people WHERE id = ? AND removed_at IS NULL", (pid,)).fetchone()
            if not row:
                raise HTTPException(404, "not_found")
            if pid == by:
                raise HTTPException(409, "not_yourself")
            if row["role"] == "admin" and not other_admins(c, pid):
                raise HTTPException(409, "last_admin")
            if row["born_on"]:
                remove_child(pid, c)
            c.execute("UPDATE tasks SET person_id = NULL WHERE person_id = ? AND status = 'open'", (pid,))
            c.execute("UPDATE events SET person_id = NULL WHERE person_id = ? AND starts_on >= ?", (pid, date.today().isoformat()))
            c.execute("UPDATE routines SET person_id = NULL WHERE person_id = ? AND removed_at IS NULL", (pid,))
            c.execute("UPDATE people SET removed_at = ?, role = 'member' WHERE id = ?", (db.now(), pid))
            return {"ok": True}

    @router.patch("/api/people/{pid}")
    def set_language(pid: int, body: PersonIn, c: Db):
        """A person's own language, from the Look page. A signed-in device changes only its own person (P1)."""
        me = pin.signed_in.get()
        if me is not None and me["id"] != pid and me["role"] != "admin":
            raise HTTPException(403, "not_you")
        if not c.execute("UPDATE people SET language = ? WHERE id = ?", (body.language, pid)).rowcount:
            raise HTTPException(404, "not_found")
        return {"ok": True}

    app.include_router(router)
    # What the other routers call
    ctx.admin_or_403 = admin_or_403
    ctx.other_admins = other_admins
