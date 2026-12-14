# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for shopping, split from the old test_app.py (R3)."""
from shared import *  # noqa: F403


@pytest.mark.parametrize("today_weekday, day, expected", [(0, 5, 5), (5, 5, 7), (6, 5, 6), (2, 1, 6), (0, 0, 7), (0, 1, 1)])
def test_next_trip_is_after_today(today_weekday, day, expected):
    today = date(2026, 11, 2) + timedelta(days=today_weekday)  # the 2nd is a Monday
    assert (shopping.next_trip(today, day) - today).days == expected


def test_the_list_lasts_until_the_next_trip_plus_a_day_and_a_half(client):
    c, folder = client
    history(folder)  # a loaf every 2 days, one left
    set_trip_in(c, 7)
    r = c.post("/api/shopping/generate").json()
    item = r["items"][0]
    assert item["name"] == "Bread" and item["source"] == "suggested" and item["reason"] == "runs_out"
    assert item["quantity"] == math.ceil(0.5 * 8.5 - 1) == 4
    assert item["runs_out"] == days_from_now(2)
    assert r["added"] == 1


def test_the_pace_uses_the_local_date_of_each_event(tmp_path):
    db.create(tmp_path / "t.db")
    conn = db.connect(tmp_path / "t.db")
    pid = conn.execute("INSERT INTO products (name, category, buying, created_at) VALUES ('Bread', 'food', 'regular', 'x')").lastrowid
    conn.execute("INSERT INTO stock_events (product_id, change, reason, at) VALUES (?, 1, 'bought', '2026-11-01T00:00:00+00:00')", (pid,))
    moment = datetime(2026, 11, 6, 0, 30).astimezone()  # just after local midnight
    for n in (14, 8, 2):
        conn.execute("INSERT INTO stock_events (product_id, change, reason, at) VALUES (?, -1, 'used', ?)",
                     (pid, (moment - timedelta(days=n)).astimezone(timezone.utc).isoformat()))
    item = shopping.plan(conn, date(2026, 11, 6), 5, 0, lambda c, p: [])["items"][0]
    assert item["pace_per_week"] == 1.5  # 3 in exactly 14 local days


def test_enough_stock_means_nothing_to_buy(client):
    c, folder = client
    history(folder, stock=20)
    set_trip_in(c, 7)
    assert c.post("/api/shopping/generate").json()["items"] == []


def test_a_new_product_isnt_guessed_from_too_little_history(client):
    c, folder = client
    history(folder, uses=2, every=5, stock=1)
    set_trip_in(c, 7)
    assert c.post("/api/shopping/generate").json()["items"] == []


def test_a_medicine_marked_always_keep_is_still_not_listed(client):
    c, folder = client
    pid = history(folder, "Ibuprofen", category="medicine", expires="2031-01-01")
    assert c.post("/api/shopping/generate").json()["items"] == []


def test_stock_expiring_before_the_trip_doesnt_count(client):
    c, folder = client
    history(folder, stock=20, expires=days_from_now(2))
    set_trip_in(c, 7)
    assert c.post("/api/shopping/generate").json()["items"][0]["quantity"] == 5


def test_running_out_before_the_trip_is_flagged(client):
    c, folder = client
    history(folder)
    set_trip_in(c, 7)
    assert c.get("/api/shopping").json()["runs_out_before_trip"] == 1
    set_trip_in(c, 1)
    assert c.get("/api/shopping").json()["runs_out_before_trip"] == 0


def test_generating_twice_adds_nothing_new(client):
    c, folder = client
    history(folder)
    assert c.post("/api/shopping/generate").json()["added"] == 1
    r = c.post("/api/shopping/generate").json()
    assert r["added"] == 0 and len(r["items"]) == 1


def test_the_one_button_works_with_the_model_off(tmp_path):
    class Dead(FakeReader):
        def ready(self):
            return False

        def read(self, data, filename="", country=None):
            raise receipts.ReaderError("model_unavailable")

    c = TestClient(create_app(tmp_path, Dead()))
    assert c.post("/api/shopping/generate").status_code == 201


