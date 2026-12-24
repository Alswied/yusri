# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""MS1: sync with the server as the only truth.

The rule these tests pin down, in one sentence a non-programmer can read:
**the server decides — a change a phone sends is taken only when nobody else changed that row first, and
otherwise it is refused and the server's own version goes back to the phone.**

This file is the iPhone port's answer key: the phone is proved by replaying these same calls and having to give
the same answers. So every case here says what the server does, not what a phone ought to do about it.
"""
import sqlite3

import pytest
from shared import *  # noqa: F403

from household import db, sync

PHONE = "phone-a"
OTHER = "phone-b"


@pytest.fixture
def stamps(monkeypatch):
    """The server's clock, stopped and stepping one second at a time. Every `changed_at` in this file is one of
    these, so nothing is ever compared against "now" (which would make the test agree with whatever happened)."""
    ticks = ["2026-03-01T09:00:0%d+00:00" % n for n in range(10)] + \
            ["2026-03-01T09:01:%02d+00:00" % n for n in range(50)]
    seen = []

    def stopped():
        seen.append(ticks[len(seen)])
        return seen[-1]

    monkeypatch.setattr(db, "now", stopped)
    return seen


@pytest.fixture
def home(tmp_path, ollama):
    """Hanna (admin), Lena (a grown-up) and Selim (a child), and a phone each."""
    app = create_app(tmp_path, FakeReader())
    hanna, lena, selim = TestClient(app), TestClient(app), TestClient(app)
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "de"}).json()["id"] for n in ("Hanna", "Lena", "Selim")}
    hanna.post("/api/kids", json={"person_id": ids["Selim"], "born_on": "2018-04-15", "language": "de"})
    return app, hanna, lena, selim, ids, tmp_path


def sign_in(client, pid, code=None):
    return client.post("/api/session", json={"person_id": pid, **({"pin": code} if code else {})})


def synced(client, device=PHONE, since=0, ops=()):
    r = client.post("/api/sync", json={"device": device, "since": since, "ops": list(ops)})
    assert r.status_code == 200, r.text
    return r.json()


TASK = {"title": "Fuer Papa", "status": "open", "created_at": "2026-03-01T09:00:00+00:00"}
MILCH = {"name": "Milch", "quantity": 1, "status": "open", "added_at": "2026-03-01T09:00:00+00:00"}


def titles_of(answer, made):
    """Only the tasks a test made: Yusri writes its own check-up reminders for a child, which are not the point here."""
    return {r["row"]["title"] for r in rows_of(answer, "tasks") if r["kind"] == "row" and r["row"]["title"] in made}


def rows_of(answer, table):
    return [c for c in answer["changes"] if c["table"] == table]


def one(answer, table):
    found = rows_of(answer, table)
    assert len(found) == 1, found
    return found[0]


def put(table, uuid, row, kind="insert", base=None):
    return {"table": table, "uuid": uuid, "kind": kind, "base": base, "row": row}


# ---------------------------------------------------------------- the shape the phone already has


def test_only_the_tables_that_sync_carry_the_three_columns(client):
    """The three columns are on the twelve tables household/sync.py syncs, and on nothing else (Hadi,
    11 December 2026): the other forty would carry columns no code reads, and `market_products` alone would add
    30 MB to this file and to every backup. The names and their order are the phone's, from
    apps/ios/gen/schema.py's PHONE_SYNC_COLUMNS, and the phone adds them to the rest itself.

    This asserts the set both ways round. A table that stops carrying them fails, and so does one that starts
    carrying them without being added to SYNC_TABLES -- otherwise the next migration could widen the database
    back and nothing here would notice."""
    c, folder = client
    conn = sqlite3.connect(folder / "household.db")
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
    assert len(tables) >= 52, "the database shrank; this test would be checking almost nothing"

    carry = {t for t in tables if "uuid" in [r[1] for r in conn.execute(f"PRAGMA table_info({t})")]}
    assert carry == set(sync.SYNC_TABLES), (
        f"only the tables that sync carry the columns: extra {sorted(carry - set(sync.SYNC_TABLES))}, "
        f"missing {sorted(set(sync.SYNC_TABLES) - carry)}")

    for table in sorted(sync.SYNC_TABLES):
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
        assert cols[-3:] == ["uuid", "changed_at", "changed_by"], table
        index = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'index' AND name = ?", (f"uuid_{table}",)).fetchone()
        assert index and "UNIQUE" in index[0] and "uuid IS NOT NULL" in index[0], table

    # A table without the columns is not a hole: it is refused by name before a column is ever looked at.
    # test_a_table_that_never_syncs_is_refused_by_name proves that end of it.
    for table in tables:
        if table in carry or table in ("sync_ops", "sync_devices"):
            continue
        assert table in sync.NEVER_SYNC, f"{table} carries no sync columns and gives no reason"
        assert conn.execute("SELECT sql FROM sqlite_master WHERE type = 'index' AND name = ?",
                            (f"uuid_{table}",)).fetchone() is None, table
    conn.close()


def test_every_row_of_a_syncing_table_was_given_a_name(client):
    """Rows that were here before the migration ran have to be named too, or the first sync would skip them."""
    c, folder = client
    conn = sqlite3.connect(folder / "household.db")
    for table in sorted(sync.SYNC_TABLES):
        unnamed = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE uuid IS NULL").fetchone()[0]
        assert unnamed == 0, f"{table} has {unnamed} rows with no name"
        rows, names = conn.execute(f"SELECT COUNT(*), COUNT(DISTINCT uuid) FROM {table}").fetchone()
        assert rows == names, f"{table} gave two rows the same name"
    conn.close()


def test_every_table_either_syncs_or_says_why_it_never_will():
    """A check that cannot switch itself off: a table added later is in neither list and fails here, instead of
    quietly not syncing (which no test would notice) or quietly starting to (which is the worse half)."""
    import tempfile, pathlib
    folder = pathlib.Path(tempfile.mkdtemp())
    db.create(folder / "h.db")
    conn = db.connect(folder / "h.db")
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")}
    conn.close()
    assert not (tables - set(sync.SYNC_TABLES) - set(sync.NEVER_SYNC)), "a table that neither syncs nor says why"
    assert not (set(sync.SYNC_TABLES) & set(sync.NEVER_SYNC))
    assert not (set(sync.SYNC_TABLES) - tables) and not (set(sync.NEVER_SYNC) - tables)


def test_the_rule_is_one_sentence_the_endpoint_hands_out(client):
    """The phone is proved against this sentence, so it is a value the server states, not a comment."""
    c, _ = client
    answer = c.get("/api/sync/tables").json()
    assert answer["rule"] == sync.RULE and answer["rule"].count(".") == 1
    assert "nobody else changed that row first" in answer["rule"]


def test_a_row_written_on_the_web_gets_a_name_and_reaches_the_phone(client, stamps):
    """Nothing in the app's 83 modules was changed to make this work: the first sync names what the web wrote."""
    c, _ = client
    assert c.post("/api/shopping", json={"name": "Milch", "quantity": 1, "category": "food"}).status_code == 201
    answer = synced(c)
    item = one(answer, "shopping_items")
    assert item["kind"] == "row" and item["row"]["name"] == "Milch"
    assert item["row"]["changed_by"] == "server" and item["changed_at"] in stamps


