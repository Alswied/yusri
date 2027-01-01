# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for stock, split from the old test_app.py (R3)."""
from shared import *  # noqa: F403


def test_discounts_and_unstocked_lines_are_spending_not_stock(client):
    c, _ = client
    d = scan(c)
    d["lines"][1]["in_stock"] = False
    d["lines"].append({"name": "Rabatt", "quantity": 1, "price_cents": -50, "category": "food"})
    confirm(c, d, total_cents=328)
    assert [s["name"] for s in c.get("/api/stock").json()] == ["BIO VOLLM 1,5%"]
    assert c.get("/api/receipts").json()[0]["lines_cents"] == 328


def test_use_is_an_event_taken_from_the_earliest_lot(client):
    c, folder = client
    for expires in ("2026-12-01", "2026-11-01"):
        d = scan(c)
        d["lines"] = d["lines"][:1]
        d["lines"][0]["expires_on"] = expires
        confirm(c, d)
    item = c.get("/api/stock").json()[0]
    assert item["quantity"] == 2 and item["expires_on"] == "2026-11-01"
    assert c.post(f"/api/stock/{item['id']}", json={"change": -1, "reason": "used"}).status_code == 201
    item = c.get("/api/stock").json()[0]
    assert item["quantity"] == 1 and item["expires_on"] == "2026-12-01"
    c.post(f"/api/stock/{item['id']}", json={"change": -1, "reason": "thrown"})
    assert c.get("/api/stock").json() == []
    conn = db.connect(folder / "household.db")
    assert [r["reason"] for r in conn.execute("SELECT reason FROM stock_events ORDER BY id")] == ["bought", "bought", "used", "thrown"]


def test_statistics_views_answer_real_questions(client):
    c, folder = client
    d = scan(c)
    d["lines"][0] |= {"name": "Milk", "quantity": 2, "unit": "l"}
    confirm(c, d)
    milk = next(x for x in c.get("/api/stock").json() if x["name"] == "Milk")
    c.post(f"/api/stock/{milk['id']}", json={"change": -1, "reason": "used"})
    conn = db.connect(folder / "household.db")
    assert [tuple(r) for r in conn.execute("SELECT month, category, store, spent_cents FROM v_monthly_spending")] == [("2026-10", "other", "REWE", 378)]
    assert conn.execute("SELECT product, reason, quantity FROM v_monthly_consumption").fetchone()[:3] == ("Milk", "used", 1)
    assert conn.execute("SELECT cents_per_unit FROM v_price_history WHERE product = 'Milk'").fetchone()[0] == 65


def test_a_barcode_finds_the_product_under_any_name(client):
    c, _ = client
    d = scan(c)
    d["lines"] = d["lines"][:1]
    d["lines"][0] |= {"name": "Milk", "barcode": "4011800123456"}
    confirm(c, d)
    d = scan(c)
    d["lines"] = d["lines"][:1]
    d["lines"][0] |= {"name": "Vollmilch", "barcode": "4011800123456"}
    confirm(c, d)
    stock = c.get("/api/stock").json()
    assert len(stock) == 1 and stock[0]["quantity"] == 2


def test_the_same_product_from_another_shop_is_found_by_its_own_barcode(client):
    """A product keeps one barcode, but the Lidl carton saved once as Milk is found by its barcode afterwards,
    on a scan and on the next receipt, and each purchase keeps the barcode it was bought with."""
    c, folder = client
    d = scan(c)
    d["lines"] = d["lines"][:1]
    d["lines"][0] |= {"name": "Milk", "barcode": "4011800123456"}
    confirm(c, d)
    assert c.get("/api/lookup", params={"barcode": "4006381333931"}).json()["product"] is None
    d = scan(c)
    d["lines"] = d["lines"][:1]
    d["lines"][0] |= {"name": "Milk", "barcode": "4006381333931"}
    confirm(c, d)
    for code in ("4006381333931", "4011800123456"):
        assert c.get("/api/lookup", params={"barcode": code}).json()["product"]["name"] == "Milk", code
    conn = db.connect(folder / "household.db")
    assert sorted(r[0] for r in conn.execute("SELECT barcode FROM purchases")) == ["4006381333931", "4011800123456"]
    assert len(c.get("/api/stock").json()) == 1


def test_stock_without_a_receipt_needs_only_name_quantity_category(client):
    c, _ = client
    assert c.post("/api/additions", json={"quantity": 1, "category": "food"}).status_code == 422
    assert c.post("/api/additions", json=ITEM | {"name": " "}).status_code == 422
    assert c.post("/api/additions", json={"name": "Milk", "category": "food"}).status_code == 422
    r = c.post("/api/additions", json=ITEM | {"expires_on": "2026-12-01", "barcode": "4011800123451"}).json()
    assert r["estimated_cents"] is None
    item = c.get("/api/stock").json()[0]
    assert item["quantity"] == 1 and item["expires_on"] == "2026-12-01" and item["last_price_cents"] is None


def test_a_missing_price_is_never_invented(client):
    c, folder = client
    c.post("/api/additions", json=ITEM)
    row = db.connect(folder / "household.db").execute("SELECT * FROM v_additions").fetchone()
    assert (row["price_cents"], row["estimated_cents"], row["price_source"]) == (None, None, "unknown")
    assert c.get("/api/quality").json()["checks"]["items_with_no_price"] == 1


def test_the_same_product_estimates_from_its_last_receipt(client):
    c, folder = client
    d = scan(c)
    d["lines"] = d["lines"][:1]
    d["lines"][0] |= {"name": "Milk", "barcode": "4011800123451", "quantity": 2, "price_cents": 200}
    confirm(c, d, total_cents=200)
    found = c.get("/api/lookup", params={"barcode": "4011800123451", "quantity": 3}).json()
    assert found["product"]["name"] == "Milk" and found["estimate"] == {"cents": 300, "basis": "same_product", "count": 1}
    r = c.post("/api/additions", json={"name": "Whatever", "barcode": "4011800123451", "quantity": 1, "category": "food"}).json()
    assert (r["estimated_cents"], r["estimate_basis"]) == (100, "same_product")
    item = c.get("/api/stock").json()[0]
    assert item["name"] == "Milk" and item["quantity"] == 3  # the barcode found the product


