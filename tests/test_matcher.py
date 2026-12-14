# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""ML1 and ML2: the product matcher and category guesser learned from the family's confirmed receipts."""
import time

import pytest
from shared import *  # noqa: F403

from household import receipts
from household.learn import matcher


@pytest.fixture
def home(client):
    c, folder = client
    con = db.connect(folder / "household.db")
    matcher._cache.clear()
    yield c, con
    con.close()


def product(con, name, category="food"):
    row = con.execute("SELECT id FROM products WHERE name = ?", (name,)).fetchone()
    return row[0] if row else con.execute("INSERT INTO products (name, category, created_at) VALUES (?, ?, '2026-01-01')", (name, category)).lastrowid


def saved(con, store, day, lines):
    """A confirmed receipt: (printed name, product, category) per line."""
    rid = con.execute("INSERT INTO receipts (store, purchased_on, total_cents, lines_cents, created_at) VALUES (?, ?, 100, 100, ?)",
                      (store, day, f"{day}T10:00:00")).lastrowid
    for raw, name, category in lines:
        con.execute("INSERT INTO purchases (receipt_id, product_id, raw_name, category, quantity, price_cents) VALUES (?, ?, ?, ?, 1, 100)",
                    (rid, product(con, name, category), raw, category))


def history(con):
    for n in range(6):
        saved(con, "REWE Markt", f"2026-0{n + 1}-10", [("BIO VOLLM 1,5%", "Bio-Vollmilch", "food"), ("ZAHNCR. SENSITIV", "Zahncreme", "hygiene")])
        saved(con, "LIDL", f"2026-0{n + 1}-12", [("H-MILCH 3,5% 1L", "H-Milch", "food"), ("SPUELMITTEL ZITRO", "Spülmittel", "household")])
    con.commit()


def test_a_line_printed_a_little_differently_is_matched_with_its_reason(home):
    _, con = home
    history(con)
    best = matcher.model(con).best("BIO VOLLM. 1,5% 1L", "REWE City")
    assert (best["product"], best["category"], best["why_count"], best["why_store"]) == ("Bio-Vollmilch", "food", 6, "REWE Markt")
    other = matcher.model(con).best("BIO VOLLM 1,5%", "Kaufland")  # a shop it hasn't seen: by the letters alone
    assert other["product"] == "Bio-Vollmilch" and other["why_store"] is None


def test_below_the_threshold_or_between_two_products_nothing_is_suggested(home):
    _, con = home
    history(con)
    assert matcher.model(con).best("KAFFEE GEMAHLEN", "REWE") is None
    saved(con, "REWE", "2026-07-01", [("MILCH 1L", "Vollmilch", "food")])
    saved(con, "REWE", "2026-07-02", [("MILCH 1L", "Hafermilch", "drinks")])  # the same print, two products: not sure
    con.commit()
    assert matcher.model(con).best("MILCH 1L", "REWE") is None


def test_it_retrains_after_a_saved_receipt_in_milliseconds(home):
    _, con = home
    history(con)
    first = matcher.model(con)
    assert matcher.model(con) is first  # nothing new: the same model
    saved(con, "EDEKA", "2026-08-01", [("KAFFEE GEMAHLEN", "Kaffee", "food")])
    con.commit()
    assert matcher.model(con) is not first and matcher.model(con).best("KAFFEE GEMAHL.", "EDEKA")["product"] == "Kaffee"
    many = [{"raw": f"PRODUKT {n} {n % 7}X", "store": "REWE", "shop": "rewe", "product_id": n, "product": f"P{n}", "category": "food", "on": "2026-01-01"}
            for n in range(2000)]
    started = time.monotonic()
    matcher.Matcher(many)
    assert time.monotonic() - started < 2


def test_the_test_on_the_familys_own_history(home):
    c, con = home
    assert matcher.evaluate(con, lambda *a: None) == {"enough": False, "reason": "too_few", "lines": 0}
    for n in range(12):
        day = f"2026-{n // 4 + 1:02d}-{n % 4 * 7 + 1:02d}"
        saved(con, "REWE", day, [("BIO VOLLM 1,5%" if n % 2 else "BIO VOLLMILCH 1,5", "Bio-Vollmilch", "food"),
                                 ("ZAHNCR. SENSITIV" if n % 3 else "ZAHNCREME SENS.", "Zahncreme", "hygiene")])
    con.commit()
    result = matcher.evaluate(con, lambda raw, store, older: None)  # a "today" that never matches
    assert result["enough"] and result["tested"] == 5 and result["matcher"]["right"] >= 4 and result["matcher_wins"]
    shown = c.get("/api/learn").json()
    assert shown["on"] == {"matcher": False, "categories": False} and shown["test"]["enough"]
    assert result["shared"] == 5, "every test line is a product the older ones taught, so the test was real"


