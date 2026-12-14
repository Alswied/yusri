# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for people, split from the old test_app.py (R3)."""
from shared import *  # noqa: F403


def test_people_and_their_language(client):
    c, _ = client
    p = c.post("/api/people", json={"name": "Leo", "language": "de"}).json()
    assert c.post("/api/people", json={"name": "leo"}).status_code == 409
    assert c.post("/api/people", json={"name": "   "}).status_code == 422
    assert c.patch(f"/api/people/{p['id']}", json={"name": "Leo", "language": "en"}).status_code == 200
    assert c.get("/api/people").json()[0]["language"] == "en"


# ---- Signing in: no passwords, each phone picks a person and remembers them. The browser part was also checked by
# hand on a copy of the data (each person, reload, restart, Change person, server off); these guard what code can see.
def test_signing_in_lists_everyone_with_children_marked(client):
    c, _ = client
    assert c.get("/api/people").json() == []  # a new home: the page asks for the first person
    for name, lang in (("Yara", "en"), ("Heidi", "de"), ("Hanna", "en")):
        c.post("/api/people", json={"name": name, "language": lang})
    kid = c.post("/api/kids", json={"name": "Selim", "born_on": "2022-04-15"})
    assert kid.status_code in (200, 201), kid.text
    people = c.get("/api/people").json()
    assert [p["name"] for p in people] == ["Hanna", "Heidi", "Selim", "Yara"]  # in name order, as the buttons show them
    assert {p["name"]: p["language"] for p in people}["Heidi"] == "de"  # each person's own language opens with them
    assert [p["name"] for p in people if p["born_on"]] == ["Selim"]


def test_adding_a_person_says_plainly_what_went_wrong(client):
    c, _ = client
    added = c.post("/api/people", json={"name": "  Ömer ", "language": "de"})
    assert added.status_code == 201 and added.json()["name"] == "Ömer" and added.json()["language"] == "de"
    for same in ("Ömer", "ömer", " ÖMER "):  # SQLite's NOCASE knows only A to Z; the check knows Ö too
        r = c.post("/api/people", json={"name": same})
        assert (r.status_code, r.json()["detail"]) == (409, "person_taken"), same
    r = c.post("/api/people", json={"name": "   "})
    assert (r.status_code, r.json()["detail"]) == (422, "empty_name")
    assert c.post("/api/people", json={"name": "x" * 41}).status_code == 422
    assert c.post("/api/people", json={"name": "Leo", "language": "tr"}).status_code == 422
    assert [p["name"] for p in c.get("/api/people").json()] == ["Ömer"]


def test_who_signed_in_survives_a_restart(tmp_path):
    """The phone keeps the person's id; after Yusri restarts, the same id is still the same person."""
    first = TestClient(create_app(tmp_path, FakeReader()))
    me = first.post("/api/people", json={"name": "Heidi", "language": "de"}).json()
    again = TestClient(create_app(tmp_path, FakeReader()))
    assert {"id": me["id"], "name": "Heidi", "language": "de"}.items() <= next(p for p in again.get("/api/people").json() if p["id"] == me["id"]).items()


def test_one_automatic_backup_a_day(client, monkeypatch):
    c, folder = client
    # One fake clock for both the day check (today) and the file name (datetime.now), so the real date never matters
    now = [datetime(2026, 11, 13, 23, 55)]
    monkeypatch.setattr(backups, "today", lambda: now[0].date())
    monkeypatch.setattr(backups, "datetime", type("Clock", (datetime,), {"now": classmethod(lambda cls, tz=None: now[0])}))
    for f in (folder / "backups").glob("household-*-auto.db"):
        f.unlink()
    autos = lambda: sorted((folder / "backups").glob("household-*-auto.db"))
    c.get("/api/people")
    c.get("/api/people")
    assert [f.name[:18] for f in autos()] == ["household-20261113"]
    now[0] = datetime(2026, 11, 14, 0, 5)
    c.get("/api/people")
    assert [f.name[:18] for f in autos()] == ["household-20261113", "household-20261114"]
    c.get("/api/people")
    assert len(autos()) == 2
    assert c.get("/api/backup/info").json()["last_auto"] is not None


def test_another_website_cant_post_here(client):
    c, _ = client
    assert c.post("/api/people", json={"name": "Eve"}, headers={"origin": "http://evil.example"}).status_code == 403
    assert c.post("/api/people", json={"name": "Leo"}, headers={"origin": "http://localhost"}).status_code == 201


