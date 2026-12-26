# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The permission model refuses by default (Hadi, 14 Dec 2026).

Until this change the last line of `pin.member_may` read `return not child or method in ("GET", "HEAD")`, so a route
that no table named was READABLE BY A CHILD. 66 of the 270 routes reached a child, 12 of them only because nothing
named them. With 21 iPhone screens still to be built, every route nobody remembered to list would have become
child-readable silently. `pin.CHILD_READS` now names the open reads one by one, and everything else is a visible 403.

These tests exist to see that fault. Each was run against the old line first and failed there.
"""
import pathlib
import re

import pytest
from shared import *  # noqa: F403
from test_routes import NoReader, api_routes

from household import pin

# What a signed-in child may reach, measured over every declared route (see `test_only_these_routes_reach_a_child`).
# A new route is refused to a child unless it is listed here on purpose. Adding a line is a decision about one of
# Hadi's children's screens, not a formality: say why, in pin.CHILD_READS.
CHILD_REACHES = {
    # The app shell and the two word tables every page shows its words from.
    ("GET", "/"), ("GET", "/index.html"), ("GET", "/icons/{size}.png"), ("GET", "/icons/{theme}/{size}.png"),
    ("GET", "/manifest/{theme}.webmanifest"), ("GET", "/api/version"), ("GET", "/api/changes"),
    ("GET", "/api/names"), ("GET", "/api/categories"), ("GET", "/api/about"),
    # Their own calendar link, which carries its own token and checks pin.reaches itself.
    ("GET", "/cal/{token}.ics"),
    # Home, and the pieces it is made of. Each refuses on its own for a child whose parent hid that page.
    ("GET", "/api/home-start"), ("GET", "/api/home"), ("GET", "/api/today"), ("GET", "/api/reminders"),
    ("GET", "/api/drafts"), ("GET", "/api/kids-view"), ("GET", "/api/routines/today"),
    # Signing in and out, their own look, language and view choices, their phone, their sync.
    ("POST", "/api/session"), ("DELETE", "/api/session"), ("PATCH", "/api/people/{pid}"),
    ("PUT", "/api/people/{pid}/look"), ("GET", "/api/people/{pid}/prefs"), ("PUT", "/api/people/{pid}/prefs"),
    ("POST", "/api/push/subscribe"), ("POST", "/api/push/unsubscribe"),
    ("POST", "/api/sync"), ("GET", "/api/sync/tables"),
    # The pages a parent left visible, at the default levels (pin.CHILD_DEFAULT).
    ("GET", "/api/agenda"), ("GET", "/api/agenda/search"), ("GET", "/api/next-up"), ("GET", "/api/tasks/{tid}"),
    ("GET", "/api/imports/sources"), ("GET", "/api/feeds"), ("POST", "/api/feeds"), ("DELETE", "/api/feeds/{fid}"),
    ("POST", "/api/feeds/{fid}/renew"),
    ("GET", "/api/routines"), ("GET", "/api/routines/on/{day}"), ("GET", "/api/routines/{rid}/icon"),
    ("GET", "/api/routines/family"), ("GET", "/api/routines/family/{fid}/icon"),
    ("PUT", "/api/routines/{rid}/days/{day}"), ("GET", "/api/stars"), ("GET", "/api/stars/{pid}"),
    ("GET", "/api/shopping"), ("POST", "/api/shopping"), ("PATCH", "/api/shopping/{sid}"),
    ("GET", "/api/settings/shopping"),
    ("GET", "/api/stock"), ("GET", "/api/lookup"), ("GET", "/api/use-first"),
    ("GET", "/api/waste"), ("POST", "/api/ask"), ("POST", "/api/ask/line"), ("POST", "/api/ask/confirm"),
}

SUB = {"token": "abc123", "code": "de", "page": "home", "key": "k", "name": "x", "lang": "de", "kind": "task"}


def real(template: str) -> str:
    """A route's path with real values in place of its `{name}` parts. The templates themselves must never be used:
    no `\\d+` pattern matches the literal `{pid}`, so every route with an id would look open (the first count of this
    fault said 32 reachable for exactly that reason, where the truth was 25)."""
    return re.sub(r"\{([^}:]+)(?::[^}]*)?\}", lambda m: SUB.get(m.group(1), "7"), template)


def declared(tmp_path) -> list[tuple[str, str]]:
    app = create_app(tmp_path, NoReader())
    return [(m, r.path) for r in api_routes(app) for m in sorted(set(r.methods) - {"OPTIONS", "HEAD"})]


@pytest.fixture
def home(tmp_path, ollama):
    """Hanna (admin), Lena (a grown-up member) and Selim (a child), each on their own phone."""
    app = create_app(tmp_path, FakeReader())
    hanna, lena, selim = TestClient(app), TestClient(app), TestClient(app)
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "en"}).json()["id"] for n in ("Hanna", "Lena", "Selim")}
    hanna.post("/api/kids", json={"person_id": ids["Selim"], "born_on": "2018-04-15", "language": "en"})
    for client, name in ((hanna, "Hanna"), (lena, "Lena"), (selim, "Selim")):
        client.post("/api/session", json={"person_id": ids[name]})
    return app, hanna, lena, selim, ids


# 1 · The whole point: a route nobody listed is refused.

def test_a_route_named_in_no_table_is_refused_to_a_child():
    """The test that will still matter when the 21 iPhone screens arrive. A route no table names must be refused,
    whichever way it is spelt, so a forgotten route is a 403 and not a silent leak."""
    for path in ("/api/something-nobody-listed", "/api/kids-allowance", "/api/screen42/summary"):
        assert not pin.child_may("GET", path, {}), path
        assert not pin.child_may("POST", path, {}), path


def test_a_route_named_in_no_table_is_refused_to_a_child_through_the_server(home):
    """The same thing end to end: a real route that nothing lists answers a grown-up and refuses a child."""
    app, hanna, lena, selim, _ = home

    @app.get("/api/nobody-listed-this")
    def unlisted():
        return {"secret": "a later screen nobody remembered to list"}
    # To the front: the page's own files are served from a mount at "/", which would answer first.
    app.router.routes.insert(0, app.router.routes.pop())

    assert selim.get("/api/nobody-listed-this").status_code == 403
    assert selim.get("/api/nobody-listed-this").json()["detail"] == "child_not_allowed"
    assert hanna.get("/api/nobody-listed-this").status_code == 200   # an admin is not held back
    assert lena.get("/api/nobody-listed-this").status_code == 200    # nor is a grown-up member


# 2 · The measurement, as a test rather than a one-off script.

def test_only_these_routes_reach_a_child(tmp_path):
    """Every declared route run through `member_may` with the default child levels, the counts pinned to an explicit
    list. Adding a route without deciding whether a child may read it fails here."""
    rows = declared(tmp_path)
    reaches = {(m, p) for m, p in rows if pin.child_may(m, real(p), {})}
    assert reaches == CHILD_REACHES, (
        f"routes a child reaches changed. Newly reachable: {sorted(reaches - CHILD_REACHES)}. "
        f"No longer reachable: {sorted(CHILD_REACHES - reaches)}. Decide each one in pin.CHILD_READS, with the reason.")
    assert len(rows) >= 270 and len(reaches) < len(rows) // 3


def alternatives(pattern: str) -> list[str]:
    """A pattern's top-level `a|b|c` parts, so each is checked on its own. Checking the whole pattern would not do:
    one dead alternative hides behind a live one, because the pattern as a whole still matches something."""
    out, depth, start = [], 0, 0
    for i, ch in enumerate(pattern):
        if i and pattern[i - 1] == "\\":
            continue
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == "|" and depth == 0:
            out.append(pattern[start:i])
            start = i + 1
    return out + [pattern[start:]]


def test_every_open_read_is_a_route_that_exists(tmp_path):
    """A line in CHILD_READS that matches nothing is a rule nobody can see is dead. Every alternative of every one
    must match a real route (the non-/api shell paths included), so a renamed route cannot leave a stale permission
    behind and no line can quietly grow a part that guards nothing."""
    paths = {real(p) for _, p in declared(tmp_path)}
    for methods, pattern in pin.CHILD_READS:
        for part in alternatives(pattern.pattern):
            assert any(re.fullmatch(part, p) for p in paths), f"{part} (in {pattern.pattern}) matches no route"


# 3 · Nothing a child's own screens need has broken.

def test_a_childs_own_screens_still_work(home):
    """Not the route table: the screens. A 403 in the wrong place is a child staring at an empty page."""
    _, _, _, selim, ids = home
    sid = ids["Selim"]
    for path in ("/api/version", "/api/changes", "/api/names", "/api/categories", "/api/about",
                 "/api/home", "/api/today", "/api/reminders", "/api/drafts", "/api/routines/today",
                 f"/api/kids-view?person_id={sid}", f"/api/people/{sid}/prefs",
                 "/api/shopping", "/api/stock", "/api/routines", "/api/waste",
                 "/api/agenda?first=2026-12-01&last=2026-12-07"):
        assert selim.get(path).status_code == 200, path


def test_home_still_draws_for_a_child(home):
    """Home in one answer: the pieces a child may see come back filled, not null, and the pieces they may not stay null."""
    _, _, _, selim, ids = home
    out = selim.get(f"/api/home-start?person_id={ids['Selim']}&child=true&language=en").json()
    assert selim.get("/api/home-start").status_code == 200
    for key in ("today", "home", "reminders", "doing", "people"):
        assert out[key] is not None, key
    for key in ("digest", "contracts_coming"):   # money and contracts: never for a child
        assert out[key] is None, key


def test_a_child_signs_in_and_keeps_their_own_view_choices(home):
    """Sign-in reads the person's own prefs. If that read were refused a child would lose every view choice."""
    _, _, _, selim, ids = home
    sid = ids["Selim"]
    assert selim.put(f"/api/people/{sid}/prefs", json={"values": {"appearance": "dark"}}).status_code == 200
    assert selim.get(f"/api/people/{sid}/prefs").json()["appearance"] == "dark"


