# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for names, split from the old test_app.py (R3)."""
from shared import *  # noqa: F403


def test_a_person_corrects_a_name_and_it_stays(named):
    named.post("/api/shopping", json={"name": "water", "quantity": 1})
    named.post("/api/names/fill")
    nid = named.get("/api/names").json()[0]["id"]
    assert named.put(f"/api/names/{nid}", json={"en": "still water", "de": "stilles Wasser"}).status_code == 200
    assert named.put(f"/api/names/{nid}", json={"en": " ", "de": "x"}).status_code == 422
    row = named.get("/api/names").json()[0]
    assert (row["en"], row["source"]) == ("still water", "person")


def test_the_original_name_stays_word_for_word():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(db.MIGRATIONS[9] + "CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT, updated_at TEXT); CREATE TABLE child_checks (name_en TEXT, name_de TEXT);")
    names.remember(conn, "BIO VOLLM 1,5%", {"language": "de", "en": "organic whole milk 1.5%", "de": "Bio-Vollmilch 1,5%"}, "m")
    names.remember(conn, "Bread", {"language": "de", "en": "bread", "de": "Brot"}, "m")  # the model mislabelled the language
    assert names.remember(conn, "Salt", {"language": "en", "en": "", "de": "Salz"}, "m") is False
    names.remember(conn, "butter", {"language": "en", "en": "butter", "de": "Butter"}, "m")
    assert tuple(conn.execute("SELECT en, de FROM names WHERE en = 'butter'").fetchone()) == ("butter", "Butter")
    assert [(r["en"], r["de"]) for r in conn.execute("SELECT * FROM names ORDER BY id")] == [("organic whole milk 1.5%", "BIO VOLLM 1,5%"), ("Bread", "Brot"), ("butter", "Butter")]
    assert names.shown(conn, "BIO VOLLM 1,5%", "en") == "organic whole milk 1.5%"
    assert names.shown(conn, "Bread", "de") == "Brot" and names.shown(conn, "Bread", "en") == "Bread"
    assert names.shown(conn, "unknown", "de") == "unknown"


def test_changing_a_translated_name_keeps_what_is_stored(named):
    c = named
    item = added(c)
    c.post("/api/names/fill")
    assert c.get("/api/names").json()[0]["en"] == "milk"
    c.patch(f"/api/stock/{item['id']}", json={"name": "whole milk", "language": "en"})
    row = c.get("/api/names").json()[0]
    assert (row["en"], row["de"], row["source"]) == ("whole milk", "Milch", "person")
    assert c.get("/api/stock").json()[0]["name"] == "Milch"
    c.patch(f"/api/stock/{item['id']}", json={"name": "Vollmilch", "language": "de"})
    assert c.get("/api/stock").json()[0]["name"] == "Vollmilch" and c.get("/api/names").json() == []


def test_both_spellings_can_be_set_on_a_stock_item(named):
    c = named
    item = added(c, name="Samn Haiwani")
    assert c.patch(f"/api/stock/{item['id']}", json={"other_name": "Butterschmalz", "language": "en"}).status_code == 200
    row = c.get("/api/names").json()[0]
    assert (row["en"], row["de"], row["source"]) == ("Samn Haiwani", "Butterschmalz", "person")
    c.patch(f"/api/stock/{item['id']}", json={"other_name": "Ghee", "language": "en"})
    assert c.get("/api/names").json()[0]["de"] == "Ghee"
    assert c.post("/api/names/fill").json() == {"filled": 0}  # a person's spelling is never replaced
    assert c.get("/api/names").json()[0]["de"] == "Ghee"


def test_correcting_the_stored_spelling_renames_the_product(named, monkeypatch):
    c = named
    monkeypatch.setitem(Translating.words, "Oliven Stalkini", ("de", "Olive Salkini", "Oliven Stalkini"))
    item = added(c, name="Oliven Stalkini")
    c.post("/api/shopping", json={"name": "Oliven Stalkini", "quantity": 1})
    c.post("/api/names/fill")
    assert c.patch(f"/api/stock/{item['id']}", json={"other_name": "Oliven Salkini", "language": "en"}).status_code == 200
    assert [s["name"] for s in c.get("/api/stock").json()] == ["Oliven Salkini"]
    assert c.get("/api/shopping").json()["items"][0]["name"] == "Oliven Salkini"
    rows = c.get("/api/names").json()
    assert [(r["en"], r["de"], r["used"]) for r in rows] == [("Olive Salkini", "Oliven Salkini", True)]
    assert c.post("/api/names/fill").json() == {"filled": 0}  # no second row appears for the old spelling