# ---------------------------------------------------------------- the conflict rule


def test_two_devices_changing_the_same_row_and_the_second_is_refused(client, stamps):
    """The case MS1 names first. Both phones saw the row as it was; the first change is taken and the second is
    refused with the reason, and the server's own version goes back to the loser untouched."""
    c, _ = client
    c.post("/api/shopping", json={"name": "Milch", "quantity": 1, "category": "food"})
    start = synced(c, PHONE)
    item = one(start, "shopping_items")
    saw = item["changed_at"]

    first = synced(c, PHONE, start["seen_op"], [put("shopping_items", item["uuid"], {"name": "Vollmilch"}, "update", saw)])
    assert [r["status"] for r in first["results"]] == ["taken"]

    second = synced(c, OTHER, start["seen_op"], [put("shopping_items", item["uuid"], {"name": "Hafermilch"}, "update", saw)])
    assert second["results"][0]["status"] == "refused" and second["results"][0]["why"] == "changed_here"
    back = one(second, "shopping_items")
    assert back["row"]["name"] == "Vollmilch", "the refused phone is handed the server's version"
    assert c.get("/api/shopping").json()["items"][0]["name"] == "Vollmilch"


def test_a_delete_racing_an_update_leaves_one_winner_and_the_other_told_why(client, stamps):
    """Both phones saw the same row; one deletes it, the other edits it. Whoever arrives second is refused, and
    an edit arriving after the delete is refused as erased, never quietly put back."""
    c, _ = client
    c.post("/api/shopping", json={"name": "Brot", "quantity": 1, "category": "food"})
    start = synced(c, PHONE)
    item = one(start, "shopping_items")
    saw = item["changed_at"]

    gone = synced(c, PHONE, start["seen_op"], [put("shopping_items", item["uuid"], None, "delete", saw)])
    assert [r["status"] for r in gone["results"]] == ["taken"]

    late = synced(c, OTHER, start["seen_op"], [put("shopping_items", item["uuid"], {"name": "Toast"}, "update", saw)])
    assert late["results"][0]["why"] == "erased"
    assert one(late, "shopping_items")["kind"] == "delete", "the other phone is told to drop its copy"
    assert c.get("/api/shopping").json()["items"] == []


