# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Price check (Market data → Preisvergleich): which products count, how they are ranked and grouped, and every
threshold of the data scientist's spec, worked out by code from made-up receipts and market files."""
import json
import pathlib

from shared import *  # noqa: F403
from household import ask, db, pin, price_levels, pricecheck, same_name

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


# P1 to P3: names from receipts are rarely written as in a price list, so Price check asks about near ones. The names
# are in tests/pricecheck_names.json, which the iPhone app copies: both must give the same answers.
NAMES = json.loads((pathlib.Path(__file__).parent / "pricecheck_names.json").read_text(encoding="utf-8"))
MISSED = {"SUCUK", "MAGERQUARK"}  # known not to be found: the list's name holds much more, or another word


def names_list(c, rows=None, name="names.csv", day=3):
    rows = NAMES["list"] if rows is None else rows
    text = "name;marke;inhalt;markt;preis;datum\n" + "".join(f"{r['name']};{r['brand']};{r['pack']};{r.get('market', 'Aldi')};{r['price'].replace('.', ',')};{ago(day)}\n" for r in rows)
    done = market_in(c, text, name, include_unusual=True)
    assert "id" in done, done


def bought_as(c, printed, name, days=5, cents=199, **extra):
    """A receipt line as a till printed it, saved under the name a person kept."""
    d = scan(c)
    line = {"raw_name": printed, "name": name, "quantity": 1, "price_cents": cents, "category": "food"} | extra
    assert confirm(c, d, store="Lidl", date=ago(days), total_cents=cents, lines=[line]).status_code == 201


def asked_about(c):
    return {m["name"]: [e["name"] for e in m["entries"]] for m in check(c)["maybe"]}


def test_near_names_are_found_and_different_things_never(client):
    c, folder = client
    names_list(c)
    conn, key = db.connect(folder / "household.db"), {}
    for r in conn.execute("SELECT key, name, pack_text, pack_amount FROM market_products"):
        key.setdefault(r["name"], []).append(r["key"])
    wanted_names = {r["id"]: r["name"] for r in NAMES["list"]}
    for n, p in enumerate(NAMES["products"]):
        conn.execute("INSERT INTO products (id, name, category, created_at) VALUES (?, ?, 'food', '2026-01-01')", (1000 + n, f"{p['name']}"))
        conn.execute("INSERT INTO aliases (raw_name, product_id) VALUES (?, ?) ON CONFLICT DO NOTHING", (p["printed"], 1000 + n))
    rows = conn.execute("SELECT id, name, brand, pack_amount, pack_unit FROM products WHERE id >= 1000").fetchall()
    found = market.ask_about(conn, rows, TODAY)
    for n, p in enumerate(NAMES["products"]):
        got = [e["name"] for e in found.get(1000 + n, [])]
        want = {wanted_names[w] for w in p["wanted"]}
        assert len(got) <= 3 and set(got) <= want, (p["printed"], got)
        assert bool(got) == bool(want) or p["printed"] in MISSED, (p["printed"], "not found")


def test_the_page_asks_most_bought_first_and_counts_nothing_before_an_answer(client):
    c, _ = client
    names_list(c)
    bought_as(c, "CLARKYS", "Clarkys", 40, 149)
    for d in (100, 50, 5):
        bought_as(c, "Stard. Orange", "Stard. Orange", d, 99)
    o = check(c)
    assert [(m["name"], m["times"], m["paid"]["store"]) for m in o["maybe"]] == [("Stard. Orange", 3, "Lidl"), ("Clarkys", 1, "Lidl")]
    star = o["maybe"][0]["entries"]
    assert [(e["name"], e["brand"], e["prices"]) for e in star] == [("Stardrink Orange", "Stardrink", [{"market": "Aldi", "price_cents": 79, "kind": "normal"}])]
    assert not any(o["groups"].values()) and o["possible_year"] == 0 and o["without"] == 2 and o["why_empty"] is None
    # Same: now it is compared. Taken back: it is asked again.
    say = {"product_id": pid(c, "Stard. Orange"), "key": star[0]["key"], "same": True}
    assert c.post("/api/market/matches", json=say).status_code == 201
    o = check(c)
    assert [m["name"] for m in o["maybe"]] == ["Clarkys"] and row(c, "Stard. Orange")["group"] == "unclear" and o["without"] == 1
    back = {"product_id": say["product_id"], "key": say["key"]}
    assert c.delete("/api/market/matches", params=back).status_code == 200 and c.delete("/api/market/matches", params=back).status_code == 404
    assert "Stard. Orange" in asked_about(c) and row(c, "Stard. Orange") is None


