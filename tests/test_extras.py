# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""H1–H5: extras at home. Each is off on a new home, switched only by an admin, and the app works the same without it."""
import pytest
from shared import *  # noqa: F403

from household import extras, pin


@pytest.fixture
def home(tmp_path):
    c = TestClient(create_app(tmp_path, FakeReader()))
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    member = c.post("/api/people", json={"name": "Lena"}).json()["id"]
    return c, admin, member


def switch_on(c, admin, *keys):
    for key in keys:
        assert c.put(f"/api/extras/{key}", json={"by": admin, "on": True}).status_code == 200


def test_every_extra_is_off_on_a_new_home_and_only_an_admin_switches_it(home):
    c, admin, member = home
    got = c.get("/api/extras").json()["extras"]
    assert [x["key"] for x in got] == extras.EXTRAS == ["ha", "use_first", "cheapest", "digest", "kids_view"]
    assert not any(x["on"] for x in got)
    for path in ("/api/ha/summary", "/api/use-first", "/api/cheapest", "/api/digest"):
        assert c.get(path).status_code == 404, path  # off: as if it weren't there
    assert c.get(f"/api/kids-view?person_id={member}").json() == {"on": False}
    assert c.put("/api/extras/digest", json={"by": member, "on": True}).status_code == 403
    assert c.put("/api/extras/radio", json={"by": admin, "on": True}).status_code == 404
    switch_on(c, admin, "digest")
    assert c.get("/api/digest").status_code == 200
    c.put("/api/extras/digest", json={"by": admin, "on": False})
    assert c.get("/api/digest").status_code == 404


def test_the_extras_page_is_for_admins_only():
    for method, path in (("GET", "/api/extras"), ("PUT", "/api/extras/ha"), ("POST", "/api/extras/ha/token")):
        assert pin.admin_only(method, path), path
    assert pin.open_route("GET", "/api/ha/summary")  # Home Assistant has its own token