def test_a_row_offered_back_after_an_erase_stays_erased(client, stamps):
    """A device that was away cannot resurrect what was deleted here, however it offers it: as an insert with
    the same name, or as an edit. The log keeps every delete for good, which is what makes this hold."""
    c, _ = client
    c.post("/api/shopping", json={"name": "Reis", "quantity": 1, "category": "food"})
    start = synced(c, PHONE)
    item = one(start, "shopping_items")
    synced(c, PHONE, start["seen_op"], [put("shopping_items", item["uuid"], None, "delete", item["changed_at"])])

    again = synced(c, OTHER, start["seen_op"], [
        put("shopping_items", item["uuid"], {"name": "Reis", "quantity": 1}, "insert"),
        put("shopping_items", item["uuid"], {"name": "Reis"}, "update", item["changed_at"])])
    assert [r["why"] for r in again["results"]] == ["erased", "erased"]
    assert c.get("/api/shopping").json()["items"] == []


def test_a_phone_cannot_make_its_change_look_newer_than_it_is(client, stamps):
    """`changed_at` is the server's own stamp in the server's own format, never the phone's: a phone with a
    wrong clock, or one trying it on, changes nothing about who won."""
    c, _ = client
    made = synced(c, PHONE, 0, [put("shopping_items", "aaaaaaaa-0000-4000-8000-000000000001",
                                    MILCH | {"changed_at": "2099-01-01T00:00:00+00:00"}, "insert")])
    assert made["results"][0]["why"] == "unknown_field", "the stamp is not a phone's to send"

    ok = synced(c, PHONE, 0, [put("shopping_items", "aaaaaaaa-0000-4000-8000-000000000002", MILCH, "insert")])
    assert ok["results"][0]["status"] == "taken"
    assert ok["results"][0]["changed_at"] in stamps, "the stamp is the server's own, from its own clock"
    assert one(synced(c, OTHER, 0), "shopping_items")["row"]["changed_at"] in stamps