def test_similar_products_give_a_fair_estimate_per_kilo(client):
    c, _ = client
    d = scan(c)
    d["lines"] = [d["lines"][1] | {"name": "Irische Butter", "category": "food", "pack_amount": 250, "pack_unit": "g", "price_cents": 250},
                  d["lines"][1] | {"name": "Bio Butter", "raw_name": "b", "category": "food", "pack_amount": 500, "pack_unit": "g", "price_cents": 600}]
    confirm(c, d, total_cents=850)
    e = c.get("/api/lookup", params={"name": "Landbutter", "category": "food", "pack_amount": 250, "pack_unit": "g"}).json()["estimate"]
    assert e == {"cents": None, "basis": None, "count": 0}  # one word isn't shared
    e = c.get("/api/lookup", params={"name": "Land Butter", "category": "food", "pack_amount": 250, "pack_unit": "g"}).json()["estimate"]
    assert e == {"cents": 275, "basis": "similar_products", "count": 2}  # 10 and 12 a kilo, so 2,75 for 250 g


def test_estimates_stay_out_of_real_spending(client):
    c, folder = client
    d = scan(c)
    d["lines"] = d["lines"][:1]
    d["lines"][0] |= {"name": "Milk", "barcode": "4011800123451", "price_cents": 100}
    confirm(c, d, total_cents=100)
    c.post("/api/additions", json={"name": "Milk", "barcode": "4011800123451", "quantity": 1, "category": "other"})
    c.post("/api/additions", json={"name": "Paid in cash", "quantity": 1, "category": "other", "price_cents": 500})
    conn = db.connect(folder / "household.db")
    assert conn.execute("SELECT SUM(spent_cents) FROM v_monthly_spending").fetchone()[0] == 100
    assert conn.execute("SELECT COUNT(*) FROM v_price_history").fetchone()[0] == 1
    sums = conn.execute("SELECT SUM(receipts_cents), SUM(entered_cents), SUM(estimated_cents) FROM v_monthly_spending_with_estimates").fetchone()
    assert tuple(sums) == (100, 500, 100)


def test_additions_cant_be_rewritten(client):
    c, folder = client
    c.post("/api/additions", json=ITEM)
    with pytest.raises(sqlite3.IntegrityError, match="append_only"):
        db.connect(folder / "household.db").execute("UPDATE additions SET quantity = 9")


def test_use_counts_against_stock_added_without_a_receipt(client):
    c, _ = client
    c.post("/api/additions", json=ITEM | {"quantity": 2, "expires_on": "2026-11-01"})
    c.post("/api/additions", json=ITEM | {"expires_on": "2026-12-01"})
    item = c.get("/api/stock").json()[0]
    c.post(f"/api/stock/{item['id']}", json={"change": -2, "reason": "used"})
    item = c.get("/api/stock").json()[0]
    assert item["quantity"] == 1 and item["expires_on"] == "2026-12-01"


def test_a_photo_of_a_barcode_is_read_on_this_computer(client):
    c, _ = client
    r = c.post("/api/barcode/read", files={"file": ("b.jpg", ean_photo("4006381333931"), "image/jpeg")})
    assert r.json() == {"barcode": "4006381333931"}


def test_a_photo_with_no_barcode_says_so(client):
    c, _ = client
    out = io.BytesIO()
    Image.new("RGB", (400, 300), "white").save(out, "JPEG")
    r = c.post("/api/barcode/read", files={"file": ("b.jpg", out.getvalue(), "image/jpeg")})
    assert r.status_code == 422 and r.json()["detail"] == "no_barcode"


@pytest.mark.parametrize("code, good", [("4006381333931", True), ("4006381333932", False), ("96385074", True), ("123", False), ("abc", False)])
def test_barcode_check_digits(code, good):
    assert barcode.valid(code) is good


def test_a_medicine_needs_an_expiry_date(client):
    c, _ = client
    assert c.post("/api/additions", json={"name": "Ibuprofen", "quantity": 1, "category": "medicine"}).status_code == 422
    assert c.post("/api/additions", json={"name": "Milk", "quantity": 1, "category": "food"}).status_code == 201
    d = scan(c)
    d["lines"][0]["category"] = "medicine"
    assert confirm(c, d).status_code == 422
    d["lines"][0]["expires_on"] = "2027-03-31"
    assert confirm(c, d).status_code == 201


def test_no_expiry_date_means_no_reminder(client):
    c, _ = client
    c.post("/api/additions", json={"name": "Rice", "quantity": 1, "category": "food"})
    assert c.get("/api/reminders").json() == []


def test_thrown_away_stock_isnt_a_reason_to_rebuy(client):
    c, _ = client
    pid = c.post("/api/additions", json={"name": "Old Tea", "quantity": 1, "category": "food"}).json()["product_id"]
    c.post(f"/api/stock/{pid}", json={"change": -1, "reason": "thrown"})
    assert c.post("/api/shopping/generate").json()["items"] == []


def test_estimates_never_enter_spending_statistics(shopped):
    c, _ = shopped
    c.post("/api/additions", json={"name": "Milk", "quantity": 1, "category": "food"})
    c.post("/api/additions", json={"name": "Cash item", "quantity": 1, "category": "other", "price_cents": 700})
    c.post("/api/additions", json={"name": "Mystery", "quantity": 1, "category": "other"})
    s = c.get("/api/stats").json()
    assert s["total_cents"] == 1400
    assert s["no_receipt"] == {"entered": 700, "estimated": 100, "unknown": 1}


def test_consumption_and_waste(shopped):
    c, _ = shopped
    stock = {x["name"]: x["id"] for x in c.get("/api/stock").json()}
    c.post(f"/api/stock/{stock['Milk']}", json={"change": -1, "reason": "used"})
    c.post(f"/api/stock/{stock['Milk']}", json={"change": -1, "reason": "thrown"})
    c.post(f"/api/stock/{stock['Wine']}", json={"change": -1, "reason": "thrown"})
    s = c.get("/api/stats").json()
    rows = {r["product"]: r for r in s["consumption"]}
    assert (rows["Milk"]["used"], rows["Milk"]["thrown"]) == (1, 1) and rows["Wine"]["thrown"] == 1
    assert s["waste_cents"] == 100 + 900 and s["waste_events"] == 2  # at the latest price by purchase date