def test_a_refused_entry_shows_on_the_product_with_a_way_back(client):
    c, _ = client
    names_list(c)
    bought_as(c, "CLARKYS", "Clarkys")
    key = check(c)["maybe"][0]["entries"][0]["key"]
    c.post("/api/market/matches", json={"product_id": pid(c, "Clarkys"), "key": key, "same": False})
    seen = c.get(f"/api/market/compare?product_id={pid(c, 'Clarkys')}").json()
    assert seen["suggestions"] == [] and [e["key"] for e in seen["not_same"]] == [key]


def test_a_different_size_is_said_and_the_same_size_comes_first(client):
    c, _ = client
    names_list(c)
    bought_as(c, "süzme yogurt", "süzme yogurt", pack_amount=1, pack_unit="kg")
    sizes = lambda: [(e["pack_amount"], e["pack_unit"], e["size"]) for e in check(c)["maybe"][0]["entries"]]  # noqa: E731
    assert sizes() == [(1, "kg", "same"), (500, "g", "other")]  # the size on the receipt line
    c.put(f"/api/market/pack/{pid(c, 'süzme yogurt')}", json={"pack_amount": 500, "pack_unit": "g"})
    assert sizes() == [(500, "g", "same"), (1, "kg", "other")]  # what a person typed on the product wins


def test_never_more_than_three_and_the_next_ones_come_after_an_answer(client):
    c, _ = client
    names_list(c, [{"name": "Ayran", "brand": b, "pack": "250 ml", "price": "0.49"} for b in ("Alp", "Berg", "Dorf", "Hof", "Tal")])
    bought_as(c, "AYRAN", "Ayran")
    entries = check(c)["maybe"][0]["entries"]
    assert [e["brand"] for e in entries] == ["Alp", "Berg", "Dorf"]
    c.post("/api/market/matches", json={"product_id": pid(c, "Ayran"), "key": entries[0]["key"], "same": False})
    assert [e["brand"] for e in check(c)["maybe"][0]["entries"]] == ["Berg", "Dorf", "Hof"]


def test_an_empty_page_says_why(client):
    c, _ = client
    why = lambda: check(c)["why_empty"]  # noqa: E731
    assert why() == "no_purchases"
    bought_as(c, "GLUEHBIRNE", "Glühbirne")
    assert why() == "no_list"
    market_in(c, "name;marke;inhalt\nMilchreis;Hof;200 g\n", "products.csv")
    assert why() == "no_prices"
    names_list(c, NAMES["list"][:3], "old.csv", day=300)
    assert why() == "old_prices"
    names_list(c)
    assert why() == "no_near"


def test_a_home_with_other_money_is_told_that_only_euros_are_compared(tmp_path):
    """T15: it said "Scan your receipts first" to a home with 17 receipts, because only euro receipts count."""
    c = TestClient(create_app(tmp_path, FakeReader()), base_url="http://localhost")
    c.put("/api/settings/country", json={"code": "EG"})
    c.post("/api/people", json={"name": "Lena", "language": "en"})
    assert check(c)["why_empty"] == "euro_only"
    receipt(c, "Market", ago(3), [("Milk", 1, 4200, "food", {})])
    assert check(c)["why_empty"] == "euro_only"
    said = c.post("/api/ask", json={"text": "Where could I buy cheaper?", "language": "en", "topic": None}).json()["text"]
    assert said == ask.TEXT["en"]["pc_ask_euro"]
    for language in ("en", "de", "fr", "es", "ar"):
        table = ask.TEXT[language]
        assert table["pc_ask_euro"] != table["pc_ask_empty"] and "pc_empty_euro_only" in (pathlib.Path(ask.__file__).parent / "web" / "i18n" / f"{language}.js").read_text("utf-8")


def test_an_answer_lasts_for_later_receipts(client):
    """P3: the same printed name reaches the same product, and so the same answer."""
    c, _ = client
    names_list(c)
    bought_as(c, "Kaesaufs.", "Käse vom Stück", 50)
    first = check(c)["maybe"][0]
    assert [e["name"] for e in first["entries"]] == ["Käseaufschnitt"]  # by what the till printed, whatever a person calls it
    c.post("/api/market/matches", json={"product_id": first["product_id"], "key": first["entries"][0]["key"], "same": True})
    d = scan(c)
    d2 = server.known_names(db.connect(client[1] / "household.db"), {"lines": [d["lines"][0] | {"raw_name": "Kaesaufs.", "barcode": None}]})
    assert d2["lines"][0]["name"] == "Käse vom Stück"
    bought_as(c, "Kaesaufs.", "Käse vom Stück", 2)
    o = check(c)
    assert o["maybe"] == [] and row(c, "Käse vom Stück")["all_purchases"] == 2