def test_two_people_adding_the_same_thing_add_up(client):
    c, _ = client
    c.post("/api/shopping", json={"name": "Milk", "quantity": 2})
    c.post("/api/shopping", json={"name": "milk"})
    items = c.get("/api/shopping").json()["items"]
    assert len(items) == 1 and items[0]["quantity"] == 3


def test_a_list_item_needs_a_name(client):
    c, _ = client
    assert c.post("/api/shopping", json={"name": "  "}).status_code == 422


def test_ticking_alone_doesnt_touch_stock(client):
    c, _ = client
    sid = c.post("/api/shopping", json={"name": "Milk"}).json()["id"]
    c.patch(f"/api/shopping/{sid}", json={"ticked": True})
    assert c.get("/api/stock").json() == []
    assert c.get("/api/shopping").json()["items"][0]["status"] == "ticked"


def test_a_receipt_closes_list_items_without_counting_twice(client):
    c, _ = client
    d = scan(c)
    d["lines"] = d["lines"][1:]
    confirm(c, d, total_cents=249)
    sid = c.post("/api/shopping", json={"name": "Butter"}).json()["id"]
    c.patch(f"/api/shopping/{sid}", json={"ticked": True})
    d = scan(c)
    d["lines"] = d["lines"][1:]
    confirm(c, d, total_cents=249)
    assert c.get("/api/shopping").json()["items"] == []
    assert c.get("/api/stock").json()[0]["quantity"] == 2  # bought twice, counted twice, no more


def test_ticked_items_go_to_stock_when_theres_no_receipt(client):
    c, _ = client
    d = scan(c)
    d["lines"] = d["lines"][1:]
    d["lines"][0] |= {"quantity": 1}
    confirm(c, d, total_cents=249)
    item = c.get("/api/stock").json()[0]
    c.post(f"/api/stock/{item['id']}", json={"change": -1, "reason": "used"})
    butter = c.post("/api/shopping", json={"name": "Butter", "quantity": 2}).json()["id"]
    new = c.post("/api/shopping", json={"name": "Salt"}).json()["id"]
    untouched = c.post("/api/shopping", json={"name": "Sugar"}).json()["id"]
    for sid in (butter, new):
        c.patch(f"/api/shopping/{sid}", json={"ticked": True})
    assert c.post("/api/shopping/to-stock", json={}).json() == {"added": 2, "skipped": 0}
    stock = {s["name"]: s for s in c.get("/api/stock").json()}
    assert stock["Butter"]["quantity"] == 2 and stock["Salt"]["quantity"] == 1
    assert stock["Butter"]["last_price_cents"] == 249 and not stock["Butter"]["price_is_estimate"]  # the real last price
    assert c.get("/api/quality").json()["checks"]["items_with_estimated_price"] == 1  # the new stock is only an estimate
    assert [i["id"] for i in c.get("/api/shopping").json()["items"]] == [untouched]


def test_a_medicine_stays_ticked_until_its_expiry_is_entered(client):
    c, _ = client
    c.post("/api/additions", json={"name": "Ibuprofen", "quantity": 1, "category": "medicine", "expires_on": "2027-01-01"})
    sid = c.post("/api/shopping", json={"name": "Ibuprofen"}).json()["id"]
    c.patch(f"/api/shopping/{sid}", json={"ticked": True})
    assert c.post("/api/shopping/to-stock", json={}).json() == {"added": 0, "skipped": 1}
    assert len(c.get("/api/shopping").json()["items"]) == 1


def test_shopping_day_setting(client):
    c, _ = client
    assert c.get("/api/settings/shopping").json() == {"day": 5, "buffer_days": 1.5, "method": "reserve", "days": [5]}
    assert c.put("/api/settings/shopping", json={"day": 2, "buffer_days": 2}).json()["day"] == 2
    assert c.put("/api/settings/shopping", json={"day": 7}).status_code == 422


def test_own_categories_can_be_suggested_for_shopping(client):
    c, folder = client
    history(folder, "Cat food", category="Pets")
    set_trip_in(c, 7)
    assert c.post("/api/shopping/generate").json()["items"][0]["name"] == "Cat food"