def test_last_price_goes_by_purchase_date_not_scan_order(shopped):
    c, _ = shopped  # the Lidl receipt was scanned later but is a month older
    milk = next(x for x in c.get("/api/stock").json() if x["name"] == "Milk")
    assert milk["last_price_cents"] == 100
    assert c.get("/api/lookup", params={"name": "Milk"}).json()["estimate"]["cents"] == 100


def test_a_typo_fixed_keeps_the_products_use_history(client):
    c, folder = client
    r = two_lines(c)
    milk = next(x for x in c.get("/api/stock").json() if x["name"].startswith("BIO"))
    c.post("/api/additions", json={"name": "Butter", "quantity": 2, "category": "food"})
    c.post(f"/api/stock/{milk['id']}", json={"change": -1, "reason": "used"})
    body = as_correction(r)
    body["lines"][0]["name"] = "Bio Vollmilch"
    new = c.put("/api/receipts/1", json=body).json()["id"]
    conn = db.connect(folder / "household.db")
    assert conn.execute("SELECT name FROM products WHERE id = ?", (milk["id"],)).fetchone()[0] == "Bio Vollmilch"
    assert conn.execute("SELECT COUNT(*) FROM stock_events WHERE product_id = ? AND reason = 'used'", (milk["id"],)).fetchone()[0] == 1
    assert "Bio Vollmilch" not in {s["name"] for s in c.get("/api/stock").json()}  # bought 1, used 1
    assert c.get("/api/quality").json()["checks"]["stock_below_zero"] == 0
    assert saved(c, new)["lines"][0]["name"] == "Bio Vollmilch"


def test_a_line_that_was_really_another_product_moves_its_use_with_it(client):
    c, _ = client
    r = two_lines(c)
    c.post("/api/additions", json={"name": "Vollmilch", "quantity": 2, "category": "food"})
    milk = next(x for x in c.get("/api/stock").json() if x["name"].startswith("BIO"))
    c.post(f"/api/stock/{milk['id']}", json={"change": -1, "reason": "used"})
    body = as_correction(r)
    body["lines"][0]["name"] = "Vollmilch"
    c.put("/api/receipts/1", json=body)
    stock = {s["name"]: s["quantity"] for s in c.get("/api/stock").json()}
    assert stock["Vollmilch"] == 2  # 2 + 1 bought, 1 used
    assert not any(n.startswith("BIO") for n in stock)
    assert c.get("/api/quality").json()["checks"]["stock_below_zero"] == 0


def test_removing_a_line_already_used_never_leaves_stock_below_zero(client):
    c, _ = client
    r = two_lines(c)
    butter = next(x for x in c.get("/api/stock").json() if x["name"] == "Butter")
    c.post(f"/api/stock/{butter['id']}", json={"change": -1, "reason": "used"})
    body = as_correction(r)
    body["lines"] = body["lines"][:1]
    c.put("/api/receipts/1", json=body | {"total_cents": 129})
    assert c.get("/api/quality").json()["checks"]["stock_below_zero"] == 0


def test_a_used_lot_stays_used_after_a_correction(client):
    c, _ = client
    d = scan(c)
    d["lines"] = d["lines"][:1]
    d["lines"][0] |= {"quantity": 2, "expires_on": days_from_now(5)}
    confirm(c, d, total_cents=129)
    item = c.get("/api/stock").json()[0]
    c.post(f"/api/stock/{item['id']}", json={"change": -1, "reason": "used"})
    c.put("/api/receipts/1", json=as_correction(saved(c)))
    item = c.get("/api/stock").json()[0]
    assert item["quantity"] == 1 and item["expires_on"] == days_from_now(5)
    assert c.get("/api/reminders").json()[0]["quantity"] == 1


def test_a_new_category_joins_the_list_for_next_time(client):
    c, folder = client
    d = scan(c)
    d["lines"][0]["category"] = "Garden"
    confirm(c, d)
    # Both sides start as the word it was typed with, untranslated, until something fills them in (HH-LANG-05).
    assert c.get("/api/categories").json() == [{"name": "Garden", "en": "Garden", "de": "Garden", "source": None, "used": True, "same": True}]
    r = c.post("/api/additions", json={"name": "Seeds", "quantity": 1, "category": "garden"})  # the same one, not a second
    assert r.status_code == 201
    assert [x["name"] for x in c.get("/api/categories").json()] == ["Garden"]
    assert {s["name"]: s["category"] for s in c.get("/api/stock").json()}["Seeds"] == "Garden"
    assert "Garden" in {x["label"] for x in c.get("/api/stats").json()["by_category"]}


@pytest.mark.parametrize("typed, key", [("Lebensmittel", "food"), ("FOOD", "food"), ("Sonstiges", "other"), ("Getränke", "drinks")])
def test_typing_a_built_in_name_uses_the_built_in_one(client, typed, key):
    c, _ = client
    c.post("/api/additions", json={"name": "Thing", "quantity": 1, "category": typed})
    assert c.get("/api/stock").json()[0]["category"] == key and c.get("/api/categories").json() == []


def test_typing_medikamente_keeps_the_medicine_rule(client):
    c, _ = client
    assert c.post("/api/additions", json={"name": "Ibuprofen", "quantity": 1, "category": "Medikamente"}).status_code == 422


def test_adding_changes_nothing_until_confirmed(asked):
    c, reader, _ = asked
    r = asks(c, reader, "add 2 liters of milk", action="pantry_add", product="milk", quantity=2)
    assert r["kind"] == "confirm" and c.get("/api/stock").json() == []
    p = r["proposals"][0]
    assert p["data"] == {"name": "milk", "quantity": 2, "unit": "l", "category": "food", "expires_on": None}
    done = c.post("/api/ask/confirm", json={"request_id": r["request_id"], "action": p["action"], "data": p["data"]})
    assert done.status_code == 201
    assert [(s["name"], s["quantity"]) for s in c.get("/api/stock").json()] == [("milk", 2)]