def test_a_test_whose_newest_lines_share_no_product_is_refused_instead_of_scored(home):
    """M-6: 25 lines is enough to split, but if the newest 20% are all products the older 80% never held, neither
    helper can answer and three zeros would read as a fair loss. It has to say there was no test."""
    c, con = home
    for n in range(20):                                             # the older 80%: one product, bought again and again
        saved(con, "REWE", f"2026-01-{n + 1:02d}", [("BIO VOLLM 1,5%", "Bio-Vollmilch", "food")])
    for n in range(5):                                              # the newest 20%: five products never seen before
        saved(con, "REWE", f"2026-03-{n + 1:02d}", [(f"NEUHEIT {n} XYZ", f"Neuheit {n}", "food")])
    con.commit()

    result = matcher.evaluate(con, lambda raw, store, older: None)
    assert result == {"enough": False, "reason": "no_shared_products", "lines": 25, "tested": 5, "shared": 0}
    assert "matcher" not in result and "matcher_wins" not in result, "no score may be shown for a test that never ran"
    assert c.get("/api/learn").json()["test"]["reason"] == "no_shared_products"

    # The guard is the overlap, not the count: one repeat among the newest lines is a real test again.
    saved(con, "REWE", "2026-03-20", [("BIO VOLLM. 1,5", "Bio-Vollmilch", "food")])
    con.commit()
    again = matcher.evaluate(con, lambda raw, store, older: None)
    assert again["enough"] and again["shared"] == 1 and "matcher_wins" in again


def test_switched_on_the_scan_suggests_the_learned_product(home):
    c, con = home
    history(con)
    admin = c.post("/api/people", json={"name": "Hanna", "language": "de"}).json()["id"]
    assert c.put("/api/learn", json={"by": admin, "matcher": True}).json()["on"] == {"matcher": True, "categories": False}
    milk = next(x for x in scan(c)["lines"] if x["raw_name"] == "BIO VOLLM 1,5%")
    assert milk["learned"] == {"product": "Bio-Vollmilch", "count": 6, "store": "REWE Markt"}
    assert milk["similar"][0]["name"] == "Bio-Vollmilch"
    c.put("/api/learn", json={"by": admin, "matcher": False})
    assert "learned" not in next(x for x in scan(c)["lines"] if x["raw_name"] == "BIO VOLLM 1,5%")
    lena = c.post("/api/people", json={"name": "Lena", "language": "de"}).json()["id"]
    assert c.put("/api/learn", json={"by": lena, "matcher": True}).json()["detail"] == "admin_only"


class CountingReader(receipts.Reader):
    """The real sorting step, with the AI replaced by a stand-in that counts its calls."""

    def __init__(self):
        super().__init__()
        self.asked = []

    def ask(self, schema, messages, longest=-1, temperature=0):
        self.asked.append(messages[-1]["content"])
        return {"lines": [{"number": 0, "category": "other"}]}


def test_categories_the_familys_receipts_settle_skip_the_ai():
    reader = CountingReader()
    draft = {"store": "REWE", "lines": [{"name": "BIO VOLLM 1,5%", "category": "other"}, {"name": "NEUES DING", "category": "other"}]}
    reader.know_category = lambda raw, store: "food" if "VOLLM" in raw else None
    reader.sort(draft)
    assert [x["category"] for x in draft["lines"]] == ["food", "other"] and reader.asked == ["0. NEUES DING"]
    assert draft["sorted"] == {"learned": 1, "ai": 1}
    every = {"store": "REWE", "lines": [{"name": "BIO VOLLM 1,5%", "category": "other"}]}
    reader.sort(every)
    assert len(reader.asked) == 1 and every["sorted"] == {"learned": 1, "ai": 0}  # no AI call at all


def test_the_learned_categories_follow_their_switch(tmp_path):
    matcher._cache.clear()
    reader = FakeReader()
    c = TestClient(create_app(tmp_path, reader))
    con = db.connect(tmp_path / "household.db")
    history(con)
    admin = c.post("/api/people", json={"name": "Hanna", "language": "de"}).json()["id"]
    assert reader.know_category("ZAHNCR. SENSITIV 75ML", "REWE") is None  # off: the AI sorts as before
    c.put("/api/learn", json={"by": admin, "categories": True})
    assert reader.know_category("ZAHNCR. SENSITIV 75ML", "REWE") == "hygiene"
    assert reader.know_category("GANZ NEUES PRODUKT", "REWE") is None
    con.close()