def test_an_answer_survives_a_new_list_a_rename_and_a_correction(client):
    c, _ = client
    names_list(c)
    bought_as(c, "CLARKYS", "Clarkys")
    product = pid(c, "Clarkys")
    key = check(c)["maybe"][0]["entries"][0]["key"]
    c.post("/api/market/matches", json={"product_id": product, "key": key, "same": False})
    assert check(c)["maybe"] == []
    # The same list again, and one that brings the same thing with a barcode, so under another key: not asked again.
    names_list(c, name="again.csv", day=1)
    market_in(c, f"ean;name;marke;inhalt;markt;preis;datum\n{MILK};Clarky's;Clarky;175 g;Rewe;1,09;{ago(1)}\n", "coded.csv")
    assert check(c)["maybe"] == []
    # Another brand of that name is another thing: it may be asked.
    market_in(c, f"name;marke;inhalt;markt;preis;datum\nClarky's;Nordwind;175 g;Rewe;1,09;{ago(1)}\n", "other.csv")
    assert [e["brand"] for e in check(c)["maybe"][0]["entries"]] == ["Nordwind"]
    c.patch(f"/api/stock/{product}", json={"name": "Clarkys Chips", "language": "de"})
    asked = check(c)["maybe"]
    assert not any(e["brand"] == "Clarky" for m in asked for e in m["entries"])


def test_a_product_corrected_into_another_takes_its_answers_along(client):
    c, folder = client
    names_list(c)
    bought_as(c, "Clarky-Tuete", "Knabberzeug", 60)
    bought_as(c, "CLARKYS", "Clarkys", 5)
    old, new = pid(c, "Clarkys"), pid(c, "Knabberzeug")
    key = check(c)["maybe"][0]["entries"][0]["key"]
    c.post("/api/market/matches", json={"product_id": old, "key": key, "same": True})
    conn = db.connect(folder / "household.db")
    server.carry_use_over(conn, old, "Knabberzeug", None, "2026-12-23T10:00:00")
    answers = lambda p: [tuple(r) for r in conn.execute("SELECT key, same FROM market_matches WHERE product_id = ?", (p,))]  # noqa: E731
    assert answers(new) == []  # something bought is still on it: two products
    conn.execute("UPDATE receipts SET voided_at = '2026-12-23' WHERE id IN (SELECT receipt_id FROM purchases WHERE product_id = ?)", (old,))
    server.carry_use_over(conn, old, "Knabberzeug", None, "2026-12-23T10:00:00")
    assert answers(new) == [(key, 1)] == answers(old)


def test_the_list_is_read_once_not_on_every_opening(client, monkeypatch):
    c, _ = client
    names_list(c)
    bought_as(c, "CLARKYS", "Clarkys")
    reads, real = [], market._look
    monkeypatch.setattr(market, "_look", lambda *a: (reads.append(1), real(*a))[1])
    for _ in range(3):
        assert asked_about(c) == {"Clarkys": ["Clarky's"]}
    assert len(reads) == 1
    bought_as(c, "SUCUK", "Sucuk")  # a new product: looked up once, the others are kept
    check(c), check(c)
    assert len(reads) == 2
    names_list(c, [{"name": "Clarkys", "brand": "", "pack": "1 kg", "price": "3.99"}], "more.csv")
    assert asked_about(c) == {"Clarkys": ["Clarky's", "Clarkys"]} and len(reads) == 3


def test_who_may_answer_and_see_the_questions_is_as_before(tmp_path, ollama):
    app = create_app(tmp_path, FakeReader())
    hanna, omar, selim = (TestClient(app) for _ in range(3))
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "de"}).json()["id"] for n in ("Hanna", "Omar", "Selim")}
    hanna.post("/api/kids", json={"person_id": ids["Selim"], "born_on": "2018-04-15", "language": "de"})
    for who, name in ((hanna, "Hanna"), (omar, "Omar"), (selim, "Selim")):
        who.post("/api/session", json={"person_id": ids[name]})
    answer = {"product_id": 1, "key": "n:x||", "same": True}
    for who in (hanna, omar, selim):
        assert who.post("/api/market/matches", json=answer).status_code == who.delete("/api/market/matches", params={"product_id": 1, "key": "n:x||"}).status_code
    assert selim.get("/api/market/check").status_code == omar.get("/api/market/check").status_code == 403
    assert selim.delete("/api/market/matches", params={"product_id": 1, "key": "n:x||"}).status_code == 403