def test_a_child_reaches_only_their_own_settings(home):
    """`/api/people/{pid}/prefs` is open to a child because they read their own on every sign-in. `member_may` sees
    only the path, so it cannot judge the id: `own_prefs` in routes/pin.py does, for everyone including an admin.
    Checked here because leaving the path open would otherwise rest on that guard staying where it is."""
    _, hanna, lena, selim, ids = home
    other = ids["Lena"]
    assert selim.get(f"/api/people/{other}/prefs").status_code == 403
    assert selim.put(f"/api/people/{other}/prefs", json={"values": {"appearance": "dark"}}).status_code == 403
    assert lena.get(f"/api/people/{ids['Hanna']}/prefs").status_code == 403   # a grown-up member likewise
    assert hanna.get(f"/api/people/{other}/prefs").status_code == 403         # nobody reads another's, an admin included


def test_what_a_child_no_longer_reads(home):
    """The four reads closed by this change. None has a child's screen: all three settings sit under More → Settings
    and the phone settings under More → Settings, both admin-only menus."""
    _, hanna, _, selim, _ = home
    for path in ("/api/push", "/api/settings/board-color", "/api/settings/deposit", "/api/settings/warning-days"):
        assert selim.get(path).status_code == 403, path
        assert hanna.get(path).status_code == 200, path