def test_a_leftover_entry_doesnt_block_a_correction():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(db.MIGRATIONS[9] + "CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT COLLATE NOCASE); "
                       "CREATE TABLE shopping_items (name TEXT, status TEXT); INSERT INTO products (name) VALUES ('Oliven Stalkini');"
                       "INSERT INTO names (en, de, source, updated_at) VALUES ('Olive Salkini', 'Oliven Salkini', 'person', 'x'), "
                       "('Olive Salkini', 'Oliven Stalkini', 'person', 'x');")
    row = conn.execute("SELECT * FROM names WHERE de = 'Oliven Stalkini'").fetchone()
    names.change(conn, row, "Olive Salkini", "Oliven Salkini", "y")
    assert [tuple(r) for r in conn.execute("SELECT en, de FROM names")] == [("Olive Salkini", "Oliven Salkini")]
    assert conn.execute("SELECT name FROM products").fetchone()[0] == "Oliven Salkini"


def test_the_names_screen_renames_too_and_refuses_a_clash(named):
    c = named
    item = added(c)
    added(c, name="Butter")
    c.post("/api/names/fill")
    rows = {r["de"]: r for r in c.get("/api/names").json()}
    assert c.put(f"/api/names/{rows['Milch']['id']}", json={"en": "milk", "de": "Vollmilch"}).status_code == 200
    assert "Vollmilch" in [s["name"] for s in c.get("/api/stock").json()]
    r = c.put(f"/api/names/{rows['Milch']['id']}", json={"en": "milk", "de": "Butter"})
    assert (r.status_code, r.json()["detail"]) == (409, "name_taken")
    assert c.put("/api/names/999", json={"en": "a", "de": "b"}).status_code == 404


def test_a_name_entry_can_be_removed(named):
    c = named
    added(c)
    c.post("/api/names/fill")
    nid = c.get("/api/names").json()[0]["id"]
    assert c.delete(f"/api/names/{nid}").status_code == 200
    assert c.get("/api/names").json() == [] and c.get("/api/stock").json()[0]["name"] == "Milch"
    assert c.post("/api/names/fill").json() == {"filled": 1}  # still in use, so it's translated again
    assert c.delete("/api/names/999").status_code == 404


def test_both_names_written_are_kept_and_never_translated(tmp_path):
    c = TestClient(create_app(tmp_path, NoTranslating()))
    body = {"name": "Jamal Oliven", "other_name": "Jamal Olives", "language": "de", "quantity": 1, "category": "food"}
    assert c.post("/api/additions", json=body).status_code == 201
    row = c.get("/api/names").json()[0]
    assert (row["en"], row["de"], row["source"]) == ("Jamal Olives", "Jamal Oliven", "person")
    assert c.post("/api/names/fill").json() == {"filled": 0}


def test_a_name_shows_with_its_row_spelling():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(db.MIGRATIONS[9] + "CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT, updated_at TEXT); CREATE TABLE child_checks (name_en TEXT, name_de TEXT);")
    conn.execute("INSERT INTO names (en, de, source, updated_at) VALUES ('Bread', 'Brot', 'model', 'x')")
    assert names.shown(conn, "brot", "de") == "Brot" and names.shown(conn, "brot", "en") == "Bread"


