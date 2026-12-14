# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Price check (Market data → Preisvergleich): which products count, how they are ranked and grouped, and every
threshold of the data scientist's spec, worked out by code from made-up receipts and market files."""
from shared import *  # noqa: F403
from household import ask, db, pin, pricecheck

TODAY = date.today()
BREAD = "4000000000037"


def ago(n: int) -> str:
    return (TODAY - timedelta(days=n)).isoformat()


def buy(c, n, cents, store="Lidl", name="Butter", barcode=MILK, amount=250, unit="g", qty=1, category="food"):
    """One receipt line, n days ago. amount=None: a pack of unknown size."""
    extra = {"barcode": barcode} | ({"pack_amount": amount, "pack_unit": unit} if amount else {})
    receipt(c, store, ago(n), [(name, qty, cents, category, extra)])


def offer_list(c, rows, name="list.csv"):
    """Market prices: (barcode, product name, pack, market, price in €, days ago, valid_to or "")."""
    text = "code,product_name,quantity,market,price,date,valid_to\n" + "\n".join(
        f"{code},{n},{pack},{m},{p},{ago(d)},{to}" for code, n, pack, m, p, d, to in rows) + "\n"
    done = market_in(c, text, name, include_unusual=True)
    assert "id" in done, done


def check(c):
    r = c.get("/api/market/check")
    assert r.status_code == 200, r.text
    return r.json()


def row(c, name):
    found = [r for g in check(c)["groups"].values() for r in g if r["name"] == name]
    return found[0] if found else None


def pid(c, name):
    return next(p["id"] for p in c.get("/api/products").json() if p["name"] == name)


def detail(c, name):
    return c.get(f"/api/market/compare?product_id={pid(c, name)}").json()["check"]


def test_a_product_counts_only_when_bought_with_a_price_and_known_to_the_market_data(client):
    c, folder = client
    buy(c, 10, 179)
    buy(c, 10, 199, name="Brot", barcode=BREAD, amount=500)
    buy(c, 10, 99, name="Gurke", barcode="96385074", amount=None)  # no market data at all
    offer_list(c, [(MILK, "Butter", "250 g", "Aldi", "1.39", 3, ""), (BREAD, "Brot", "500 g", "Aldi", "1.49", 3, "")])
    o = check(c)
    assert {r["name"] for g in o["groups"].values() for r in g} == {"Butter", "Brot"} and o["without"] == 1
    # A person said the barcode match isn't the same item: no usable match, only counted.
    c.post("/api/market/matches", json={"product_id": pid(c, "Brot"), "key": "b" + BREAD, "same": False})
    o = check(c)
    assert row(c, "Brot") is None and o["without"] == 2
    # One a person said is the same counts, even with another barcode.
    c.post("/api/market/matches", json={"product_id": pid(c, "Gurke"), "key": "b" + BREAD, "same": True})
    assert row(c, "Gurke") is not None
    # An item added by hand counts with a typed price, never with an estimate or none.
    c.post("/api/additions", json={"name": "Milch", "quantity": 1, "category": "food", "barcode": "4000000000044", "pack_amount": 1, "pack_unit": "l"})
    offer_list(c, [("4000000000044", "Milch", "1 l", "Aldi", "0.99", 3, "")], "milk.csv")
    assert row(c, "Milch") is None  # no price, or only an estimate: not bought with a price
    c.post("/api/additions", json={"name": "Milch", "quantity": 1, "category": "food", "barcode": "4000000000044", "pack_amount": 1, "pack_unit": "l", "price_cents": 119})
    milk = row(c, "Milch")
    assert milk["paid"]["store"] is None and milk["typical"] == 119 and detail(c, "Milch")["history"][0]["source"] == "added"


