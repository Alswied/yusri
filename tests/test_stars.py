# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""KR1: stars and rewards for children's routines. A tick on a child's routine earns its stars, counted from the ticks
(so taking a tick back takes them back) and only from the day stars began. A parent sets rewards and marks one as
given, which takes its stars off; a child sees only their own and changes nothing."""
import pathlib
import sqlite3
from datetime import date, timedelta

import pytest
from shared import *  # noqa: F403

from household import db


@pytest.fixture
def family(tmp_path, ollama):
    """Hanna (admin), Selim and Mia (children), each with a routine; three phones."""
    app = create_app(tmp_path, FakeReader())
    hanna, selim, mia = TestClient(app), TestClient(app), TestClient(app)
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "de"}).json()["id"] for n in ("Hanna", "Selim", "Mia")}
    for kid, born in (("Selim", "2018-04-15"), ("Mia", "2016-02-01")):
        hanna.post("/api/kids", json={"person_id": ids[kid], "born_on": born, "language": "de"})
    every = [0, 1, 2, 3, 4, 5, 6]
    teeth = hanna.post("/api/routines", json={"name": "Zähne putzen", "person_id": ids["Selim"], "days": every, "stars": 1}).json()["id"]
    room = hanna.post("/api/routines", json={"name": "Zimmer aufräumen", "person_id": ids["Selim"], "days": every, "stars": 2}).json()["id"]
    mias = hanna.post("/api/routines", json={"name": "Hausaufgaben", "person_id": ids["Mia"], "days": every, "stars": 1}).json()["id"]
    return app, hanna, selim, mia, ids, {"teeth": teeth, "room": room, "mias": mias}, tmp_path


def tick(client, rid, day, done=True):
    return client.put(f"/api/routines/{rid}/days/{day}", json={"done": done, "slot": ""})


def card(client, pid):
    return next(c for c in client.get("/api/stars").json() if c["person_id"] == pid)


def test_the_app_the_database_and_the_tests_agree_on_the_day(tmp_path):
    """They did not across midnight: Python's day stands still in a run (conftest.py), SQLite's went on."""
    conn = db.connect(tmp_path / "x.db")
    assert conn.execute("SELECT date('now', 'localtime')").fetchone()[0] == date.today().isoformat()
    assert conn.execute("SELECT date('2026-12-31', '+1 day')").fetchone()[0] == "2027-01-01"  # everything else is SQLite's own
    conn.close()


def test_a_tick_earns_the_routines_stars_and_taking_it_back_takes_them_back(family):
    _, hanna, _, _, ids, r, _ = family
    today = date.today().isoformat()
    assert card(hanna, ids["Selim"])["stars"] == 0
    tick(hanna, r["teeth"], today)
    tick(hanna, r["room"], today)
    assert card(hanna, ids["Selim"])["stars"] == 3  # 1 + 2
    tick(hanna, r["room"], today, done=False)
    assert card(hanna, ids["Selim"])["stars"] == 1
    assert card(hanna, ids["Mia"])["stars"] == 0  # Selim's ticks are Selim's


def test_ticks_from_before_stars_began_earn_nothing(family):
    _, hanna, _, _, ids, r, _ = family
    tick(hanna, r["teeth"], (date.today() - timedelta(days=3)).isoformat())
    assert card(hanna, ids["Selim"])["stars"] == 0
    page = hanna.get(f"/api/stars/{ids['Selim']}").json()
    assert page["since"] == date.today().isoformat() and page["history"] == []


def test_a_routine_with_no_stars_and_a_grown_ups_routine_earn_nothing(family):
    _, hanna, _, _, ids, r, _ = family
    hanna.put(f"/api/routines/{r['teeth']}", json={"name": "Zähne putzen", "person_id": ids["Selim"], "days": [0, 1, 2, 3, 4, 5, 6], "stars": 0})
    tick(hanna, r["teeth"], date.today().isoformat())
    assert card(hanna, ids["Selim"])["stars"] == 0
    assert hanna.post("/api/routines", json={"name": "x", "days": [1], "stars": 11}).status_code == 422
    assert ids["Hanna"] not in [c["person_id"] for c in hanna.get("/api/stars").json()]  # cards only for children


def test_a_parent_sets_a_reward_and_marks_it_given(family):
    _, hanna, _, _, ids, r, _ = family
    today = date.today().isoformat()
    kino = hanna.post(f"/api/stars/{ids['Selim']}/rewards", json={"name": "Kino", "stars": 3}).json()["id"]
    hanna.post(f"/api/stars/{ids['Selim']}/rewards", json={"name": "Eis", "stars": 2})
    assert card(hanna, ids["Selim"])["next"]["name"] == "Eis"  # the cheapest not reached yet
    assert hanna.post(f"/api/rewards/{kino}/redeem").status_code == 409  # not enough stars
    tick(hanna, r["teeth"], today)
    tick(hanna, r["room"], today)
    page = hanna.get(f"/api/stars/{ids['Selim']}").json()
    assert page["stars"] == 3 and all(w["reached"] for w in page["rewards"]) and page["next"] == page["next"] | {"name": "Kino", "reached": True}
    assert hanna.post(f"/api/rewards/{kino}/redeem?person_id={ids['Hanna']}").status_code == 201
    page = hanna.get(f"/api/stars/{ids['Selim']}").json()
    assert page["stars"] == 0 and page["history"][0]["kind"] == "redeemed" and page["history"][0]["n"] == -3
    assert {h["name"] for h in page["history"] if h["kind"] == "earned"} == {"Zähne putzen", "Zimmer aufräumen"}
    # A reward that's removed is no longer offered; what it was given for stays.
    assert hanna.delete(f"/api/rewards/{kino}").status_code == 200 and hanna.delete(f"/api/rewards/{kino}").status_code == 404
    page = hanna.get(f"/api/stars/{ids['Selim']}").json()
    assert [w["name"] for w in page["rewards"]] == ["Eis"] and page["history"][0]["name"] == "Kino"
    for bad in ({"name": " ", "stars": 3}, {"name": "X", "stars": 0}, {"name": "X", "stars": 1001}):
        assert hanna.post(f"/api/stars/{ids['Selim']}/rewards", json=bad).status_code == 422
    assert hanna.post(f"/api/stars/{ids['Hanna']}/rewards", json={"name": "X", "stars": 1}).status_code == 404  # not a child


def test_undo_after_redeeming_keeps_available_stars_at_zero(family):
    _, hanna, _, _, ids, routines, _ = family
    child = ids["Selim"]
    today = date.today().isoformat()
    reward = hanna.post(f"/api/stars/{child}/rewards", json={"name": "Kino", "stars": 2}).json()["id"]
    assert tick(hanna, routines["room"], today).status_code == 200
    assert hanna.post(f"/api/rewards/{reward}/redeem").status_code == 201
    assert tick(hanna, routines["room"], today, done=False).status_code == 200
    assert card(hanna, child)["stars"] == 0
    detail = hanna.get(f"/api/stars/{child}").json()
    assert detail["stars"] == 0 and detail["history"][0]["kind"] == "redeemed"
    assert hanna.post(f"/api/rewards/{reward}/redeem").status_code == 409
    assert tick(hanna, routines["room"], today).status_code == 200
    assert card(hanna, child)["stars"] == 0


def test_a_child_sees_only_their_own_stars_and_changes_nothing(family):
    _, hanna, selim, _, ids, r, _ = family
    hanna.post(f"/api/stars/{ids['Selim']}/rewards", json={"name": "Kino", "stars": 1})
    wid = hanna.get(f"/api/stars/{ids['Selim']}").json()["rewards"][0]["id"]
    hanna.post("/api/session", json={"person_id": ids["Hanna"]})
    selim.post("/api/session", json={"person_id": ids["Selim"]})
    assert tick(selim, r["teeth"], date.today().isoformat()).status_code == 200  # ticking is allowed by default
    assert [c["person_id"] for c in selim.get("/api/stars").json()] == [ids["Selim"]]
    assert selim.get(f"/api/stars/{ids['Selim']}").json()["stars"] == 1
    assert selim.get(f"/api/stars/{ids['Mia']}").status_code == 404
    for method, path in (("POST", f"/api/stars/{ids['Selim']}/rewards"), ("POST", f"/api/rewards/{wid}/redeem"), ("DELETE", f"/api/rewards/{wid}"), ("PATCH", f"/api/rewards/{wid}")):
        assert selim.request(method, path, json={"name": "Alles", "stars": 1}).status_code == 403, path
    assert selim.get(f"/api/stars/{ids['Selim']}").json()["stars"] == 1


def test_a_parent_edits_a_rewards_name_stars_and_celebration(family):
    """Hadi, 4 Dec 2026: a reward could only be deleted. Now its name, stars and celebration can change; what was
    already given keeps its own name and stars in the history."""
    _, hanna, _, _, ids, r, _ = family
    wid = hanna.post(f"/api/stars/{ids['Selim']}/rewards", json={"name": "Kino", "stars": 1}).json()["id"]
    tick(hanna, r["teeth"], date.today().isoformat())
    assert hanna.post(f"/api/rewards/{wid}/redeem").status_code == 201
    got = hanna.patch(f"/api/rewards/{wid}", json={"name": " Kino mit Popcorn ", "stars": 5, "effect": "balloons"})
    assert got.status_code == 200 and got.json() == {"id": wid, "name": "Kino mit Popcorn", "stars": 5, "effect": "balloons"}
    page = hanna.get(f"/api/stars/{ids['Selim']}").json()
    assert [(w["name"], w["stars"], w["effect"]) for w in page["rewards"]] == [("Kino mit Popcorn", 5, "balloons")]
    given = next(h for h in page["history"] if h["kind"] == "redeemed")
    assert (given["name"], given["n"]) == ("Kino", -1) and page["stars"] == 0
    assert hanna.patch(f"/api/rewards/{wid}", json={"effect": "hearts"}).json()["name"] == "Kino mit Popcorn"  # one field alone
    for bad in ({"name": " "}, {"stars": 0}, {"stars": 1001}, {"effect": "rockets"}, {"name": "x" * 81}):
        assert hanna.patch(f"/api/rewards/{wid}", json=bad).status_code == 422, bad
    hanna.delete(f"/api/rewards/{wid}")
    assert hanna.patch(f"/api/rewards/{wid}", json={"stars": 2}).status_code == 404


def test_the_dearest_reward_the_count_comes_to_again_plays(family):
    """Hadi, 10 Dec 2026: stars for 1, fireworks for 2 always showed the stars. Each tick counts on: 1 plays the 1-star
    celebration, 2 the 2-star one, 3 the 1-star one, 4 (two steps of 2) the 2-star one, 5 the 5-star one the first time
    it is reached. Fireworks set for 5 still wait for the fifth star (4 Dec 2026)."""
    _, hanna, _, _, ids, r, _ = family
    for name, stars, effect in (("Eis", 1, "balloons"), ("Kino", 2, "hearts"), ("Schokolade", 5, "fireworks")):
        hanna.post(f"/api/stars/{ids['Selim']}/rewards", json={"name": name, "stars": stars, "effect": effect})
    today = date.today().isoformat()
    ones = [r["teeth"]] + [hanna.post("/api/routines", json={"name": f"Aufgabe {n}", "person_id": ids["Selim"], "days": list(range(7)), "stars": 1}).json()["id"]
                           for n in range(5)]
    got = [tick(hanna, rid, today).json()["celebration"] for rid in ones]
    assert got == ["balloons", "hearts", "balloons", "hearts", "fireworks", "hearts"]
    tick(hanna, ones[-1], today, False)  # back to 5, and ticking again comes to 6 again
    assert tick(hanna, ones[-1], today).json()["celebration"] == "hearts"
    assert tick(hanna, r["room"], today).json()["celebration"] == "hearts"  # 2 stars at once: 7 and 8, and 8 is four steps of 2


def test_without_a_one_star_reward_the_ticks_in_between_show_plain_stars(family):
    _, hanna, _, _, ids, r, _ = family
    hanna.post(f"/api/stars/{ids['Selim']}/rewards", json={"name": "Schokolade", "stars": 3, "effect": "fireworks"})
    today = date.today().isoformat()
    ones = [r["teeth"]] + [hanna.post("/api/routines", json={"name": f"Aufgabe {n}", "person_id": ids["Selim"], "days": list(range(7)), "stars": 1}).json()["id"]
                           for n in range(5)]
    assert [tick(hanna, rid, today).json()["celebration"] for rid in ones] == ["stars", "stars", "fireworks"] * 2


def test_stars_go_with_the_routines_file(family):
    _, hanna, _, _, ids, r, folder = family
    data = hanna.get("/api/export/routines.json").json()
    assert {x["name"]: x["stars"] for x in data["routines"]} == {"Zähne putzen": 1, "Zimmer aufräumen": 2, "Hausaufgaben": 1}
    conn = db.connect(folder / "household.db")
    conn.execute("UPDATE routines SET starts_on = '2020-01-01' WHERE id = ?", (r["room"],))  # so the file's routine is new again
    conn.close()
    data["routines"] = [x for x in data["routines"] if x["name"] == "Zimmer aufräumen"]
    del data["routines"][0]["stars"]  # a file from before stars
    import json
    r = hanna.post("/api/import/routines", files={"file": ("x.json", json.dumps(data).encode())}).json()
    assert r["added"] == 1
    conn = db.connect(folder / "household.db")
    assert conn.execute("SELECT stars FROM routines WHERE name = 'Zimmer aufräumen' AND starts_on != '2020-01-01'").fetchone()[0] == 1
    conn.close()


EFFECTS = ["stars", "fireworks", "balloons", "confetti", "hearts", "snow", "bubbles", "petals", "sparkles"]


def test_every_celebration_the_page_offers_can_be_saved(family):
    """Hadi, 10 Dec 2026: snow, bubbles, petals and sparkles were offered, but saving one said something went wrong,
    because the database still allowed only the first five. Every one is saved, as a new reward and as a change."""
    _, hanna, _, _, ids, _, _ = family
    for effect in EFFECTS:
        got = hanna.post(f"/api/stars/{ids['Selim']}/rewards", json={"name": f"Belohnung {effect}", "stars": 2, "effect": effect})
        assert got.status_code == 201, effect
        assert hanna.patch(f"/api/rewards/{got.json()['id']}", json={"effect": EFFECTS[0] if effect != "stars" else "snow"}).status_code == 200
    wid = hanna.post(f"/api/stars/{ids['Selim']}/rewards", json={"name": "Eis", "stars": 1}).json()["id"]
    for effect in EFFECTS:
        assert hanna.patch(f"/api/rewards/{wid}", json={"effect": effect}).json()["effect"] == effect


def test_the_page_the_request_and_the_database_offer_the_same_celebrations():
    """The bug above came from three lists drifting apart: the page's, the request's and the column's CHECK."""
    import re
    import typing

    from household import schemas
    assert list(typing.get_args(schemas.RewardEffect)) == EFFECTS
    page = (pathlib.Path(__file__).parent.parent / "household" / "web" / "celebration.js").read_text("utf-8")
    assert re.findall(r"(\w+):\[", page.split("const REWARD_EFFECTS = {")[1].split("};")[0]) == EFFECTS
    column = next(m for m in reversed(db.MIGRATIONS) if "CHECK(effect IN" in m)
    assert re.findall(r"'(\w+)'", column.split("CHECK(effect IN")[1].split(")")[0]) == EFFECTS


