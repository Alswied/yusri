# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for analytics, split from the old test_app.py (R3)."""
from shared import *  # noqa: F403


def test_statistics_match_figures_worked_out_by_hand(shopped):
    c, _ = shopped
    s = c.get("/api/stats").json()
    assert s["total_cents"] == 1400 and s["receipts"] == 3 and s["average_cents"] == 467
    assert s["this_month_cents"] == 400 and s["last_month_cents"] == 100
    assert [(m["month"], m["cents"]) for m in s["monthly"]] == [(month_ago(7)[:7], 900), (month_ago(1)[:7], 100), (month_ago(0)[:7], 400)]
    assert [(x["label"], x["cents"]) for x in s["by_category"]] == [("drinks", 900), ("hygiene", 300), ("food", 200)]
    assert [(x["label"], x["cents"]) for x in s["by_store"]] == [("REWE", 1300), ("Lidl", 100)]


@pytest.mark.parametrize("months, cents", [(1, 400), (3, 500), (6, 500), (12, 1400), (0, 1400)])
def test_the_period_filter(shopped, months, cents):
    c, _ = shopped
    assert c.get("/api/stats", params={"months": months}).json()["total_cents"] == cents


def test_bad_period_is_refused(client):
    c, _ = client
    assert c.get("/api/stats", params={"months": 5}).status_code == 422


def test_empty_statistics_dont_break(client):
    c, _ = client
    s = c.get("/api/stats").json()
    assert s["total_cents"] == 0 and s["average_cents"] is None and s["monthly"] == [] and s["tasks"] == []


def test_medicines_expiring_within_three_months(client):
    c, _ = client
    receipt(c, "dm", month_ago(0), [("Aspirin", 1, 300, "medicine", {"expires_on": days_from_now(30)}),
                                    ("Ibuprofen", 1, 300, "medicine", {"expires_on": days_from_now(200)})])
    assert [m["product"] for m in c.get("/api/stats").json()["medicines_expiring"]] == ["Aspirin"]


def test_price_history_compares_sizes_fairly(client):
    c, _ = client
    receipt(c, "REWE", "2026-01-10", [("Butter", 1, 250, "food", {"pack_amount": 250, "pack_unit": "g"})])
    receipt(c, "Lidl", "2026-03-10", [("Butter", 1, 300, "food", {"pack_amount": 500, "pack_unit": "g"})])
    s = c.get("/api/stats").json()
    assert s["price_products"][0]["product"] == "Butter"
    history = c.get(f"/api/stats/price/{s['price_products'][0]['product_id']}").json()
    assert [(h["cents"], h["per"], h["store"]) for h in history] == [(1000, "kg", "REWE"), (600, "kg", "Lidl")]  # dearer pack, cheaper kilo


def test_a_correction_changes_the_price_in_statistics(client):
    c, _ = client
    aid = bought(c)
    fix(c, aid, price_cents=500)
    assert c.get("/api/stats").json()["no_receipt"]["entered"] == 500


def test_all_time_starts_at_the_first_purchase(client):
    c, _ = client
    spend(c, "Rewe", "2026-08-20", [("Milch", "food", 200, 1, 0)])
    r = c.get("/api/analytics", params={"last": "2026-10-31", "by": "month"}).json()
    assert r["first"] == "2026-08-20" and [x["key"] for x in r["view"]["rows"]] == ["2026-08", "2026-09", "2026-10"]
    assert [f for f in r["findings"] if f["kind"] == "per_week"][0]["cents"] == round(200 / 73 * 7)


def test_the_period_before_lines_up():
    assert analytics.previous_period(date(2026, 11, 1), date(2026, 11, 7)) == (date(2026, 10, 1), date(2026, 10, 7))
    assert analytics.previous_period(date(2026, 3, 1), date(2026, 3, 31)) == (date(2026, 2, 1), date(2026, 2, 28))
    assert analytics.previous_period(date(2026, 1, 1), date(2026, 3, 31)) == (date(2025, 10, 1), date(2025, 12, 31))
    assert analytics.previous_period(date(2026, 10, 10), date(2026, 10, 16)) == (date(2026, 10, 3), date(2026, 10, 9))