def test_what_to_buy_and_when_comes_from_the_plan(asked):
    c, reader, folder = asked
    history(folder, "Bread")
    c.post("/api/shopping", json={"name": "Bananas", "quantity": 2})
    r = asks(c, reader, "what should I buy and when?", action="shopping_query")
    assert "Next shopping day" in r["text"] and r["open"] == "shop"
    assert {"Bananas", "Bread"} <= {x["text"] for x in r["rows"]}


def test_a_list_item_gets_both_languages_as_typed(named):
    named.post("/api/shopping", json={"name": "water", "quantity": 1})
    assert named.post("/api/names/fill").json() == {"filled": 1}
    row = named.get("/api/names").json()[0]
    assert (row["en"], row["de"], row["source"]) == ("water", "Wasser", "model")
    assert named.post("/api/names/fill").json() == {"filled": 0}
    named.post("/api/shopping", json={"name": "Wasser", "quantity": 2})  # the same thing in the other language
    assert [(i["name"], i["quantity"]) for i in named.get("/api/shopping").json()["items"]] == [("water", 3)]


def test_a_translation_failure_changes_nothing(tmp_path):
    class Off(FakeReader):
        def translate(self, names):
            raise receipts.ReaderError("model_unavailable")
    c = TestClient(create_app(tmp_path, Off()))
    c.post("/api/shopping", json={"name": "water", "quantity": 1})
    assert c.post("/api/names/fill").json() == {"filled": 0}
    assert c.get("/api/names").json() == []
    assert c.get("/api/shopping").json()["items"][0]["name"] == "water"


def test_a_list_item_can_be_changed(client):
    c, _ = client
    sid = c.post("/api/shopping", json={"name": "milk", "quantity": 1}).json()["id"]
    assert c.patch(f"/api/shopping/{sid}", json={"quantity": 2.5, "unit": "l", "note": "the bio one"}).status_code == 200
    item = c.get("/api/shopping").json()["items"][0]
    assert (item["name"], item["quantity"], item["unit"], item["note"]) == ("milk", 2.5, "l", "the bio one")
    c.patch(f"/api/shopping/{sid}", json={"note": "", "unit": ""})
    item = c.get("/api/shopping").json()["items"][0]
    assert (item["note"], item["unit"], item["quantity"]) == (None, None, 2.5)
    assert c.patch(f"/api/shopping/{sid}", json={"name": " "}).status_code == 422
    assert c.patch(f"/api/shopping/{sid}", json={"quantity": 0}).status_code == 422
    assert c.patch("/api/shopping/999", json={"quantity": 1}).status_code == 404


def test_renaming_a_list_item_matches_it_afresh(client):
    c, _ = client
    c.post("/api/additions", json={"name": "Butter", "quantity": 1, "category": "food", "price_cents": 100})
    product = c.get("/api/stock").json()[0]["id"]
    sid = c.post("/api/shopping", json={"name": "marg", "quantity": 1}).json()["id"]
    c.patch(f"/api/shopping/{sid}", json={"name": "butter"})
    item = c.get("/api/shopping").json()["items"][0]
    assert (item["name"], item["product_id"]) == ("Butter", product)


def test_renaming_onto_an_item_already_listed_joins_them(client):
    c, _ = client
    c.post("/api/shopping", json={"name": "milk", "quantity": 2})
    sid = c.post("/api/shopping", json={"name": "mlik", "quantity": 1}).json()["id"]
    c.patch(f"/api/shopping/{sid}", json={"name": "Milk"})
    assert [(i["name"], i["quantity"]) for i in c.get("/api/shopping").json()["items"]] == [("milk", 3)]


def test_nothing_comes_back_unless_a_person_says_so(client):
    c, _ = client
    used_up(c, "PVC-SCHLAUCH")
    used_up(c, "Tee", "drinks")
    assert listed(c) == []
    assert [r["name"] for r in c.get("/api/shopping").json()["to_decide"]] == ["PVC-SCHLAUCH", "Tee"]