def test_using_up_offers_what_is_left_and_refuses_more(asked):
    c, reader, _ = asked
    c.post("/api/additions", json={"name": "Butter", "quantity": 2, "category": "food"})
    r = asks(c, reader, "we used the last butter", action="pantry_use", product="butter")
    p = r["proposals"][0]
    assert p["data"]["quantity"] == 2 and p["data"]["reason"] == "used"
    assert c.post("/api/ask/confirm", json={"action": p["action"], "data": p["data"] | {"quantity": 9}}).status_code == 201
    assert c.get("/api/stock").json() == []
    assert c.post("/api/ask/confirm", json={"action": p["action"], "data": p["data"]}).status_code == 422


def test_two_matches_offer_a_choice(asked):
    c, reader, _ = asked
    for name in ("Vollmilch", "Hafermilch"):
        c.post("/api/additions", json={"name": name, "quantity": 1, "category": "food"})
    assert len(asks(c, reader, "the milch is finished", action="pantry_use", product="milch")["proposals"]) == 2


def test_throwing_away_prefers_the_medicine(asked):
    c, reader, _ = asked
    c.post("/api/additions", json={"name": "Hustensaft", "quantity": 1, "category": "medicine", "expires_on": days_from_now(9)})
    p = asks(c, reader, "ich habe den Hustensaft entsorgt", "de", action="medicine_dispose", product="Hustensaft")["proposals"][0]
    assert p["data"]["reason"] == "thrown" and p["title"].startswith("Als weggeworfen")


def test_a_note_lands_on_the_product(asked):
    c, reader, _ = asked
    c.post("/api/additions", json={"name": "Olive oil", "quantity": 1, "category": "food"})
    p = asks(c, reader, "note on the olive oil: buy the one from Lidl", action="pantry_note", product="olive oil", note="buy the one from Lidl")["proposals"][0]
    c.post("/api/ask/confirm", json={"action": p["action"], "data": p["data"]})
    assert c.get("/api/stock").json()[0]["note"] == "buy the one from Lidl"


def test_expiry_answers_come_from_stock(asked):
    c, reader, _ = asked
    c.post("/api/additions", json={"name": "Yoghurt", "quantity": 1, "category": "food", "expires_on": days_from_now(3)})
    c.post("/api/additions", json={"name": "Rice", "quantity": 1, "category": "food", "expires_on": days_from_now(300)})
    r = asks(c, reader, "what expires soon?", action="pantry_query", query="expiring")
    assert [x["text"] for x in r["rows"]] == ["Yoghurt"]
    c.post("/api/additions", json={"name": "Aspirin", "quantity": 1, "category": "medicine", "expires_on": days_from_now(-2)})
    assert [x["text"] for x in asks(c, reader, "expired?", action="medicine_query", query="expired")["rows"]] == ["Aspirin"]
    assert asks(c, reader, "how much rice?", action="pantry_query", query="stock", product="rice")["text"] == "You have 1 Rice."


def test_spending_counts_receipts_only(asked):
    c, reader, _ = asked
    confirm(c, scan(c))
    c.post("/api/additions", json={"name": "Tea", "quantity": 1, "category": "food", "price_cents": 500})
    r = asks(c, reader, "how much did we spend at Rewe in October?", action="report", report="spending", store="Rewe")
    assert "3.78 €" in r["text"] and "1 receipt" in r["text"]
    assert "nothing" in asks(c, reader, "at Lidl?", action="report", report="spending", store="Lidl")["text"]
    assert "REWE" in asks(c, reader, "how much at rewe?", action="report", report="spending")["text"]  # the model left it out
    assert "3,78 €" in asks(c, reader, "Ausgaben", "de", action="report", report="spending")["text"]


@pytest.mark.parametrize("width", [900, 500, 350])
def test_a_small_barcode_in_a_large_gallery_photo_is_read(client, width):
    c, _ = client
    r = c.post("/api/barcode/read", files={"file": ("IMG_1.jpg", big_photo("4006381333931", width), "image/jpeg")})
    assert r.json() == {"barcode": "4006381333931"}


def test_a_sideways_gallery_photo_is_read(client):
    c, _ = client
    r = c.post("/api/barcode/read", files={"file": ("IMG_2.jpg", big_photo("4006381333931", 700, angle=90), "image/jpeg")})
    assert r.json() == {"barcode": "4006381333931"}


def test_amounts_use_the_home_currency():
    assert details.priced(1505, "EUR", "de") == "15,05 €"
    assert details.priced(1505, "USD", "en") == "$15.05"
    assert details.priced(1505, "CHF", "en") == "15.05 CHF"


def test_a_person_finds_and_sees_products_in_their_language(tmp_path):
    class Using(Translating):
        def fill(self, schema, system, text):
            return {"action": "pantry_use"} if "action" in schema["properties"] else {"product": "milk", "quantity": 1}
    c = TestClient(create_app(tmp_path, Using()))
    c.post("/api/additions", json={"name": "Milch", "quantity": 2, "category": "food", "price_cents": 100})
    assert c.post("/api/names/fill").json() == {"filled": 1}
    r = c.post("/api/ask", json={"text": "we used the milk", "language": "en"}).json()
    assert r["proposals"][0]["title"] == "Mark as used: milk"
    assert [s["name"] for s in c.get("/api/stock").json()] == ["Milch"]  # stored as it was
    c.post("/api/additions", json={"name": "milk", "quantity": 1, "category": "food", "price_cents": 100})
    assert [(s["name"], s["quantity"]) for s in c.get("/api/stock").json()] == [("Milch", 3)]
    assert "name_en" in (csv := c.get("/api/export/purchases.csv").text.splitlines()[0]) and "name_de" in csv


def test_a_stock_item_can_be_changed(client):
    c, folder = client
    item = added(c)
    r = c.patch(f"/api/stock/{item['id']}", json={"name": "Vollmilch", "category": "drinks", "unit": "l", "note": "from Rewe", "language": "de"})
    assert r.status_code == 200
    now = c.get("/api/stock").json()[0]
    assert (now["name"], now["category"], now["unit"], now["note"], now["quantity"]) == ("Vollmilch", "drinks", "l", "from Rewe", 3)
    assert c.patch(f"/api/stock/{item['id']}", json={"note": ""}).status_code == 200
    assert c.get("/api/stock").json()[0]["note"] is None
    assert c.patch("/api/stock/999", json={"note": "x"}).status_code == 404
    assert c.patch(f"/api/stock/{item['id']}", json={"name": " "}).status_code == 422