# P4 and P5: how sure a match is. The cases are in tests/pricecheck_levels.json, which the iPhone app copies.
LEVELS = json.loads((pathlib.Path(__file__).parent / "pricecheck_levels.json").read_text(encoding="utf-8"))["cases"]


def sized(text):
    amount, unit = market.pack(text or "")
    return {"pack_amount": amount, "pack_unit": unit} if amount else {}


@pytest.mark.parametrize("case", LEVELS, ids=[x["name"] for x in LEVELS])
def test_how_sure_a_match_is(client, case):
    c, _ = client
    ours, entry, want = case["ours"], case["entry"], case["want"]
    market_in(c, f"ean;name;marke;inhalt;markt;preis;datum\n{entry['barcode']};{entry['name']};{entry['brand']};{entry['pack']};{entry['market']};{entry['price'].replace('.', ',')};{ago(1)}\n",
              "levels.csv", include_unusual=True)
    line = {"raw_name": ours["printed"], "name": ours["name"], "quantity": 1, "price_cents": round(float(ours["price"]) * 100), "category": "food",
            "brand": ours.get("brand"), "barcode": ours.get("barcode")} | sized(ours.get("pack"))
    assert confirm(c, scan(c), store=ours["store"], date=ago(5), total_cents=line["price_cents"], lines=[line]).status_code == 201
    product, key = pid(c, ours["name"]), "b" + entry["barcode"]
    before = {e["key"]: e for m in check(c)["maybe"] for e in m["entries"]}.get(key, {})
    for word in ("similar", "takes_pack"):
        if word + "_before" in want:
            assert before[word] is want[word + "_before"], word
    say = {"product_id": product, "key": key, "same": True}
    if isinstance(case["do"], dict):
        found = c.get("/api/market/scan", params={"product_id": product, "barcode": case["do"]["scan"]}).json()
        assert found["result"] == want["scan"] and bool(found["entry"]) == (want["scan"] in ("asked", "other"))
        if found["result"] == "asked":
            assert c.post("/api/market/matches", json=say | {"barcode": case["do"]["scan"]}).status_code == 201
    elif case["do"] != "nothing":
        assert c.post("/api/market/matches", json=say).status_code == 201
        if case["do"] == "same_and_pack":
            c.put(f"/api/market/pack/{product}", json={"pack_amount": before["pack_amount"], "pack_unit": before["pack_unit"]})
    seen = c.get(f"/api/market/compare?product_id={product}").json()
    now = next(e for e in seen["matched"] + seen["suggestions"] if e["key"] == key)
    assert now["level"] == want["level"]
    for word in ("similar", "takes_pack"):
        if word in want:
            assert now[word] is before[word] is want[word], word
    listed = row(c, ours["name"])
    if "group" in want:
        assert (listed and listed["group"]) == want["group"]
    if "per" in want:
        assert listed["per"] == want["per"]
    if "best" in want:
        assert (listed["best"]["value"], listed["best"]["similar"]) == (want["best"], want["best_similar"])


def test_a_scanned_answer_is_taken_back_whole_and_goes_along_with_a_correction(client):
    c, folder = client
    case = LEVELS[3]
    test_how_sure_a_match_is.__wrapped__(client, case) if hasattr(test_how_sure_a_match_is, "__wrapped__") else test_how_sure_a_match_is(client, case)
    product, key, conn = pid(c, "Clarkys"), "b" + case["entry"]["barcode"], db.connect(folder / "household.db")
    say = {"product_id": product, "key": key, "same": True}
    level = lambda: c.get(f"/api/market/compare?product_id={product}").json()["matched"][0]["level"]  # noqa: E731
    for wrong in ({"barcode": "4001234000021"}, {"barcode": case["entry"]["barcode"], "same": False}):
        assert c.post("/api/market/matches", json=say | wrong).json()["detail"] == "barcode_differs"
    assert level() == "identical"
    c.put(f"/api/market/pack/{product}", json={"pack_amount": 175, "pack_unit": "g"})
    assert c.delete("/api/market/matches", params={"product_id": product, "key": key, "pack": True}).status_code == 200
    assert price_levels.scanned(conn) == set() and conn.execute("SELECT pack_amount FROM products WHERE id = ?", (product,)).fetchone()[0] is None
    c.post("/api/market/matches", json=say)
    assert level() == "confirmed"  # said by hand now, no longer scanned
    c.put(f"/api/market/pack/{product}", json={"pack_amount": 150, "pack_unit": "g"})
    c.delete("/api/market/matches", params={"product_id": product, "key": key, "pack": True})
    assert conn.execute("SELECT pack_amount FROM products WHERE id = ?", (product,)).fetchone()[0] == 150  # changed by a person since: it stays