def test_refunds_deposits_and_other_currencies_never_count(client):
    c, folder = client
    buy(c, 10, 179)
    buy(c, 5, 25, name="Pfand", barcode=BREAD, amount=None, category="deposit")
    offer_list(c, [(MILK, "Butter", "250 g", "Aldi", "1.39", 3, ""), (BREAD, "Pfand", "", "Aldi", "0.25", 3, "")])
    assert row(c, "Pfand") is None and check(c)["without"] == 0  # a deposit isn't a product bought
    conn = db.connect(folder / "household.db")
    conn.execute("UPDATE receipts SET currency = 'CHF'")
    conn.close()
    assert row(c, "Butter") is None  # not EUR: never compared with euro prices
    assert pricecheck.purchases(db.connect(folder / "household.db"), pid(c, "Butter"), True) == []


def test_typical_is_the_median_of_the_last_three_and_the_groups_follow_the_gap(client):
    c, folder = client
    for n, cents in ((40, 300), (30, 149), (20, 199), (10, 169)):
        buy(c, n, cents)
    buy(c, 10, 99, name="Brot", barcode=BREAD, amount=500)
    buy(c, 10, 120, name="Gurke", barcode="96385074", amount=None)
    offer_list(c, [(MILK, "Butter", "250 g", "Aldi", "1.39", 3, ""), (BREAD, "Brot", "500 g", "Aldi", "1.49", 3, ""),
                   ("96385074", "Gurke", "", "Aldi", "0.89", 3, "")])
    butter = row(c, "Butter")
    assert butter["typical"] == 169 and butter["group"] == "cheaper" and butter["gap"] == 30  # median of 149, 199, 169
    assert butter["per"] == {"pack": True, "size": [250, "g"]} and butter["spark"] == [300, 149, 199, 169]
    brot = row(c, "Brot")
    assert brot["group"] == "cheap" and brot["gap"] == 0 and brot["spark"] is None  # the sparkline only where it's cheaper elsewhere
    gurke = row(c, "Gurke")
    assert gurke["group"] == "unclear" and gurke["why"] == "size_unknown" and gurke["saving_year"] is None and gurke["gap"] is None
    assert gurke["side"] == [{"market": "Aldi", "price_cents": 89, "size": None}]  # side by side, no saving


def test_sizes_in_another_unit_are_not_compared_and_mixed_sizes_go_per_kg(client):
    c, folder = client
    buy(c, 20, 249, amount=250)
    buy(c, 10, 449, amount=500)  # another pack size: compared per kg
    offer_list(c, [(MILK, "Butter", "250 g", "Aldi", "1.39", 3, "")])
    butter = row(c, "Butter")
    assert butter["per"] == {"pack": False, "unit": "kg"} and butter["best"]["value"] == 556 and butter["typical"] == round((996 + 898) / 2)
    buy(c, 10, 99, name="Saft", barcode=BREAD, amount=1, unit="l")
    offer_list(c, [(BREAD, "Saft", "1 kg", "Aldi", "0.89", 3, "")], "saft.csv")
    saft = row(c, "Saft")
    assert saft["group"] == "unclear" and saft["why"] == "size_differs"


def test_a_years_amount_needs_three_purchases_over_sixty_days(client):
    c, folder = client
    offer_list(c, [(MILK, "Butter", "250 g", "Aldi", "1.00", 3, "")])
    buy(c, 59, 300)
    buy(c, 30, 300)
    assert row(c, "Butter")["saving_year"] is None and row(c, "Butter")["score"] is None and row(c, "Butter")["few"]  # 2 purchases
    buy(c, 0, 300)
    butter = row(c, "Butter")
    assert butter["saving_year"] is None and butter["score"] is None and not butter["few"]  # 3, but over 59 days
    buy(c, 60, 300)  # now spread over 60 days: 1 kg in 60 days, scaled to a year
    conn = db.connect(folder / "household.db")
    found = pricecheck.assess(conn, pid(c, "Butter"), TODAY)
    conn.close()
    assert found["per_year"] == round(1.0 * 365 / 60, 3)
    assert found["saving_year"] == round((1200 - 400) * (365 / 60) / 100)  # 2 € less a pack is 8 €/kg