def test_a_changed_amount_is_a_new_event(client):
    c, folder = client
    item = added(c)
    c.patch(f"/api/stock/{item['id']}", json={"quantity": 1})
    assert c.get("/api/stock").json()[0]["quantity"] == 1
    conn = sqlite3.connect(folder / "household.db")
    assert [tuple(r) for r in conn.execute("SELECT change, reason FROM stock_events ORDER BY id")] == [(3, "bought"), (-2, "corrected")]
    c.patch(f"/api/stock/{item['id']}", json={"quantity": 0})
    assert c.get("/api/stock").json() == []


def test_a_changed_expiry_leaves_the_purchase_alone(client):
    c, folder = client
    d = scan(c)
    assert confirm(c, d).status_code == 201
    item = next(s for s in c.get("/api/stock").json() if s["name"] == "Butter")
    lot = item["lots"][0]
    c.patch(f"/api/stock/{item['id']}", json={"lots": [{"event_id": lot["event_id"], "expires_on": "2030-01-02"}]})
    assert next(s for s in c.get("/api/stock").json() if s["name"] == "Butter")["expires_on"] == "2030-01-02"
    conn = sqlite3.connect(folder / "household.db")
    assert conn.execute("SELECT expires_on FROM purchases WHERE raw_name = 'Butter'").fetchone()[0] is None
    assert c.patch(f"/api/stock/{item['id']}", json={"lots": [{"event_id": lot["event_id"], "expires_on": "soon"}]}).status_code == 422
    assert c.patch(f"/api/stock/{item['id']}", json={"lots": [{"event_id": 999, "expires_on": "2030-01-02"}]}).status_code == 404


def test_each_batch_keeps_its_own_date_and_more_stock_takes_the_latest(client):
    c, _ = client
    added(c, expires_on="2031-01-01")
    item = added(c, expires_on="2032-01-01")
    assert [l["expires_on"] for l in item["lots"]] == ["2031-01-01", "2032-01-01"]
    c.patch(f"/api/stock/{item['id']}", json={"quantity": 8})
    lot = c.get("/api/stock").json()[0]["lots"][-1]
    assert lot == {"event_id": 3, "quantity": 2, "expires_on": "2032-01-01", "bought_on": lot["bought_on"]} and len(lot["bought_on"]) == 10


def test_a_medicine_cant_lose_its_expiry(client):
    c, _ = client
    item = added(c, name="Ibuprofen", category="medicine", expires_on="2031-01-01")
    lot = item["lots"][0]
    r = c.patch(f"/api/stock/{item['id']}", json={"lots": [{"event_id": lot["event_id"], "expires_on": None}]})
    assert (r.status_code, r.json()["detail"]) == (422, "medicine_needs_expiry")
    assert c.get("/api/stock").json()[0]["expires_on"] == "2031-01-01"  # nothing was half saved
    food = added(c)
    assert c.patch(f"/api/stock/{food['id']}", json={"category": "medicine"}).status_code == 422
    assert next(s for s in c.get("/api/stock").json() if s["name"] == "Milch")["category"] == "food"


def test_a_name_already_used_is_refused(client):
    c, _ = client
    item = added(c)
    added(c, name="Butter")
    r = c.patch(f"/api/stock/{item['id']}", json={"name": "butter", "language": "de"})
    assert (r.status_code, r.json()["detail"]) == (409, "name_taken")


def test_always_keep_goes_on_the_list_at_once_and_only_once_never(client):
    c, _ = client
    hose, bread = used_up(c, "Schlauch"), used_up(c, "Brot", "food")
    assert c.post(f"/api/products/{bread['id']}/buying", json={"buying": "regular"}).json() == {"added": 1}
    assert c.post(f"/api/products/{hose['id']}/buying", json={"buying": "one_off"}).json() == {"added": 0}
    view = c.get("/api/shopping").json()
    assert view["to_decide"] == [] and [(i["name"], i["reason"]) for i in view["items"]] == [("Brot", "ran_out")]
    assert listed(c) == ["Brot"]
    assert c.post("/api/products/999/buying", json={"buying": "one_off"}).status_code == 404
    assert c.post(f"/api/products/{hose['id']}/buying", json={"buying": "maybe"}).status_code == 422


def test_always_keep_is_listed_when_it_falls_to_its_level(client):
    c, _ = client
    c.post("/api/additions", json={"name": "Brot", "quantity": 5, "category": "food", "price_cents": 100})
    item = c.get("/api/stock").json()[0]
    c.patch(f"/api/stock/{item['id']}", json={"buying": "regular", "reorder_at": 2})
    assert c.get("/api/stock").json()[0]["reorder_at"] == 2
    assert listed(c) == []
    c.post(f"/api/stock/{item['id']}", json={"change": -3, "reason": "used"})
    first = c.post("/api/shopping/generate").json()["items"][0]
    assert (first["name"], first["reason"], first["quantity"]) == ("Brot", "low", 1)


def test_the_level_asks_for_what_is_missing(client):
    c, _ = client
    c.post("/api/additions", json={"name": "Eier", "quantity": 2, "category": "food", "price_cents": 100})
    item = c.get("/api/stock").json()[0]
    c.patch(f"/api/stock/{item['id']}", json={"buying": "regular", "reorder_at": 6})
    assert c.post("/api/shopping/generate").json()["items"][0]["quantity"] == 4


def test_making_the_list_drops_only_stale_suggestions(client):
    c, folder = client
    item = used_up(c, "Tee", "drinks")
    c.post(f"/api/products/{item['id']}/buying", json={"buying": "regular"})
    c.post("/api/shopping", json={"name": "Kerzen", "quantity": 1})
    conn = sqlite3.connect(folder / "household.db")
    conn.execute("UPDATE products SET buying = 'one_off' WHERE name = 'Tee'")
    conn.commit()
    assert listed(c) == ["Kerzen"]


