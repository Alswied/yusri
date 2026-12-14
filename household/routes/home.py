# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Everything Home needs to draw, in one answer (HH-UI-10c, Hadi 5 Dec 2026).

Home used to ask for fourteen things at once. A phone opens at most six connections to one server over HTTP/1.1, so
those fourteen queued in waves and Home took visibly longer to appear than every other tab, which ask for two or three.
This router asks each of the same routes itself, in the server, where there is no such limit, and sends one answer.

It never widens what anybody may see. Each piece is looked up by its own path and run only when `pin.member_may` (the
same check the `who_guard` middleware makes for a direct request) allows the person who is signed in to reach that
path; a piece that is off or refused comes back `null`, exactly as the browser's own `.catch(() => null)` left it.
Registered last, so every route it calls already exists."""

import inspect

from fastapi import APIRouter, HTTPException, Request, Response as ApiResponse

from .. import pin

# key -> (the path it stands for, extra arguments). `person` means the chosen person, and only where Home sent one.
PIECES = [
    ("status", "/api/status", {}),
    ("drafts", "/api/drafts", {}),
    ("reminders", "/api/reminders", {}),
    ("today", "/api/today", {"person_id": "child_only"}),
    ("people", "/api/people", {}),
    ("doing", "/api/routines/today", {"person_id": "person"}),
    ("all_doing", "/api/routines/today", {}),
    ("home", "/api/home", {}),
    ("use_first", "/api/use-first", {"language": "language"}),
    ("digest", "/api/digest", {}),
    ("kids_view", "/api/kids-view", {"person_id": "child_only"}),
    ("contracts_coming", "/api/contracts/coming", {}),
    ("stars", "/api/stars", {}),
    ("next_up", "/api/next-up", {"person_id": "child_only"}),
    ("award_routines", "/api/routines", {}),
]


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db

    def endpoints() -> dict:
        """Every GET route registered so far, by path. Built on the first call, once every router is in place.
        An included router keeps its own routes, the same walk tests/test_routes.py makes."""
        out = {}
        for route in app.routes:
            found_here = [route] if hasattr(route, "endpoint") else getattr(getattr(route, "original_router", None), "routes", [])
            for r in found_here:
                if "GET" in (getattr(r, "methods", None) or ()) and getattr(r, "path", "").startswith("/api/"):
                    out.setdefault(r.path, r.endpoint)
        return out

    found: dict = {}

    @router.get("/api/home-start")
    def home_start(c: Db, request: Request, person_id: int | None = None, child: bool = False, language: str = "en"):
        """Everything Home draws, in one answer: the same routes it used to ask for one by one, each still behind its
        own permission. A piece a person may not see, or an extra that is off, comes back null."""
        if not found:
            found.update(endpoints())
        me = pin.signed_in.get()
        # `child` only narrows: Home says it is showing a child's own day, so that person's id goes to those routes.
        mine = person_id if person_id and (child or (me and me["child"])) else None
        out = {}
        for key, path, extras_ in PIECES:
            handler = found.get(path)
            allowed = handler is not None and (pin.open_route("GET", path) or me is None
                                               or (me["role"] == "admin" and not pin.admin_only("GET", path))
                                               or pin.member_may("GET", path, me["may"], me["child"]))
            if not allowed:
                out[key] = None
                continue
            pool = {"c": c, "request": request, "response": ApiResponse(),
                    "person_id": mine if extras_.get("person_id") == "child_only" else (person_id if extras_.get("person_id") == "person" else None),
                    "language": language if extras_.get("language") else "en"}
            if extras_.get("person_id") == "child_only" and mine is None and path == "/api/kids-view":
                out[key] = None  # that route needs a person; Home only asks it for a child
                continue
            try:
                out[key] = handler(**{name: pool[name] for name in inspect.signature(handler).parameters if name in pool})
            except HTTPException:  # an extra that is off answers 404, as it does for a direct request
                out[key] = None
        return out

    app.include_router(router)