def test_only_home_addresses_are_answered(client):
    """DNS rebinding: another website's name pointed at this computer still arrives with that name as the Host."""
    c, _ = client
    evil = {"host": "evil.example"}
    for path in ("/api/status", "/api/people", "/api/backup", "/"):
        r = c.get(path, headers=evil)
        assert r.status_code == 400 and r.json() == {"detail": "unknown_host"}, path
    assert c.post("/api/people", json={"name": "Eve"}, headers=evil).status_code == 400
    assert c.post("/api/backup", headers=evil).status_code == 400
    assert "Eve" not in [p["name"] for p in c.get("/api/people").json()]
    for host in ("192.168.1.20:8080", "localhost:8091", "yusri.local", "10.0.0.5", "[::1]:8080", "127.0.0.1"):
        assert c.get("/api/status", headers={"host": host}).status_code == 200, host
    for host in ("8.8.8.8", "yusri", "localhost.evil.example", "192.168.1.20.nip.io", ""):
        assert c.get("/api/status", headers={"host": host}).status_code == 400, host


def test_a_childs_reminders_show_on_everyones_home(client):
    c, folder = client
    me = c.post("/api/people", json={"name": "Parent"}).json()["id"]
    born = date.today() - timedelta(days=8 * 30)
    pid = c.post("/api/kids", json={"name": "Lea", "born_on": born.isoformat(), "kinds": ["u"]}).json()["id"]
    conn = db.connect(folder / "household.db")
    titles = [r[0] for r in conn.execute("SELECT title FROM tasks WHERE person_id = ? AND status = 'open'", (pid,))]
    assert titles
    home = c.get(f"/api/today?person_id={me}").json()
    shown = [t["title"] for t in home["today"]["tasks"] + home["overdue"]]
    assert any(t in shown for t in titles)


def test_the_first_person_is_the_admin_and_only_an_admin_changes_people(client):
    c, folder = client
    hanna = c.post("/api/people", json={"name": "Hanna"}).json()
    heidi = c.post("/api/people", json={"name": "Heidi", "language": "de"}).json()
    assert hanna["role"] == "admin" and heidi["role"] == "member"
    assert {p["name"]: p["role"] for p in c.get("/api/people").json()} == {"Hanna": "admin", "Heidi": "member"}
    # A member can't rename, promote or remove anyone, not even themself.
    assert c.put(f"/api/people/{hanna['id']}", json={"by": heidi["id"], "name": "X"}).json()["detail"] == "admin_only"
    assert c.put(f"/api/people/{heidi['id']}", json={"by": heidi["id"], "role": "admin"}).status_code == 403
    assert c.delete(f"/api/people/{hanna['id']}?by={heidi['id']}").status_code == 403 and c.put("/api/people/1", json={"by": 99, "name": "X"}).status_code == 403
    # The admin renames, and names stay one per person.
    assert c.put(f"/api/people/{heidi['id']}", json={"by": hanna["id"], "name": "Heidi A.", "language": "en"}).json() == {"id": heidi["id"], "name": "Heidi", "nickname": "Heidi", "full_name": "Heidi A.", "language": "en", "born_on": None, "role": "member"}
    assert c.put(f"/api/people/{heidi['id']}", json={"by": hanna["id"], "name": "hanna"}).json()["detail"] == "person_taken"
    assert c.put(f"/api/people/{heidi['id']}", json={"by": hanna["id"], "name": "  "}).json()["detail"] == "empty_name"
    assert c.put("/api/people/99", json={"by": hanna["id"], "name": "X"}).status_code == 404
    # There is always one admin, a child is never one, and nobody removes their own profile.
    assert c.put(f"/api/people/{hanna['id']}", json={"by": hanna["id"], "role": "member"}).json()["detail"] == "last_admin"
    assert c.delete(f"/api/people/{hanna['id']}?by={hanna['id']}").json()["detail"] == "not_yourself"
    selim = c.post("/api/kids", json={"name": "Selim", "born_on": "2022-04-15", "kinds": ["u"]}).json()["id"]
    assert c.put(f"/api/people/{selim}", json={"by": hanna["id"], "role": "admin"}).json()["detail"] == "child_admin"
    assert c.put(f"/api/people/{heidi['id']}", json={"by": hanna["id"], "role": "admin"}).json()["role"] == "admin"
    assert c.put(f"/api/people/{hanna['id']}", json={"by": heidi["id"], "role": "member"}).json()["role"] == "member"  # now there are two, one may step down
    # Marking the only admin as a child is refused; with a second admin, the one who becomes a child stops being one.
    assert c.post("/api/kids", json={"person_id": heidi["id"], "born_on": "2015-01-01", "kinds": ["u"]}).json()["detail"] == "last_admin"
    c.put(f"/api/people/{hanna['id']}", json={"by": heidi["id"], "role": "admin"})
    assert c.post("/api/kids", json={"person_id": heidi["id"], "born_on": "2015-01-01", "kinds": ["u"]}).status_code == 201
    assert {p["name"]: p["role"] for p in c.get("/api/people").json()}["Heidi"] == "member"  # lists show the nickname