def test_an_item_typed_in_another_language_isnt_listed_twice(named):
    c = named
    item = used_up(c, "Milch", "food")
    c.post("/api/shopping", json={"name": "milk", "quantity": 10})
    c.post("/api/names/fill")
    c.post(f"/api/products/{item['id']}/buying", json={"buying": "regular"})
    assert [(i["name"], i["quantity"]) for i in c.post("/api/shopping/generate").json()["items"]] == [("milk", 10)]


def test_a_removed_item_comes_back_when_the_list_is_made_again(client):
    c, _ = client
    item = used_up(c, "Tee", "drinks")
    c.post(f"/api/products/{item['id']}/buying", json={"buying": "regular"})
    sid = c.get("/api/shopping").json()["items"][0]["id"]
    assert c.delete(f"/api/shopping/{sid}").status_code == 200
    assert c.get("/api/shopping").json()["items"] == []
    assert listed(c) == ["Tee"]
    assert c.delete("/api/shopping/999").status_code == 404


def test_a_medicine_is_never_listed_or_asked_about(client):
    c, _ = client
    item = used_up(c, "Ibuprofen", "medicine", expires_on="2031-01-01")
    assert c.get("/api/shopping").json()["to_decide"] == []
    assert c.post(f"/api/products/{item['id']}/buying", json={"buying": "regular"}).status_code == 422
    assert listed(c) == []


def test_only_once_on_a_suggestion_stops_it_for_good(client):
    c, _ = client
    item = used_up(c, "Tee", "drinks")
    c.post(f"/api/products/{item['id']}/buying", json={"buying": "regular"})
    sid = c.get("/api/shopping").json()["items"][0]["id"]
    assert c.post(f"/api/shopping/{sid}/never").status_code == 200
    assert listed(c) == [] and c.get("/api/shopping").json()["to_decide"] == []
    assert c.post("/api/shopping/999/never").status_code == 404


def test_an_entry_nothing_uses_is_marked(named):
    c = named
    c.post("/api/shopping", json={"name": "water", "quantity": 1})
    c.post("/api/names/fill")
    sid = c.get("/api/shopping").json()["items"][0]["id"]
    assert c.get("/api/names").json()[0]["used"] is True
    c.delete(f"/api/shopping/{sid}")
    assert c.get("/api/names").json()[0]["used"] is False


def test_a_family_can_have_several_shopping_days(client):
    c, _ = client
    monday = date(2026, 11, 9)
    assert shopping.next_trip(monday, 5) == date(2026, 11, 14) and shopping.next_trip(monday, [5]) == date(2026, 11, 14)
    assert shopping.next_trip(monday, [2, 5]) == date(2026, 11, 11) and shopping.next_trip(date(2026, 11, 11), [2, 5]) == date(2026, 11, 14)
    assert shopping.next_trip(date(2026, 11, 14), [5]) == date(2026, 11, 21) and shopping.next_trip(date(2026, 11, 14), [0, 5]) == date(2026, 11, 16)
    saved = c.put("/api/settings/shopping", json={"days": [5, 2, 2], "buffer_days": 0}).json()
    assert saved == {"day": 2, "days": [2, 5], "buffer_days": 0, "method": "reserve"}
    assert c.put("/api/settings/shopping", json={"day": 3}).json()["days"] == [3]  # how one day was sent before still works
    for bad in ({"days": []}, {"days": [7]}, {"buffer_days": 1}, {"days": [-1, 2]}):
        assert c.put("/api/settings/shopping", json=bad).status_code == 422, bad
    c.put("/api/settings/shopping", json={"days": [0, 3]})
    trip = date.fromisoformat(c.get("/api/shopping").json()["next_trip"])
    assert trip.weekday() in (0, 3) and 1 <= (trip - date.today()).days <= 4