def test_a_full_year_isnt_scaled_and_an_older_purchase_doesnt_count_in_it(client):
    c, folder = client
    offer_list(c, [(MILK, "Butter", "250 g", "Aldi", "1.00", 3, "")])
    for n in (500, 300, 200, 100):
        buy(c, n, 300)
    conn = db.connect(folder / "household.db")
    assert pricecheck.assess(conn, pid(c, "Butter"), TODAY)["per_year"] == 0.75  # three in the last 365 days, first > a year ago
    conn.close()


def test_ranking_by_saving_a_year_then_by_gap_when_unknown(client):
    c, folder = client
    for n in (200, 100, 10):
        buy(c, n, 300)  # butter: 2 € a pack too much, 3 packs a year-ish
        buy(c, n, 500, name="Kaffee", barcode=BREAD, amount=500)  # coffee: 1 € too much
    buy(c, 10, 900, name="Käse", barcode="4000000000044", amount=400)  # cheese: 5 € too much, only once
    offer_list(c, [(MILK, "Butter", "250 g", "Aldi", "1.00", 3, ""), (BREAD, "Kaffee", "500 g", "Aldi", "4.00", 3, ""),
                   ("4000000000044", "Käse", "400 g", "Aldi", "4.00", 3, "")])
    cheaper = check(c)["groups"]["cheaper"]
    assert [r["name"] for r in cheaper] == ["Butter", "Kaffee", "Käse"]  # known savings first, the unknown after
    assert cheaper[0]["score"] > cheaper[1]["score"] and cheaper[2]["score"] is None and cheaper[2]["few"]
    o = check(c)
    assert o["possible_year"] == sum(r["saving_year"] for r in cheaper if r["saving_year"]) and o["possible_count"] == 2


def test_old_stale_and_open_ended_offers(client):
    c, folder = client
    buy(c, 10, 300)
    offer_list(c, [(MILK, "Butter", "250 g", "Edeka", "1.00", 183, ""), (MILK, "Butter", "250 g", "Rewe", "2.50", 181, ""),
                   (MILK, "Butter", "250 g", "Aldi", "2.80", 57, "")])
    k = detail(c, "Butter")
    by = {p["market"]: p for p in k["prices"]}
    assert by["Edeka"]["old"] and not by["Rewe"]["old"]  # 26 weeks: older is greyed and never the best
    assert k["best"]["market"] == "Rewe" and by["Rewe"]["stale"] and by["Aldi"]["stale"]  # older than 8 weeks: may be out of date
    assert k["prices"][-1]["market"] == "Edeka"  # old ones last
    # An offer with no end date counts for 14 days from its date; one that ended is never shown.
    conn = db.connect(folder / "household.db")
    imp = conn.execute("SELECT MAX(id) FROM market_imports").fetchone()[0]
    for m, d, to in (("Penny", 13, None), ("Netto", 15, None), ("Lidl", 3, ago(1))):
        conn.execute("INSERT INTO market_prices (key, market, kind, price_cents, valid_from, valid_to, data_date, import_id, first_import_id) "
                     "VALUES (?, ?, 'offer', 90, NULL, ?, ?, ?, ?)", ("b" + MILK, m, to, ago(d), imp, imp))
    conn.close()
    k = detail(c, "Butter")
    by = {p["market"]: p for p in k["prices"]}
    assert not by["Penny"]["old"] and by["Netto"]["old"] and "Lidl" not in by
    assert k["best"]["market"] == "Penny" and k["best"]["offer"]