def test_an_append_only_row_adds_and_is_never_overwritten(client, stamps):
    """Stock events and ticks done add up rather than overwrite (MS1's own wording). A phone may add one; an
    edit or a delete is refused with the reason, and the database's own guard stands behind that."""
    c, _ = client
    c.post("/api/shopping", json={"name": "Eier", "quantity": 1, "category": "food"})
    start = synced(c, PHONE)
    product = None
    for table in ("products",):
        found = rows_of(start, table)
        product = found[0] if found else None
    assert product is None  # nothing bought yet, so no product exists

    scanned = scan(c)
    confirm(c, scanned)
    after = synced(c, PHONE, start["seen_op"])
    events = rows_of(after, "stock_events")
    assert events, "a confirmed receipt's stock events reach the phone"
    uuid = events[0]["uuid"]
    refused = synced(c, PHONE, after["seen_op"], [
        put("stock_events", uuid, {"change": 99}, "update", events[0]["changed_at"]),
        put("stock_events", uuid, None, "delete", events[0]["changed_at"])])
    assert [r["why"] for r in refused["results"]] == ["append_only", "append_only"]


# ---------------------------------------------------------------- what sync must never widen


def test_sync_never_hands_a_phone_a_row_its_person_may_not_see(home, stamps):
    """The fault that would matter most. Lena's phone syncs and must receive only what the access card lets her
    account see — the home's shared rows, her own, the ones naming her. Hanna's private task is not one of them."""
    app, hanna, lena, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(lena, ids["Lena"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    hanna.post("/api/tasks", json={"title": "Nadias Sache", "person_id": ids["Hanna"]})
    hanna.post("/api/tasks", json={"title": "Lenas Sache", "person_id": ids["Lena"]})
    hanna.post("/api/tasks", json={"title": "Alle"})  # nobody named: the whole home's

    made = {"Nadias Sache", "Lenas Sache", "Alle"}
    titles = titles_of(synced(lena, "lena-phone"), made)
    assert titles == {"Lenas Sache", "Alle"}, titles


def test_a_childs_phone_receives_a_childs_view(home, stamps):
    """A child never gets money, in pages, Ask, exports or counts (the house rules) — and now not through sync
    either. Selim's phone receives his own rows and the home's shared ones, no receipt and nobody else's."""
    app, hanna, lena, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(selim, ids["Selim"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    confirm(hanna, scan(hanna))
    hanna.post("/api/tasks", json={"title": "Finns Sache", "person_id": ids["Selim"]})
    hanna.post("/api/tasks", json={"title": "Lenas Sache", "person_id": ids["Lena"]})

    answer = synced(selim, "selim-phone")
    assert rows_of(answer, "receipts") == [], "a child's phone is never sent money"
    assert "receipts" not in selim.get("/api/sync/tables").json()["tables"]
    titles = titles_of(answer, {"Finns Sache", "Lenas Sache"})
    assert titles == {"Finns Sache"}, titles
    assert rows_of(answer, "child_checks") == [], "the Children pages are never a child's"


def test_an_admins_phone_is_never_limited(home, stamps):
    """An admin is never held back (Hadi, 10 Dec 2026, the rule pin.viewing keeps). Found by reading, not by a
    failing test: `visible` was asking `db.may_see`, which with nothing stored answers a grown-up their own and
    the children's — so another grown-up's plans would never have reached the admin's own phone."""
    app, hanna, lena, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(lena, ids["Lena"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    lena.post("/api/tasks", json={"title": "Lenas Sache", "person_id": ids["Lena"]})

    assert titles_of(synced(hanna, "hanna-phone"), {"Lenas Sache"}) == {"Lenas Sache"}
    assert sync.tables_for({"id": ids["Hanna"], "role": "admin", "child": False, "may": {}}) == sync.SYNC_TABLES


def test_a_phone_cannot_write_a_row_onto_somebody_it_may_not_see(home, stamps):
    """The other half of the same boundary: a phone may only write a row it would be allowed to read back, so a
    child cannot make a task for a parent and a grown-up cannot park one on an account outside their reach."""
    app, hanna, lena, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(selim, ids["Selim"])
    sign_in(lena, ids["Lena"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})

    # Selim's calendar level is "see" (pin.CHILD_DEFAULT), so he may not write a task at all — the level his
    # parent chose holds through sync exactly as it holds on the routes.
    mine = synced(selim, "selim-phone", 0, [put("tasks", "bbbbbbbb-0000-4000-8000-000000000001", TASK | {"person_id": ids["Hanna"]}, "insert")])
    assert mine["results"][0]["why"] == "not_allowed"
    hanna.put(f"/api/people/{ids['Selim']}/may", json={"by": ids["Hanna"], "may": {**__import__("household").pin.CHILD_DEFAULT, "calendar": "add"}})
    allowed = synced(selim, "selim-phone", 0, [put("tasks", "bbbbbbbb-0000-4000-8000-000000000003", TASK | {"person_id": ids["Hanna"]}, "insert")])
    assert allowed["results"][0]["why"] == "not_yours", "may add, but never onto a parent"

    hers = synced(lena, "lena-phone", 0, [put("tasks", "bbbbbbbb-0000-4000-8000-000000000002",
                                              TASK | {"title": "Fuer Hanna", "person_id": ids["Hanna"]}, "insert")])
    assert hers["results"][0]["why"] == "not_yours"
    assert titles_of(synced(hanna, "hanna-phone", 0), {"Fuer Papa", "Fuer Hanna"}) == set(), "neither row was written"


def test_a_phone_cannot_change_a_row_it_may_not_see(home, stamps):
    """Knowing a row's name is not permission to touch it: the answer is the same whether the row is out of
    reach or not there at all, so nothing is learnt by asking."""
    app, hanna, lena, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(lena, ids["Lena"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    hanna.post("/api/tasks", json={"title": "Nadias Sache", "person_id": ids["Hanna"]})
    mine = [r for r in rows_of(synced(hanna, "hanna-phone"), "tasks")
            if r["kind"] == "row" and r["row"]["title"] == "Nadias Sache"]
    assert len(mine) == 1
    his = mine[0]

    tried = synced(lena, "lena-phone", 0, [put("tasks", his["uuid"], {"title": "Geaendert"}, "update", his["changed_at"])])
    assert tried["results"][0]["why"] == "not_yours"
    assert titles_of(synced(hanna, "hanna-phone", 0), {"Nadias Sache", "Geaendert"}) == {"Nadias Sache"}


# ---------------------------------------------------------------- erasing a child


def test_erasing_a_child_removes_the_childs_rows_from_every_phone(home, stamps):
    """`household/erase.py` deletes a child completely here; sync must carry that to the other phones rather
    than leave them holding the rows. Each deleted row leaves its line in the log, so the next sync says drop it."""
    app, hanna, _, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    hanna.post("/api/tasks", json={"title": "Finns Sache", "person_id": ids["Selim"]})
    assert hanna.post("/api/routines", json={"person_id": ids["Selim"], "name": "Zaehne", "days": [1, 2, 3]}).status_code == 201
    start = synced(hanna, "hanna-phone")
    had = {(c["table"], c["uuid"]) for c in start["changes"] if c["kind"] == "row"}
    assert any(t == "tasks" for t, _ in had) and any(t == "routines" for t, _ in had)

    gone = hanna.post(f"/api/kids/{ids['Selim']}/erase", json={"by": ids["Hanna"], "name": "Selim"})
    assert gone.status_code == 200, gone.text

    after = synced(hanna, "hanna-phone", start["seen_op"])
    dropped = {(c["table"], c["uuid"]) for c in after["changes"] if c["kind"] == "delete"}
    assert any(t == "tasks" for t, _ in dropped), "the child's task is dropped on the phones"
    assert any(t == "routines" for t, _ in dropped), "the child's routine too"

    offered = [put(t, u, {"title": "zurueck"} if t == "tasks" else {"name": "zurueck"}, "insert") for t, u in dropped]
    back = synced(hanna, "other-phone", start["seen_op"], offered)
    assert {r["why"] for r in back["results"]} == {"erased"}


# ---------------------------------------------------------------- a batch that fails halfway


def test_a_batch_that_fails_halfway_leaves_the_database_exactly_as_it_was(client, stamps):
    """All of it or none of it, on the data layer's own savepoints (`db.tx`) rather than transaction handling
    invented here: the second change in the batch meets a database error, and the first one is gone with it."""
    c, folder = client
    c.post("/api/shopping", json={"name": "Milch", "quantity": 1, "category": "food"})
    start = synced(c)
    item = one(start, "shopping_items")
    all_or_nothing(folder, "INSERT ON sync_devices", "1", lambda: c.post("/api/sync", json={
        "device": PHONE, "since": start["seen_op"], "ops": [
            put("shopping_items", item["uuid"], {"name": "Vollmilch"}, "update", item["changed_at"]),
            put("tasks", "cccccccc-0000-4000-8000-000000000001", TASK | {"title": "x"}, "insert")]}))
    assert c.get("/api/shopping").json()["items"][0]["name"] == "Milch", "the first change did not survive the failure"


# ---------------------------------------------------------------- a device that has been away


def test_a_device_away_a_long_time_gets_one_answer_per_row_not_one_per_change(client, stamps):
    """A phone back after a month asks from the watermark it has, not from a date, and is sent each row once as
    it stands now — not the forty changes it missed. The one it already saw is not sent again."""
    c, _ = client
    c.post("/api/shopping", json={"name": "Milch", "quantity": 1, "category": "food"})
    start = synced(c, PHONE)
    item = one(start, "shopping_items")
    base = item["changed_at"]
    for n in range(6):
        answer = synced(c, OTHER, 0, [put("shopping_items", item["uuid"], {"name": f"Milch {n}"}, "update", base)])
        assert answer["results"][0]["status"] == "taken"
        base = answer["results"][0]["changed_at"]
    for n in range(4):
        c.post("/api/shopping", json={"name": f"Neu {n}", "quantity": 1, "category": "food"})

    away = synced(c, PHONE, start["seen_op"])
    items = rows_of(away, "shopping_items")
    assert len(items) == 5, [i["row"]["name"] for i in items]
    assert {i["row"]["name"] for i in items} == {"Milch 5", "Neu 0", "Neu 1", "Neu 2", "Neu 3"}
    assert synced(c, PHONE, away["seen_op"])["changes"] == [], "caught up, so nothing comes twice"


def test_a_phone_that_lost_its_copy_asks_from_the_start_and_gets_everything(client, stamps):
    c, _ = client
    c.post("/api/shopping", json={"name": "Milch", "quantity": 1, "category": "food"})
    first = synced(c, PHONE)
    assert synced(c, PHONE, first["seen_op"])["changes"] == []
    again = synced(c, PHONE, 0)
    assert len(rows_of(again, "shopping_items")) == 1


def test_what_each_phone_has_seen_is_remembered(client, stamps):
    c, folder = client
    c.post("/api/shopping", json={"name": "Milch", "quantity": 1, "category": "food"})
    answer = synced(c, PHONE)
    conn = sqlite3.connect(folder / "household.db")
    row = conn.execute("SELECT device, seen_op FROM sync_devices").fetchone()
    conn.close()
    assert row[0] == PHONE and row[1] == answer["seen_op"]


# ---------------------------------------------------------------- the log


def test_the_log_records_every_insert_update_and_delete_in_order(client, stamps):
    c, folder = client
    c.post("/api/shopping", json={"name": "Milch", "quantity": 1, "category": "food"})
    start = synced(c)
    item = one(start, "shopping_items")
    synced(c, PHONE, start["seen_op"], [put("shopping_items", item["uuid"], {"name": "Hafer"}, "update", item["changed_at"])])
    after = synced(c, PHONE, start["seen_op"])
    synced(c, PHONE, after["seen_op"], [put("shopping_items", item["uuid"], None, "delete", one(after, "shopping_items")["changed_at"])])
    conn = sqlite3.connect(folder / "household.db")
    kinds = [r[0] for r in conn.execute("SELECT kind FROM sync_ops WHERE table_name = 'shopping_items' ORDER BY id")]
    with pytest.raises(sqlite3.IntegrityError, match="append_only"):
        conn.execute("DELETE FROM sync_ops")
    conn.close()
    assert kinds == ["insert", "update", "delete"]


def test_a_column_added_later_reaches_the_phone_with_no_change_to_the_log(client, stamps):
    """Why the log keeps no copy of the row: it holds the row's name and the endpoint reads the row itself, so a
    column a later migration adds travels at once. A log that copied the columns would need rewriting every
    time, and the day somebody forgot, that column would quietly stop reaching the phones."""
    c, _ = client
    c.post("/api/shopping", json={"name": "Milch", "quantity": 1, "category": "food", "note": "zwei Liter"})
    item = one(synced(c), "shopping_items")
    assert item["row"]["note"] == "zwei Liter"
    assert set(item["row"]) >= {"name", "quantity", "status", "uuid", "changed_at", "changed_by"}
    assert "id" not in item["row"], "the local key is each device's own"


def test_a_row_the_database_will_not_have_is_refused_and_the_rest_of_the_batch_stands(client, stamps):
    """A column the row needs left out is the phone's mistake, not a reason to throw the whole batch away: that
    operation alone is rolled back to its own savepoint and refused with a reason."""
    c, _ = client
    answer = synced(c, PHONE, 0, [
        put("shopping_items", "ffffffff-0000-4000-8000-000000000001", MILCH, "insert"),
        put("shopping_items", "ffffffff-0000-4000-8000-000000000002", {"name": "ohne Datum"}, "insert")])
    assert [r["status"] for r in answer["results"]] == ["taken", "refused"]
    assert answer["results"][1]["why"] == "refused_by_the_database"
    assert [i["name"] for i in c.get("/api/shopping").json()["items"]] == ["Milch"]


def test_an_unknown_field_is_refused_rather_than_dropped(client, stamps):
    """A phone is never told its change was taken when part of it was thrown away."""
    c, _ = client
    answer = synced(c, PHONE, 0, [put("shopping_items", "dddddddd-0000-4000-8000-000000000001",
                                      MILCH | {"erfunden": 1}, "insert")])
    assert answer["results"][0]["why"] == "unknown_field"
    assert c.get("/api/shopping").json()["items"] == []


def test_a_table_that_never_syncs_is_refused_by_name(client, stamps):
    c, _ = client
    answer = synced(c, PHONE, 0, [put("sessions", "eeeeeeee-0000-4000-8000-000000000001", {"person_id": 1}, "insert")])
    assert answer["results"][0]["why"] == "not_synced"
    assert "sessions" in sync.NEVER_SYNC and "sign-in" in sync.NEVER_SYNC["sessions"]


def test_a_moved_home_answers_a_phone_but_takes_no_change(home, stamps):
    """FN-12: a home that moved away is read only. A phone still gets what it has not seen, and each change it sends
    is refused with `moved_away`, so nothing lands on the old computer."""
    _, hanna, lena, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    hanna.post("/api/tasks", json={"title": "Before the move", "created_by": ids["Hanna"]})
    hanna.post("/api/move/out", json={"by": ids["Hanna"]})
    answer = synced(hanna, PHONE, 0, [put("tasks", "aaaaaaaa-0000-4000-8000-000000000001", TASK)])
    assert [r["why"] for r in answer["results"]] == ["moved_away"] and answer["taken"] == 0 and answer["refused"] == 1
    assert "Before the move" in titles_of(answer, {"Before the move", TASK["title"]})
    assert TASK["title"] not in titles_of(synced(hanna, PHONE, 0), {TASK["title"]})  # and it is not there afterwards
    sign_in(lena, ids["Lena"])
    assert lena.post("/api/move/stay", json={"by": ids["Lena"]}).json()["detail"] == "admin_only"  # a grown-up who isn't admin
