# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for receipts, split from the old test_app.py (R3)."""
import base64
import tomllib

from shared import *  # noqa: F403


@pytest.mark.parametrize("printed, value", [("1,29 B", 129), ("-1,00", -100), ("1,00-", -100), ("1.234,56", 123456),
                                            ("13.20 €", 1320), ("7", 700), ("", None), ("B", None), (None, None)])
def test_prices_become_exact_cents(printed, value):
    assert receipts.cents(printed) == value


@pytest.mark.parametrize("printed, value", [("26.02.2025", "2025-02-26"), ("2025.02.19", "2025-02-19"), ("08.12.07 16:27", "2007-12-08"),
                                            ("2026-10-14", "2026-10-14"), ("sometime", None), (None, None)])
def test_dates_become_iso(printed, value):
    assert receipts.iso_date(printed) == value


def test_scan_makes_a_clean_draft(client):
    c, _ = client
    d = scan(c)
    assert d["store"] == "REWE" and d["date"] == "2026-10-14" and d["total_cents"] == 378
    assert [x["name"] for x in d["lines"]] == ["BIO VOLLM 1,5%", "Butter"]  # the subtotal is gone
    assert d["lines"][0]["price_cents"] == 129
    assert len(c.get("/api/drafts").json()) == 1


def test_the_photo_is_never_stored(client):
    c, folder = client
    d = scan(c)
    confirm(c, d)
    for file in pathlib.Path(folder).rglob("*"):
        if file.is_file():
            assert b"secret-photo-bytes" not in file.read_bytes(), file


def test_confirming_stores_extra_details_and_stock(client):
    c, _ = client
    d = scan(c)
    d["lines"][0] |= {"name": "Milk", "expires_on": "2026-10-30", "produced_on": "2026-10-01", "note": "the good one", "unit": "l"}
    assert confirm(c, d).status_code == 201
    assert c.get("/api/drafts").json() == []
    full = c.get("/api/receipts/1").json()
    assert full["lines_cents"] == 378 and full["purchased_on"] == "2026-10-14"
    milk = full["lines"][0]
    assert (milk["name"], milk["raw_name"], milk["expires_on"], milk["produced_on"], milk["note"]) == (
        "Milk", "BIO VOLLM 1,5%", "2026-10-30", "2026-10-01", "the good one")
    stock = {s["name"]: s for s in c.get("/api/stock").json()}
    assert stock["Milk"]["quantity"] == 1 and stock["Milk"]["expires_on"] == "2026-10-30"


def test_a_correction_is_remembered_next_time(client):
    c, _ = client
    d = scan(c)
    d["lines"][0] |= {"name": "Milk", "category": "drinks"}
    confirm(c, d)
    again = scan(c)["lines"][0]
    assert (again["name"], again["category"], again["known"]) == ("Milk", "drinks", True)


def test_nothing_is_saved_until_confirmed(client):
    c, _ = client
    d = scan(c)
    assert c.get("/api/stock").json() == [] and c.get("/api/receipts").json() == []
    assert c.delete(f"/api/drafts/{d['id']}").json() == {"ok": True}
    assert c.get("/api/drafts").json() == []


def test_a_draft_confirms_only_once(client):
    c, _ = client
    d = scan(c)
    assert confirm(c, d).status_code == 201
    assert confirm(c, d).status_code == 404
    assert len(c.get("/api/receipts").json()) == 1


@pytest.mark.parametrize("change", [{"expires_on": "2026-13-01"}, {"expires_on": "tomorrow"}, {"category": "  "}, {"category": "x" * 41},
                                    {"quantity": 0}, {"name": ""}])
def test_bad_values_are_refused_and_change_nothing(client, change):
    c, _ = client
    d = scan(c)
    d["lines"][0] |= change
    assert confirm(c, d).status_code == 422
    assert c.get("/api/receipts").json() == [] and len(c.get("/api/drafts").json()) == 1


def test_a_failure_part_way_saves_nothing(client, monkeypatch):
    c, folder = client
    d = scan(c)
    conn = db.connect(folder / "household.db")
    conn.execute("CREATE TRIGGER stop BEFORE INSERT ON stock_events WHEN NEW.product_id = 2 BEGIN SELECT RAISE(ABORT, 'x'); END")
    with pytest.raises(Exception):
        confirm(c, d)
    assert c.get("/api/receipts").json() == [] and c.get("/api/stock").json() == []
    assert len(c.get("/api/drafts").json()) == 1


def test_a_migration_first_saves_the_old_database(tmp_path):
    (tmp_path / "fresh").mkdir()
    assert db.create(tmp_path / "fresh" / "household.db") is None  # a fresh database has nothing to save
    assert not (tmp_path / "fresh" / "backups").exists()
    old = sqlite3.connect(tmp_path / "household.db")
    old.executescript("; ".join(db.MIGRATIONS[:24]) + f"; PRAGMA user_version = 24;")
    old.execute("INSERT INTO people (name, language, created_at) VALUES ('Hanna', 'de', '2026-01-01')")
    old.commit()
    old.close()
    saved = db.create(tmp_path / "household.db")
    assert saved.name.startswith(f"before-migration-v24-to-v{len(db.MIGRATIONS)}-") and saved.parent == tmp_path / "backups"
    copy = sqlite3.connect(saved)
    assert copy.execute("PRAGMA user_version").fetchone()[0] == 24 and copy.execute("SELECT name FROM people").fetchone()[0] == "Hanna"
    assert db.create(tmp_path / "household.db") is None  # up to date: nothing more
    assert len(list((tmp_path / "backups").glob("before-migration-*.db"))) == 1


def test_history_cant_be_rewritten(client):
    c, folder = client
    confirm(c, scan(c))
    conn = db.connect(folder / "household.db")
    for sql in ("UPDATE purchases SET price_cents = 1", "DELETE FROM purchases",
                "UPDATE stock_events SET change = 9", "DELETE FROM stock_events"):
        with pytest.raises(sqlite3.IntegrityError, match="append_only"):
            conn.execute(sql)


def test_migrations_run_once_and_keep_data(client, tmp_path):
    c, folder = client
    confirm(c, scan(c))
    path = folder / "household.db"
    version = db.connect(path).execute("PRAGMA user_version").fetchone()[0]
    assert version == len(db.MIGRATIONS)
    db.create(path)
    assert db.connect(path).execute("SELECT COUNT(*) FROM purchases").fetchone()[0] == 2


def test_a_repeat_receipt_is_flagged_not_blocked(client):
    c, _ = client
    first = scan(c)
    assert first["repeat_of"] is None and first["adds_up"]
    confirm(c, first)
    again = scan(c)
    assert again["repeat_of"] == 1  # same photo
    other = c.post("/api/scan", files={"file": ("b.jpg", b"another-photo", "image/jpeg")}).json()
    assert other["repeat_of"] == 1  # same store, date and total


def test_what_the_model_read_is_kept_apart_from_what_was_confirmed(client):
    c, folder = client
    d = scan(c)
    d["lines"][0] |= {"name": "Milk", "price_cents": 139}
    d["lines"].append({"raw_name": None, "name": "Added by hand", "quantity": 1, "category": "food", "price_cents": 100})
    d["lines"].pop(1)
    confirm(c, d, store="Rewe City")
    row = db.connect(folder / "household.db").execute("SELECT * FROM extractions").fetchone()
    assert row["status"] == "confirmed" and row["receipt_id"] == 1 and row["model"] == "fake" and row["prompt_version"] == receipts.PROMPT_VERSION
    assert json.loads(row["raw"])["items"][0]["price"] == "1,29 B"
    assert (row["lines_unchanged"], row["lines_edited"], row["lines_added"], row["lines_removed"], row["header_edited"]) == (0, 1, 1, 1, 1)


def test_quality_report_measures_the_model_and_the_data(client):
    c, _ = client
    confirm(c, scan(c))
    d = scan(c)
    d["lines"][0]["price_cents"] = 200
    d["lines"][0]["expires_on"], d["lines"][0]["produced_on"] = "2026-01-01", "2026-06-01"
    confirm(c, d)
    c.delete(f"/api/drafts/{scan(c)['id']}")
    q = c.get("/api/quality").json()
    assert (q["reads"], q["confirmed"], q["discarded"]) == (3, 2, 1)
    assert q["line_accuracy"] == 0.75
    assert q["checks"]["receipts_not_adding_up"] == 1
    assert q["checks"]["expiry_before_production"] == 1


def test_every_field_for_fair_price_comparison_is_kept(client):
    c, folder = client
    d = scan(c)
    d["lines"][1] |= {"name": "Irische Butter", "brand": "Kerrygold", "barcode": "4011800123456", "pack_amount": 250,
                      "pack_unit": "g", "price_terms": "member"}
    confirm(c, d, branch="Hauptstr. 12, Berlin", currency="EUR")
    row = dict(db.connect(folder / "household.db").execute(
        "SELECT * FROM v_price_history WHERE product = 'Irische Butter'").fetchone())
    assert (row["brand"], row["barcode"], row["branch"], row["currency"], row["price_terms"]) == (
        "Kerrygold", "4011800123456", "Hauptstr. 12, Berlin", "EUR", "member")
    assert (row["base_unit"], row["cents_per_base_unit"]) == ("kg", 996)  # 2,49 for 250 g is 9,96 a kilo
    assert (row["store"], row["purchased_on"], row["price_cents"]) == ("REWE", "2026-10-14", 249)
    assert "T" not in row["purchased_on"]  # a date, with no time of day