def test_an_offer_is_never_in_the_saving_the_group_or_the_ranking(client):
    """The group, the ranking and the saving come from normal prices only. The offer is the cheapest tile and its own
    line in what stands out, and the saving sentence names the normal price it stands on."""
    c, folder = client
    for n in (200, 100, 10):
        buy(c, n, 300)
    offer_list(c, [(MILK, "Butter", "250 g", "Aldi", "2.50", 3, ""), (MILK, "Butter", "250 g", "Rewe", "1.00", 2, (TODAY + timedelta(days=5)).isoformat())])
    k = detail(c, "Butter")
    assert k["best"]["market"] == "Rewe" and k["best"]["offer"]  # the cheapest tile
    assert k["best_normal"]["market"] == "Aldi" and k["gap"] == 50 and k["group"] == "cheaper"  # from the normal price
    per_year = k["per_year"]
    assert k["saving_year"] == round((1200 - 1000) * per_year / 100) and k["score"] == pytest.approx(50 * 4 * per_year, rel=1e-3)  # per kg, normal price only
    first = k["insights"][0]
    assert first["kind"] == "cheaper" and first["typical"] == 300 and first["saving_year"] == k["saving_year"]
    assert first["normal"]["market"] == "Aldi" and first["normal"]["price"] == 250 and first["offer"] == {"market": "Rewe", "price": 100, "valid_to": (TODAY + timedelta(days=5)).isoformat()}
    # Only an offer cheaper, the normal price not: no saving, no "cheaper elsewhere"; the offer is still named.
    offer_list(c, [(MILK, "Butter", "250 g", "Aldi", "3.50", 1, "")], "b.csv")
    k = detail(c, "Butter")
    assert k["group"] == "cheap" and k["saving_year"] is None and not k["saving_small"] and k["gap"] == 0
    assert k["insights"][0]["normal"] is None and k["insights"][0]["offer"]["market"] == "Rewe"
    assert row(c, "Butter")["group"] == "cheap"


def test_an_offer_alone_ranks_by_its_gap_but_makes_no_group(client):
    c, folder = client
    for n in (200, 100, 10):
        buy(c, n, 300)
    offer_list(c, [(MILK, "Butter", "250 g", "Rewe", "1.00", 2, (TODAY + timedelta(days=5)).isoformat())])
    k = detail(c, "Butter")
    assert k["best_normal"] is None and k["gap"] == 200 and k["group"] == "cheap" and k["saving_year"] is None


def test_purchases_without_a_size_stay_in_the_history_but_out_of_the_figures(client):
    """The scale is the newest purchase with a known size: a newer one without a size doesn't make the product
    not comparable, and is listed in the history as size unknown."""
    c, folder = client
    for n, cents in ((200, 300), (100, 320), (50, 310)):
        buy(c, n, cents)
    buy(c, 5, 99, amount=None)  # the newest, with no size
    offer_list(c, [(MILK, "Butter", "250 g", "Aldi", "2.50", 3, "")])
    butter = row(c, "Butter")
    assert butter["group"] == "cheaper" and butter["typical"] == 310 and butter["paid"]["value"] == 310
    assert (butter["purchases"], butter["all_purchases"]) == (3, 4)
    k = detail(c, "Butter")
    assert [h["left_out"] for h in k["history"]] == [None, None, None, "unknown"] and k["history"][-1]["value"] is None
    assert len(k["chart"]) == 3 and k["per_year"] == round(0.75 * 365 / 200, 3)
    # Another unit is left out too; with no size at all, nothing is compared.
    buy(c, 4, 199, amount=1, unit="l")
    k = detail(c, "Butter")
    assert k["unit"] == "l" and k["group"] == "unclear" and k["history"][0]["left_out"] == "other"


def test_the_price_check_has_an_index_for_items_added_by_hand(client):
    c, folder = client
    conn = db.connect(folder / "household.db")
    assert conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'index' AND name = 'additions_product'").fetchone()
    conn.close()


def test_a_saving_under_two_euros_a_year_isnt_named(client):
    c, folder = client
    for n in (200, 100, 10):
        buy(c, n, 105)
    offer_list(c, [(MILK, "Butter", "250 g", "Aldi", "1.00", 3, "")])
    butter = row(c, "Butter")
    assert butter["group"] == "cheaper" and butter["saving_year"] is None and butter["saving_small"]
    assert not check(c)["possible_year"]


