# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for household/stock.py, the stock logic lifted out of its request handlers.

The routes are covered by test_stock.py and go on being. These call the functions
directly, which the old code made impossible: everything lived inside the handlers.
"""
from shared import *  # noqa: F403

from household import db, stock


def a_database(folder):
    path = folder / "household.db"
    db.create(path)
    return db.connect(path)


def a_product(c, name="Milch", category="food", **more):
    columns = {"name": name, "category": category, "created_at": db.now(), **more}
    keys = sorted(columns)
    c.execute(f"INSERT INTO products ({', '.join(keys)}) VALUES ({', '.join('?' * len(keys))})",
              [columns[k] for k in keys])
    return c.execute("SELECT id FROM products WHERE name = ?", (name,)).fetchone()["id"]


def test_only_in_stock_is_a_yes_or_no_not_a_piece_of_sql(tmp_path):
    """The old code took the HAVING clause from its caller. Now nobody can reach in."""
    c = a_database(tmp_path)
    used_up = a_product(c, "Butter")
    left = a_product(c, "Milch")
    stock.used(c, used_up, 1, "corrected", None, db.now())
    stock.used(c, used_up, -1, "used", None, db.now())
    stock.used(c, left, 2, "corrected", None, db.now())

    assert [p["name"] for p in stock.listed(c, True, True)] == ["Milch"]
    assert [p["name"] for p in stock.listed(c, False, True)] == ["Butter", "Milch"]


def test_a_child_is_shown_no_money(tmp_path):
    c = a_database(tmp_path)
    pid = a_product(c)
    stock.used(c, pid, 1, "corrected", None, db.now())
    c.execute("INSERT INTO additions (product_id, category, quantity, price_cents, at) VALUES (?, 'food', 1, 199, ?)",
              (pid, db.now()))

    grown_up = stock.listed(c, True, True)[0]
    child = stock.listed(c, True, False)[0]
    assert grown_up["last_price_cents"] == 199
    for money in ("last_price_cents", "added_price_cents", "added_is_estimate", "price_is_estimate"):
        assert money not in child
    assert child["quantity"] == 1 and child["name"] == "Milch"


def test_a_price_taken_from_an_addition_is_marked_an_estimate(tmp_path):
    c = a_database(tmp_path)
    pid = a_product(c)
    stock.used(c, pid, 1, "corrected", None, db.now())
    c.execute("INSERT INTO additions (product_id, category, quantity, estimated_cents, at) VALUES (?, 'food', 1, 250, ?)",
              (pid, db.now()))

    item = stock.listed(c, True, True)[0]
    assert item["last_price_cents"] == 250 and item["price_is_estimate"] is True


def test_what_a_person_set_on_the_product_beats_the_receipt(tmp_path):
    c = a_database(tmp_path)
    set_by_hand = a_product(c, "Mehl", pack_amount=1000, pack_unit="g")
    # It also has a newer pack from the form: what the person set still wins, and
    # `last_pack` says nothing rather than overriding it.
    c.execute("INSERT INTO additions (product_id, category, quantity, pack_amount, pack_unit, at) "
              "VALUES (?, 'dry', 1, 250, 'g', ?)", (set_by_hand, db.now()))
    assert stock.last_pack(c, c.execute("SELECT * FROM products WHERE id = ?", (set_by_hand,)).fetchone()) == {}

    from_the_form = a_product(c, "Zucker")
    c.execute("INSERT INTO additions (product_id, category, quantity, pack_amount, pack_unit, at) "
              "VALUES (?, 'food', 1, 500, 'g', ?)", (from_the_form, db.now()))
    row = c.execute("SELECT * FROM products WHERE id = ?", (from_the_form,)).fetchone()
    assert stock.last_pack(c, row) == {"pack_amount": 500, "pack_unit": "g"}


def test_a_product_we_do_not_have_is_said_to_be_missing(tmp_path):
    c = a_database(tmp_path)
    pid = a_product(c)
    assert stock.exists(c, pid) is True
    assert stock.exists(c, pid + 999) is False


def test_using_writes_an_event_and_never_edits_one(tmp_path):
    c = a_database(tmp_path)
    pid = a_product(c)
    stock.used(c, pid, 2, "corrected", None, db.now())
    stock.used(c, pid, -1, "used", None, db.now())
    events = c.execute("SELECT change, reason FROM stock_events WHERE product_id = ? ORDER BY id", (pid,)).fetchall()
    assert [(e["change"], e["reason"]) for e in events] == [(2, "corrected"), (-1, "used")]


def test_quality_counts_nothing_without_falling_over(tmp_path):
    c = a_database(tmp_path)
    answer = stock.quality(c)
    assert answer["reads"] == 0 and answer["line_accuracy"] is None
    assert answer["checks"]["products_in_other"] == 0
    a_product(c, "Rätsel", category="other")
    assert stock.quality(c)["checks"]["products_in_other"] == 1


def test_line_accuracy_is_the_share_left_untouched_rounded_to_three(tmp_path):
    c = a_database(tmp_path)
    # 5 of 7 lines came back from the model unchanged: 0.714285... reads as 0.714.
    c.execute("INSERT INTO extractions (status, model, prompt_version, seconds, photo_sha256, raw, lines_found, "
              "adds_up, lines_unchanged, lines_edited, lines_added, lines_removed, created_at) "
              "VALUES ('confirmed', 'a-model', 1, 2.5, 'x', '{}', 7, 1, 5, 1, 1, 0, ?)", (db.now(),))
    answer = stock.quality(c)
    assert answer["line_accuracy"] == 0.714
    assert answer["reads"] == 1 and answer["confirmed"] == 1