def test_a_removed_profile_leaves_the_lists_and_keeps_what_it_saved(client):
    c, folder = client
    hanna = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    heidi = c.post("/api/people", json={"name": "Heidi"}).json()["id"]
    selim = c.post("/api/kids", json={"name": "Selim", "born_on": "2022-04-15", "kinds": ["u"]}).json()["id"]
    confirm(c, scan(c), person_id=heidi)
    today = date.today().isoformat()
    task = c.post("/api/tasks", json={"title": "Call school", "due_on": today, "person_id": heidi}).json()["id"]
    c.post("/api/events", json={"title": "Dentist", "starts_on": today, "person_id": heidi})
    c.post("/api/routines", json={"name": "Gym", "days": [0], "person_id": heidi})
    assert c.delete(f"/api/people/{heidi}?by={hanna}").status_code == 200 and c.delete(f"/api/people/{heidi}?by={hanna}").status_code == 404
    assert [p["name"] for p in c.get("/api/people").json()] == ["Hanna", "Selim"]
    conn = db.connect(folder / "household.db")
    assert conn.execute("SELECT person_id FROM receipts").fetchone()[0] == heidi  # what was saved keeps its name
    assert [conn.execute(f"SELECT person_id FROM {t}").fetchone()[0] for t in ("tasks WHERE id = %d" % task, "events", "routines")] == [None, None, None]  # the family sees them now
    # A child's profile goes with its list and open reminders; the children page no longer shows it.
    assert c.delete(f"/api/people/{selim}?by={hanna}").status_code == 200
    assert c.get("/api/kids").json() == [] and conn.execute("SELECT COUNT(*) FROM child_checks WHERE removed_at IS NULL").fetchone()[0] == 0
    conn.close()
    # The same name brings the profile back, as an ordinary member with its old number.
    back = c.post("/api/people", json={"name": "heidi", "language": "de"}).json()
    assert back == {"id": heidi, "name": "Heidi", "nickname": "Heidi", "full_name": "Heidi", "language": "de", "born_on": None, "role": "member"} and len(c.get("/api/people").json()) == 2
    assert c.post("/api/people", json={"name": "Heidi"}).json()["detail"] == "person_taken"


def test_removing_a_person_is_all_or_nothing(client):
    c, folder = client
    hanna = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    heidi = c.post("/api/people", json={"name": "Heidi"}).json()["id"]
    c.post("/api/tasks", json={"title": "Call school", "due_on": date.today().isoformat(), "person_id": heidi})
    c.post("/api/events", json={"title": "Dentist", "starts_on": date.today().isoformat(), "person_id": heidi})
    c.post("/api/routines", json={"name": "Gym", "days": [0], "person_id": heidi})
    all_or_nothing(folder, "UPDATE ON people", "NEW.removed_at IS NOT NULL", lambda: c.delete(f"/api/people/{heidi}?by={hanna}"))
    selim = c.post("/api/kids", json={"name": "Selim", "born_on": "2022-04-15", "kinds": ["u"]}).json()["id"]
    c.get(f"/api/kids/{selim}")
    all_or_nothing(folder, "UPDATE ON people", "NEW.removed_at IS NOT NULL", lambda: c.delete(f"/api/people/{selim}?by={hanna}"))
    assert c.delete(f"/api/people/{heidi}?by={hanna}").status_code == 200


def test_a_refused_person_edit_changes_nothing(client):
    c, folder = client
    hanna = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    before = everything(folder)
    assert c.put(f"/api/people/{hanna}", json={"by": hanna, "name": "Hanna A.", "language": "de", "role": "member"}).json()["detail"] == "last_admin"
    assert everything(folder) == before  # the new name and language went back with the refused role
    all_or_nothing(folder, "UPDATE ON people", "NEW.language = 'de'", lambda: c.put(f"/api/people/{hanna}", json={"by": hanna, "name": "Hanna A.", "language": "de"}))