def test_home_assistant_reads_a_summary_with_its_token_only(home):
    c, admin, member = home
    switch_on(c, admin, "ha")
    assert c.get(f"/api/extras?by={member}").json()["ha"]["token"] is None  # only an admin sees the token
    token = c.get(f"/api/extras?by={admin}").json()["ha"]["token"]
    assert len(token) >= 40
    assert c.get("/api/ha/summary").status_code == 401
    assert c.get("/api/ha/summary", headers={"Authorization": "Bearer wrong"}).status_code == 401
    ok = c.get("/api/ha/summary", headers={"Authorization": f"Bearer {token}"})
    assert ok.status_code == 200 and c.get(f"/api/extras?by={admin}").json()["ha"]["read"]  # the page shows when HA last read it
    # A new token: the old one stops working.
    fresh = c.post("/api/extras/ha/token", json={"by": admin}).json()["ha"]["token"]
    assert fresh != token
    assert c.get("/api/ha/summary", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    assert c.post("/api/extras/ha/token", json={"by": member}).status_code == 403
    # Switched off, the token is forgotten: switching on again makes a new one.
    c.put("/api/extras/ha", json={"by": admin, "on": False})
    assert c.get("/api/ha/summary", headers={"Authorization": f"Bearer {fresh}"}).status_code == 404
    switch_on(c, admin, "ha")
    assert c.get(f"/api/extras?by={admin}").json()["ha"]["token"] not in (token, fresh)


def test_the_summary_is_counted_by_code_and_matches_home(home):
    c, admin, member = home
    switch_on(c, admin, "ha")
    token = c.get(f"/api/extras?by={admin}").json()["ha"]["token"]
    today = date.today()
    tomorrow, after = today + timedelta(days=1), today + timedelta(days=2)
    c.post("/api/waste/pickups", json={"rows": [{"day": tomorrow.isoformat(), "bin": "rest"}, {"day": after.isoformat(), "bin": "paper"}], "language": "en"})
    add(c, "Milk", days=2)
    add(c, "Yoghurt", days=10)
    add(c, "Ibuprofen", category="medicine", days=1)
    c.post("/api/tasks", json={"title": "Call the school", "due_on": today.isoformat(), "person_id": member})
    c.post("/api/tasks", json={"title": "Old one", "due_on": (today - timedelta(days=3)).isoformat()})
    c.post("/api/shopping", json={"name": "Bread"})
    s = c.get("/api/ha/summary", headers={"Authorization": f"Bearer {token}"}).json()
    home_cards = c.get("/api/home").json()
    on = {b["key"] for b in c.get("/api/waste").json()["settings"]["bins"] if b.get("on")}
    assert s["on_list"] == home_cards["on_list"] == 1
    assert bool(s["bins_tonight"]["en"]) == ("rest" in on) == bool(home_cards["bins"] and home_cards["bins"]["tonight"])
    assert s["state"] == len(s["bins_tonight"]["en"])
    assert s["expiring_3_days"] == 2 and s["expiring_items"] == ["Milk"]  # a medicine is counted, never named
    assert s["tasks_today"]["Lena"] == {"today": ["Call the school"], "overdue": 0}
    assert s["tasks_today"]["family"]["overdue"] == 1  # the bin reminder for tonight is a family task too
    assert set(s["tasks_today"]) == {"Lena", "family"}
    assert "digest" not in s
    switch_on(c, admin, "digest")
    assert "digest" in c.get("/api/ha/summary", headers={"Authorization": f"Bearer {token}"}).json()


def test_use_first_picks_food_by_code_and_the_ai_only_writes_words(asked):
    c, reader, _ = asked
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    switch_on(c, admin, "use_first")
    assert c.get("/api/use-first").json() == {"items": []}
    assert c.post("/api/use-first/ideas", json={"language": "en"}).json() == {"text": None, "unsure": False}
    add(c, "Spinach", days=1)
    add(c, "Cream", days=3)
    add(c, "Rice", days=30)
    add(c, "Ibuprofen", category="medicine", days=1)
    items = c.get("/api/use-first").json()["items"]
    assert [i["name"] for i in items] == ["Spinach", "Cream"]
    reader.wrote = "Spinach pasta with Cream.\nCreamed spinach."
    got = c.post("/api/use-first/ideas", json={"language": "en"}).json()
    assert got == {"text": "Spinach pasta with Cream.\nCreamed spinach.", "unsure": False}
    assert "Spinach" in reader.system and "Ibuprofen" not in reader.system and "Rice" not in reader.system
    reader.wrote = "Spinach soup for 4 people, 2,50 €."  # a number the items don't hold
    assert c.post("/api/use-first/ideas", json={"language": "en"}).json() == {"text": None, "unsure": True}


def test_the_cheapest_shop_compares_only_what_both_shops_sell(home):
    c, admin, _ = home
    switch_on(c, admin, "cheapest")
    day = lambda n: (date.today() - timedelta(days=n)).isoformat()  # noqa: E731
    receipt(c, "REWE", day(20), [("Milk", 1, 129, "food", {}), ("Butter", 1, 249, "food", {}), ("Caviar", 1, 2999, "food", {})])
    receipt(c, "REWE", day(10), [("Milk", 1, 119, "food", {}), ("Butter", 1, 259, "food", {})])
    receipt(c, "Lidl", day(15), [("Milk", 1, 99, "food", {}), ("Butter", 1, 199, "food", {})])
    receipt(c, "Lidl", day(5), [("Milk", 1, 109, "food", {}), ("Caviar", 1, 2999, "food", {})])
    receipt(c, "Lidl", day(200), [("Butter", 1, 1, "food", {})])  # older than 90 days: not counted
    got = c.get("/api/cheapest").json()
    assert got["basket"] == 3 and got["compared"] == 3 and got["cheapest"] == "Lidl"
    shops = {s["store"]: s for s in got["shops"]}
    # Medians: REWE milk 124, butter 254, caviar 2999; Lidl milk 104, butter 199, caviar 2999.
    assert shops["REWE"]["cents"] == 124 + 254 + 2999 and shops["Lidl"]["cents"] == 104 + 199 + 2999
    assert shops["REWE"]["more_cents"] == 75 and shops["Lidl"]["more_cents"] == 0


def test_the_cheapest_shop_says_nothing_with_one_shop(home):
    c, admin, _ = home
    switch_on(c, admin, "cheapest")
    receipt(c, "REWE", date.today().isoformat(), [("Milk", 1, 129, "food", {})])
    receipt(c, "REWE", date.today().isoformat(), [("Milk", 1, 129, "food", {})])
    got = c.get("/api/cheapest").json()
    assert got["cheapest"] is None and got["shops"] == [] and got["basket"] == 1


def test_the_digest_counts_the_week_by_code(home):
    c, admin, _ = home
    switch_on(c, admin, "digest")
    today = date.today()
    first = today - timedelta(days=today.weekday())
    receipt(c, "REWE", today.isoformat(), [("Milk", 1, 129, "food", {}), ("Pfand", 1, 25, "deposit", {})])
    soon = today + timedelta(days=3)
    c.post("/api/waste/pickups", json={"rows": [{"day": soon.isoformat(), "bin": "bio"}], "language": "en"})
    got = c.get("/api/digest").json()
    assert got["first"] == first.isoformat() and got["last"] == today.isoformat()
    assert got["spent_cents"] == 129 and got["receipts"] == 1  # bottle deposit left out, as in Statistics
    assert [b["day"] for b in got["bins"]] == [soon.isoformat()]
    assert got["sunday"] == (today.weekday() == 6)


def test_a_child_sees_stickers_with_a_streak_and_a_grown_up_doesnt(home):
    c, admin, member = home
    child = c.post("/api/kids", json={"name": "Mia", "born_on": "2018-03-01", "kinds": []}).json()["id"]
    start = (date.today() - timedelta(days=3)).isoformat()
    rid = c.post("/api/routines", json={"name": "Brush teeth", "days": list(range(7)), "person_id": child, "starts_on": start}).json()["id"]
    assert c.get(f"/api/kids-view?person_id={child}").json() == {"on": False}
    switch_on(c, admin, "kids_view")
    for n in (1, 2):
        c.put(f"/api/routines/{rid}/days/{(date.today() - timedelta(days=n)).isoformat()}", json={"done": True})
    got = c.get(f"/api/kids-view?person_id={child}").json()
    assert got["on"] is True
    (r,) = got["routines"]
    assert r["name"] == "Brush teeth" and r["streak"] == 2
    assert [s["done"] for s in r["stickers"]] == [False, True, True, False]  # three days ago, two, yesterday, today
    assert "price" not in str(got) and "cents" not in str(got)
    assert c.get(f"/api/kids-view?person_id={member}").json() == {"on": False}  # a grown-up keeps the usual Home


def test_one_child_never_sees_another_childs_stickers(home):
    """The kids' view takes ?person_id from the page, so a child could ask for a sibling. The route puts it through
    pin.own, which hands a signed-in child their own id whatever they asked for. Nothing tested that until 15
    December 2026, when the route turned out to be reachable by a child and listed nowhere: the guard in
    tests/test_pin.py asked without the parameter, got 422 and counted it unreachable. pin.own is the whole of what
    keeps one child out of another's Home, so it is tested here on its own."""
    c, admin, _ = home
    yara = c.post("/api/kids", json={"name": "Yara", "born_on": "2018-03-01", "kinds": []}).json()["id"]
    heidi = c.post("/api/kids", json={"name": "Heidi", "born_on": "2019-05-02", "kinds": []}).json()["id"]
    for who, what in ((yara, "Brush teeth"), (heidi, "Feed the cat")):
        c.post("/api/routines", json={"name": what, "days": list(range(7)), "person_id": who})
    switch_on(c, admin, "kids_view")

    # Yara's phone: signed in as Yara, on a device a parent trusted.
    parent = TestClient(c.app)
    parent.post("/api/session", json={"person_id": admin})
    parent.put(f"/api/people/{admin}/pin", json={"by": admin, "pin": "2468"})
    parent.post("/api/device/trust", json={"by": admin})
    hers = TestClient(c.app)
    hers.cookies.update({k: v for k, v in parent.cookies.items() if k == "yusri_device"})
    assert hers.post("/api/session", json={"person_id": yara}).status_code == 200

    own = hers.get(f"/api/kids-view?person_id={yara}").json()
    assert [r["name"] for r in own["routines"]] == ["Brush teeth"]
    asked_for_her_sister = hers.get(f"/api/kids-view?person_id={heidi}").json()
    assert [r["name"] for r in asked_for_her_sister["routines"]] == ["Brush teeth"]  # her own, never Heidi's
    assert "Feed the cat" not in str(asked_for_her_sister)


def test_home_assistant_is_given_the_home_address_never_localhost(home, monkeypatch):
    c, admin, _ = home
    monkeypatch.setenv("HOUSEHOLD_ADDRESS", "192.168.1.20")
    switch_on(c, admin, "ha")
    assert c.get(f"/api/extras?by={admin}").json()["ha"]["url"] == "http://192.168.1.20:8080/api/ha/summary"