def test_purchases_show_the_expiry_in_force(client):
    c, _ = client
    bought(c)
    item = c.get("/api/stock").json()[0]
    c.patch(f"/api/stock/{item['id']}", json={"lots": [{"event_id": item["lots"][0]["event_id"], "expires_on": "2032-02-02"}]})
    assert row(c)["expires_on"] == "2032-02-02"


def test_correcting_an_item_without_a_receipt_keeps_the_old_row(client):
    c, folder = client
    aid = bought(c)
    before = row(c)["date"]
    assert fix(c, aid, quantity=5, price_cents=450, note="bigger pack").status_code == 200
    now = row(c)
    assert (now["quantity"], now["price_cents"], now["note"], now["date"]) == (5, 450, "bigger pack", before)
    assert c.get("/api/stock").json()[0]["quantity"] == 5
    assert len(c.get("/api/purchases").json()) == 1
    conn = sqlite3.connect(folder / "household.db")
    assert conn.execute("SELECT COUNT(*) FROM additions").fetchone()[0] == 2
    assert tuple(conn.execute("SELECT addition_id, replaced_by, reason FROM additions_voided").fetchone()) == (aid, now["id"], "corrected")
    assert fix(c, aid).status_code == 409
    assert fix(c, 999).status_code == 404


def test_what_was_used_stays_used_through_a_correction(client):
    c, _ = client
    aid = bought(c)
    item = c.get("/api/stock").json()[0]
    c.post(f"/api/stock/{item['id']}", json={"change": -1, "reason": "used"})
    fix(c, aid, quantity=4)
    now = c.get("/api/stock").json()[0]
    assert now["quantity"] == 3 and [l["quantity"] for l in now["lots"]] == [3]


def test_correcting_below_what_was_used_stops_at_zero(client):
    c, _ = client
    aid = bought(c)
    item = c.get("/api/stock").json()[0]
    c.post(f"/api/stock/{item['id']}", json={"change": -3, "reason": "used"})
    fix(c, aid, quantity=1)
    assert c.get("/api/stock").json() == []
    assert c.get("/api/quality").json()["checks"]["stock_below_zero"] == 0


def test_a_typo_fixed_on_the_only_purchase_renames_the_product(client):
    c, _ = client
    aid = bought(c, name="Mlich")
    item = c.get("/api/stock").json()[0]
    c.post(f"/api/stock/{item['id']}", json={"change": -1, "reason": "used"})
    fix(c, aid)
    now = c.get("/api/stock").json()
    assert [(s["id"], s["name"], s["quantity"]) for s in now] == [(item["id"], "Milch", 2)]


def test_a_medicine_needs_its_expiry_when_corrected(client):
    c, _ = client
    aid = bought(c, name="Ibuprofen", category="medicine", expires_on="2031-01-01")
    assert fix(c, aid, name="Ibuprofen", category="medicine").status_code == 422
    assert c.get("/api/stock").json()[0]["expires_on"] == "2031-01-01"


def test_a_deleted_item_leaves_stock_and_totals(client):
    c, folder = client
    aid = bought(c)
    assert c.delete(f"/api/additions/{aid}").status_code == 200
    assert c.get("/api/purchases").json() == [] and c.get("/api/stock").json() == []
    assert c.get("/api/stats").json()["no_receipt"]["entered"] == 0
    assert c.delete(f"/api/additions/{aid}").status_code == 409
    assert c.delete("/api/additions/999").status_code == 404
    conn = sqlite3.connect(folder / "household.db")
    assert conn.execute("SELECT COUNT(*) FROM additions").fetchone()[0] == 1


def test_every_product_can_be_found_even_when_used_up(client):
    c, _ = client
    used_up(c, "Tee", "drinks")
    assert c.get("/api/stock").json() == []
    rows = c.get("/api/products").json()
    assert [(r["name"], r["quantity"], r["lots"]) for r in rows] == [("Tee", 0, [])]


def test_a_products_details_can_be_corrected(client):
    c, _ = client
    c.post("/api/additions", json={"name": "Oliven", "quantity": 1, "category": "food", "barcode": "4262457090836", "brand": "Jamal"})
    pid = c.get("/api/products").json()[0]["id"]
    r = c.patch(f"/api/stock/{pid}", json={"brand": "Al Jamal", "barcode": "4262457090843", "pack_amount": 500, "pack_unit": "g"})
    assert r.status_code == 200
    now = c.get("/api/products").json()[0]
    assert (now["brand"], now["barcode"], now["pack_amount"], now["pack_unit"]) == ("Al Jamal", "4262457090843", 500, "g")
    found = c.get("/api/lookup?barcode=4262457090843").json()["product"]
    assert (found["id"], found["pack_amount"]) == (pid, 500)
    # The old barcode was saved with the first addition, so it still finds the olives, never another product.
    assert c.get("/api/lookup?barcode=4262457090836").json()["product"]["id"] == pid
    c.patch(f"/api/stock/{pid}", json={"brand": "", "barcode": "", "pack_amount": None, "pack_unit": ""})
    now = c.get("/api/products").json()[0]
    assert (now["brand"], now["barcode"], now["pack_amount"], now["pack_unit"]) == (None, None, None, None)


def test_a_barcode_belongs_to_one_product(client):
    c, _ = client
    c.post("/api/additions", json={"name": "Oliven", "quantity": 1, "category": "food", "barcode": "4262457090836"})
    c.post("/api/additions", json={"name": "Reis", "quantity": 1, "category": "food"})
    rice = next(p for p in c.get("/api/products").json() if p["name"] == "Reis")
    r = c.patch(f"/api/stock/{rice['id']}", json={"barcode": "4262457090836"})
    assert (r.status_code, r.json()["detail"]) == (409, "barcode_taken")
    assert c.patch(f"/api/stock/{rice['id']}", json={"barcode": "12"}).status_code == 422


def test_a_corrected_brand_leaves_the_receipt_as_printed(client):
    c, folder = client
    d = scan(c)
    d["lines"][0]["brand"] = "Old Brand"
    confirm(c, d)
    pid = next(p for p in c.get("/api/products").json() if p["brand"] == "Old Brand")["id"]
    c.patch(f"/api/stock/{pid}", json={"brand": "New Brand"})
    conn = sqlite3.connect(folder / "household.db")
    assert conn.execute("SELECT brand FROM purchases WHERE product_id = ?", (pid,)).fetchone()[0] == "Old Brand"