def test_the_rewards_rebuild_keeps_every_reward_and_what_was_given(tmp_path):
    """Migration 64 rebuilds the rewards table: ids, rows and the given rewards that point at them stay, foreign keys
    are on again afterwards, and the new celebrations are allowed."""
    path = tmp_path / "household.db"
    conn = db.connect(path)
    for number, script in enumerate(db.MIGRATIONS[:63], start=1):
        conn.executescript(f"BEGIN; {script}; PRAGMA user_version = {number}; COMMIT;")
    conn.execute("INSERT INTO people (id, name, language, created_at) VALUES (1, 'Selim', 'de', 'x')")
    conn.execute("INSERT INTO rewards (id, person_id, name, stars, created_at, effect) VALUES (7, 1, 'Kino', 3, 'x', 'hearts')")
    conn.execute("INSERT INTO reward_redemptions (reward_id, person_id, stars, at, name) VALUES (7, 1, 3, 'x', 'Kino')")
    conn.close()
    assert db.create(path) is not None  # a copy is kept before migrating
    conn = db.connect(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(db.MIGRATIONS)
    assert tuple(conn.execute("SELECT id, name, stars, effect FROM rewards").fetchone()) == (7, "Kino", 3, "hearts")
    assert conn.execute("SELECT COUNT(*) FROM reward_redemptions r JOIN rewards w ON w.id = r.reward_id").fetchone()[0] == 1
    conn.execute("UPDATE rewards SET effect = 'petals' WHERE id = 7")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE rewards SET effect = 'rockets' WHERE id = 7")
    with pytest.raises(sqlite3.IntegrityError):  # foreign keys are on again
        conn.execute("INSERT INTO reward_redemptions (reward_id, person_id, stars, at) VALUES (99, 1, 1, 'x')")
