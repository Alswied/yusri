# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The pack size of a product: "single pieces" stays (D14), a size put right once comes back on the next receipt (FN-20),
and a line taken off the shopping list by mistake comes back (UX-33)."""
from shared import *  # noqa: F403

from household import db, packs, pin, server


def add(c, name="Fladenbrot", **more):
    c.post("/api/additions", json={"name": name, "quantity": 1, "category": "food", "pack_amount": 5, "pack_unit": "piece", "price_cents": 149} | more)
    return next(p for p in c.get("/api/products").json() if p["name"] == name)


def pack(c, pid):
    p = next(p for p in c.get("/api/products").json() if p["id"] == pid)
    return p["pack_amount"], p["pack_unit"]


def test_single_pieces_stay_single_pieces(client):
    """Saved, read again, and bought once more from a receipt that prints a pack: the person's choice holds."""
    c, folder = client
    pid = add(c)["id"]
    assert pack(c, pid) == (5, "piece")
    assert c.patch(f"/api/stock/{pid}", json={"pack_amount": None, "pack_unit": ""}).status_code == 200
    assert pack(c, pid) == (None, None)
    conn = db.connect(folder / "household.db")
    conn.execute("INSERT INTO receipts (store, purchased_on, lines_cents, currency, created_at) VALUES ('Markt', '2026-12-01', 199, 'EUR', ?)", (db.now(),))
    conn.execute("INSERT INTO purchases (receipt_id, product_id, raw_name, category, quantity, price_cents, pack_amount, pack_unit) "
                 "VALUES (last_insert_rowid(), ?, 'FLADEN', 'food', 1, 199, 4, 'piece')", (pid,))
    conn.commit()
    assert pack(c, pid) == (None, None)
    assert c.get("/api/lookup", params={"name": "Fladenbrot"}).json()["product"]["pack_amount"] is None


def test_a_pack_said_later_is_the_newer_choice(client):
    c, _ = client
    pid = add(c)["id"]
    c.patch(f"/api/stock/{pid}", json={"pack_amount": None, "pack_unit": ""})
    c.patch(f"/api/stock/{pid}", json={"pack_amount": 6, "pack_unit": "piece"})
    c.patch(f"/api/stock/{pid}", json={"note": "warm"})
    assert pack(c, pid) == (6, "piece")
    c.patch(f"/api/stock/{pid}", json={"pack_amount": None, "pack_unit": ""})
    add(c, pack_amount=8)
    assert pack(c, pid) == (8, "piece")


def test_nobody_said_is_no_choice(client):
    """Another detail saved on a product with no pack at all: a pack printed on the next receipt still shows."""
    c, folder = client
    pid = add(c, pack_amount=None, pack_unit=None)["id"]
    c.patch(f"/api/stock/{pid}", json={"pack_amount": None, "pack_unit": "", "note": "x"})
    assert packs.singles(db.connect(folder / "household.db")) == set()
    add(c, pack_amount=3)
    assert pack(c, pid) == (3, "piece")


def test_the_choice_needs_no_newer_database(client):
    """An iPhone app refuses a backup with a newer database version, so the choice is a setting."""
    c, folder = client
    pid = add(c)["id"]
    c.patch(f"/api/stock/{pid}", json={"pack_amount": None, "pack_unit": ""})
    conn = db.connect(folder / "household.db")
    assert json.loads(conn.execute("SELECT value FROM settings WHERE key = 'single_pieces'").fetchone()[0]) == [pid]
    conn.execute("UPDATE settings SET value = 'broken' WHERE key = 'single_pieces'")
    assert packs.singles(conn) == set()


def test_a_pack_put_right_once_is_filled_in_on_the_next_receipt(client):
    c, folder = client
    pid = add(c, barcode="4262457090836")["id"]
    c.patch(f"/api/stock/{pid}", json={"pack_amount": 6, "pack_unit": "piece"})
    conn = db.connect(folder / "household.db")

    def line(**more):
        draft = {"lines": [{"raw_name": "FLADEN", "name": "FLADEN", "unit": None, "brand": None, "barcode": "4262457090836",
                            "category": "other", "pack_amount": None, "pack_unit": None} | more]}
        x = server.known_names(conn, draft)["lines"][0]
        return x["pack_amount"], x["pack_unit"]
    assert line() == (6, "piece")
    assert line(pack_amount=4, pack_unit="piece") == (4, "piece")  # what the receipt prints is not overwritten
    assert line(unit="kg") == (None, None)  # sold by weight: no pack
    c.patch(f"/api/stock/{pid}", json={"pack_amount": None, "pack_unit": ""})
    assert line() == (None, None)