def test_a_name_gets_a_suggestion_on_request_and_can_be_asked_again(tmp_path):
    class Suggesting(Translating):
        words = {"Zwiebeln": ("de", "onions", "Zwiebeln"), "Zwieblen": ("de", "Zwieblen", "Zwieblen"), "Fool": ("en", "Fool", "Fool"),
                 "Hummus": ("de", "Hummus", "Hummus")}
        asked: list = []

        def suggest_name(self, en, de, avoid=(), again=False):
            self.asked = self.asked + [(en, de, list(avoid))]
            if en == "onion":
                return {"en": "onions", "de": "Zwiebeln"}
            if en == "Fool":
                return {"en": "Ful beans", "de": "Ful-Bohnen"} if "Ful beans|Ful-Bohnen" not in avoid else {"en": "Fava beans", "de": "Saubohnen"}
            return {"en": en, "de": de}
    reader = Suggesting()
    c = TestClient(create_app(tmp_path, reader))
    for name in ("Zwiebeln", "Zwieblen", "Fool", "Hummus"):
        c.post("/api/shopping", json={"name": name, "quantity": 1})
    c.post("/api/names/fill")
    rows = {r["de"]: r for r in c.get("/api/names").json()}
    assert rows["Zwieblen"]["same"] and rows["Hummus"]["same"] and not rows["Zwiebeln"]["same"]
    ask_ = lambda name, avoid=(), **now: c.post(f"/api/names/{rows[name]['id']}/suggest", json={"avoid": list(avoid)} | now).json()  # noqa: E731
    # A near twin among the saved names comes first, with no model; turned down, the AI is asked.
    assert ask_("Zwieblen") == {"en": "onions", "de": "Zwiebeln", "by": "name"} and reader.asked == []
    assert ask_("Zwieblen", ["onions|Zwiebeln"]) == {"en": "Zwieblen", "de": "Zwieblen", "fine": True} and reader.asked == [("Zwieblen", "Zwieblen", ["onions|Zwiebeln"])]
    # The AI's suggestion, and a different one when the first is turned down. Nothing is stored or changed.
    assert ask_("Fool") == {"en": "Ful beans", "de": "Ful-Bohnen", "by": "ai"}
    assert ask_("Fool", ["Ful beans|Ful-Bohnen"]) == {"en": "Fava beans", "de": "Saubohnen", "by": "ai"}
    assert ask_("Fool") == {"en": "Ful beans", "de": "Ful-Bohnen", "by": "ai"}  # asked afresh, it comes again
    assert ask_("Hummus") == {"en": "Hummus", "de": "Hummus", "fine": True}  # really the same in both: it says so
    # What is in the boxes now is translated, saved or not: "onion" typed over "Zwieblen".
    assert ask_("Zwieblen", en="onion", de="Zwieblen", again=True) == {"en": "onions", "de": "Zwiebeln", "by": "ai"}
    assert {r["de"] for r in c.get("/api/names").json()} == {"Zwiebeln", "Zwieblen", "Fool", "Hummus"}
    assert c.post("/api/names/999/suggest", json={}).status_code == 404
    # Taking it is the normal correction.
    assert c.put(f"/api/names/{rows['Fool']['id']}", json={"en": "Ful beans", "de": "Ful-Bohnen"}).status_code == 200
    assert not next(r for r in c.get("/api/names").json() if r["id"] == rows["Fool"]["id"])["same"]


def test_ai_name_suggestions_skip_cosmetic_changes_and_printed_codes():
    row = {"en": "A.Brot", "de": "A.Brot"}
    assert names.differs(row, {"en": "A. Brot", "de": "a. brot"}) is None  # spaces and capitals only
    code = {"en": "Isana NFB", "de": "ISANA NFB PFINGSTR"}
    assert names.differs(code, {"en": "Isana NFB", "de": "ISANA NFB PFINGSTSENDFILLER"}) is None  # a guess at a receipt's short form
    assert names.differs({"en": "Tomatn", "de": "Tomatn"}, {"en": "tomato", "de": "Tomate"}) == {"en": "tomato", "de": "Tomate"}
    assert names.differs({"en": "Olive Oil", "de": "Olivenol"}, {"en": "Olive Oil", "de": "Olivenöl"}) == {"en": "Olive Oil", "de": "Olivenöl"}
    # Shortened names and lost sizes are no fix: what the model gave on the real names.
    assert names.differs({"en": "Basmati Rice", "de": "Basmatireis"}, {"en": "Rice", "de": "Reis"}) is None
    assert names.differs({"en": "27er Original coal", "de": "27er Orginal kohle"}, {"en": "Original", "de": "Orginal"}) is None
    assert names.differs({"en": "Grinding disc K400", "de": "SCHLEIF- BOGEN K400"}, {"en": "Grinding disc", "de": "Schleifscheibe"}) is None
    assert names.differs({"en": "Samn Haiwani", "de": "Samn Haiwani"}, {"en": "Samnan", "de": "Samnan"}) is None
    assert names.differs({"en": "27er Original coal", "de": "27er Orginal kohle"}, {"en": "27er Original coal", "de": "27er Original Kohle"}) == \
        {"en": "27er Original coal", "de": "27er Original Kohle"}
    assert names.differs({"en": "Zwieblen", "de": "Zwieblen"}, {"en": "onion", "de": "Zwiebeln"}) == {"en": "onion", "de": "Zwiebeln"}


def test_a_corrected_name_is_all_or_nothing(client):
    c, folder = client
    c.post("/api/additions", json={"name": "Milch", "quantity": 1, "category": "food", "other_name": "Milk", "language": "de"})
    row = c.get("/api/names").json()[0]
    assert (row["en"], row["de"]) == ("Milk", "Milch")
    all_or_nothing(folder, "UPDATE ON products", "1", lambda: c.put(f"/api/names/{row['id']}", json={"en": "Milk", "de": "Vollmilch"}))