def test_shopping_list_writes_are_all_or_nothing(client):
    c, folder = client
    bread = history(folder)
    set_trip_in(c, 7)
    c.post("/api/shopping", json={"name": "Old idea", "quantity": 1})
    conn = db.connect(folder / "household.db")
    conn.execute("UPDATE shopping_items SET source = 'suggested'")  # a suggestion the plan no longer stands behind
    conn.close()
    all_or_nothing(folder, "INSERT ON shopping_items", "1", lambda: c.post("/api/shopping/generate"))
    all_or_nothing(folder, "INSERT ON shopping_items", "1", lambda: c.post(f"/api/products/{bread}/buying", json={"buying": "regular"}))
    sid = c.post("/api/shopping", json={"name": "Milk", "quantity": 1}).json()["id"]
    all_or_nothing(folder, "UPDATE ON shopping_items", "NEW.quantity = 3", lambda: c.patch(f"/api/shopping/{sid}", json={"ticked": True, "quantity": 3}))
    c.post("/api/shopping/generate")
    listed = next(i for i in c.get("/api/shopping").json()["items"] if i["product_id"] == bread)
    all_or_nothing(folder, "UPDATE ON shopping_items", "1", lambda: c.post(f"/api/shopping/{listed['id']}/never"))
    c.patch(f"/api/shopping/{sid}", json={"ticked": True})
    c.patch(f"/api/shopping/{listed['id']}", json={"ticked": True})
    all_or_nothing(folder, "UPDATE ON shopping_items", "NEW.status = 'bought' AND NEW.name = 'Bread'", lambda: c.post("/api/shopping/to-stock", json={}))


def test_each_line_suggests_the_market_where_it_is_bought_most_and_a_choice_is_remembered(client):
    c, folder = client
    receipt(c, "LIDL", month_ago(2), [("Milk", 1, 100, "food", {}), ("Bulgur", 1, 200, "food", {})])
    receipt(c, "Lidl", month_ago(1), [("Milk", 1, 100, "food", {})])
    receipt(c, "Bizim Market", month_ago(0), [("Milk", 1, 110, "food", {}), ("Bulgur", 1, 190, "food", {})])
    for name in ("Milk", "Bulgur", "Batteries"):
        c.post("/api/shopping", json={"name": name, "quantity": 1})
    view = c.get("/api/shopping").json()
    at = {i["name"]: i for i in view["items"]}
    assert at["Milk"]["market"].lower() == "lidl" and at["Milk"]["market_from"] == "usual"  # 2 of 3 receipts
    assert at["Bulgur"]["market"] == "Bizim Market"  # a tie: the latest receipt wins
    assert at["Batteries"]["market"] is None and at["Batteries"]["market_from"] is None
    assert [m.lower() for m in view["markets"]] == ["lidl", "bizim market"]  # most used first, spellings joined
    assert c.patch(f"/api/shopping/{at['Batteries']['id']}", json={"market": "Rossmann"}).status_code == 200
    assert c.patch(f"/api/shopping/{at['Milk']['id']}", json={"market": "Bizim Market"}).status_code == 200
    at = {i["name"]: i for i in c.get("/api/shopping").json()["items"]}
    assert at["Batteries"]["market"] == "Rossmann" and at["Milk"]["market"] == "Bizim Market" and at["Milk"]["market_from"] == "chosen"
    c.delete(f"/api/shopping/{at['Milk']['id']}")  # next time milk is on the list, it's still in Bizim
    c.post("/api/shopping", json={"name": "Milk", "quantity": 1})
    milk = next(i for i in c.get("/api/shopping").json()["items"] if i["name"] == "Milk")
    assert milk["market"] == "Bizim Market"
    c.patch(f"/api/shopping/{milk['id']}", json={"market": ""})  # empty: back to the suggestion
    assert next(i for i in c.get("/api/shopping").json()["items"] if i["name"] == "Milk")["market"].lower() == "lidl"


def test_the_shop_page_groups_by_market_and_keeps_the_chosen_one():
    page = (pathlib.Path(__file__).parent.parent / "household" / "web" / "pages" / "shop.js").read_text()
    assert "marketGroups(" in page and 'store.set("shopMarket"' in page and "market_none" in page and "!offlineSince ? marketPicker(i)" in page