def test_older_databases_are_upgraded_with_their_data(tmp_path):
    path = tmp_path / "old.db"
    conn = db.connect(path)
    conn.executescript(f"BEGIN; {db.MIGRATIONS[0]}; PRAGMA user_version = 1; COMMIT;")
    conn.execute("INSERT INTO receipts (store, lines_cents, created_at) VALUES ('Aldi', 100, 'x')")
    conn.close()
    db.create(path)
    conn = db.connect(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(db.MIGRATIONS)
    assert tuple(conn.execute("SELECT store, currency, branch FROM receipts").fetchone()) == ("Aldi", "EUR", None)


@pytest.mark.parametrize("name, amount, unit", [("Butter Irische 250g", 250, "g"), ("Olivenöl Extra 0,75L", 0.75, "l"), ("Äpfel 1kg", 1, "kg"),
                                                ("Hanuta 12er", 12, "piece"), ("Bio Vollmilch 1,5%", None, None), ("Bananen lose", None, None)])
def test_pack_size_is_read_from_the_name(name, amount, unit):
    assert receipts.pack_size(name) == (amount, unit)


@pytest.mark.parametrize("name, price, terms", [("Rabatt Olivenöl", -100, "discount"), ("Lidl Plus Rabatt", -20, "member"), ("Coupon 10%", -50, "coupon"), ("Milch", 99, "normal"), ("Nachlass", 99, "discount")])
def test_price_terms_are_marked(name, price, terms):
    assert receipts.price_terms(name, price) == terms


def test_sorting_failure_costs_nothing(monkeypatch):
    def offline(*args, **kwargs):
        raise receipts.httpx.ConnectError("Synthetic model unavailable")

    monkeypatch.setattr(receipts.httpx, "post", offline)
    reader = receipts.Reader("http://127.0.0.1:1")
    draft = receipts.draft_from({"items": [{"name": "Milch", "price": "1,00"}]})
    reader.sort(draft)
    assert draft["lines"][0]["category"] == "other"


@pytest.mark.parametrize("change", [{"name": "   "}, {"name": None}, {"price_cents": None}, {"quantity": None}, {"category": None}])
def test_a_line_needs_name_quantity_price_and_category(client, change):
    c, _ = client
    d = scan(c)
    d["lines"][0] |= change
    assert confirm(c, d).status_code == 422
    assert c.get("/api/receipts").json() == []


@pytest.mark.parametrize("change", [{"store": ""}, {"store": "  "}, {"store": None}, {"date": ""}, {"date": None}])
def test_a_receipt_needs_store_and_date(client, change):
    c, _ = client
    assert confirm(c, scan(c), **change).status_code == 422


def test_a_medicine_line_not_kept_in_stock_needs_no_expiry(client):
    c, _ = client
    d = scan(c)
    d["lines"][0] |= {"category": "medicine", "in_stock": False}
    assert confirm(c, d).status_code == 201


def test_first_month_crosses_the_year():
    assert server.first_month(date(2026, 2, 15), 3) == "2025-12" and server.first_month(date(2026, 2, 15), 1) == "2026-02"


def test_correcting_a_price_changes_totals_and_keeps_the_original(client):
    c, folder = client
    body = as_correction(two_lines(c))
    body["lines"][0]["price_cents"] = 199
    new = c.put("/api/receipts/1", json=body | {"total_cents": 448}).json()["id"]
    assert [r["id"] for r in c.get("/api/receipts").json()] == [new]
    assert c.get("/api/stats").json()["total_cents"] == 448
    old = saved(c, 1)
    assert (old["void_reason"], old["replaced_by"]) == ("corrected", new) and old["lines"][0]["price_cents"] == 129  # untouched
    assert saved(c, new)["replaces"] == 1
    assert db.connect(folder / "household.db").execute("SELECT COUNT(*) FROM purchases").fetchone()[0] == 4


def test_correcting_doesnt_change_stock_unless_the_quantity_changes(client):
    c, _ = client
    body = as_correction(two_lines(c))
    body["lines"][0]["price_cents"] = 199
    c.put("/api/receipts/1", json=body)
    assert sorted(s["quantity"] for s in c.get("/api/stock").json()) == [1, 1]
    new = c.get("/api/receipts").json()[0]["id"]
    body = as_correction(saved(c, new))
    body["lines"][0]["quantity"] = 3
    c.put(f"/api/receipts/{new}", json=body)
    assert sorted(s["quantity"] for s in c.get("/api/stock").json()) == [1, 3]


def test_a_correction_is_all_or_nothing(client):
    c, folder = client
    body = as_correction(two_lines(c))
    db.connect(folder / "household.db").execute(
        "CREATE TRIGGER stop BEFORE UPDATE OF voided_at ON receipts BEGIN SELECT RAISE(ABORT, 'x'); END")
    with pytest.raises(Exception):
        c.put("/api/receipts/1", json=body)
    assert [r["id"] for r in c.get("/api/receipts").json()] == [1]
    assert sorted(s["quantity"] for s in c.get("/api/stock").json()) == [1, 1]


def test_a_correction_keeps_the_required_fields(client):
    c, _ = client
    body = as_correction(two_lines(c))
    assert c.put("/api/receipts/1", json=body | {"store": " "}).status_code == 422
    body["lines"][0]["name"] = ""
    assert c.put("/api/receipts/1", json=body).status_code == 422
    assert [r["id"] for r in c.get("/api/receipts").json()] == [1]


def test_a_replaced_receipt_cant_be_changed_again(client):
    c, _ = client
    body = as_correction(two_lines(c))
    c.put("/api/receipts/1", json=body)
    assert c.put("/api/receipts/1", json=body).status_code == 409
    assert c.delete("/api/receipts/1").status_code == 409
    assert c.put("/api/receipts/99", json=body).status_code == 404


def test_deleting_a_receipt_removes_it_from_everything_but_erases_nothing(client):
    c, folder = client
    two_lines(c)
    assert c.delete("/api/receipts/1").json() == {"ok": True}
    assert c.get("/api/receipts").json() == [] and c.get("/api/stock").json() == []
    assert c.get("/api/stats").json()["total_cents"] == 0
    assert "BIO" not in c.get("/api/export/purchases.csv").text
    conn = db.connect(folder / "household.db")
    assert conn.execute("SELECT COUNT(*) FROM purchases").fetchone()[0] == 2
    assert saved(c)["void_reason"] == "deleted"


def test_a_deleted_duplicate_no_longer_counts_as_a_repeat(client):
    c, _ = client
    two_lines(c)
    c.delete("/api/receipts/1")
    assert scan(c)["repeat_of"] is None


def test_a_corrected_price_becomes_the_last_price_and_old_prices_leave_history(client):
    c, folder = client
    body = as_correction(two_lines(c))
    body["lines"][1]["price_cents"] = 300
    c.put("/api/receipts/1", json=body | {"total_cents": 429})
    assert next(s for s in c.get("/api/stock").json() if s["name"] == "Butter")["last_price_cents"] == 300
    rows = db.connect(folder / "household.db").execute("SELECT price_cents FROM v_price_history WHERE product = 'Butter'").fetchall()
    assert [r[0] for r in rows] == [300]


def test_quality_counts_corrections(client):
    c, _ = client
    c.put("/api/receipts/1", json=as_correction(two_lines(c)))
    assert c.get("/api/quality").json()["corrected_after_saving"] == 1


def test_anything_else_gets_the_fixed_reply_and_is_logged(asked):
    c, reader, folder = asked
    r = asks(c, reader, "tell me a joke", action="out_of_scope")
    assert r["kind"] == "refused" and r["text"].startswith("I can't help with that")  # not called medical (HELP-1)
    assert asks(c, reader, "erzähl mir einen Witz", "de", action="out_of_scope")["text"].startswith("Dabei kann ich nicht helfen")
    outcome = db.connect(folder / "household.db").execute("SELECT outcome, model FROM requests").fetchall()
    assert [tuple(o) for o in outcome] == [("refused", "fake")] * 2


def test_dose_questions_never_reach_the_model(asked):
    c, reader, _ = asked
    r = asks(c, reader, "how much ibuprofen should I give my son?", action="pantry_query", query="stock", product="ibuprofen")
    assert r["kind"] == "refused"


def test_a_name_that_cannot_be_copied_is_left_for_a_person():
    def fill(schema, system, text):
        if "action" in schema["properties"]:
            return {"action": "shopping_add"}
        if "enum" in schema["properties"]["product"]:
            raise receipts.ReaderError("not_understood")
        return {"product": "Wasser"}
    form = ask.understand(fill, "Add water to the shopping list", [], date.today())
    assert form["action"] == "shopping_add" and form["product"] is None


def test_a_reply_cut_off_keeps_the_action():
    def fill(schema, system, text):
        if "action" in schema["properties"]:
            return {"action": "task_add"}
        raise receipts.ReaderError("not_understood")
    assert ask.understand(fill, "Ben needs boots by Friday", ["Ben"], date.today())["person"] == "Ben"


def test_a_date_only_counts_as_expiry_when_the_request_says_so(asked):
    c, reader, _ = asked
    r = asks(c, reader, "got 3 packs of pasta today", action="pantry_add", product="pasta", quantity=3)
    assert r["proposals"][0]["data"]["expires_on"] is None
    r = asks(c, reader, "we bought 6 eggs, best before tomorrow", action="pantry_add", product="eggs", quantity=6)
    assert r["proposals"][0]["data"]["expires_on"] == days_from_now(1)


def test_an_unknown_product_is_said_not_guessed(asked):
    c, reader, _ = asked
    r = asks(c, reader, "we used the kefir", action="pantry_use", product="kefir")
    assert r["kind"] == "answer" and "kefir" in r["text"] and not r["proposals"]


def test_household_hosts_adds_names(tmp_path, monkeypatch):
    monkeypatch.setenv("HOUSEHOLD_HOSTS", "yusri, *.tail1234.ts.net")
    c = TestClient(create_app(tmp_path, FakeReader()))
    for host in ("yusri:8080", "YUSRI", "home.tail1234.ts.net"):
        assert c.get("/api/status", headers={"host": host}).status_code == 200, host
    assert c.get("/api/status", headers={"host": "tail1234.ts.net.evil.example"}).status_code == 400


def test_home_address_helper():
    from household import hosts
    for a in ("10.1.2.3", "172.16.0.1", "172.31.255.255", "192.168.0.10", "100.64.0.1", "127.0.0.1", "::1",
              "fd12::1", "fe80::1%eth0", "::ffff:192.168.1.2"):
        assert hosts.is_home_address(a), a
    for a in ("172.32.0.1", "8.8.8.8", "100.128.0.1", "2001:db8::1", "::ffff:8.8.8.8", "localhost", "", "nas.local"):
        assert not hosts.is_home_address(a), a
    assert hosts.split_host("[FE80::1]:80") == "fe80::1" and hosts.split_host("Yusri.Local.:8080") == "yusri.local"
    assert hosts.split_host("fe80::1") == "fe80::1"
    assert hosts.allowed("mybox:8080", [], {"mybox"}) and not hosts.allowed("mybox.evil.example", [], {"mybox"})


def test_large_uploads_are_refused(client):
    c, _ = client
    assert c.post("/api/scan", files={"file": ("big.jpg", b"0" * (25 * 1024 * 1024 + 1))}).status_code == 413


def test_prepare_shrinks_images_and_refuses_rubbish():
    out = io.BytesIO()
    Image.new("RGB", (3000, 6000), "white").save(out, "JPEG")
    assert max(Image.open(io.BytesIO(receipts.prepare(out.getvalue()))).size) == receipts.MAX_SIDE
    with pytest.raises(receipts.ReaderError):
        receipts.prepare(b"not an image")


def test_the_app_page_is_served(client):
    c, _ = client
    page = c.get("/")
    assert page.status_code == 200 and "Yusri" in page.text


def test_a_german_receipt_is_checked_in_german_with_the_other_language_beside_it(tmp_path):
    """Hadi, 10 Dec 2026: with Yusri in English, the check screen showed a German receipt's names translated to English,
    so a misread could only be corrected in English. Now Product stays in the receipt's language for everyone, the
    other language comes in a second box, and reading never waits for a translation."""
    class Receipt(Translating):
        asked = 0

        def read(self, data, filename="", country=None):
            draft = FakeReader.read(self, data, filename, country)
            draft["lines"][0] |= {"name": "Milch", "raw_name": "Milch"}
            return draft

        def translate(self, names):
            Receipt.asked += 1
            return super().translate(names)
    c = TestClient(create_app(tmp_path, Receipt()))
    for language in ("en", "de"):
        line = c.post("/api/scan", files=PHOTO, data={"language": language}).json()["lines"][0]
        assert (line["name"], line["raw_name"], line["other_name"]) == ("Milch", "Milch", None)
    assert Receipt.asked == 0  # no translation while reading
    assert c.post("/api/scan/translate", json={"name": "Milch", "to": "en"}).json() == {"name": "milk", "by": "ai"}
    assert c.post("/api/scan/translate", json={"name": "water", "to": "de"}).json()["name"] == "Wasser"  # the other way too
    assert c.post("/api/scan/translate", json={"name": "Quark", "to": "en"}).status_code == 503  # nothing usable: the box stays
    assert c.post("/api/scan/translate", json={"name": " ", "to": "en"}).status_code == 422
    assert c.post("/api/scan/translate", json={"name": "Milch", "to": "fr"}).status_code == 422
    assert not c.get("/api/names").json()  # a suggestion is never stored


def test_both_names_from_the_check_screen_are_saved_as_written(tmp_path):
    """A shortened German name and a corrected English one are both kept word for word, marked as a person's, and
    show on the next receipt with that product."""
    c = TestClient(create_app(tmp_path, Translating()))
    d = scan(c)
    d["lines"][0] |= {"name": "Vollmilch 3,5%", "other_name": " Whole milk 3.5% "}
    assert confirm(c, d).status_code == 201
    row = next(r for r in c.get("/api/names").json() if r["de"] == "Vollmilch 3,5%")
    assert (row["en"], row["source"]) == ("Whole milk 3.5%", "person")
    again = scan(c)
    again["lines"][0] |= {"name": "Vollmilch 3,5%", "other_name": "Whole milk"}
    assert confirm(c, again).status_code == 201  # correcting the English side of a known product
    assert [r["en"] for r in c.get("/api/names").json() if r["de"] == "Vollmilch 3,5%"] == ["Whole milk"]
    assert c.post("/api/scan/translate", json={"name": "Vollmilch 3,5%", "to": "en"}).json() == {"name": "Whole milk", "by": "saved"}


def test_an_english_name_already_taken_does_not_stop_the_receipt(tmp_path):
    c = TestClient(create_app(tmp_path, Translating()))
    first = scan(c)
    first["lines"][0] |= {"name": "Butter", "other_name": "Butter"}
    first["lines"][1] |= {"name": "Margarine", "other_name": "Spread"}
    assert confirm(c, first).status_code == 201
    second = scan(c)
    second["lines"][1] |= {"name": "Margarine", "other_name": "Butter"}  # another product is called that
    assert confirm(c, second).status_code == 201


def test_purchases_lists_receipts_and_items_without_one(client):
    c, _ = client
    assert confirm(c, scan(c)).status_code == 201
    bought(c, note="from the market", expires_on="2031-02-03")
    rows = c.get("/api/purchases").json()
    assert {r["kind"] for r in rows} == {"receipt", "addition"} and len(rows) == 3
    assert rows[0]["date"] >= rows[-1]["date"]
    line = row(c, "Butter")
    assert (line["kind"], line["store"], line["price_cents"]) == ("receipt", "REWE", 249) and line["receipt_id"] == 1
    mine = row(c)
    assert (mine["store"], mine["price_source"], mine["expires_on"], mine["note"]) == (None, "entered", "2031-02-03", "from the market")


def test_purchases_before_the_newest_two_thousand_can_be_had_and_the_totals_count_them(client, monkeypatch):
    """The list ended after 2,000 lines without a word. The first answer stays that short; the rest and the true totals are asked for apart."""
    c, folder = client
    assert confirm(c, scan(c)).status_code == 201
    bought(c, price_cents=300)
    totals = c.get("/api/purchases/totals").json()
    all_of_it = c.get("/api/purchases").json()
    assert totals["lines"] == len(all_of_it) == 3 and totals["cents"] == sum(r["price_cents"] or 0 for r in all_of_it)
    assert totals["receipts"] == 1 and totals["receipt_cents"] == sum(r["price_cents"] for r in all_of_it if r["kind"] == "receipt")
    assert totals["months"] == sorted({r["date"][:7] for r in all_of_it}, reverse=True) and totals["stores"] == ["REWE"]
    assert totals["categories"] == sorted({r["category"] for r in all_of_it}) and totals["people"] == sorted({r["person"] for r in all_of_it if r["person"]})
    conn = db.connect(folder / "household.db")
    conn.executemany("INSERT INTO additions (product_id, quantity, category, price_cents, at) SELECT id, 1, 'food', 1, ? FROM products LIMIT 1",
                     [(f"2020-01-01T00:00:{n % 60:02d}+00:00",) for n in range(2100)])
    conn.commit()
    first, rest = c.get("/api/purchases").json(), c.get("/api/purchases?offset=2000").json()
    assert len(first) == 2000 and len(rest) == 103 and not {(r["kind"], r["id"]) for r in first} & {(r["kind"], r["id"]) for r in rest}
    assert min(r["date"] for r in first) >= max(r["date"] for r in rest) and c.get("/api/purchases/totals").json()["lines"] == 2103
    assert c.get("/api/purchases?offset=-1").status_code == 422
    c.delete("/api/receipts/1")
    assert c.get("/api/purchases/totals").json()["receipts"] == 0  # a deleted receipt counts nowhere


def test_a_corrected_receipt_appears_once(client):
    c, _ = client
    d = scan(c)
    confirm(c, d)
    r = c.get("/api/receipts/1").json()
    lines = [{"name": l["name"], "quantity": l["quantity"], "category": l["category"], "price_cents": l["price_cents"]} for l in r["lines"]]
    lines[0]["price_cents"] = 999
    assert c.put("/api/receipts/1", json={"store": "REWE", "date": r["purchased_on"], "lines": lines}).status_code == 200
    assert sorted(x["price_cents"] for x in c.get("/api/purchases").json()) == [249, 999]


def test_asking_about_routines_with_none_or_an_unknown_name(asked):
    c, reader, _ = asked
    assert "No routines yet" in asks(c, reader, "how is the gym going?", action="routine_query", product="gym")["text"]
    gym(c, starts_on="2026-01-05")
    r = asks(c, reader, "how was yoga?", action="routine_query", product="yoga")
    assert "can't find a routine called yoga" in r["text"] and r["rows"][0]["text"] == "Gym"


def test_a_routine_ticked_before_this_change_keeps_its_ticks(tmp_path):
    path = tmp_path / "t.db"
    conn = sqlite3.connect(path)
    for script in db.MIGRATIONS[:18]:
        conn.executescript(script)
    conn.execute("PRAGMA user_version = 18")
    conn.execute("INSERT INTO routines (id, name, days, starts_on, created_at) VALUES (1, 'Gym', '0', '2026-01-05', 'x')")
    conn.execute("INSERT INTO routine_checks VALUES (1, '2026-01-05', 1, NULL, 'x')")
    conn.commit()
    conn.close()
    db.create(path)
    row = sqlite3.connect(path).execute("SELECT routine_id, on_date, slot, done FROM routine_ticks").fetchone()
    assert row == (1, "2026-01-05", "", 1)


def test_a_barcode_must_pass_its_check_digit():
    assert receipts.real_barcode("4037400345871") and receipts.real_barcode("2000012871269")
    assert not receipts.real_barcode("4066134116369")  # one misread digit
    assert not receipts.real_barcode("80065530454902") and not receipts.real_barcode("D636401") and not receipts.real_barcode(None)


def test_coupons_are_kept_only_if_the_receipt_then_adds_up():
    d = draft_of(total="2,00")
    Steps([{"name": "Coupon", "amount": "1,00"}], []).find_savings(d, "x")
    assert d["lines"][-1]["price_cents"] == -100 and d["lines"][-1]["price_terms"] == "coupon"
    d = draft_of(total="2,00")
    Steps([{"name": "Coupon", "amount": "0,50"}], []).find_savings(d, "x")
    assert len(d["lines"]) == 2


def test_only_a_real_barcode_is_stored():
    d = draft_of()
    receipts.keep_barcodes([{"number": 0, "barcode": "4037400345871"}, {"number": 1, "barcode": "4066134116369"}, {"number": 9, "barcode": "4037400345864"}], d["lines"])
    assert [x["barcode"] for x in d["lines"]] == ["4037400345871", None]


def test_a_count_and_a_saving_are_read():
    d = receipts.draft_from({"items": [{"name": "FACELLE", "quantity": 3, "price": "€2,67"}, {"name": "10% COUPONAKTION", "price": "€2,37"}, {"name": "Bon 1", "price": "1,00"}]})
    assert [(x["quantity"], x["price_cents"]) for x in d["lines"]] == [(3, 267), (1, -237), (1, -100)]


def test_counts_after_the_price_are_trusted_only_on_a_till_that_prints_them():
    class Counts(receipts.Reader):
        answer: list = []

        def ask(self, schema, messages, longest=-1):
            return {"lines": self.answer}
    d = draft_of(total="6,00", prices=("1,00", "2,00", "3,00"))
    r = Counts()
    r.answer = [{"number": 0, "barcode": None, "digit": "1"}, {"number": 1, "barcode": None, "digit": "1"}, {"number": 2, "barcode": None, "digit": "2"}]
    r.find_details(d, "x")
    assert [x["quantity"] for x in d["lines"]] == [1, 1, 2]
    d = draft_of(total="6,00", prices=("1,00", "2,00", "3,00"))
    r.answer = [{"number": 0, "barcode": None, "digit": "B"}, {"number": 1, "barcode": None, "digit": "2"}, {"number": 2, "barcode": None, "digit": "A"}]
    r.find_details(d, "x")
    assert [x["quantity"] for x in d["lines"]] == [1, 1, 1]


def test_a_count_printed_after_the_price_is_read():
    d = receipts.draft_from({"items": [{"name": "Malbuch", "price": "3,00 2"}, {"name": "Etui", "price": "4,00 1"}, {"name": "Tee", "price": "1,29 B"}, {"name": "Saft", "quantity": 3, "price": "2,67*B"}]})
    assert [(x["quantity"], x["price_cents"]) for x in d["lines"]] == [(2, 300), (1, 400), (1, 129), (3, 267)]


def test_coupons_come_off_the_products_they_belong_to():
    d = rossmann_lines()
    receipts.apply_coupons(d)
    assert len(d["lines"]) == 10 and sum(x["price_cents"] for x in d["lines"]) == 2162
    line = {x["name"][:6]: x for x in d["lines"]}
    assert line["EINWEG"]["price_cents"] == 25 and line["EINWEG"].get("discount_cents", 0) == 0
    assert line["SOS DE"]["discount_cents"] > 39 and line["SOS DE"]["price_terms"] == "coupon"  # 20% and its share of the 10%
    both = line["H&S SH"]["discount_cents"] + line["H & S "]["discount_cents"]
    assert both > 695  # the free one, shared by the two lines, and their share of the 10%
    assert line["H & S "]["discount_cents"] > 200  # "H & S" with spaces is matched too
    assert sum(x.get("discount_cents", 0) for x in d["lines"]) == 971


def test_a_coupon_for_a_free_item_is_found_by_its_price():
    d = receipts.draft_from({"total": "3,00", "items": [{"name": "Tee", "price": "1,00"}, {"name": "Saft", "price": "3,00"}, {"name": "Coupon 2+1", "price": "-1,00"}]})
    receipts.apply_coupons(d)
    assert [(x["name"], x["price_cents"]) for x in d["lines"]] == [("Tee", 0), ("Saft", 300)]


def test_a_coupon_bigger_than_its_lines_stays_visible():
    d = receipts.draft_from({"total": "0,00", "items": [{"name": "Tee", "price": "1,00"}, {"name": "Coupon", "price": "-5,00"}]})
    receipts.apply_coupons(d)
    assert len(d["lines"]) == 2


def test_a_saved_line_keeps_its_discount(client):
    c, folder = client
    d = scan(c)
    d["lines"][0] |= {"discount_cents": 50, "price_terms": "coupon"}
    assert confirm(c, d).status_code == 201
    conn = sqlite3.connect(folder / "household.db")
    assert conn.execute("SELECT MAX(discount_cents) FROM purchases").fetchone()[0] == 50
    assert c.get("/api/receipts/1").json()["lines"][0]["discount_cents"] == 50


def test_advice_never_covers_medical_questions(asked):
    c, reader, _ = asked
    reader.wrote = "Take two."
    for text in ("which medicine helps with a headache?", "ich habe Fieber, was soll ich tun?", "what should I do about my back pain?"):
        r = asks(c, reader, text, action="advise")
        assert r["kind"] == "refused", text


def test_general_questions_are_answered_and_labelled(asked):
    c, reader, _ = asked
    reader.wrote = "Napoleon was born in 1769."
    r = asks(c, reader, "who was Napoleon?", action="chat")
    assert r["kind"] == "answer" and r["text"] == "Napoleon was born in 1769." and "can be wrong" in r["rows"][0]["text"]
    assert "no internet" in reader.system


def test_a_medical_question_is_refused_however_it_is_sorted(asked):
    c, reader, _ = asked
    reader.wrote = "Take two."
    assert asks(c, reader, "was hilft gegen Fieber?", "de", action="chat")["kind"] == "refused"


def test_a_report_adds_up_by_hand(client):
    c, _ = client
    spend(c, "Rewe", "2026-10-05", [("Milch", "food", 200, 2, 0), ("Seife", "hygiene", 300, 1, 50)])
    spend(c, "Lidl", "2026-10-20", [("Brot", "food", 500, 1, 0)])
    spend(c, "Rewe", "2026-09-10", [("Milch", "food", 100, 1, 0)])
    r = query(c)
    assert r["now"] == {"spent": 1000, "receipts": 2, "items": 4, "saved": 50, "average": 500, "waste": 0}
    assert r["before"]["spent"] == 100 and (r["before_first"], r["before_last"]) == ("2026-09-01", "2026-09-30")
    rows = {x["key"]: x for x in r["view"]["rows"]}
    assert rows["food"]["value"] == 700 and rows["hygiene"]["value"] == 300 and rows["food"]["share"] == 70 and rows["food"]["before"] == 100
    assert sum(x["value"] for x in r["view"]["rows"]) == r["view"]["total"] == 1000


def test_every_measure_and_group_adds_up_to_its_total(client):
    c, _ = client
    spend(c, "Rewe", "2026-10-05", [("Milch", "food", 200, 2, 0), ("Seife", "hygiene", 300, 1, 50)])
    spend(c, "Lidl", "2026-10-07", [("Brot", "food", 500, 1, 0)])
    for by in ("category", "store", "product", "month", "week", "weekday", "person"):
        for measure in ("spent", "saved", "items"):
            view = query(c, measure=measure, by=by)["view"]
            assert sum(x["value"] for x in view["rows"]) == view["total"], (by, measure)


def test_filters_apply_to_everything(client):
    c, _ = client
    spend(c, "Rewe", "2026-10-05", [("Milch", "food", 200, 1, 0), ("Seife", "hygiene", 300, 1, 0)])
    spend(c, "Lidl", "2026-10-20", [("Brot", "food", 500, 1, 0)])
    assert query(c, store="Rewe")["now"]["spent"] == 500
    assert query(c, category="food")["now"]["spent"] == 700
    r = query(c, store="Rewe", category="food", by="product")
    assert r["now"]["spent"] == 200 and [x["key"] for x in r["view"]["rows"]] == ["Milch"]
    assert query(c, store="Rewe")["now"]["waste"] is None  # a store can't be told from a stock event
    assert query(c, store="x' OR 1=1 --")["now"]["spent"] == 0


def test_a_voided_receipt_is_left_out(client):
    c, _ = client
    spend(c, "Rewe", "2026-10-05", [("Milch", "food", 200, 1, 0)])
    spend(c, "Lidl", "2026-10-06", [("Brot", "food", 500, 1, 0)])
    c.delete("/api/receipts/2")
    assert query(c)["now"]["spent"] == 200


def test_empty_weeks_and_months_still_show(client):
    c, _ = client
    spend(c, "Rewe", "2026-10-05", [("Milch", "food", 200, 1, 0)])
    weeks = query(c, by="week")["view"]["rows"]
    assert [x["key"] for x in weeks] == ["2026-09-28", "2026-10-05", "2026-10-12", "2026-10-19", "2026-10-26"] and weeks[1]["value"] == 200 and weeks[0]["value"] == 0
    months = query(c, first="2026-08-01", last="2026-10-31", by="month")["view"]["rows"]
    assert [(x["key"], x["value"]) for x in months] == [("2026-08", 0), ("2026-09", 0), ("2026-10", 200)]
    assert query(c, by="weekday")["view"]["rows"][0] == {"key": "0", "value": 200, "before": None, "share": 100}


def test_what_stands_out_is_worked_out(client):
    c, _ = client
    spend(c, "Rewe", "2026-10-05", [("Milch", "food", 800, 1, 100)])
    spend(c, "Lidl", "2026-10-06", [("Seife", "hygiene", 200, 1, 0)])
    spend(c, "Rewe", "2026-09-05", [("Milch", "food", 500, 1, 0)])
    found = {f["kind"]: f for f in query(c)["findings"]}
    assert found["change"]["percent"] == 100 and found["top_category"] == {"kind": "top_category", "key": "food", "percent": 80}
    assert found["top_store"]["key"] == "Rewe" and found["saved"]["cents"] == 100 and found["per_week"]["cents"] == round(1000 / 31 * 7)


def test_a_pdf_gives_its_first_page_on_any_system():
    out = io.BytesIO()
    scanned_page().save(out, "PDF", save_all=True, append_images=[Image.new("RGB", (200, 900), "black")])
    image = Image.open(io.BytesIO(receipts.prepare(out.getvalue(), "bill.pdf")))
    assert image.width == receipts.MAX_SIDE and image.height == receipts.MAX_SIDE // 2
    assert image.getpixel((100, 100))[0] < 40 and image.getpixel((1500, 100))[0] > 215


# A made-up 64 x 32 HEIC, black on the left and white on the right: pi-heif only reads HEIC (no encoder, so no GPL x265),
# so the test can't make one itself. Written once with the encoder; not a photo.
TINY_HEIC = base64.b64decode(
    "AAAAHGZ0eXBoZWljAAAAAG1pZjFoZWljbWlhZgAAAX1tZXRhAAAAAAAAACFoZGxyAAAAAAAAAABwaWN0AAAAAAAAAAAAAAAAAAAA"
    "ACJpbG9jAAAAAERAAAEAAQAAAAABoQABAAAAAAAAALUAAAAjaWluZgAAAAAAAQAAABVpbmZlAgAAAAABAABodmMxAAAAAA5waXRt"
    "AAAAAAABAAAA/WlwcnAAAADdaXBjbwAAAHZodmNDAQNwAAAAkAAAAAAAHvAA/P34+AAADwNgAAEAGEABDAH//wNwAAADAJAAAAMA"
    "AAMAHroCQGEAAQAqQgEBA3AAAAMAkAAAAwAAAwAeoCCBBZbq5Ka5uAhoMCAAAAMDIAAAAwAhYgABAAZEAcFzwIkAAAATY29scm5j"
    "bHgAAQANAAaAAAAAFGlzcGUAAAAAAAAAQAAAAEAAAAAoY2xhcAAAAEAAAAABAAAAIAAAAAEAAAAAAAAAAv///+AAAAACAAAAEHBp"
    "eGkAAAAAAwgICAAAABhpcG1hAAAAAAAAAAEAAQWBAgMFhAAAAL1tZGF0AAAAsSgBrwY4ifLD6b/q/AjYYlf9/+mW+U1Ii2LDQ1tb"
    "z6scPu8/4B/d3+xWre8WfmoHqozNLJqzIW3gWW4J8EcNtWpPQanXPnujUGpIdep75z/5oIw6Hoz33Guyje/f0MWfWW6NT3nUkOxM"
    "q82DMSiLdAZ++gXripNMqlTzbV5RR5wYJ9M8ZXE2l4+p31PCGXIaini47s9/1/zUbXyP5l5lxn/3oADvjc8X8JWeMSxX1o+Dlg==")


def test_an_iphone_photo_reads_on_any_system():
    image = Image.open(io.BytesIO(receipts.prepare(TINY_HEIC, "IMG_1.HEIC")))
    w, h = image.size
    assert w == 2 * h and image.getpixel((w // 8, h // 2))[0] < 40 and image.getpixel((w - w // 8, h // 2))[0] > 215


def test_heic_is_read_without_the_gpl_encoder():
    """pi-heif's wheels are LGPL-3.0 (libheif, libde265); pillow-heif's bundle x265 under GPL-2.0."""
    deps = tomllib.loads((pathlib.Path(__file__).parent.parent / "pyproject.toml").read_text())["project"]["dependencies"]
    assert any(d.startswith("pi-heif") for d in deps) and not any(d.startswith("pillow-heif") for d in deps)


@pytest.mark.parametrize("data, name", [(b"%PDF-1.7 broken", "x.pdf"), (b"....ftypheic broken", "x.heic"), (b"not a pdf", "x.pdf")])
def test_a_broken_file_gets_a_clear_refusal(data, name):
    with pytest.raises(receipts.ReaderError):
        receipts.prepare(data, name)


@pytest.mark.parametrize("question", ["how do I install Yusri on Windows?", "wie richte ich Yusri unter Linux ein?"])
def test_yusri_can_explain_setting_up(asked, question):
    c, reader, _ = asked
    r = asks(c, reader, question, "de" if "richte" in question else "en", action="app_help", topic="settings")
    assert "Ollama" in " ".join(row["text"] for row in r["rows"])


def test_the_start_scripts_agree():
    root = pathlib.Path(__file__).parent.parent
    sh, bat = (root / "start.sh").read_text("utf-8"), (root / "start.bat").read_bytes().decode("utf-8")
    assert "\r\n" not in sh and bat.count("\n") == bat.count("\r\n")  # each system needs its own line endings
    assert receipts.MODEL in sh and receipts.MODEL in bat
    for needed in ("ollama.com/download", "astral.sh/uv"):
        assert needed in sh and needed in bat


def test_the_scorer_counts_each_printed_line_once():
    s = scoring()
    truth = [{"name": "KATJES", "price": 1.39}, {"name": "KATJES", "price": 1.39}, {"name": "Butter", "price": 2.49}]
    got = [{"name": "KATJES GRUEN", "cents": 139}, {"name": "KATJES YOG", "cents": 139}, {"name": "KATJES YOG", "cents": 139}, {"name": "Butter", "cents": 249}]
    r = s.score_lines(got, truth)
    assert (r["right"], r["duplicates"], r["omitted"], r["extra"]) == (3, 1, 0, 0) and not s.lines_clean(r)


def test_the_scorer_tells_a_wrong_price_from_a_missing_line():
    s = scoring()
    r = s.score_lines([{"name": "Butter", "cents": 250}, {"name": "Tee", "cents": 100}], [{"name": "Butter", "price": 2.49}, {"name": "Brot", "price": 1.1}])
    assert (r["right"], r["wrong_price"], r["omitted"], r["extra"]) == (0, 1, 1, 1)


def test_the_scorer_uses_exact_money():
    assert scoring().want_cents(1.1) == 110 and scoring().want_cents(0.29) == 29 and scoring().want_cents(-6.95) == -695


def test_a_valid_barcode_on_the_wrong_line_still_counts_as_wrong():
    s = scoring()
    truth = [{"name": "Tee", "price": 1, "barcode": "4006381333931"}, {"name": "Reis", "price": 2, "barcode": None}]
    r = s.score_lines([{"name": "Tee", "cents": 100, "barcode": "4037400345871"}, {"name": "Reis", "cents": 200, "barcode": "4006381333931"}], truth)
    assert (r["barcode_right"], r["barcode_wrong"], r["barcode_invented"]) == (0, 1, 1)


def test_a_right_total_alone_is_not_a_perfect_receipt():
    s = scoring()
    truth = {"store": "Rewe", "date": "2026-10-05", "total": 3, "items": [{"name": "Tee", "price": 1, "quantity": 1}, {"name": "Reis", "price": 2, "quantity": 1}]}
    final = {"store": "REWE", "date": "2026-10-05", "total_cents": 300, "adds_up": True, "lines": [{"price_cents": 300}]}
    r = s.score_receipt([], [{"name": "Tee Reis", "cents": 300}], final, truth, [])
    assert r["total"] and r["adds_up"] and not r["perfect"]


def test_a_misread_letter_is_not_a_missing_line():
    r = scoring().score_lines([{"name": "Etul", "cents": 400}], [{"name": "Etui", "price": 4}])
    assert (r["right"], r["misread_name"], r["omitted"], r["extra"]) == (0, 1, 0, 0) and not scoring().lines_clean(r)


def test_a_stray_number_that_passes_the_check_digit_is_not_a_barcode():
    lines = [{"name": str(n)} for n in range(9)]
    receipts.keep_barcodes(details_of((0, "60121998", None)), lines)  # a card terminal's ID, found on a real receipt
    assert not any(x.get("barcode") for x in lines)


def test_a_till_that_prints_article_numbers_keeps_them():
    lines = [{"name": "a"}, {"name": "b"}, {"name": "c"}, {"name": "d"}]
    receipts.keep_barcodes(details_of((0, "4037400345871", None), (1, "4037400345860", None), (9, "4305615839226", None)), lines)
    assert not any(x.get("barcode") for x in lines)  # one fails its check digit and one has no line, so one of four is left
    receipts.keep_barcodes(details_of((0, "4037400345871", None), (1, "4037400345864", None), (2, "1234", None)), lines)
    assert [x.get("barcode") for x in lines] == ["4037400345871", "4037400345864", None, None]


def test_a_count_needs_every_line_and_mostly_ones():
    lines = [{"name": "a", "quantity": 1}, {"name": "b", "quantity": 1}, {"name": "c", "quantity": 1}]
    receipts.keep_counts(details_of((0, None, "1"), (1, None, "2")), lines)
    assert [x["quantity"] for x in lines] == [1, 1, 1]
    receipts.keep_counts(details_of((0, None, "7"), (1, None, "7"), (2, None, "1")), lines)
    assert [x["quantity"] for x in lines] == [1, 1, 1]
    receipts.keep_counts(details_of((0, None, "1"), (1, None, "2"), (2, None, "1")), lines)
    assert [x["quantity"] for x in lines] == [1, 2, 1]


@pytest.mark.parametrize("typed, saved, alike", [
    ("Banan", "Banana", True), ("BANANE LOSE", "Banane", True), ("Banana loose 1kg", "Banana", True),
    ("Tomaten", "Tomate", True), ("Äpfel", "Apfel", True), ("apfel", "Apfel", True),
    ("Apfel", "Apfelsaft", False), ("Milch", "Milka", False), ("Butter", "Banane", False)])
def test_nearly_the_same_name_is_similar(typed, saved, alike):
    from household.similar import closeness, plain
    assert bool(closeness(plain(typed), plain(saved))) is alike


@pytest.mark.parametrize("text, deposit", [
    ("PFAND 0,25", True), ("EINWEGPFAND", True), ("EINWEGPFPAND - 19 %", True), ("Leergut", True), ("LEERGUTBON", True),
    ("Pfandrückgabe", True), ("Bottle deposit", True), ("Pfund Kaffee", False), ("Pfannkuchen", False), ("Banane", False)])
def test_deposit_words_match_small_misreadings(text, deposit):
    from household.deposit import WORDS, is_deposit
    assert is_deposit(text, WORDS) is deposit


def test_a_count_on_its_own_line_goes_to_the_article_it_adds_up_to():
    lines = [{"price_cents": p, "quantity": 1} for p in (25, 78, 50, 1198, 164)]  # Leergut, Schorle 2 x 0,39, Leergut 2 x 0,25, Öl 2 x 5,99, bananas
    found = [{"number": 0, "count": 2, "each": "0,39"},  # tied to the line above, as on a Netto receipt
             {"number": 2, "count": 2, "each": "0,25"}, {"number": 3, "count": 2, "each": "5,99"},
             {"number": 4, "count": 1.272, "each": "1,29"},  # a weight, not a count
             {"number": 1, "count": 3, "each": "0,50"}]  # fits nothing near it, so nothing changes
    receipts.keep_count_lines(found, lines)
    assert [x["quantity"] for x in lines] == [1, 2, 2, 2, 1]


def test_a_count_in_the_name_is_used_when_it_adds_up():
    d = receipts.draft_from({"items": [{"name": "aaabrot (2St *1,20 €/St)", "price": "2,40"}, {"name": "Brot (3St *1,20 €/St)", "price": "2,40"}]})
    assert [x["quantity"] for x in d["lines"]] == [2, 1]


@pytest.mark.parametrize("printed, iso", [("07.November.2026 18:14", "2026-11-07"), ("11/7/2026, 7:21 PM", "2026-11-07"),
                                          ("7.11.26", "2026-11-07"), ("Datum 06.11.26 18:11", "2026-11-06"), ("2025.02.19", "2025-02-19")])
def test_dates_as_tills_print_them(printed, iso):
    assert receipts.iso_date(printed) == iso


def test_a_price_per_litre_is_not_a_line_and_a_count_must_divide_the_price():
    d = receipts.draft_from({"items": [{"name": "Super", "price": "49.70"}, {"name": "Fuel pump 2", "price": "1.969", "quantity": 25.24},
                                       {"name": "Sucuk", "price": "3,99", "quantity": 2}, {"name": "Ayran", "price": "1,96", "quantity": 4}]})
    assert [(x["name"], x["quantity"]) for x in d["lines"]] == [("Super", 1), ("Sucuk", 1), ("Ayran", 4)]


def test_one_article_costs_the_whole_receipt():
    d = receipts.draft_from({"total": "6.47 €", "items": [{"name": "HAFA-PLATTE WEISS", "price": "13.20 €"}]})
    assert d["lines"][0]["price_cents"] == 647


def test_count_lines_copied_as_items_join_the_article_they_add_up_to():
    netto = receipts.draft_from({"items": [
        {"name": "Leergut 0,25 EUR EW", "price": "0,25"}, {"name": "2 x 0,39", "price": "0,39"}, {"name": "Stard. Apfel-Schorle", "price": "0,78"},
        {"name": "Bananen Lose", "price": "1,64"}, {"name": "1,272 kg x 1,29 EUR/kg", "price": "1,29"}]})
    assert [(x["name"], x["quantity"]) for x in netto["lines"]] == [("Leergut 0,25 EUR EW", 1), ("Stard. Apfel-Schorle", 2), ("Bananen Lose", 1.272)]
    assert netto["lines"][-1]["unit"] == "kg"  # the weight line under it, 1,272 x 1,29 = 1,64 (Hadi, 11 Dec 2026)
    bizim = receipts.draft_from({"items": [{"name": "Ayran 0,25L", "price": "1,96"}, {"name": "4 Stk x 0,49", "price": "0,49"}, {"name": "Sucuk", "price": "3,99"}]})
    assert [(x["name"], x["quantity"]) for x in bizim["lines"]] == [("Ayran 0,25L", 4), ("Sucuk", 1)]


def test_saved_stores_are_offered_with_their_address(client):
    c, _ = client
    confirm(c, scan(c), branch="Hauptstr. 12, Berlin")
    confirm(c, scan(c), branch="Hauptstr. 12, Berlin")
    confirm(c, scan(c), store="Netto", branch="")
    assert c.get("/api/stores").json() == [
        {"store": "REWE", "branch": "Hauptstr. 12, Berlin", "receipts": 2, "last": "2026-10-14"},
        {"store": "Netto", "branch": None, "receipts": 1, "last": "2026-10-14"}]


def test_an_item_is_kept_once_and_a_newer_entry_replaces_it(client):
    c, folder = client
    first = market_in(c, f"code,product_name,brands,quantity\n{MILK},Milk,Farm,1 l\n{MILK},Milk,,\n{BUTTER},Butter,Alp,250 g\n", data_date="2026-10-01")
    assert first["counts"] == {"new": 2, "updated": 0, "unchanged": 0, "older": 0, "skipped": 1} and first["skipped"] == {"duplicate": 1}
    assert [(r["name"], r["brand"], r["pack_amount"], r["pack_unit"]) for r in market_rows(folder)] == [("Milk", "Farm", 1, "l"), ("Butter", "Alp", 250, "g")]
    # The same file again changes nothing, and the page says it was imported before.
    same = f"code,product_name,brands,quantity\n{MILK},Milk,Farm,1 l\n{MILK},Milk,,\n{BUTTER},Butter,Alp,250 g\n"
    assert market_file(c, same, data_date="2026-10-01").json()["imported_before"]
    assert market_in(c, same, data_date="2026-10-01")["counts"] == {"new": 0, "updated": 0, "unchanged": 2, "older": 0, "skipped": 1}
    # Newer: the name is replaced, the blank brand erases nothing, and the code written with spaces is the same item.
    newer = market_in(c, f"code,product_name,brands,quantity\n4000 0000 00013,Whole milk,,\n", data_date="2026-11-01")
    assert newer["counts"]["updated"] == 1 and newer["counts"]["new"] == 0
    milk = market_rows(folder)[0]
    assert (milk["name"], milk["brand"], milk["pack_amount"], milk["data_date"]) == ("Whole milk", "Farm", 1, "2026-11-01")
    # An older file after a newer one changes nothing. Butter was not in the newer file and is still there.
    older = market_in(c, f"code,product_name\n{MILK},Old milk\n", data_date="2026-09-01")
    assert older["counts"] == {"new": 0, "updated": 0, "unchanged": 1, "older": 1, "skipped": 0}
    assert [r["name"] for r in market_rows(folder)] == ["Whole milk", "Butter"] and market_rows(folder)[1]["data_date"] == "2026-10-01"
    # A field left unticked isn't taken.
    market_in(c, f"code,product_name,brands\n{BUTTER},Butter,Other brand\n", data_date="2026-11-02", fields=["name"])
    assert market_rows(folder)[1]["brand"] == "Alp"


def test_rows_without_a_barcode_are_matched_by_name_brand_and_size(client):
    c, folder = client
    seen = market_file(c, "name,brand,size\nHafer Drink,Oatly,1 l\nhafer drink 1L,OATLY,1l\nHafer Drink,Oatly,500 ml\n,,\nab,,\n").json()
    assert seen["uncertain"] == 2 and seen["counts"]["new"] == 2 and seen["skipped"] == {"duplicate": 1, "no_key": 1}


def test_an_old_family_gets_its_first_grown_up_as_admin(tmp_path):
    path = tmp_path / "household.db"
    conn = sqlite3.connect(path, isolation_level=None)
    for number, script in enumerate(db.MIGRATIONS[:24], start=1):
        conn.executescript(f"BEGIN; {script}; PRAGMA user_version = {number}; COMMIT;")
    conn.execute("INSERT INTO people (name, language, born_on, created_at) VALUES ('Selim', 'de', '2022-04-15', 'x'), ('Hanna', 'en', NULL, 'x'), ('Heidi', 'de', NULL, 'x')")
    conn.close()
    db.create(path)
    conn = db.connect(path)
    assert {r["name"]: r["role"] for r in conn.execute("SELECT name, role FROM people")} == {"Selim": "member", "Hanna": "admin", "Heidi": "member"}
    conn.close()


def test_tx_commits_rolls_back_and_nests(tmp_path):
    db.create(tmp_path / "household.db")
    conn = db.connect(tmp_path / "household.db")
    with db.tx(conn):
        conn.execute("INSERT INTO people (name, created_at) VALUES ('A', 'x')")
    with pytest.raises(ZeroDivisionError), db.tx(conn):
        conn.execute("INSERT INTO people (name, created_at) VALUES ('B', 'x')")
        1 / 0
    with db.tx(conn):  # an inner failure the caller handles rolls back only the inner part
        conn.execute("INSERT INTO people (name, created_at) VALUES ('C', 'x')")
        try:
            with db.tx(conn):
                conn.execute("INSERT INTO people (name, created_at) VALUES ('D', 'x')")
                raise ValueError
        except ValueError:
            pass
        with db.tx(conn):
            conn.execute("INSERT INTO people (name, created_at) VALUES ('E', 'x')")
    with pytest.raises(KeyError), db.tx(conn):  # an inner part that worked goes too when the outer one fails
        with db.tx(conn):
            conn.execute("INSERT INTO people (name, created_at) VALUES ('F', 'x')")
        raise KeyError
    assert [r[0] for r in conn.execute("SELECT name FROM people ORDER BY id")] == ["A", "C", "E"] and not conn.in_transaction


def test_dropping_a_draft_is_all_or_nothing(client):
    c, folder = client
    d = scan(c)
    all_or_nothing(folder, "UPDATE ON extractions", "1", lambda: c.delete(f"/api/drafts/{d['id']}"))
    assert len(c.get("/api/drafts").json()) == 1


def test_a_count_and_price_of_one_printed_beside_the_name_leave_the_name():
    """Hadi, 10 Dec 2026: some tills print "Brot 5 x 0,80" and the name field got all of it. The count goes to How
    many when it adds up, the name keeps only the product, and the printed line stays in raw_name. A pack size such
    as 6x1,5L or 10 Stück is part of what was bought and stays."""
    for printed, price, name, many in [("Brot 5 x 0,80", "4,00", "Brot", 5), ("Brot 5St x 0,80 €/St", "4,00", "Brot", 5),
                                       ("Simit (2St *1,20 €/St)", "2,40", "Simit", 2), ("Brötchen 5 Stk à 0,30 €", "1,50", "Brötchen", 5),
                                       ("Brot 5 x 0,80", "3,99", "Brot", 1),  # doesn't add up: the count isn't trusted, the name is still clean
                                       ("Wasser 6x1,5L", "3,00", "Wasser 6x1,5L", 1), ("Eier 10 Stück", "2,99", "Eier 10 Stück", 1),
                                       ("Mehl 1,5 x 2,00", "3,00", "Mehl 1,5 x 2,00", 1)]:
        line = receipts.draft_from({"items": [{"name": printed, "price": price}]})["lines"][0]
        assert (line["name"], line["quantity"], line["raw_name"]) == (name, many, printed), printed



@pytest.mark.parametrize("barcode", [None, "4000000000013"])
@pytest.mark.parametrize("before", [False, True])
def test_correcting_a_saved_receipt_renames_both_sides(tmp_path, barcode, before):
    """Hadi, 10 Dec 2026: bread was saved as "BR" in German and English. Correct this receipt, write Brot and Bread,
    Save: the receipt still said BR, and opening the correction again showed BR. Also when the product has a barcode
    or was bought before."""
    c = TestClient(create_app(tmp_path, Translating()))
    if before:
        r = c.post("/api/additions", json={"name": "BR", "quantity": 1, "category": "food", "other_name": "BR", "language": "de"})
        assert r.status_code == 201, r.text
    d = scan(c)
    d["lines"][0] |= {"name": "BR", "other_name": "BR", "barcode": barcode}
    rid = confirm(c, d).json()["id"]
    saved = c.get(f"/api/receipts/{rid}").json()
    fixed = {"store": saved["store"], "date": saved["purchased_on"], "total_cents": saved["total_cents"],
             "lines": [{k: l[k] for k in ("name", "raw_name", "category", "quantity", "unit", "price_cents", "barcode")}
                       | {"purchase_id": l["id"], "in_stock": True} for l in saved["lines"]]}
    fixed["lines"][0] |= {"name": "Brot", "other_name": "Bread"}
    new = c.put(f"/api/receipts/{rid}", json=fixed)
    assert new.status_code == 200, new.text
    assert c.get(f"/api/receipts/{new.json()['id']}").json()["lines"][0]["name"] == "Brot"
    names = {(r["de"], r["en"]) for r in c.get("/api/names").json()}
    assert ("Brot", "Bread") in names
    # Bought before with no barcode, "BR" is another entry that stays as it was; otherwise its translation goes.
    assert (("BR", "BR") in names) == (before and not barcode), names
    # Corrected once more, opened again: still Brot (a receipt's replaced versions never block a rename).
    again = c.get(f"/api/receipts/{new.json()['id']}").json()
    body = fixed | {"lines": [{k: l[k] for k in ("name", "raw_name", "category", "quantity", "unit", "price_cents", "barcode")}
                              | {"purchase_id": l["id"], "in_stock": True} for l in again["lines"]]}
    body["lines"][0] |= {"name": "Brot Vollkorn", "other_name": "Wholemeal bread"}
    third = c.put(f"/api/receipts/{again['id']}", json=body)
    assert third.status_code == 200, third.text
    assert c.get(f"/api/receipts/{third.json()['id']}").json()["lines"][0]["name"] == "Brot Vollkorn"
    assert ("Brot Vollkorn", "Wholemeal bread") in {(r["de"], r["en"]) for r in c.get("/api/names").json()}


def test_a_corrected_receipt_text_is_saved_and_the_misreading_still_matches(client):
    """On the receipt (Hadi, 10 Dec 2026): a person puts the AI's misreading right; the line keeps the corrected
    text, both spellings find the product next time, and the model's accuracy counts it as an edited line."""
    c, folder = client
    d = scan(c)
    misread = d["lines"][0]["raw_name"]
    d["lines"][0] |= {"raw_name": "BIO VOLLMILCH 1,5%", "read_as": misread}
    confirm(c, d)
    conn = db.connect(folder / "household.db")
    assert conn.execute("SELECT raw_name FROM purchases ORDER BY id").fetchone()["raw_name"] == "BIO VOLLMILCH 1,5%"
    found = {r["raw_name"]: r["product_id"] for r in conn.execute("SELECT * FROM aliases")}
    assert found["BIO VOLLMILCH 1,5%"] == found[misread]
    row = conn.execute("SELECT * FROM extractions").fetchone()
    assert (row["lines_unchanged"], row["lines_edited"], row["lines_added"], row["lines_removed"]) == (1, 1, 0, 0)


def test_the_receipt_text_has_a_length_limit(client):
    c, _ = client
    d = scan(c)
    d["lines"][0]["read_as"] = "x" * 201
    assert confirm(c, d).status_code == 422


def weighed(d):
    return [(x["name"], x["quantity"], x["unit"]) for x in d["lines"]]


def test_a_weighed_article_keeps_its_weight_wherever_the_model_put_it():
    """Hadi, 11 Dec 2026: Zucchini Mini 0,610 kg * 3,99 €/kg = 2,43 was saved as 1 piece. The weight is kept when weight
    times price per kilo is the line's price; otherwise nothing is guessed."""
    in_name = receipts.draft_from({"items": [{"name": "Zuchini Mini 0,610 kg * 3,99 €/kg", "price": "2,43 € A"}]})
    assert weighed(in_name) == [("Zuchini Mini", 0.61, "kg")] and in_name["lines"][0]["pack_amount"] is None
    assert in_name["lines"][0]["raw_name"] == "Zuchini Mini 0,610 kg * 3,99 €/kg"
    split = receipts.draft_from({"items": [  # the model's own split: weight in quantity, the kilo price somewhere else
        {"name": "Lange Aubergine", "price": "1,40 €", "quantity": 0.352, "barcode": "3,99 €/kg"},
        {"name": "Bananen", "price": "1,86 €", "quantity": 1.484, "barcode": "1,25 €/kg"}]})
    assert weighed(split) == [("Lange Aubergine", 0.352, "kg"), ("Bananen", 1.484, "kg")]
    own_line = receipts.draft_from({"items": [{"name": "Tomaten", "price": "1,50"}, {"name": "0,602 kg * 2,49 €/kg", "price": "1,50"},
                                              {"name": "Petersilie", "price": "1,25"}]})
    assert weighed(own_line) == [("Tomaten", 0.602, "kg"), ("Petersilie", 1, None)]
    above = receipts.draft_from({"items": [{"name": "1,522 kg x 2,99 EUR/kg", "price": ""}, {"name": "Granatapfel Süß", "price": "4,55"}]})
    assert weighed(above) == [("Granatapfel Süß", 1.522, "kg")]


def test_a_weight_that_does_not_add_up_is_not_kept():
    wrong = receipts.draft_from({"items": [{"name": "Zuchini Mini 0,610 kg * 3,99 €/kg", "price": "1,21"},
                                           {"name": "Gurken", "price": "1,21", "quantity": 0.5, "barcode": "2,99 €/kg"},
                                           {"name": "Joghurt 0,5 kg", "price": "1,99"}]})
    assert [(q, u) for _, q, u in weighed(wrong)] == [(1, None), (0.5, None), (1, None)]
    assert wrong["lines"][2]["pack_amount"] == 0.5 and wrong["lines"][2]["pack_unit"] == "kg"  # a pack size stays a pack size
    assert weighed(receipts.draft_from({"items": [{"name": "Petersilie", "price": "1,25"}, {"name": "0,602 kg * 2,49 €/kg", "price": "1,50"}]})) \
        == [("Petersilie", 1, None)]


def test_the_details_question_finds_weights_the_first_reading_dropped():
    """Bizim's tills print the weight on the line under the name, and the first reading often skips that line."""
    class Details(receipts.Reader):
        def ask(self, schema, messages, longest=-1):
            assert "weight" in schema["properties"]["lines"]["items"]["properties"]
            return {"lines": [{"number": 0, "barcode": None, "digit": None, "count": None, "each": None, "weight": None, "per_kg": None},
                              {"number": 2, "barcode": None, "digit": None, "count": None, "each": None, "weight": "0,610", "per_kg": "3,99 €/kg"},
                              {"number": 2, "barcode": None, "digit": None, "count": None, "each": None, "weight": "0,406 kg", "per_kg": "2,99"},
                              {"number": 3, "barcode": None, "digit": "2", "count": None, "each": None, "weight": "9,999", "per_kg": "1,00"}]}
    d = draft_of(total="6,04", prices=("1,25", "2,43", "1,21", "1,15"))
    Details().find_details(d, "x")
    assert [(x["quantity"], x["unit"]) for x in d["lines"]] == [(1, None), (0.61, "kg"), (0.406, "kg"), (1, None)]


def test_a_weighed_line_never_takes_a_count():
    lines = [{"name": "a", "quantity": 0.61, "unit": "kg", "price_cents": 243}, {"name": "b", "quantity": 1, "unit": None, "price_cents": 100}]
    receipts.keep_counts(details_of((0, None, "2"), (1, None, "1")), lines)
    receipts.keep_count_lines([{"number": 0, "count": 3, "each": "0,81"}], lines)
    assert [(x["quantity"], x["unit"]) for x in lines] == [(0.61, "kg"), (1, None)]


PHONE_RECEIPT = {"store": "Rewe", "date": "2026-10-14", "total_cents": 378, "currency": None,
                 "uuid": "6F1C2B9A-3D4E-4F50-8A61-7B8C9D0E1F23",
                 "lines": [{"name": "Milk", "raw_name": "BIO VOLLM 1,5%", "quantity": 1, "category": "food", "price_cents": 129},
                           {"name": "Butter", "quantity": 1, "category": "food", "price_cents": 249}]}


def test_a_receipt_the_phone_read_is_saved_in_one_step(client):
    """FN-07: no draft on the server, so the phone sends the checked receipt itself. One request, one receipt, its stock
    and prices, and no 'corrected' mark: it was never saved before."""
    c, folder = client
    answer = c.post("/api/receipts", json=PHONE_RECEIPT)
    assert answer.status_code == 201 and answer.json()["again"] is False
    rid = answer.json()["id"]
    full = c.get(f"/api/receipts/{rid}").json()
    assert (full["store"], full["purchased_on"], full["total_cents"], full["lines_cents"]) == ("Rewe", "2026-10-14", 378, 378)
    assert (full["voided_at"], full["replaces"], full["currency"]) == (None, None, "EUR")  # the home's currency, as a draft gets
    assert full["uuid"] == PHONE_RECEIPT["uuid"].lower()
    assert [x["name"] for x in full["lines"]] == ["Milk", "Butter"] and all(x["in_stock"] for x in full["lines"])
    stock = {s["name"]: s["quantity"] for s in c.get("/api/stock").json()}
    assert stock == {"Milk": 1, "Butter": 1}
    con = db.connect(folder / "household.db")
    ops = con.execute("SELECT kind FROM sync_ops WHERE table_name = 'receipts' AND row_uuid = ?", (full["uuid"],)).fetchall()
    assert [r["kind"] for r in ops] == ["insert"]  # phones that sync see it as a new row, once
    con.close()


def test_the_same_phone_receipt_sent_twice_is_saved_once(client):
    c, _ = client
    first = c.post("/api/receipts", json=PHONE_RECEIPT).json()
    again = c.post("/api/receipts", json=PHONE_RECEIPT | {"uuid": PHONE_RECEIPT["uuid"].lower()})
    assert again.status_code == 200 and again.json() == {"id": first["id"], "again": True}
    assert len(c.get("/api/receipts").json()) == 1
    assert {s["name"]: s["quantity"] for s in c.get("/api/stock").json()} == {"Milk": 1, "Butter": 1}  # stock not doubled
    other = c.post("/api/receipts", json=PHONE_RECEIPT | {"uuid": "11111111-2222-4333-8444-555555555555"})
    assert other.status_code == 201 and other.json()["id"] != first["id"]  # another receipt is another receipt


def test_a_phone_receipt_without_its_own_id_still_saves(client):
    c, _ = client
    body = {k: v for k, v in PHONE_RECEIPT.items() if k not in ("uuid", "currency")}
    assert c.post("/api/receipts", json=body).status_code == 201
    assert c.post("/api/receipts", json=body).status_code == 201  # nothing to know it again by: the phone should send one
    assert len(c.get("/api/receipts").json()) == 2


def test_a_phone_receipt_in_another_currency_is_refused(client):
    """It was saved with 201, and 3,78 dollars counted as 3,78 euros."""
    c, _ = client
    r = c.post("/api/receipts", json=PHONE_RECEIPT | {"currency": "USD"})
    assert (r.status_code, r.json()["detail"]) == (422, "other_currency")
    assert c.get("/api/receipts").json() == [] and c.get("/api/stock").json() == []
    assert c.post("/api/receipts", json=PHONE_RECEIPT | {"currency": "EUR"}).status_code == 201


def test_a_home_in_dollars_takes_its_own_receipts_and_no_euros(client):
    c, _ = client
    assert c.put("/api/settings/currency", json={"code": "USD"}).status_code == 200
    assert c.post("/api/receipts", json=PHONE_RECEIPT | {"currency": "EUR"}).json()["detail"] == "other_currency"
    rid = c.post("/api/receipts", json=PHONE_RECEIPT | {"currency": "USD"}).json()["id"]
    assert c.get(f"/api/receipts/{rid}").json()["currency"] == "USD"


@pytest.mark.parametrize("change", [{"uuid": "not-a-uuid"}, {"uuid": "x" * 36}, {"lines": []}, {"store": " "},
                                    {"date": "14.10.2026"}, {"currency": "euro"}])
def test_a_phone_receipt_is_checked_like_a_draft(client, change):
    c, _ = client
    assert c.post("/api/receipts", json=PHONE_RECEIPT | change).status_code == 422
    assert c.get("/api/receipts").json() == []


def test_a_phone_receipt_deleted_for_good_elsewhere_does_not_come_back(client):
    """A receipt erased through sync leaves its delete line for good: the same phone id sent later is refused, not saved
    again from an old copy."""
    c, folder = client
    con = db.connect(folder / "household.db")
    with db.tx(con):
        con.execute("INSERT INTO sync_ops (table_name, row_uuid, kind, at) VALUES ('receipts', ?, 'delete', ?)",
                    (PHONE_RECEIPT["uuid"].lower(), db.now()))
    con.close()
    answer = c.post("/api/receipts", json=PHONE_RECEIPT)
    assert answer.status_code == 410 and answer.json()["detail"] == "not_found"
    assert c.get("/api/receipts").json() == []


def test_a_discount_by_hand_is_saved_with_its_lines_and_can_be_corrected_later(client):
    """The page shares it out to the cent (tests/web/receipt-list.test.cjs); here it is kept, counted once and taken off again (HH-REC-14)."""
    c, folder = client
    body = as_correction(two_lines(c))
    paid = [x["price_cents"] for x in body["lines"]]
    for line, share in zip(body["lines"], (13, 24)):
        line |= {"price_cents": line["price_cents"] - share, "discount_cents": share, "price_terms": "discount"}
    total = sum(paid) - 37
    new = c.put("/api/receipts/1", json=body | {"total_cents": total}).json()["id"]
    got = saved(c, new)
    assert [(x["price_cents"], x["discount_cents"], x["price_terms"]) for x in got["lines"]] == [(paid[0] - 13, 13, "discount"), (paid[1] - 24, 24, "discount")]
    assert c.get("/api/stats").json()["total_cents"] == total  # what was paid, never the price before
    back = as_correction(got)
    for line, price in zip(back["lines"], paid):
        line |= {"price_cents": price, "discount_cents": 0, "price_terms": "normal"}
    again = c.put(f"/api/receipts/{new}", json=back | {"total_cents": sum(paid)}).json()["id"]
    assert [x["discount_cents"] for x in saved(c, again)["lines"]] == [0, 0] and c.get("/api/stats").json()["total_cents"] == sum(paid)
    free = as_correction(saved(c, again))
    free["lines"][0] |= {"price_cents": 0, "discount_cents": paid[0], "price_terms": "discount"}  # 100 per cent
    assert c.put(f"/api/receipts/{again}", json=free | {"total_cents": paid[1]}).status_code == 200