def test_single_pieces_are_never_offered_a_pack_size(client):
    c, folder = client
    names_list(c)
    bought_as(c, "CLARKYS", "Clarkys")
    offered = lambda: check(c)["maybe"][0]["entries"][0]["takes_pack"]  # noqa: E731
    assert offered() is True
    for size in ({"pack_amount": 6, "pack_unit": "piece"}, {"pack_amount": None, "pack_unit": ""}):  # a size taken away: sold as single pieces
        c.patch(f"/api/stock/{pid(c, 'Clarkys')}", json=size)
    assert offered() is False


@pytest.mark.parametrize("ours, longer", [("Milch.", "Milchreis"), ("Bio Milch.", "Bio Milchreis"), ("Reis.", "Reisnudeln"), ("Bio Reis.", "Bio Reiswaffeln"), ("Bio Butter.", "Bio Buttermilch"),
                                          ("Bio Apfel.", "Bio Apfelmus"), ("Bio Tomate.", "Bio Tomatenmark"), ("Bio Hafer.", "Bio Haferflocken")])
def test_a_dot_after_a_whole_word_is_only_a_dot(ours, longer):
    """"Milch." is milk, not the start of Milchreis: the list WHOLE in same_name.py says which words are whole."""
    word = ours.split()[-1].rstrip(".")
    assert same_name.closeness(same_name.Name(ours), same_name.Name(longer)) == 0
    assert same_name.closeness(same_name.Name(ours), same_name.Name(ours.rstrip("."))) == 1
    assert same_name.letters(word) in same_name.WHOLE


def test_a_dot_after_a_word_cut_short_still_marks_the_cut():
    assert same_name.closeness(same_name.Name("Kaesaufs."), same_name.Name("Käseaufschnitt")) > 0


def test_a_pack_size_taken_over_with_same_goes_with_it_also_after_a_reload(client):
    """The page only remembered it until it was loaded again, so Not the same left the size on the product. The home remembers it now."""
    c, folder = client
    names_list(c)
    bought_as(c, "CLARKYS", "Clarkys")
    entry, product = check(c)["maybe"][0]["entries"][0], pid(c, "Clarkys")
    say, size = {"product_id": product, "key": entry["key"]}, {"pack_amount": entry["pack_amount"], "pack_unit": entry["pack_unit"]}
    conn = db.connect(folder / "household.db")
    now = lambda: tuple(conn.execute("SELECT pack_amount, pack_unit FROM products WHERE id = ?", (product,)).fetchone())  # noqa: E731
    answer = lambda same: c.post("/api/market/matches", json=say | {"same": same}).status_code  # noqa: E731
    take = lambda: c.put(f"/api/market/pack/{product}", json=size | {"key": entry["key"]}).status_code  # noqa: E731
    assert answer(True) == 201 and take() == 200 and now()[0] == entry["pack_amount"]
    assert answer(True) == 201 and now()[0] == entry["pack_amount"]  # said once more: nothing changes
    assert answer(False) == 201 and now() == (None, None)  # not the same after all, from any device
    assert answer(True) == 201 and take() == 200 and c.delete("/api/market/matches", params=say).status_code == 200 and now() == (None, None)  # taken back
    # Typed by a person since, even the very same size: it is theirs now and stays.
    assert answer(True) == 201 and take() == 200 and c.put(f"/api/market/pack/{product}", json=size).status_code == 200
    assert answer(False) == 201 and now()[0] == entry["pack_amount"]
    c.patch(f"/api/stock/{product}", json={"pack_amount": None, "pack_unit": ""})
    # A size changed elsewhere (Products) since then stays as well, and so does one that never came from the entry.
    assert answer(True) == 201 and take() == 200
    c.patch(f"/api/stock/{product}", json={"pack_amount": 150, "pack_unit": "g"})
    assert answer(False) == 201 and now() == (150, "g")
    conn.execute("UPDATE settings SET value = 'broken' WHERE key = 'market_packs'"); conn.commit()
    assert answer(True) == 201 and answer(False) == 201 and now() == (150, "g")  # unreadable: as if nothing had been taken over