def test_what_stands_out_price_change_and_cheapest_shop(client):
    c, folder = client
    buy(c, 100, 149, store="Lidl")
    buy(c, 75, 159, store="Lidl")
    offer_list(c, [(MILK, "Butter", "250 g", "Aldi", "1.39", 3, "")])
    kinds = lambda: [i["kind"] for i in detail(c, "Butter")["insights"]]  # noqa: E731
    assert kinds() == ["cheaper"]  # +7 %, one shop: nothing more
    buy(c, 80, 199, store="Rewe")  # a second shop, but the price only once at Rewe
    buy(c, 10, 179, store="Lidl")
    k = detail(c, "Butter")
    change, shops = k["insights"][1], k["insights"][2]
    assert change == {"kind": "change", "since": ago(100), "percent": 20, "up": True, "from": 149, "to": 179}
    assert shops == {"kind": "shops", "shops": [{"store": "Lidl", "count": 3, "price": 159}, {"store": "Rewe", "count": 1, "price": 199}]}
    assert len(k["insights"]) <= 3


def test_a_price_change_needs_thirty_days(client):
    c, folder = client
    buy(c, 29, 149)
    buy(c, 0, 199)
    offer_list(c, [(MILK, "Butter", "250 g", "Aldi", "1.39", 3, "")])
    assert "change" not in [i["kind"] for i in detail(c, "Butter")["insights"]]


def test_the_product_page_has_the_whole_history_chart_and_sources(client):
    c, folder = client
    for n in (400, 200, 10):
        buy(c, n, 179)
    offer_list(c, [(MILK, "Butter", "250 g", "Aldi", "1.39", 3, "")], "aldi-prices.csv")
    k = detail(c, "Butter")
    assert [h["day"] for h in k["history"]] == [ago(400), ago(200), ago(10)] and [p["day"] for p in k["chart"]] == [ago(200), ago(10)]
    assert k["sources"] == [["aldi-prices.csv", ago(3)]] and check(c)["sources"][0]["filename"] == "aldi-prices.csv"
    assert c.get("/api/market/compare?product_id=999").status_code == 404
    # Never bought with a price: the compare page still works, with no check.
    c.post("/api/additions", json={"name": "Brot", "quantity": 1, "category": "food", "barcode": BREAD})
    assert c.get(f"/api/market/compare?product_id={pid(c, 'Brot')}").json()["check"] is None


def test_a_child_never_gets_the_price_check(tmp_path, ollama):
    app = create_app(tmp_path, FakeReader())
    hanna, selim = TestClient(app), TestClient(app)
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "de"}).json()["id"] for n in ("Hanna", "Selim")}
    hanna.post("/api/kids", json={"person_id": ids["Selim"], "born_on": "2018-04-15", "language": "de"})
    hanna.post("/api/session", json={"person_id": ids["Hanna"]})
    selim.post("/api/session", json={"person_id": ids["Selim"]})
    assert hanna.get("/api/market/check").status_code == 200
    assert selim.get("/api/market/check").json()["detail"] == "child_not_allowed"
    assert selim.get("/api/market/compare?product_id=1").json()["detail"] == "child_not_allowed"


def test_ask_says_where_its_cheaper_from_the_price_check(asked):
    """"Where could we buy cheaper?" is answered by code from the Price check, whatever the model picked: the saving a
    year, each product with its cheapest market, a named product alone, and the page to open. Never for a child."""
    c, reader, folder = asked
    offer_list(c, [(MILK, "Butter", "250 g", "Aldi", "1.00", 3, ""), (BREAD, "Brot", "500 g", "Lidl", "0.50", 3, "")])
    for n in (90, 45, 0):
        buy(c, n, 300)
        buy(c, n, 200, name="Brot", barcode=BREAD, amount=500)
    r = asks(c, reader, "Where could we buy cheaper?", action="chat")
    assert r["open"] == "pricecheck" and "a year" in r["text"]
    assert {row["text"] for row in r["rows"]} == {"Butter", "Brot"} and any("Aldi" in row["sub"] for row in r["rows"])
    r = asks(c, reader, "Ist Butter woanders günstiger?", language="de", action="advise")
    assert [row["text"] for row in r["rows"]] == ["Butter"] and "Aldi" in r["rows"][0]["sub"]
    token = pin.signed_in.set({"id": 99, "child": True, "may": {}})
    try:
        r = ask.answer(db.connect(folder / "household.db"), {"action": "pricecheck_query"}, "cheaper?", "en", None, date.today(), None)
    finally:
        pin.signed_in.reset(token)
    assert r["kind"] == "refused"