def test_no_other_site_can_frame_or_sniff_the_app(client):
    c, _ = client
    for where in ("/", "/api/people"):
        headers = c.get(where).headers
        assert headers["x-frame-options"] == "DENY" and headers["x-content-type-options"] == "nosniff"
        assert headers["referrer-policy"] == "no-referrer"


# ---- Full name and nickname (migration 54): the full name is for the admin's account list, the nickname shows everywhere.
def test_a_nickname_comes_from_the_first_name_and_must_be_short_and_unique(client):
    c, folder = client
    max_ = c.post("/api/people", json={"name": "Maximilian Muster"}).json()
    assert max_["nickname"] == "Maximili" and max_["full_name"] == "Maximilian Muster"  # first word, cut to 8
    assert c.post("/api/people", json={"name": "Lena Muster", "nickname": "maximili"}).json()["detail"] == "nickname_taken"
    assert c.post("/api/people", json={"name": "Lena Muster", "nickname": "Lenchen12"}).status_code == 422
    assert c.post("/api/people", json={"name": "Lena Muster", "nickname": "Lenchen"}).json()["name"] == "Lenchen"
    conn = db.connect(folder / "household.db")  # a profile written without one, like any older row, still gets one
    conn.execute("INSERT INTO people (name, language, role, created_at) VALUES ('Johannes Beispiel', 'de', 'member', '2026-01-01')")
    assert conn.execute("SELECT nickname FROM people WHERE name = 'Johannes Beispiel'").fetchone()[0] == "Johannes"
    conn.close()


def test_only_an_admin_sees_full_names(client):
    c, _ = client
    admin = c.post("/api/people", json={"name": "Lena Muster"}).json()["id"]
    member = c.post("/api/people", json={"name": "Jonas Beispiel"}).json()["id"]
    phone = TestClient(c.app)
    c.post("/api/session", json={"person_id": admin})
    phone.post("/api/session", json={"person_id": member})
    assert {p["full_name"] for p in c.get("/api/people").json()} == {"Lena Muster", "Jonas Beispiel"}
    seen = phone.get("/api/people").json()
    assert [p["name"] for p in seen] == ["Jonas", "Lena"] and all("full_name" not in p for p in seen)


def test_a_profile_added_back_keeps_its_own_spelling_and_nickname(client):
    c, _ = client
    hanna = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    selim = c.post("/api/people", json={"name": "Selim Beispiel", "nickname": "Sammy"}).json()["id"]
    assert c.delete(f"/api/people/{selim}?by={hanna}").status_code == 200
    back = c.post("/api/people", json={"name": "selim beispiel"}).json()
    assert back["id"] == selim and back["full_name"] == "Selim Beispiel" and back["nickname"] == "Sammy"


def test_statistics_and_exports_name_people_by_their_nickname(tmp_path):
    """The full name stays in People; every view behind Statistics, Purchases and the CSV exports shows the nickname."""
    from household import db
    path = tmp_path / "household.db"
    db.create(path)
    c = db.connect(path)
    with db.tx(c):
        pid = c.execute("INSERT INTO people (name, created_at) VALUES ('Lena Musterfrau', '2026-12-01')").lastrowid
        product = c.execute("INSERT INTO products (name, created_at) VALUES ('Milk', '2026-12-01')").lastrowid
        receipt = c.execute("INSERT INTO receipts (purchased_on, lines_cents, created_at, person_id) "
                            "VALUES ('2026-12-01', 119, '2026-12-01', ?)", (pid,)).lastrowid
        c.execute("INSERT INTO purchases (receipt_id, product_id, category, price_cents, quantity) VALUES (?, ?, 'dairy', 119, 1)", (receipt, product))
        c.execute("INSERT INTO additions (product_id, category, quantity, at, person_id) VALUES (?, 'dairy', 1, '2026-12-01', ?)", (product, pid))
        c.execute("INSERT INTO stock_events (product_id, change, reason, at, person_id) VALUES (?, -1, 'used', '2026-12-02', ?)", (product, pid))
        task = c.execute("INSERT INTO tasks (title, created_at) VALUES ('Bins', '2026-12-01')").lastrowid
        c.execute("INSERT INTO task_completions (task_id, at, person_id) VALUES (?, '2026-12-02', ?)", (task, pid))
    assert c.execute("SELECT nickname FROM people WHERE id = ?", (pid,)).fetchone()[0] == "Lena"
    for view in ("v_purchases", "v_spending", "v_additions", "v_stock_events", "v_task_completions"):
        assert {r[0] for r in c.execute(f"SELECT person FROM {view}")} == {"Lena"}, view
