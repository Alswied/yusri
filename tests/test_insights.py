# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""ML7: what stands out, by code. Each check on made-up data, and no alarm on too little data."""
from datetime import date, timedelta

import pytest
from shared import *  # noqa: F403

from household import insights

TODAY = date(2026, 11, 15)


@pytest.fixture
def home(client):
    c, folder = client
    con = db.connect(folder / "household.db")
    yield c, con
    con.close()


def product(con, name, unit="piece"):
    return con.execute("INSERT INTO products (name, category, unit, created_at) VALUES (?, 'food', ?, '2026-01-01')", (name, unit)).lastrowid


def bought(con, pid, store, day, cents, quantity=1, expires=None, photo=None):
    rid = con.execute("INSERT INTO receipts (store, purchased_on, total_cents, lines_cents, created_at) VALUES (?, ?, ?, ?, ?)",
                      (store, day, cents, cents, f"{day}T10:00:00")).lastrowid
    con.execute("INSERT INTO purchases (receipt_id, product_id, category, quantity, price_cents, expires_on) VALUES (?, ?, 'food', ?, ?, ?)",
                (rid, pid, quantity, cents, expires))
    if photo:
        con.execute("INSERT INTO extractions (receipt_id, status, model, prompt_version, seconds, photo_sha256, raw, lines_found, adds_up, created_at) "
                    "VALUES (?, 'confirmed', 'fake', 1, 1, ?, '{}', 1, 1, ?)", (rid, photo, day))
    return rid


def days_ago(n):
    return (TODAY - timedelta(days=n)).isoformat()


def test_a_price_jump_needs_five_earlier_prices_and_a_real_change(home):
    _, con = home
    butter, milk, salt = product(con, "Butter"), product(con, "Milch"), product(con, "Salz")
    for n, cents in enumerate([199, 199, 205, 199, 195, 201]):
        bought(con, butter, "REWE", days_ago(60 - n * 7), cents)
    bought(con, butter, "REWE", days_ago(2), 259)  # +30%
    for n, cents in enumerate([99, 99, 99, 99, 99]):
        bought(con, milk, "REWE", days_ago(50 - n * 7), cents)
    bought(con, milk, "REWE", days_ago(1), 103)  # +4%: not worth a word
    for n in range(4):
        bought(con, salt, "LIDL", days_ago(40 - n * 7), 49)
    bought(con, salt, "LIDL", days_ago(1), 99)  # doubled, but only 4 earlier prices
    con.commit()
    found = insights.price_jumps(con, TODAY)
    assert [(f["product"], f["store"], f["cents"], f["usual_cents"], f["percent"], f["earlier"]) for f in found] == [("Butter", "REWE", 259, 199, 30, 6)]


def test_identical_earlier_prices_still_let_a_change_show():
    z, usual = insights.robust_z(129, [99] * 5)
    assert usual == 99 and z > insights.Z
    assert abs(insights.robust_z(100, [99] * 5)[0]) < insights.Z


def test_a_likely_duplicate_receipt(home):
    _, con = home
    pid = product(con, "Brot")
    first = bought(con, pid, "REWE", days_ago(3), 2340, photo="a" * 64)
    second = bought(con, pid, "rewe", days_ago(2), 2340, photo="b" * 64)
    bought(con, pid, "REWE", days_ago(3), 2341, photo="c" * 64)  # another total
    bought(con, pid, "LIDL", days_ago(3), 2340, photo="d" * 64)  # another shop
    bought(con, pid, "REWE", days_ago(10), 2340, photo="e" * 64)  # a week apart
    bought(con, pid, "EDEKA", days_ago(3), 999, photo="f" * 64)
    bought(con, pid, "EDEKA", days_ago(3), 999, photo="f" * 64)  # the very same photo: the app already says so when scanning
    con.commit()
    found = insights.duplicates(con, TODAY)
    assert [(f["first_id"], f["second_id"], f["cents"]) for f in found] == [(first, second, 2340)]


def test_a_corrected_receipt_is_not_a_duplicate(home):
    _, con = home
    pid = product(con, "Brot")
    first = bought(con, pid, "REWE", days_ago(3), 500)
    second = bought(con, pid, "REWE", days_ago(3), 500)
    con.execute("UPDATE receipts SET replaces = ? WHERE id = ?", (first, second))
    con.commit()
    assert insights.duplicates(con, TODAY) == []