def test_a_bad_query_is_refused(client):
    c, _ = client
    for extra in ({"measure": "price; drop"}, {"by": "password"}, {"first": "soon"}, {"first": "2026-11-01", "last": "2026-10-01"}):
        assert c.get("/api/analytics", params={"first": "2026-10-01", "last": "2026-10-31"} | extra).status_code == 422, extra


def test_the_view_downloads_as_csv(client):
    c, _ = client
    spend(c, "Rewe", "2026-10-05", [("Milch", "food", 250, 1, 0)])
    rows = list(csv.reader(io.StringIO(c.get("/api/analytics.csv", params={"first": "2026-10-01", "last": "2026-10-31", "by": "store"}).text)))
    assert rows[0] == ["store", "spent", "share_percent", "previous_period"] and rows[1][:3] == ["Rewe", "2.5", "100"]


def test_use_and_waste_follow_the_chosen_months(client):
    c, _ = client
    spend(c, "Rewe", "2026-10-05", [("Milch", "food", 200, 1, 0)])
    assert c.get("/api/stats", params={"first": "2026-10-01", "last": "2026-10-31"}).json()["total_cents"] == 200
    assert c.get("/api/stats", params={"first": "2026-09-01", "last": "2026-09-30"}).json()["total_cents"] == 0


def test_market_data_never_touches_receipts_or_spending(client):
    c, folder = client
    confirm(c, scan(c))
    conn = db.connect(folder / "household.db")
    count = lambda: [conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("receipts", "purchases", "products", "stock_events")]
    before = count()
    market_in(c, f"code,product_name,market,price\n{MILK},Milk,Aldi,0.99\n")
    assert count() == before and c.get("/api/stats").status_code in (200, 404)
    conn.close()


def test_used_amounts_in_kg_are_rounded(client):
    """2.2720000000000002 kg of bananas showed as is: amounts add up to float noise, so the server rounds them."""
    c, _ = client
    receipt(c, "REWE", month_ago(0), [("Bananas", 5, 300, "food", {})])
    pid = c.get("/api/stock").json()[0]["id"]
    for amount in (0.1, 0.2, 1.972):
        assert c.post(f"/api/stock/{pid}", json={"change": -amount, "reason": "used"}).status_code == 201
    used = c.get("/api/stats").json()["consumption"][0]
    assert used["used"] == 2.272 and used["thrown"] == 0


def test_the_statistics_filter_narrows_use_and_prices(client):
    """The Filter used to change only Overview and Explore. Use and waste follows the category, the products with
    price changes follow the store and category."""
    c, _ = client
    receipt(c, "REWE", month_ago(0), [("Milk", 2, 200, "food", {}), ("Soap", 2, 300, "hygiene", {})])
    receipt(c, "Lidl", month_ago(0), [("Milk", 1, 120, "food", {}), ("Soap", 1, 250, "hygiene", {})])
    for item in c.get("/api/stock").json():
        assert c.post(f"/api/stock/{item['id']}", json={"change": -1, "reason": "used"}).status_code == 201
    every = c.get("/api/stats").json()
    assert sorted(x["product"] for x in every["consumption"]) == ["Milk", "Soap"]
    food = c.get("/api/stats", params={"category": "food"}).json()
    assert [x["product"] for x in food["consumption"]] == ["Milk"]
    assert [x["product"] for x in food["price_products"]] == ["Milk"]
    assert c.get("/api/stats", params={"store": "Lidl"}).json()["price_products"] == []  # one Lidl price each: no change yet
    assert c.get("/api/stats", params={"person": "Nobody"}).json()["consumption"] == []