def test_a_line_taken_off_by_mistake_comes_back(client):
    c, _ = client
    sid = c.post("/api/shopping", json={"name": "Reis", "quantity": 2, "note": "basmati"}).json()["id"]
    c.delete(f"/api/shopping/{sid}")
    assert c.post(f"/api/shopping/{sid}/restore").json() == {"id": sid}
    [item] = c.get("/api/shopping").json()["items"]
    assert (item["name"], item["quantity"], item["note"], item["status"]) == ("Reis", 2, "basmati", "open")
    assert c.post(f"/api/shopping/{sid}/restore").json() == {"id": sid}  # sent twice: nothing happens
    assert [i["quantity"] for i in c.get("/api/shopping").json()["items"]] == [2]
    assert c.post("/api/shopping/999/restore").status_code == 404
    c.delete(f"/api/shopping/{sid}")
    other = c.post("/api/shopping", json={"name": "Reis", "quantity": 1}).json()["id"]
    for _again in range(3):  # a double tap, or a retry on bad Wi-Fi: the amount is added once
        assert c.post(f"/api/shopping/{sid}/restore").json() == {"id": other}
    assert [i["quantity"] for i in c.get("/api/shopping").json()["items"]] == [3]


def test_only_who_may_take_a_line_off_may_bring_it_back():
    rules = dict(pin.PAGE_ROUTES["shopping"])
    fits = {level: any("POST" in methods and rx.fullmatch("/api/shopping/7/restore") for methods, rx in rules[level]) for level in rules}
    assert fits == {"see": False, "tick": False, "add": False, "all": True}


def draft(folder, **pack):
    """A receipt read and waiting, with one line for the flatbread."""
    conn = db.connect(folder / "household.db")
    line = {"raw_name": "FLADEN", "name": "Fladenbrot", "quantity": 1, "unit": None, "price_cents": 199, "category": "food", "brand": None,
            "barcode": None, "pack_amount": None, "pack_unit": None} | pack
    data = {"store": "Markt", "branch": None, "date": "2026-12-01", "total_cents": 199, "lines": [line]}
    did = conn.execute("INSERT INTO drafts (data, created_at) VALUES (?, ?)", (json.dumps(data), db.now())).lastrowid
    conn.commit()
    return did, {k: data[k] for k in ("store", "date", "total_cents")} | {"lines": [line]}


def single(c, folder):
    """A product known from a receipt that printed a pack, then said to be sold as single pieces."""
    did, body = draft(folder, pack_amount=5, pack_unit="piece")
    c.post(f"/api/drafts/{did}/confirm", json=body)
    pid = c.get("/api/products").json()[0]["id"]
    assert pack(c, pid) == (5, "piece")
    c.patch(f"/api/stock/{pid}", json={"pack_amount": None, "pack_unit": ""})
    assert pack(c, pid) == (None, None)
    return pid


def test_a_size_only_read_from_the_paper_leaves_the_choice_alone(client):
    c, folder = client
    pid = single(c, folder)
    did, body = draft(folder, pack_amount=4, pack_unit="piece")
    assert c.post(f"/api/drafts/{did}/confirm", json=body).status_code == 201
    assert pack(c, pid) == (None, None)


def test_a_size_typed_while_checking_a_receipt_is_the_newer_choice(client):
    c, folder = client
    pid = single(c, folder)
    did, body = draft(folder, pack_amount=4, pack_unit="piece")
    body["lines"][0] |= {"pack_amount": 6, "pack_unit": "piece"}
    assert c.post(f"/api/drafts/{did}/confirm", json=body).status_code == 201
    assert pack(c, pid) == (6, "piece")


def test_a_size_typed_while_correcting_a_receipt_is_the_newer_choice(client):
    c, folder = client
    pid = single(c, folder)
    did, body = draft(folder, pack_amount=4, pack_unit="piece")
    rid = c.post(f"/api/drafts/{did}/confirm", json=body).json()["id"]
    line = body["lines"][0] | {"purchase_id": c.get(f"/api/receipts/{rid}").json()["lines"][0]["id"]}
    rid = c.put(f"/api/receipts/{rid}", json=body | {"lines": [line | {"price_cents": 189}]}).json()["id"]
    assert pack(c, pid) == (None, None)  # only the price was corrected
    line["purchase_id"] = c.get(f"/api/receipts/{rid}").json()["lines"][0]["id"]
    assert c.put(f"/api/receipts/{rid}", json=body | {"lines": [line | {"pack_amount": 8}]}).status_code == 200
    assert pack(c, pid) == (8, "piece")