def test_shelf_life_is_learned_and_prefills_the_expiry_date(home):
    _, con = home
    milk, eggs = product(con, "Milch"), product(con, "Eier")
    for n, keeps in enumerate([8, 10, 9]):
        bought(con, milk, "REWE", days_ago(90 - n * 20), 99, expires=(TODAY - timedelta(days=90 - n * 20 - keeps)).isoformat())
    bought(con, eggs, "REWE", days_ago(30), 249, expires=days_ago(2))  # only one earlier pack: no guess
    con.commit()
    lives = insights.shelf_life(con)
    assert lives[milk] == {"product_id": milk, "product": "Milch", "days": 9, "from": 3} and eggs not in lives
    draft = {"date": "2026-11-20", "lines": [{"name": "Milch", "known": True, "price_cents": 99, "expires_on": None},
                                             {"name": "Milch", "known": True, "price_cents": 99, "expires_on": "2026-11-23"},
                                             {"name": "Eier", "known": True, "price_cents": 249, "expires_on": None}]}
    insights.prefill_expiry(con, draft)
    assert [(x["expires_on"], x.get("expiry_guess")) for x in draft["lines"]] == [
        ("2026-11-29", {"days": 9, "from": 3}), ("2026-11-23", None), (None, None)]


def test_products_often_thrown_away(home):
    _, con = home
    yoghurt, bread = product(con, "Joghurt"), product(con, "Brot")
    at = lambda n: f"{days_ago(n)}T12:00:00"  # noqa: E731
    con.executemany("INSERT INTO stock_events (product_id, change, reason, at) VALUES (?, ?, ?, ?)", [
        (yoghurt, 8, "bought", at(100)), (yoghurt, -2, "thrown", at(60)), (yoghurt, -1, "thrown", at(5)), (yoghurt, -5, "used", at(30)),
        (bread, 10, "bought", at(100)), (bread, -1, "thrown", at(50)), (bread, -9, "used", at(20)),
        (bread, -1, "thrown", at(400))])  # long ago: doesn't count
    con.commit()
    found = insights.often_thrown(con, TODAY)
    assert [(f["product"], f["thrown"], f["bought"], f["times"], f["percent"]) for f in found] == [("Joghurt", 3, 8, 2, 38)]


def test_too_little_data_raises_no_alarm(home):
    _, con = home
    pid = product(con, "Butter")
    bought(con, pid, "REWE", days_ago(3), 199)
    con.execute("INSERT INTO stock_events (product_id, change, reason, at) VALUES (?, 1, 'bought', ?), (?, -1, 'thrown', ?)",
                (pid, days_ago(10), pid, days_ago(5)))
    con.commit()
    assert insights.findings(con, TODAY) == {"items": [], "new": 0} and insights.shelf_life(con) == {}


def test_findings_can_be_dismissed_and_home_counts_the_new_ones(home):
    c, con = home
    pid = product(con, "Brot")
    today = date.today()
    for n in range(2):
        bought(con, pid, "REWE", (today - timedelta(days=1)).isoformat(), 777, photo=str(n) * 64)
    con.commit()
    out = c.get("/api/insights").json()
    assert [f["kind"] for f in out["items"]] == ["duplicate"] and out["new"] == 1 and out["items"][0]["new"]
    assert c.get("/api/home").json()["standing_out"] == 1
    assert c.post("/api/insights/dismiss", json={"key": out["items"][0]["key"]}).json() == {"ok": True}
    assert c.get("/api/insights").json() == {"items": [], "new": 0} and c.get("/api/home").json()["standing_out"] == 0


def test_a_scan_prefills_the_expiry_of_a_known_product(client):
    c, folder = client
    con = db.connect(folder / "household.db")
    pid = product(con, "Vollmilch")
    con.execute("INSERT INTO aliases (raw_name, product_id) VALUES ('BIO VOLLM 1,5%', ?)", (pid,))
    for n in range(3):
        bought(con, pid, "REWE", days_ago(60 - n * 10), 129, expires=(TODAY - timedelta(days=60 - n * 10 - 7)).isoformat())
    con.commit()
    con.close()
    milk = next(x for x in scan(c)["lines"] if x["name"] == "Vollmilch")
    assert milk["expiry_guess"] == {"days": 7, "from": 3} and milk["expires_on"] == "2026-10-21"  # the receipt's date + 7
    assert c.get("/api/insights/shelf-life").json() == [{"product_id": pid, "product": "Vollmilch", "days": 7, "from": 3}]