# 4 · An admin and a grown-up member are unaffected.

def old_rule(method: str, path: str, may: dict, child: bool) -> bool:
    """`member_may` exactly as it stood before this change, to compare against. Only its last line differs."""
    if pin.admin_only(method, path) or (child and pin._match(pin.CHILD_NEVER, method, path)):
        return False
    if pin._match(pin.CHILD_ALWAYS, method, path):
        return True
    for page, steps in pin.PAGE_ROUTES.items():
        for needed, rules in steps:
            if pin._match(rules, method, path):
                return pin.reaches(may, page, needed)
    return not child or method in ("GET", "HEAD")


def test_a_grown_up_member_is_unaffected(tmp_path):
    """`member_may` is asked for grown-up members too, and the new default must not touch them: for every route, with
    their own levels and with none set, the answer is the same as before this change, route for route."""
    for may in (pin.levels({}, child=False), {}, {"pricecheck": "see", "statistics": "see"}):
        for m, p in declared(tmp_path):
            path = real(p)
            assert pin.member_may(m, path, may, child=False) == old_rule(m, path, may, child=False), f"{m} {p}"


def test_an_admin_never_reaches_this_check(home):
    """An admin is never limited: `who_guard` only asks `member_may` for a person who is not an admin."""
    app, hanna, _, _, _ = home

    @app.get("/api/nobody-listed-this-either")
    def unlisted():
        return {"ok": True}
    app.router.routes.insert(0, app.router.routes.pop())
    assert hanna.get("/api/nobody-listed-this-either").status_code == 200


def test_a_grown_up_member_still_reaches_their_daily_pages(home):
    _, _, lena, _, _ = home
    for path in ("/api/today", "/api/shopping", "/api/stock", "/api/routines", "/api/home", "/api/purchases",
                 "/api/stats", "/api/contracts", "/api/push", "/api/settings/warning-days",
                 "/api/settings/board-color", "/api/settings/deposit"):
        assert lena.get(path).status_code == 200, path


# 5 · The schema of all 270 routes is no longer served.

def test_the_openapi_schema_is_not_served(tmp_path):
    """docs_url and redoc_url were already off, but the machine-readable schema of every route was still public."""
    c = TestClient(create_app(tmp_path, NoReader()))
    for path in ("/openapi.json", "/docs", "/redoc"):
        assert c.get(path).status_code == 404, path


# 6 · The API page says what the server actually does.

def test_the_api_page_agrees_with_the_check(tmp_path):
    """`scripts/api_docs.py` works out its own "what a child may do" column. It held a second copy of the old default,
    so after this change it would have told the page "yes" for routes the server refuses. Route for route: a column
    that says "yes" must be a route a child reaches, and one that says "never" must be a route they do not. A column
    naming a level ("scan ≥ on") is honest either way, since the answer then depends on what a parent chose."""
    import sys
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
    import api_docs

    for m, p in declared(tmp_path):
        path = real(p)
        if pin.open_route(m, path) or not path.startswith("/api/"):
            continue   # answered before the guard, or never guarded at all
        said, may = api_docs.who(m, p)[1], pin.child_may(m, path, {})
        if said == "yes":
            assert may, f"{m} {p}: the page says a child may read it, the server refuses"
        if said == "never":
            assert not may, f"{m} {p}: the page says never, the server allows it"