def test_a_receipt_text_counts_as_used_and_shows_its_product(client):
    """Stock translation (Hadi, 10 Dec 2026): a name made from a receipt's own text, such as SULANINEN, is used even
    though no product is stored under it; it reaches its product, and each product lists how it was printed."""
    c, folder = client
    confirm(c, scan(c))
    conn = db.connect(folder / "household.db")
    printed, product = conn.execute("SELECT u.raw_name, p.name FROM purchases u JOIN products p ON p.id = u.product_id ORDER BY u.id").fetchone()
    at = db.now()
    conn.execute("INSERT INTO names (en, de, source, updated_at) VALUES ('Organic milk', ?, 'model', ?)", (printed, at))
    conn.execute("INSERT INTO names (en, de, source, updated_at) VALUES ('Spare', 'Übrig', 'model', ?)", (at,))
    conn.execute("INSERT INTO names (en, de, source, updated_at) VALUES ('Shopping', ?, 'model', ?)", (product, at))
    conn.commit()
    got = {r["en"]: r for r in c.get("/api/names").json()}
    links = c.get("/api/names/links").json()
    assert got["Organic milk"]["used"] and not got["Spare"]["used"]
    receipt_row = links[str(got["Organic milk"]["id"])]
    assert receipt_row["used"] and receipt_row["products"] == [product] and printed in receipt_row["printed"]
    assert links[str(got["Shopping"]["id"])]["printed"] == receipt_row["printed"]  # the product's own name shows the same texts
    assert links[str(got["Spare"]["id"])] == {"products": [], "printed": [], "used": False}


def test_a_receipt_text_is_corrected_on_stock_translation(client):
    """Stock translation (Hadi, 11 Dec 2026): a misread receipt text is corrected in place. The receipt line keeps what
    was read (append-only), the page shows the correction, either spelling matches the product, and a text that is
    another product's is refused."""
    c, folder = client
    confirm(c, scan(c))
    conn = db.connect(folder / "household.db")
    printed, pid, product = conn.execute("SELECT u.raw_name, p.id, p.name FROM purchases u JOIN products p ON p.id = u.product_id ORDER BY u.id").fetchone()
    other = conn.execute("SELECT raw_name FROM aliases WHERE product_id <> ? LIMIT 1", (pid,)).fetchone()
    at = db.now()
    conn.execute("INSERT INTO names (en, de, source, updated_at) VALUES ('Shopping', ?, 'model', ?)", (product, at))
    conn.commit()
    nid = str(next(r["id"] for r in c.get("/api/names").json() if r["en"] == "Shopping"))
    assert c.put("/api/names/printed", json={"old": printed, "new": "FIXED TEXT"}).status_code == 200
    shown = c.get("/api/names/links").json()[nid]["printed"]
    assert "FIXED TEXT" in shown and printed not in shown
    assert conn.execute("SELECT raw_name FROM purchases WHERE product_id = ? ORDER BY id", (pid,)).fetchone()[0] == printed  # the line keeps what was read
    assert {r[0] for r in conn.execute("SELECT raw_name FROM aliases WHERE product_id = ?", (pid,))} >= {"FIXED TEXT"}
    # correcting the correction moves the misreading along; going back to the read text drops the fix
    assert c.put("/api/names/printed", json={"old": "FIXED TEXT", "new": "FIXED AGAIN"}).status_code == 200
    assert conn.execute("SELECT fixed FROM text_fixes WHERE raw_name = ?", (printed,)).fetchone()[0] == "FIXED AGAIN"
    assert "FIXED TEXT" not in c.get("/api/names/links").json()[nid]["printed"]  # the in-between text is gone, not left as a receipt text
    assert c.put("/api/names/printed", json={"old": "FIXED AGAIN", "new": printed}).status_code == 200
    assert conn.execute("SELECT COUNT(*) FROM text_fixes WHERE raw_name = ?", (printed,)).fetchone()[0] == 0
    assert printed in c.get("/api/names/links").json()[nid]["printed"]
    if other:
        assert c.put("/api/names/printed", json={"old": printed, "new": other[0]}).json()["detail"] == "text_taken"
    assert c.put("/api/names/printed", json={"old": "NEVER PRINTED", "new": "X"}).status_code == 404
    assert c.put("/api/names/printed", json={"old": " ", "new": "X"}).status_code == 422