def test_a_pack_size_typed_on_price_check_makes_the_product_comparable(client):
    """Hadi, 4 Dec 2026: H & S Citrus Fresh, bought at Rossmann for 4.18 € with no pack size on the receipt; dm lists
    500 ml for 6.95 €. The row said "you 4.18 €", Cheapest stayed empty and the size couldn't be typed anywhere. Now the
    row names the shop, a grown-up types 500 ml on the product, and Cheapest names the cheapest shop, his own included."""
    c, folder = client
    code = "8001090896216"
    buy(c, 3, 418, store="ROSSMANN", name="H & S Citrus Fresh", barcode=code, amount=None, category="care")
    offer_list(c, [(code, "head&shoulders Citrus Fresh", "500 ml", "dm", "6.95", 2, "")])
    before = row(c, "H & S Citrus Fresh")
    assert before["group"] == "unclear" and before["why"] == "size_unknown" and before["paid"]["store"] == "ROSSMANN"
    assert detail(c, "H & S Citrus Fresh")["cheapest"] is None
    product = pid(c, "H & S Citrus Fresh")
    for bad in ({"pack_amount": 0, "pack_unit": "ml"}, {"pack_amount": 500, "pack_unit": "bottle"}, {"pack_amount": 500}):
        assert c.put(f"/api/market/pack/{product}", json=bad).status_code == 422, bad
    assert c.put("/api/market/pack/99999", json={"pack_amount": 500, "pack_unit": "ml"}).status_code == 404
    saved = c.put(f"/api/market/pack/{product}", json={"pack_amount": 500, "pack_unit": "ml"})
    assert saved.status_code == 200 and saved.json()["pack_unit"] == "ml"
    k = detail(c, "H & S Citrus Fresh")
    assert k["group"] == "cheap" and k["why"] is None and k["history"][0]["left_out"] is None
    assert k["cheapest"] == {"market": "ROSSMANN", "value": 418, "own": True, "on": ago(3)}  # his own shop is cheapest
    # A cheaper market wins the tile again.
    offer_list(c, [(code, "head&shoulders Citrus Fresh", "500 ml", "Müller", "3.99", 1, "")], name="mueller.csv")
    k = detail(c, "H & S Citrus Fresh")
    assert k["cheapest"]["market"] == "Müller" and k["cheapest"]["own"] is False and k["group"] == "cheaper"
    # The receipt itself is unchanged: only the product carries the size.
    conn = db.connect(folder / "household.db")
    assert [r[0] for r in conn.execute("SELECT pack_amount FROM purchases WHERE product_id = ?", (product,))] == [None]
    conn.close()


def test_a_child_never_types_a_pack_size(tmp_path, ollama):
    app = create_app(tmp_path, FakeReader())
    hanna, selim = TestClient(app), TestClient(app)
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "de"}).json()["id"] for n in ("Hanna", "Selim")}
    hanna.post("/api/kids", json={"person_id": ids["Selim"], "born_on": "2018-04-15", "language": "de"})
    hanna.post("/api/session", json={"person_id": ids["Hanna"]})
    selim.post("/api/session", json={"person_id": ids["Selim"]})
    assert selim.put("/api/market/pack/1", json={"pack_amount": 500, "pack_unit": "ml"}).json()["detail"] == "child_not_allowed"
    assert pin._match(pin.CHILD_NEVER, "PUT", "/api/market/pack/1")