def test_renaming_with_both_names_keeps_both(tmp_path):
    c = TestClient(create_app(tmp_path, NoTranslating()))
    c.post("/api/additions", json={"name": "Oliven", "other_name": "Olives", "language": "de", "quantity": 1, "category": "food"})
    pid = c.get("/api/products").json()[0]["id"]
    r = c.patch(f"/api/stock/{pid}", json={"name": "Oliven Salkini", "other_name": "Olive Salkini", "language": "de"})
    assert r.status_code == 200
    assert [(n["en"], n["de"], n["source"]) for n in c.get("/api/names").json()] == [("Olive Salkini", "Oliven Salkini", "person")]
    assert c.get("/api/products").json()[0]["name"] == "Oliven Salkini"
    assert c.post("/api/names/fill").json() == {"filled": 0}


def test_a_second_name_that_clashes_is_refused_cleanly(tmp_path):
    c = TestClient(create_app(tmp_path, NoTranslating()), raise_server_exceptions=False)
    c.post("/api/additions", json={"name": "Oliven", "other_name": "Olives", "language": "de", "quantity": 1, "category": "food"})
    c.post("/api/additions", json={"name": "Reis", "other_name": "Rice", "language": "de", "quantity": 1, "category": "food"})
    rice = next(p for p in c.get("/api/products").json() if p["name"] == "Reis")
    r = c.patch(f"/api/stock/{rice['id']}", json={"name": "Oliven", "language": "de"})
    assert (r.status_code, r.json()["detail"]) == (409, "name_taken")


def test_the_period_a_progress_question_looks_back_on():
    thursday = date(2026, 11, 5)
    assert details.find_past_range("how was last week?", thursday) == (date(2026, 10, 26), date(2026, 11, 1))
    assert details.find_past_range("wie war letzte Woche?", thursday) == (date(2026, 10, 26), date(2026, 11, 1))
    assert details.find_past_range("this week", thursday) == (date(2026, 11, 2), thursday)
    assert details.find_past_range("letzten Monat", thursday) == (date(2026, 10, 1), date(2026, 10, 31))
    assert details.find_past_range("how is it going?", thursday) == (date(2026, 11, 1), thursday)


def test_a_receipt_line_with_a_known_barcode_finds_the_product(client):
    c, _ = client
    c.post("/api/additions", json={"name": "Oliven", "quantity": 1, "category": "food", "barcode": "4262457090836", "brand": "Jamal"})
    conn = db.connect(_ / "household.db")
    draft = {"lines": [{"raw_name": "OLIV", "name": "OLIV", "unit": None, "brand": None, "barcode": "4262457090836", "category": "other"}]}
    line = server.known_names(conn, draft)["lines"][0]
    assert (line["name"], line["brand"], line["category"]) == ("Oliven", "Jamal", "food")


def test_advice_comes_from_the_family_data(asked):
    c, reader, _ = asked
    c.post("/api/additions", json={"name": "Reis", "quantity": 3, "category": "food", "expires_on": "2031-01-01"})
    gym(c, starts_on=date.today().isoformat())
    r = asks(c, reader, "what can I cook?", action="advise")
    assert r["kind"] == "answer" and r["text"] == "Use the Tee you have." and "AI" in r["rows"][0]["text"]
    assert "Reis 3" in reader.system and "Routine Gym" in reader.system and "English" in reader.system


def test_an_invented_number_is_not_shown(asked):
    c, reader, _ = asked
    c.post("/api/additions", json={"name": "Reis", "quantity": 3, "category": "food"})
    reader.wrote = "You spent 512,40 euros on rice."
    r = asks(c, reader, "how much?", action="advise")
    assert "512" not in r["text"] and "reliably" in r["text"]
    reader.wrote = "You have 3 Reis."
    assert asks(c, reader, "what do I have?", action="advise")["text"] == "You have 3 Reis."


def test_a_new_scan_suggests_a_saved_product_but_never_joins_it(client):
    c, _ = client
    receipt(c, "REWE", month_ago(0), [("Banane", 1, 129, "food", {})])
    assert [p["name"] for p in c.get("/api/products/similar", params={"name": "BANANE LOSE"}).json()] == ["Banane"]
    assert c.get("/api/products/similar", params={"name": "banane"}).json() == []  # already the same product
    assert c.get("/api/products/similar", params={"name": "Butter"}).json() == []
    reader = FakeReader()
    reader.answer["items"] = [{"name": "Banan", "price": "1,29", "category": "food"}]
    reader.answer["total"] = "1,29"
    c2 = TestClient(create_app(_, reader))
    d = c2.post("/api/scan", files=PHOTO).json()
    assert [p["name"] for p in d["lines"][0]["similar"]] == ["Banane"] and d["lines"][0]["name"] == "Banan"


def test_bottle_deposit_is_never_stock_and_refunds_count_alike(client):
    c, folder = client
    reader = FakeReader()
    reader.answer = {"store": "Lidl", "date": "14.10.2026", "total": "2,00", "items": [
        {"name": "Wasser 6x1,5l", "price": "1,50", "category": "drinks"},
        {"name": "EINWEGPFPAND", "price": "1,50", "category": "drinks"},
        {"name": "Leergut", "price": "-1,00", "category": "other"}]}
    c2 = TestClient(create_app(folder, reader))
    d = c2.post("/api/scan", files=PHOTO).json()
    assert [(x["category"] == "deposit", x.get("in_stock")) for x in d["lines"]] == [(False, None), (True, False), (True, False)]
    assert d["adds_up"]  # the receipt total stays as printed
    assert confirm(c2, d).status_code == 201
    assert [s["name"] for s in c2.get("/api/stock").json()] == ["Wasser 6x1,5l"]
    assert c2.get("/api/products/similar", params={"name": "Pfand"}).json() == []
    assert c2.get("/api/stats").json()["total_cents"] == 150  # left out: paid and back alike
    assert c2.put("/api/settings/deposit", json={"words": ["Pfand", "Leergut"], "count": True}).json()["count"] is True
    assert c2.get("/api/stats").json()["total_cents"] == 200
    added = c2.post("/api/additions", json={"name": "Pfand", "category": "Pfand", "quantity": 1})
    assert added.status_code == 422 and "deposit_not_stock" in added.text


def test_receipt_and_stock_writes_are_all_or_nothing(client):
    c, folder = client
    d = scan(c)
    all_or_nothing(folder, "INSERT ON stock_events", "1", lambda: confirm(c, d))
    assert confirm(c, d).status_code == 201
    all_or_nothing(folder, "UPDATE ON receipts", "1", lambda: c.delete("/api/receipts/1"))
    all_or_nothing(folder, "INSERT ON stock_events", "1", lambda: c.post("/api/additions", json={"name": "Tea", "quantity": 2, "category": "food"}))
    milk = c.get("/api/stock").json()[0]
    all_or_nothing(folder, "INSERT ON stock_events", "1", lambda: c.patch(f"/api/stock/{milk['id']}", json={"note": "fridge", "quantity": 5}))


def test_a_change_of_nothing_is_refused(client):
    c, _ = client
    d = scan(c)
    d["lines"] = d["lines"][:1]
    confirm(c, d)
    item = c.get("/api/stock").json()[0]
    assert c.post(f"/api/stock/{item['id']}", json={"change": 0, "reason": "used"}).status_code == 422
    assert c.get("/api/stock").json()[0]["quantity"] == item["quantity"]


def test_a_pack_typed_when_adding_shows_on_stock(client):
    """A bag of 5 flatbreads added as 1 pack: the Stock list knows what's inside, for Sold as and its 'à 5 Stk.'."""
    c, _ = client
    c.post("/api/additions", json={"name": "Fladenbrot", "quantity": 1, "category": "food", "pack_amount": 5, "pack_unit": "piece", "price_cents": 149})
    item = next(i for i in c.get("/api/stock").json() if i["name"] == "Fladenbrot")
    assert (item["quantity"], item["pack_amount"], item["pack_unit"]) == (1, 5, "piece")


@pytest.mark.parametrize("before, just_after, evening, month, earlier", [
    ("2026-12-31T22:30:00+00:00", "2026-12-31T23:30:00+00:00", "2027-01-31T22:30:00+00:00", "2027-01", "2026-12"),  # winter: 23:30, 00:30 on the 1st, and 23:30 on the 31st
    ("2026-06-30T21:30:00+00:00", "2026-06-30T22:30:00+00:00", "2026-07-31T21:30:00+00:00", "2026-07", "2026-06")])  # summer, two hours from UTC
def test_half_past_midnight_on_the_first_counts_for_the_new_month(client, monkeypatch, berlin, before, just_after, evening, month, earlier):
    """Statistics took the day from the UTC time, so what was thrown away at 00:30 on the 1st counted for the month before."""
    from household import db
    c, folder = client
    for name, at in (("Early", before), ("Night", just_after), ("Late", evening)):
        monkeypatch.setattr(db, "now", lambda at=at: at)
        assert c.post("/api/additions", json={"name": name, "quantity": 9, "category": "food", "price_cents": 900}).status_code == 201
        pid = next(s["id"] for s in c.get("/api/stock").json() if s["name"] == name)
        assert c.post(f"/api/stock/{pid}", json={"change": -2, "reason": "thrown"}).status_code == 201
        assert c.post(f"/api/tasks/{c.post('/api/tasks', json={'title': name}).json()['id']}/done", json={}).status_code == 200
    for which, names in ((month, {"Night", "Late"}), (earlier, {"Early"})):
        got = c.get("/api/stats", params={"first": f"{which}-01", "last": f"{which}-28"}).json()
        assert {x["product"] for x in got["consumption"]} == names and got["waste_events"] == len(names), which
        assert got["no_receipt"]["entered"] == 900 * len(names) and sum(t["count"] for t in got["tasks"]) == len(names), which
    assert {x["name"]: x["date"][:7] for x in c.get("/api/purchases").json()} == {"Early": earlier, "Night": month, "Late": month}
    assert c.get("/api/purchases/totals").json()["months"] == [month, earlier]
    # The tile "Thrown away" counts days, not months: it has a price only from a receipt, so its SQL is asked for the days themselves.
    conn = db.connect(next(folder.rglob("*.db")))
    days = [r[0] for r in conn.execute(f"SELECT {db.home_day('at')} FROM stock_events WHERE reason = 'thrown' ORDER BY at")]
    assert [d[5:] for d in days] == ([("12-31"), ("01-01"), ("01-31")] if month.endswith("01") else ["06-30", "07-01", "07-31"])
    assert conn.execute(f"SELECT {db.home_day('?')}", ("no time", "no time")).fetchone()[0] == "no time"  # what cannot be read keeps its own day


def test_the_tile_thrown_away_counts_the_homes_own_day(client, monkeypatch, berlin):
    from household import db
    c, _ = client
    confirm(c, scan(c))
    item = next(s for s in c.get("/api/stock").json())
    monkeypatch.setattr(db, "now", lambda: "2026-12-31T23:30:00+00:00")
    assert c.post(f"/api/stock/{item['id']}", json={"change": -1, "reason": "thrown"}).status_code == 201
    waste = lambda first, last: c.get("/api/analytics", params={"first": first, "last": last}).json()["now"]["waste"]  # noqa: E731
    assert waste("2027-01-01", "2027-01-01") > 0 and waste("2026-12-01", "2026-12-31") == 0


def test_a_reward_given_after_midnight_has_that_day(client, monkeypatch, berlin):
    from household import db, stars
    c, folder = client
    conn = db.connect(next(folder.rglob("*.db")))
    who = c.post("/api/people", json={"name": "Mia"}).json()["id"]
    conn.execute("INSERT INTO rewards (person_id, name, stars, created_at) VALUES (?, 'Ice', 1, ?)", (who, db.now()))
    conn.execute("INSERT INTO reward_redemptions (reward_id, person_id, name, stars, at) VALUES (last_insert_rowid(), ?, 'Ice', 1, '2026-06-30T22:30:00+00:00')", (who,))
    assert [x["day"] for x in stars.history(conn, who)] == ["2026-07-01"]
