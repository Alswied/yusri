# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for market, split from the old test_app.py (R3)."""
from shared import *  # noqa: F403
from household import pin
from household.schemas import MarketImportIn


@pytest.mark.parametrize("written, code", [("4000000000013", MILK), (" 4000 0000 00013 ", MILK), ("04000000000013", MILK), ("4000000000014", None),
                                           ("abc", None), ("", None), ("0000", None), ("96385074", "96385074"), ("0096385074", "96385074")])
def test_a_barcode_has_one_spelling(written, code):
    assert market.canonical(written) == code


def test_only_codes_with_a_price_or_weight_inside_are_left_out():
    assert market.in_store("2912345001230") and market.in_store("0212345000007")
    assert not market.in_store("2000000000008") and not market.in_store("20000004") and not market.in_store(MILK)  # a discounter's own brand


@pytest.mark.parametrize("text, size", [("500 g", (500, "g")), ("1,5 l", (1.5, "l")), ("6 x 1,5 l", (9, "l")), ("1kg", (1, "kg")), ("5pcs", (5, "piece")),
                                        ("6 Stück", (6, "piece")), ("2 dl", (200, "ml")), ("330 ML", (330, "ml")), ("big", (None, None)), ("", (None, None))])
def test_pack_sizes_become_numbers(text, size):
    assert market.pack(text) == size


def test_a_file_is_read_whatever_its_shape():
    german = "EAN;Bezeichnung;Marke;Inhalt;Preis\n4000000000013;Vollmilch;Hof;1 l;1,19\n".encode("cp1252")
    kind, headers, rows = market.read_table(german, "preise.csv")
    assert kind == "csv" and market.columns(headers) == {"barcode": 0, "name": 1, "brand": 2, "pack": 3, "price": 4} and rows[0][4] == "1,19"
    assert market.read_table("Größe;Name\n1 l;Müsli\n".encode("cp1252"))[2] == [["1 l", "Müsli"]]  # an older spreadsheet's letters
    assert market.read_table(b'code\tproduct_name\n4000000000013\tMilk "fresh\n')[0] == "tsv"  # a stray quote is just a letter
    assert market.read_table(b'[{"code": "4000000000013", "name": "Milk", "stores": ["A", "B"]}]')[1:] == (["code", "name", "stores"], [["4000000000013", "Milk", "A, B"]])
    assert market.read_table(b'{"code": "1"}\n{"code": "2"}\n')[2] == [["1"], ["2"]]
    for bad in (b"PK\x03\x04", b"%PDF-1.7", b"just words\nmore words\n"):
        with pytest.raises(market.MarketError):
            market.read_table(bad)
    assert market.columns(["a", "b"], {"name": "b", "barcode": "a"}) == {"barcode": 0, "name": 1}
    assert market.columns(["code", "name"], {"name": ""}) == {"barcode": 0}


def test_a_file_shows_how_full_it_is_before_anything_is_saved(client):
    c, folder = client
    text = f"code,product_name,brands,quantity\n{MILK},Milk,Farm,1 l\n{BUTTER},Butter,,\n4000000000014,Wrong,,\n2912345001230,Weighed cheese,,\n,,,\n"
    seen = market_file(c, text).json()
    assert seen["kind"] == "products" and seen["rows"] == 4 and seen["format"] == "csv" and seen["imported_before"] is None
    assert seen["fields"]["barcode"]["filled"] == 3 and seen["fields"]["name"]["percent"] == 100 and seen["fields"]["brand"]["filled"] == 1
    assert seen["fields"]["price"]["mapped"] is False and seen["complete"] == 1
    assert seen["counts"] == {"new": 2, "updated": 0, "unchanged": 0, "older": 0, "skipped": 2} and seen["skipped"] == {"bad_barcode": 1, "in_store": 1}
    assert market_rows(folder) == [] and c.get("/api/market").json()["products"] == 0
    assert market_file(c, text, require=["brand"]).json()["skipped"]["incomplete"] == 1
    assert market_file(c, "nothing here", "x.csv").status_code == 422 and market_file(c, "PK", "x.xlsx").json()["detail"] == "market_format"


def test_prices_are_one_per_item_market_and_kind(client):
    c, folder = client
    text = f"ean;name;inhalt;markt;preis;bis\n{MILK};Milch;1 l;Aldi;0,99;\n{MILK};Milch;1 l;Rewe;1,29;\n{MILK};Milch;1 l;Rewe;0,89;2099-01-01\n{MILK};Milch;1 l;Lidl;0,79;2020-01-01\n{MILK};Milch;1 l;Edeka;;\n{MILK};Milch;1 l;Netto;-1,00;\n"
    seen = market_file(c, text, "preise.csv", data_date="2026-11-01").json()
    assert seen["kind"] == "prices" and seen["fields"]["price"]["filled"] == 5 and seen["fields"]["market"]["percent"] == 100
    # A price that can't be used leaves out only the price: the product is kept (ticked "leave these out", the whole row goes).
    left = market_file(c, text, "preise.csv", data_date="2026-11-01", skip_no_price=True).json()
    assert left["skipped"] == {"expired": 1, "no_price": 1, "bad_price": 1} and left["no_price"] == {}
    done = market_in(c, text, "preise.csv", data_date="2026-11-01")
    assert done["counts"] == {"new": 3, "updated": 0, "unchanged": 0, "older": 0, "skipped": 0} and done["no_price"] == {"expired": 1, "no_price": 1, "bad_price": 1}
    assert done["products"] == {"new": 1, "updated": 0}
    assert [(p["market"], p["kind"], p["price_cents"]) for p in market_rows(folder, "market_prices")] == [("Aldi", "normal", 99), ("Rewe", "normal", 129), ("Rewe", "offer", 89)]
    # A newer price replaces the old one; the market's name may be written differently. A price far off waits for a tick.
    again = f"ean;markt;preis\n{MILK};ALDI;1,05\n{MILK};rewe;12,90\n"
    assert market_in(c, again, "neu.csv", data_date="2026-11-08")["skipped"] == {"unusual": 1}
    prices = {(p["market"], p["kind"]): p for p in market_rows(folder, "market_prices")}
    assert prices[("Aldi", "normal")]["price_cents"] == 105 and prices[("Aldi", "normal")]["data_date"] == "2026-11-08" and prices[("Rewe", "normal")]["price_cents"] == 129
    assert market_in(c, again, "neu.csv", data_date="2026-11-08", include_unusual=True)["counts"]["updated"] == 1
    # The same price in a newer file only moves its date, so the page knows the data is fresh.
    assert market_in(c, f"ean;markt;preis\n{MILK};Aldi;1,05\n", "n2.csv", data_date="2026-11-10")["counts"]["unchanged"] == 1
    assert {p["market"]: p["data_date"] for p in market_rows(folder, "market_prices") if p["kind"] == "normal"}["Aldi"] == "2026-11-10"
    # A file with no market column needs the market named.
    assert market_file(c, f"ean;preis\n{BUTTER};2,49\n", "p.csv").json()["no_price"] == {"no_market": 1}  # the butter is kept, without a market's price
    assert market_in(c, f"ean;preis\n{BUTTER};2,49\n", "p.csv", market="Penny")["counts"]["new"] == 1
    shown = c.get("/api/market").json()
    assert shown["prices"] == 4 and [m["market"] for m in shown["markets"]] == ["Aldi", "Penny", "Rewe"] and shown["products"] == 2


def test_the_newest_import_can_be_taken_back(client):
    c, folder = client
    market_in(c, f"code,product_name,brands\n{MILK},Milk,Farm\n", data_date="2026-10-01")
    before = market_rows(folder)
    second = market_in(c, f"code,product_name,market,price\n{MILK},Whole milk,Aldi,0.99\n{BUTTER},Butter,Aldi,2.49\n", data_date="2026-11-01")
    assert len(market_rows(folder)) == 2 and len(market_rows(folder, "market_prices")) == 2
    shown = c.get("/api/market").json()["imports"]
    # Every import can be taken back: the newest exactly (Undo), an older one by Remove.
    assert [(i["can_undo"], i["newest"]) for i in shown] == [(True, True), (True, False)] and shown[0]["kind"] == "prices"
    assert c.post("/api/market/imports/99/undo").status_code == 404
    assert c.post(f"/api/market/imports/{second['id']}/undo").status_code == 200
    assert market_rows(folder) == before and market_rows(folder, "market_prices") == []
    assert c.post(f"/api/market/imports/{second['id']}/undo").status_code == 409
    assert c.get("/api/market").json()["imports"][0]["undone_at"]


def test_a_failed_import_saves_nothing(client, monkeypatch):
    c, folder = client
    name = market_file(c, f"code,product_name\n{MILK},Milk\n").json()["name"]
    conn = db.connect(folder / "household.db")
    headers, rows = ["code", "product_name"], [[MILK, "Milk"]]
    planned = market.plan(conn, headers, rows, {}, date.today())
    planned["writes"]["products"].append(({"key": "broken"}, None))  # a row that can't be written
    with pytest.raises(KeyError):
        market.apply(conn, planned, name, "x", None, db.now())
    assert conn.execute("SELECT COUNT(*) FROM market_products").fetchone()[0] == 0 and conn.execute("SELECT COUNT(*) FROM market_imports").fetchone()[0] == 0
    conn.close()


def test_a_file_in_the_import_folder_is_listed_and_stays(client):
    c, folder = client
    (folder / "import").mkdir()
    (folder / "import" / "from-usb.tsv").write_text(f"code\tproduct_name\n{MILK}\tMilk\n")
    (folder / "import" / ".hidden").write_text("x")
    assert [f["name"] for f in c.get("/api/market").json()["files"]] == ["from-usb.tsv"]
    seen = c.post("/api/market/preview", data={"source": "folder", "name": "from-usb.tsv"}).json()
    assert seen["format"] == "tsv" and seen["counts"]["new"] == 1
    assert c.post("/api/market/import", json={"source": "folder", "name": "from-usb.tsv"}).status_code == 201
    assert (folder / "import" / "from-usb.tsv").exists()  # the family's own file is never deleted
    for name in ("../household.db", ".hidden", "missing.csv"):
        assert c.post("/api/market/preview", data={"source": "folder", "name": name}).status_code == 404, name
    # A sent file is a copy: it's gone once imported.
    market_in(c, f"code,product_name\n{BUTTER},Butter\n")
    assert list((folder / "import" / ".uploads").iterdir()) == []


def test_a_purchase_is_compared_with_the_market_data(client):
    c, folder = client
    d = scan(c)
    lines = [{"name": "Vollmilch", "quantity": 1, "price_cents": 119, "category": "food", "barcode": MILK, "pack_amount": 1, "pack_unit": "l"},
             {"name": "Butter", "quantity": 1, "price_cents": 249, "category": "food"}]
    assert confirm(c, d, lines=lines, total_cents=368).status_code == 201
    products = {p["name"]: p["id"] for p in c.get("/api/products").json()}
    empty = c.get(f"/api/market/compare?product_id={products['Vollmilch']}").json()
    assert empty["prices"] == [] and empty["matched"] == [] and empty["paid"]["value"] == 119
    old = (date.today() - timedelta(days=70)).isoformat()
    market_in(c, f"ean;name;inhalt;markt;preis\n{MILK};Milch;1 l;Aldi;0,99\n{MILK};Milch;1 l;Rewe;1,29\n", data_date=date.today().isoformat())
    market_in(c, f"ean;markt;preis\n{MILK};Lidl;1,09\n", "alt.csv", data_date=old)
    market_in(c, "name;marke;inhalt;markt;preis\nButter;Alp;250 g;Aldi;1,99\nButter;Hof;250 g;Rewe;2,29\n", "butter.csv")
    r = c.get(f"/api/market/compare?product_id={products['Vollmilch']}").json()
    assert r["unit"] == "l" and r["lowest"] == 99 and r["paid"] == {"store": "REWE", "on": "2026-10-14", "value": 119}
    assert [(p["market"], p["value"], p["stale"]) for p in r["prices"]] == [("Aldi", 99, False), ("Lidl", 109, True), ("Rewe", 129, False)]
    assert r["stale_markets"] == ["Lidl"] and r["prices"][1]["weeks"] == 10 and r["newest"] == date.today().isoformat()
    # A similar name is only a suggestion, until a person says same or not the same.
    butter = c.get(f"/api/market/compare?product_id={products['Butter']}").json()
    assert butter["prices"] == [] and [s["brand"] for s in butter["suggestions"]] == ["Alp", "Hof"]
    alp, hof = (s["key"] for s in butter["suggestions"])
    assert c.post("/api/market/matches", json={"product_id": products["Butter"], "key": alp, "same": True}).status_code == 201
    assert c.post("/api/market/matches", json={"product_id": products["Butter"], "key": hof, "same": False}).status_code == 201
    butter = c.get(f"/api/market/compare?product_id={products['Butter']}").json()
    assert butter["suggestions"] == [] and [(p["market"], p["price_cents"], p["per_cents"], p["per"]) for p in butter["prices"]] == [("Aldi", 199, 796, "kg")]
    assert butter["unit"] is None and butter["prices"][0]["value"] == 199  # the family's butter has no size, so packs are compared
    # Saying the barcode match isn't the same item takes it out.
    c.post("/api/market/matches", json={"product_id": products["Vollmilch"], "key": "b" + MILK, "same": False})
    assert c.get(f"/api/market/compare?product_id={products['Vollmilch']}").json()["prices"] == []
    assert c.get("/api/market/compare?product_id=999").status_code == 404
    assert c.post("/api/market/matches", json={"product_id": products["Butter"], "key": "bnothing", "same": True}).status_code == 404


def test_market_import_and_undo_are_all_or_nothing(client):
    c, folder = client
    text = f"code,product_name,brands,quantity\n{MILK},Milk,Farm,1 l\n{BUTTER},Butter,Alp,250 g\n"
    seen = market_file(c, text, data_date="2026-10-01")
    send = lambda: c.post("/api/market/import", json={"source": "upload", "name": seen.json()["name"], "options": {"data_date": "2026-10-01"}})  # noqa: E731
    all_or_nothing(folder, "INSERT ON market_products", "NEW.name LIKE 'Butter%'", send)
    done = send().json()
    all_or_nothing(folder, "UPDATE ON market_imports", "1", lambda: c.post(f"/api/market/imports/{done['id']}/undo"))


def admin_and_member(c, folder):
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    member = c.post("/api/people", json={"name": "Lena"}).json()["id"]
    conn = db.connect(folder / "household.db")
    conn.execute("UPDATE people SET role = 'member' WHERE id = ?", (member,))
    conn.close()
    return admin, member


def test_a_person_corrects_a_market_entry_by_hand(client):
    c, folder = client
    admin, member = admin_and_member(c, folder)
    market_in(c, f"code,product_name,brands,quantity\n{MILK},Mlk,Farm,big\n{BUTTER},Butter,Alp,250 g\n", data_date="2026-10-01")
    key = "b" + MILK
    found = c.get("/api/market/entries", params={"q": "mlk"}).json()
    assert found["total"] == 1 and found["entries"][0]["key"] == key and found["entries"][0]["fixed"] == []
    assert c.get("/api/market/entries", params={"show": "no_pack"}).json()["total"] == 1
    assert c.get("/api/market/entries", params={"q": MILK[-4:]}).json()["total"] == 1  # by barcode too
    assert c.get("/api/market/entries", params={"show": "nonsense"}).status_code == 422
    # Only an admin may change market data, as with importing.
    assert c.put("/api/market/entry", json={"by": member, "key": key, "name": "Vollmilch"}).status_code == 403
    assert c.put("/api/market/entry", json={"by": admin, "key": "bnothing", "name": "x"}).status_code == 404
    done = c.put("/api/market/entry", json={"by": admin, "key": key, "name": " Vollmilch ", "brand": "Farm", "pack": "1 l"}).json()
    assert (done["name"], done["brand"], done["pack_amount"], done["pack_unit"], done["pack_text"]) == ("Vollmilch", "Farm", 1, "l", None)
    assert done["fixed"] == ["name", "pack"]  # the brand was already so: not marked
    row = {r["key"]: r for r in market_rows(folder)}[key]
    assert row["plain"] == market.similar.plain("Vollmilch") and row["fixed_by"] == admin and row["fixed_at"]
    assert c.get("/api/market/entries", params={"show": "fixed"}).json()["total"] == 1 and c.get("/api/market").json()["fixed"] == 1
    assert c.get("/api/market/entry", params={"key": key}).json()["name"] == "Vollmilch"
    # A size that can't be read stays as text; an empty brand is what the person typed, too.
    done = c.put("/api/market/entry", json={"by": admin, "key": "b" + BUTTER, "pack": "ein Stück", "brand": ""}).json()
    assert (done["pack_amount"], done["pack_text"], done["brand"], done["fixed"]) == (None, "ein Stück", None, ["brand", "pack"])


def test_a_later_import_never_changes_what_a_person_typed(client):
    c, folder = client
    admin, _ = admin_and_member(c, folder)
    market_in(c, f"code,product_name,brands,quantity,category\n{MILK},Mlk,Farm,1 l,dairy\n", data_date="2026-10-01")
    key = "b" + MILK
    c.put("/api/market/entry", json={"by": admin, "key": key, "name": "Vollmilch", "pack": "1,5 l"})
    newer = market_in(c, f"code,product_name,brands,quantity,category\n{MILK},Milk UHT,Hof,1 l,drinks\n", "new.csv", data_date="2026-11-01")
    assert newer["counts"]["updated"] == 1
    row = {r["key"]: r for r in market_rows(folder)}[key]
    assert (row["name"], row["pack_amount"], row["pack_unit"]) == ("Vollmilch", 1.5, "l")  # typed: kept
    assert (row["brand"], row["category"], row["data_date"]) == ("Hof", "drinks", "2026-11-01")  # not typed: the newer file's
    assert row["fixed"] == "name,pack"
    # The same file again: nothing typed differs, so it's unchanged.
    again = market_file(c, f"code,product_name,brands,quantity,category\n{MILK},Milk UHT,Hof,1 l,drinks\n", "new2.csv", data_date="2026-11-01").json()
    assert again["counts"]["unchanged"] == 1 and again["counts"]["updated"] == 0
    # Letting files change it again: the values stay until a newer file brings others.
    done = c.put("/api/market/entry", json={"by": admin, "key": key, "release": True}).json()
    assert done["fixed"] == [] and done["name"] == "Vollmilch"
    market_in(c, f"code,product_name\n{MILK},Milk UHT\n", "newest.csv", data_date="2026-11-05")
    assert {r["key"]: r for r in market_rows(folder)}[key]["name"] == "Milk UHT"


def test_undoing_an_import_leaves_hand_corrections_alone(client):
    c, folder = client
    admin, _ = admin_and_member(c, folder)
    market_in(c, f"code,product_name,brands\n{MILK},Mlk,Farm\n", data_date="2026-10-01")
    later = market_in(c, f"code,product_name,brands,quantity\n{MILK},Milk,Hof,1 l\n{BUTTER},Buter,Alp,250 g\n", "later.csv", data_date="2026-11-01")
    # After the import, a person corrects the milk's name and the butter the import added.
    c.put("/api/market/entry", json={"by": admin, "key": "b" + MILK, "name": "Vollmilch"})
    c.put("/api/market/entry", json={"by": admin, "key": "b" + BUTTER, "name": "Butter"})
    assert c.post(f"/api/market/imports/{later['id']}/undo").status_code == 200
    rows = {r["key"]: r for r in market_rows(folder)}
    milk = rows["b" + MILK]
    assert (milk["name"], milk["brand"], milk["pack_amount"], milk["data_date"]) == ("Vollmilch", "Farm", None, "2026-10-01")  # typed stays, the rest as before
    assert milk["fixed"] == "name"
    assert rows["b" + BUTTER]["name"] == "Butter" and rows["b" + BUTTER]["fixed"] == "name"  # added by the import, but corrected: it stays
    # Without a correction, undo works as before.
    bread = "4000000000037"
    third = market_in(c, f"code,product_name\n{bread},Brot\n", "third.csv", data_date="2026-11-10")
    c.post(f"/api/market/imports/{third['id']}/undo")
    assert "b" + bread not in {r["key"] for r in market_rows(folder)}


def test_a_hand_correction_shows_where_the_entry_is_compared(client):
    c, folder = client
    admin, _ = admin_and_member(c, folder)
    d = scan(c)
    lines = [{"name": "Vollmilch", "quantity": 1, "price_cents": 119, "category": "food", "barcode": MILK, "pack_amount": 1, "pack_unit": "l"}]
    assert confirm(c, d, lines=lines, total_cents=119).status_code == 201
    pid = c.get("/api/products").json()[0]["id"]
    market_in(c, f"ean;name;markt;preis\n{MILK};Mlk;Aldi;0,99\n", data_date=date.today().isoformat())
    c.put("/api/market/entry", json={"by": admin, "key": "b" + MILK, "name": "Milch"})
    r = c.get(f"/api/market/compare?product_id={pid}").json()
    assert r["matched"][0]["name"] == "Milch" and r["matched"][0]["fixed"] == "name" and r["prices"][0]["price_cents"] == 99
    # A Not the same answer is kept through a correction, as before.
    c.post("/api/market/matches", json={"product_id": pid, "key": "b" + MILK, "same": False})
    c.put("/api/market/entry", json={"by": admin, "key": "b" + MILK, "name": "Vollmilch"})
    assert c.get(f"/api/market/compare?product_id={pid}").json()["prices"] == []


def test_only_admins_correct_market_entries_and_a_child_never_sees_them():
    for method, path in (("GET", "/api/market/entries"), ("GET", "/api/market/entry"), ("PUT", "/api/market/entry")):
        assert not pin.child_may(method, path, pin.CHILD_DEFAULT | {p: levels[-1] for p, levels in pin.LEVELS.items()}), path
        assert not pin.open_route(method, path), path
    assert pin.admin_only("PUT", "/api/market/entry") and not pin.admin_only("GET", "/api/market/entries")


def test_an_open_food_facts_download_keeps_each_product_whole_with_its_name():
    """Its tab file quotes a field with a line break, and names each product per language only: one product stays one
    row, and the most filled language gives the name, another language where that one is empty."""
    head = "code\tproduct_name_de\tproduct_name_en\tbrands\tquantity\tingredients_text\n"
    body = ('4061458055734\tEiweißbrot\t\tGoldähren\t500 g\t"Weizen,\nWasser"\n'
            '4009249019923\tVollkorntoast\tWholegrain toast\tGolden Toast\t500 g\tMehl\n'
            '8008698024065\t\tGluten free bread\tSchär\t250 g\t"Reis\n\nMais"\n')
    kind, headers, rows = market.read_table((head + body).encode(), "bread_openfoodfacts_export.csv")
    found = market.columns(headers)
    assert kind == "tsv" and len(rows) == 3
    assert [r[found["name"]] for r in rows] == ["Eiweißbrot", "Vollkorntoast", "Gluten free bread"]
    assert [market.canonical(r[found["barcode"]]) for r in rows] == ["4061458055734", "4009249019923", "8008698024065"]


def test_a_tab_file_with_stray_quote_marks_is_read_as_before():
    """Open data tab files with a lone quote in a name: the quote is just a letter, nothing is swallowed."""
    text = 'code\tproduct_name\tbrands\n4009249019923\tPizza 12" Margherita\tX\n4061458055734\tBrot\tY\n'
    _, headers, rows = market.read_table(text.encode(), "p.tsv")
    assert [r[1] for r in rows] == ['Pizza 12" Margherita', "Brot"]


def test_a_scanned_barcode_from_an_imported_list_fills_in_the_add_form(client):
    """A barcode the family never had, but an imported product list has: its name, first brand and pack size come back
    with the file and date. One of the family's own products always wins; an unknown barcode gets nothing."""
    c, folder = client
    (folder / "import").mkdir()
    (folder / "import" / "bread.tsv").write_text(
        "code\tproduct_name_de\tproduct_name_en\tbrands\tquantity\n"
        "4061458055734\tEiweißbrot\t\tGoldähren, Aldi\t500 g\n"
        "8008698024065\t\tGluten free bread\tSchär\t5 Stück\n")
    assert c.post("/api/market/import", json={"source": "folder", "name": "bread.tsv"}).status_code == 201
    got = c.get("/api/lookup?barcode=4061458055734").json()
    assert got["product"] is None and got["market"]["name"] == "Eiweißbrot" and got["market"]["brand"] == "Goldähren"
    assert (got["market"]["pack_amount"], got["market"]["pack_unit"], got["market"]["source"]) == (500, "g", "bread.tsv")
    assert c.get("/api/lookup?barcode=8008698024065").json()["market"]["pack_unit"] == "piece"
    assert c.get("/api/lookup?barcode=4009249019923").json()["market"] is None  # in no list
    c.post("/api/additions", json={"name": "Unser Brot", "quantity": 1, "category": "food", "barcode": "4061458055734"})
    mine = c.get("/api/lookup?barcode=4061458055734").json()
    assert mine["product"]["name"] == "Unser Brot" and mine["market"] is None  # the family's own wins



def test_a_price_file_with_ean_barcode_and_offers_marked_in_the_category(client):
    """German Supermarket Prices: its barcode column is ean_barcode, and a leaflet offer says "Angebot" in its category,
    with no end date. The barcode is found, an offer counts a leaflet week from its date, and an old one is left out
    rather than posing as today's price."""
    c, folder = client
    week_ago, old = (date.today() - timedelta(days=3)).isoformat(), (date.today() - timedelta(days=90)).isoformat()
    (folder / "import").mkdir()
    (folder / "import" / "prices.csv").write_text(
        "retailer,product_name,ean_barcode,category,price_eur,price_date\n"
        f"dm,Zahnpasta,4009249019923,Hygiene,1.45,{week_ago}\n"
        f"Lidl,Butter,4061458055734,Angebot · Milch,1.79,{week_ago}\n"
        f"REWE,Butter,4061458055734,Angebot · Milch,1.69,{old}\n")
    seen = c.post("/api/market/preview", data={"source": "folder", "name": "prices.csv"}).json()
    assert seen["counts"]["new"] == 2 and seen["skipped"] == {} and seen["no_price"] == {"expired": 1}  # the butter stays, its old offer doesn't
    assert c.post("/api/market/import", json={"source": "folder", "name": "prices.csv"}).status_code == 201
    conn = db.connect(folder / "household.db")
    rows = {(r["market"], r["kind"]): r["valid_to"] for r in conn.execute("SELECT market, kind, valid_to FROM market_prices")}
    assert rows[("dm", "normal")] is None
    assert rows[("Lidl", "offer")] == (date.fromisoformat(week_ago) + timedelta(days=market.OFFER_DAYS)).isoformat()
    assert conn.execute("SELECT barcode FROM market_products WHERE name = 'Zahnpasta'").fetchone()[0] == "4009249019923"


# The names' language (German or English), price hints under Stock → Add, and Remove on every import.
BREAD = "4000000000037"


def test_the_names_language_is_told_by_the_file_or_guessed_from_the_words():
    off = ["code", "product_name_de", "product_name_en"]
    headers, rows = market._one_name(off, [[MILK, "Vollmilch", ""], [BUTTER, "Butter", "Butter"], [BREAD, "", "Bread"]])
    assert market.name_language(headers, rows, headers.index("product_name"), "en") == "de"  # most names came from the German column
    headers, rows = market._one_name(off, [[MILK, "", "Milk"], [BUTTER, "", "Butter"], [BREAD, "Brot", ""]])
    assert market.name_language(headers, rows, headers.index("product_name"), "de") == "en"
    assert market.name_language(["code", "product_name_en"], [[MILK, "Milch"]], 1, "de") == "en"  # the column says so
    assert market.name_language(["code", "product_name_fr"], [[MILK, "Lait"]], 1, "de") == "de"  # neither: the app's language
    # A file with product_name and the language columns beside it (an Open Food Facts export): where the names match.
    both = [[MILK, "Milk", "Milch", "Milk"], [BUTTER, "Butter", "Butter", "Butter"], [BREAD, "Bread", "", "Bread"]]
    assert market.name_language(["code", "product_name", "product_name_de", "product_name_en"], both, 1, "de") == "en"
    # No language columns: the words.
    german = [[MILK, "Vollmilch fettarm 1,5%"], [BUTTER, "Süßrahmbutter"], [BREAD, "Vollkorn Brot mit Körnern"]]
    english = [[MILK, "Semi skimmed milk"], [BUTTER, "Salted butter with sea salt"], [BREAD, "Wholemeal bread"]]
    assert market.name_language(["code", "name"], german, 1, "en") == "de"
    assert market.name_language(["code", "name"], english, 1, "de") == "en"
    for unsure in ("en", "de"):  # brand names and codes say nothing: the app's language
        assert market.name_language(["code", "name"], [[MILK, "Zott Monte"], [BUTTER, "XYZ 250"]], 1, unsure) == unsure


def test_the_names_language_is_shown_changeable_stored_and_given_to_the_add_form(client):
    c, folder = client
    off = f"code\tproduct_name_de\tproduct_name_en\tquantity\n{MILK}\tVollmilch\t\t1 l\n{BUTTER}\tButter\tButter\t250 g\n{BREAD}\t\tWhite bread\t500 g\n"
    seen = market_file(c, off, "off.tsv").json()
    assert seen["name_language"] == "de"
    assert market_file(c, off, "off.tsv", name_language="en").json()["name_language"] == "en"  # a person changed it
    assert market_file(c, off, "off.tsv", name_language="fr").status_code == 422
    assert market_file(c, f"code,name\n{MILK},Zott Monte\n", app_language="en").json()["name_language"] == "en"
    assert market_file(c, f"code,name\n{MILK},Zott Monte\n", app_language="de").json()["name_language"] == "de"
    assert market_file(c, f"code,market,price\n{MILK},Aldi,0.99\n").json()["name_language"] is None  # no names in the file
    market_in(c, off, "off.tsv", data_date="2026-10-01")
    assert [i["name_language"] for i in c.get("/api/market").json()["imports"]] == ["de"]
    got = c.get(f"/api/lookup?barcode={MILK}").json()["market"]
    assert (got["name"], got["name_language"]) == ("Vollmilch", "de")
    # A price list later (no names) keeps the name's language from the list that brought it.
    market_in(c, f"code,market,price\n{MILK},Aldi,0.99\n", "p.csv", data_date="2026-10-05")
    assert c.get(f"/api/lookup?barcode={MILK}").json()["market"]["name_language"] == "de"
    market_in(c, f"code,product_name\n{BREAD},Semi skimmed milk with honey\n", "en.csv", data_date="2026-10-06")
    assert c.get(f"/api/lookup?barcode={BREAD}").json()["market"]["name_language"] == "en"
    # A name an admin corrected by hand has no known language: it goes into the main box, as typed.
    conn = db.connect(folder / "household.db")
    conn.execute("UPDATE market_products SET fixed = 'name' WHERE key = ?", ("b" + MILK,))
    conn.close()
    assert c.get(f"/api/lookup?barcode={MILK}").json()["market"]["name_language"] is None


def test_an_item_can_be_added_with_only_the_other_languages_name(client):
    """A German market name scanned on an English page goes into the German box; the main box stays empty. The product
    is saved under that name, in German, and the translation adds the English one later."""
    c, folder = client
    body = {"name": "", "other_name": " Eiweißbrot ", "language": "en", "quantity": 1, "category": "food", "barcode": "4061458055734"}
    assert c.post("/api/additions", json=body).status_code == 201
    product = c.get("/api/lookup?barcode=4061458055734").json()["product"]
    assert product["name"] == "Eiweißbrot"
    conn = db.connect(folder / "household.db")
    assert conn.execute("SELECT COUNT(*) FROM names").fetchone()[0] == 0 and "Eiweißbrot" in names.missing(conn)  # waits for the translation
    conn.close()
    # Both empty is still refused; a name in the main box works as before.
    assert c.post("/api/additions", json=body | {"other_name": "  "}).status_code == 422
    assert c.post("/api/additions", json=body | {"other_name": None}).status_code == 422
    assert c.post("/api/additions", json={"name": "Milk", "other_name": "Milch", "language": "en", "quantity": 1, "category": "food"}).status_code == 201
    conn = db.connect(folder / "household.db")
    assert [tuple(r) for r in conn.execute("SELECT en, de FROM names")] == [("Milk", "Milch")]
    conn.close()


def test_the_add_form_gets_the_market_prices_as_hints(client):
    c, folder = client
    today = date.today()
    day = lambda n: (today - timedelta(days=n)).isoformat()  # noqa: E731
    rows = [f"{MILK},Aldi,0.99,,{day(9)}", f"{MILK},Rewe,1.29,,{day(3)}", f"{MILK},Edeka,0.65,{(today + timedelta(days=4)).isoformat()},{day(1)}",
            f"{MILK},Lidl,0.79,{day(2)},{day(5)}", *(f"{MILK},Markt {n},1.0{n},,{day(10 + n)}" for n in range(5))]
    market_in(c, "code,market,price,valid_to,date\n" + "\n".join(rows) + "\n", "prices.csv", include_unusual=True)
    hints = c.get(f"/api/lookup?barcode={MILK}").json()["market_prices"]
    assert len(hints) == market.PRICE_HINTS == 6
    assert [(h["market"], h["kind"], h["price_cents"]) for h in hints[:3]] == [("Edeka", "offer", 65), ("Rewe", "normal", 129), ("Aldi", "normal", 99)]
    assert "Lidl" not in {h["market"] for h in hints}  # its offer ended
    assert [h["data_date"] for h in hints] == sorted((h["data_date"] for h in hints), reverse=True) and set(hints[0]) == {"market", "kind", "price_cents", "data_date", "valid_to", "pack_amount", "pack_unit"}
    # Also when the family has the product; none for a barcode in no list, or with no barcode.
    c.post("/api/additions", json={"name": "Milch", "quantity": 1, "category": "food", "barcode": MILK})
    mine = c.get(f"/api/lookup?barcode={MILK}").json()
    assert mine["product"]["name"] == "Milch" and mine["market"] is None and len(mine["market_prices"]) == 6
    assert c.get(f"/api/lookup?barcode={BUTTER}").json()["market_prices"] == [] and c.get("/api/lookup?name=Milch").json()["market_prices"] == []


def test_a_child_gets_no_market_prices_in_the_add_form(tmp_path, ollama):
    """Market data is never a child's (pin.CHILD_NEVER): the look-up a child may use for stock has no market prices."""
    app = create_app(tmp_path, FakeReader())
    hanna, selim = TestClient(app), TestClient(app)
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "de"}).json()["id"] for n in ("Hanna", "Selim")}
    hanna.post("/api/kids", json={"person_id": ids["Selim"], "born_on": "2018-04-15", "language": "de"})
    hanna.post("/api/session", json={"person_id": ids["Hanna"]})
    selim.post("/api/session", json={"person_id": ids["Selim"]})
    market_in(hanna, f"code,market,price\n{MILK},Aldi,0.99\n", data_date=date.today().isoformat())
    assert len(hanna.get(f"/api/lookup?barcode={MILK}").json()["market_prices"]) == 1
    got = selim.get(f"/api/lookup?barcode={MILK}")
    assert got.status_code == 200 and got.json()["market_prices"] == []
    assert selim.get("/api/market").json()["detail"] == "child_not_allowed"


def test_every_import_can_be_removed_and_only_what_it_alone_brought_goes(client):
    c, folder = client
    admin, _ = admin_and_member(c, folder)
    first = market_in(c, f"code,product_name,market,price\n{MILK},Milk,Aldi,0.99\n{BUTTER},Butter,Aldi,2.49\n{BREAD},Brod,Aldi,1.49\n", "a.csv", data_date="2026-10-01")
    c.put("/api/market/entry", json={"by": admin, "key": "b" + BREAD, "name": "Brot"})  # a person corrected the bread
    second = market_in(c, f"code,product_name,market,price\n{MILK},Whole milk,Aldi,1.09\n{MILK},Whole milk,Rewe,1.19\n", "b.csv", data_date="2026-11-01")
    # The older import goes: the butter and its price, which only it brought. The milk a later file changed stays, and so
    # does the bread a person corrected (its price goes: no one corrected that).
    removed = c.post(f"/api/market/imports/{first['id']}/undo")
    assert removed.status_code == 200 and removed.json()["removed"] == {"products": 1, "prices": 2}
    assert {r["key"]: r["name"] for r in market_rows(folder)} == {"b" + MILK: "Whole milk", "b" + BREAD: "Brot"}
    assert [(p["market"], p["price_cents"]) for p in market_rows(folder, "market_prices")] == [("Aldi", 109), ("Rewe", 119)]
    shown = {i["id"]: i for i in c.get("/api/market").json()["imports"]}
    assert shown[first["id"]]["undone_at"] and not shown[first["id"]]["can_undo"] and shown[second["id"]]["can_undo"]
    assert c.post(f"/api/market/imports/{first['id']}/undo").status_code == 409  # once is enough
    # The newest is still taken back exactly; what the removed file alone brought doesn't come back with it.
    assert c.post(f"/api/market/imports/{second['id']}/undo").status_code == 200
    assert {r["key"]: r["name"] for r in market_rows(folder)} == {"b" + BREAD: "Brot"} and market_rows(folder, "market_prices") == []


def test_after_undoing_the_newest_an_older_import_can_still_be_removed(client):
    """The old bug: only MAX(id) could be taken back, even once it was undone, so older imports never could."""
    c, folder = client
    first = market_in(c, f"code,product_name\n{MILK},Milk\n", "a.csv", data_date="2026-10-01")
    second = market_in(c, f"code,product_name\n{BUTTER},Butter\n", "b.csv", data_date="2026-11-01")
    assert c.post(f"/api/market/imports/{second['id']}/undo").status_code == 200
    assert c.post(f"/api/market/imports/{first['id']}/undo").status_code == 200
    assert market_rows(folder) == [] and all(i["undone_at"] for i in c.get("/api/market").json()["imports"])


def test_removing_market_data_never_touches_the_familys_own_data(client):
    """Market data lives in its own tables. Importing, undoing and removing never change products, receipts, purchases,
    additions or stock: the family's own data is the truth."""
    c, folder = client
    d = scan(c)
    lines = [{"name": "Vollmilch", "quantity": 1, "price_cents": 119, "category": "food", "barcode": MILK, "pack_amount": 1, "pack_unit": "l"}]
    assert confirm(c, d, lines=lines, total_cents=119).status_code == 201
    assert c.post("/api/additions", json={"name": "Butter", "quantity": 2, "category": "food", "barcode": BUTTER, "price_cents": 249}).status_code == 201
    own = ("products", "receipts", "purchases", "additions", "stock_events", "names")

    def snapshot():
        conn = db.connect(folder / "household.db")
        try:
            return {t: [tuple(r) for r in conn.execute(f"SELECT * FROM {t} ORDER BY rowid")] for t in own}
        finally:
            conn.close()
    before = snapshot()
    assert before["products"] and before["purchases"] and before["additions"] and before["stock_events"]
    first = market_in(c, f"code,product_name,market,price\n{MILK},Milk,Aldi,0.99\n{BUTTER},Butter,Aldi,2.49\n", "a.csv", data_date="2026-10-01")
    second = market_in(c, f"code,product_name,market,price\n{MILK},Vollmilch,Rewe,1.19\n", "b.csv", data_date="2026-11-01")
    assert snapshot() == before
    assert c.post(f"/api/market/imports/{first['id']}/undo").status_code == 200  # removed (older)
    assert snapshot() == before
    assert c.post(f"/api/market/imports/{second['id']}/undo").status_code == 200  # undone (newest)
    assert snapshot() == before and market_rows(folder) == [] and market_rows(folder, "market_prices") == []
    assert c.get("/api/stock").json() and c.get("/api/purchases").status_code == 200


def test_only_an_admin_removes_an_import(tmp_path, ollama):
    app = create_app(tmp_path, FakeReader())
    hanna, lena = TestClient(app), TestClient(app)
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "de"}).json()["id"] for n in ("Hanna", "Lena")}
    hanna.put(f"/api/people/{ids['Lena']}", json={"by": ids["Hanna"], "name": "Lena", "language": "de", "role": "member"})
    hanna.post("/api/session", json={"person_id": ids["Hanna"]})
    lena.post("/api/session", json={"person_id": ids["Lena"]})
    first = market_in(hanna, f"code,product_name\n{MILK},Milk\n", "a.csv", data_date="2026-10-01")
    market_in(hanna, f"code,product_name\n{BUTTER},Butter\n", "b.csv", data_date="2026-11-01")
    assert pin.admin_only("POST", f"/api/market/imports/{first['id']}/undo")
    assert lena.post(f"/api/market/imports/{first['id']}/undo").json()["detail"] == "admin_only"
    assert hanna.post(f"/api/market/imports/{first['id']}/undo").status_code == 200


def test_removing_an_import_keeps_what_a_later_file_also_has(client):
    """A later file with the same row, unchanged on the same date or older, takes it over: removing the first file keeps
    it, with the later file's prices still shown when scanning. Undoing the later file gives it back to the first."""
    c, folder = client
    first = market_in(c, f"code,product_name,market,price\n{MILK},Milch,Aldi,0.99\n", "a.csv", data_date="2026-10-01")
    second = market_in(c, f"code,product_name,market,price\n{MILK},Milch,Aldi,0.99\n{BREAD},Brot,Aldi,1.49\n{MILK},Milch,Rewe,1.09\n", "b.csv", data_date="2026-10-01")
    assert second["counts"]["unchanged"] == 1  # still counted as unchanged
    rows = {r["key"]: r for r in market_rows(folder)}
    assert rows["b" + MILK]["import_id"] == second["id"] and rows["b" + MILK]["first_import_id"] == first["id"] and rows["b" + MILK]["name"] == "Milch"
    # The exact undo of the later file puts the row back as the first file's.
    assert c.post(f"/api/market/imports/{second['id']}/undo").status_code == 200
    assert {r["key"]: r["import_id"] for r in market_rows(folder)} == {"b" + MILK: first["id"]}
    assert [(p["market"], p["import_id"]) for p in market_rows(folder, "market_prices")] == [("Aldi", first["id"])]
    third = market_in(c, f"code,product_name,market,price\n{MILK},Milch,Aldi,0.99\n{BREAD},Brot,Aldi,1.49\n{MILK},Milch,Rewe,1.09\n", "c.csv", data_date="2026-10-01")
    assert c.post(f"/api/market/imports/{first['id']}/undo").status_code == 200  # removed: older now
    assert {r["key"] for r in market_rows(folder)} == {"b" + MILK, "b" + BREAD}
    hints = c.get(f"/api/lookup?barcode={MILK}").json()
    assert hints["market"]["name"] == "Milch" and {(h["market"], h["price_cents"]) for h in hints["market_prices"]} == {("Aldi", 99), ("Rewe", 109)}
    assert all(p["import_id"] == third["id"] for p in market_rows(folder, "market_prices"))


def test_removing_an_import_keeps_what_a_later_but_older_file_has(client):
    """A file imported later but with older data changes nothing, yet it has the row too: removing the newer data's file
    keeps the row (and its values) as long as another file has it."""
    c, folder = client
    first = market_in(c, f"code,product_name,market,price\n{MILK},Vollmilch,Aldi,1.09\n", "new.csv", data_date="2026-11-01")
    second = market_in(c, f"code,product_name,market,price\n{MILK},Milch,Aldi,0.99\n", "old.csv", data_date="2026-10-01")
    assert second["counts"]["older"] == 1
    rows = market_rows(folder)
    assert rows[0]["name"] == "Vollmilch" and rows[0]["data_date"] == "2026-11-01" and rows[0]["import_id"] == second["id"]
    assert c.post(f"/api/market/imports/{first['id']}/undo").status_code == 200
    assert [r["name"] for r in market_rows(folder)] == ["Vollmilch"] and [p["price_cents"] for p in market_rows(folder, "market_prices")] == [109]
    assert c.get(f"/api/lookup?barcode={MILK}").json()["market_prices"][0]["price_cents"] == 109


def test_the_names_language_is_the_one_of_the_file_that_brought_the_name(client):
    """A price list without names, or an English list read later, doesn't change which language a German name is in."""
    c, folder = client
    market_in(c, f"code,product_name\n{MILK},Vollmilch mit Honig und Äpfeln\n", "de.csv", data_date="2026-10-01")
    market_in(c, f"code,market,price\n{MILK},Aldi,0.99\n", "p.csv", data_date="2026-10-05")  # newest writer, no names
    assert c.get(f"/api/lookup?barcode={MILK}").json()["market"]["name_language"] == "de"
    market_in(c, f"code,product_name,brands\n{MILK},,Hof\n", "brand.csv", data_date="2026-10-06", app_language="en")  # names column, but empty here
    assert c.get(f"/api/lookup?barcode={MILK}").json()["market"]["name_language"] == "de"
    market_in(c, f"code,product_name\n{MILK},Whole milk with honey and apples\n", "en.csv", data_date="2026-10-07")
    got = c.get(f"/api/lookup?barcode={MILK}").json()["market"]
    assert (got["name"], got["name_language"]) == ("Whole milk with honey and apples", "en")


def test_a_price_chip_is_one_packs_price_whatever_the_item_is_sold_as():
    """The chip's arithmetic, run in node from the page's own code: per pack or piece as it is; by weight or volume per kg
    or litre when the list knows the pack size, else the total for one pack."""
    import shutil
    import subprocess
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    web = pathlib.Path(__file__).resolve().parent.parent / "household" / "web"
    core, stock = (web / "core.js").read_text("utf-8"), (web / "pages" / "stock.js").read_text("utf-8")
    pick = lambda text, start, end: text[text.index(start):text.index(end, text.index(start))]  # noqa: E731
    code = "\n".join([re.search(r"const PIECE_WORDS = .*", core)[0], pick(core, "const plainUnit", "const shortUnit"),
                      pick(stock, "const BASE_FACTOR", "function priceHints"), """
const h = (price_cents, pack_amount, pack_unit) => ({ price_cents, pack_amount, pack_unit });
console.log(JSON.stringify([
  hintPrice({ unit: "", pack_unit: "g", pack_amount: 500 }, h(165, 500, "g")),
  hintPrice({ unit: "", pack_unit: null }, h(165, 500, "g")),
  hintPrice({ unit: "kg" }, h(165, 500, "g")),
  hintPrice({ unit: "g" }, h(199, 250, "g")),
  hintPrice({ unit: "l" }, h(99, 1.5, "l")),
  hintPrice({ unit: "ml" }, h(129, 33, "cl")),
  hintPrice({ unit: "kg" }, h(165, null, null)),
  hintPrice({ unit: "kg" }, h(165, 6, "piece")),
]));"""])
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [{"per": 165}, {"per": 165}, {"per": 330}, {"per": 796}, {"per": 66}, {"per": 391},
                                      {"total": 165}, {"total": 165}]


def test_nothing_is_imported_by_default_and_no_dataset_ships():
    """Hadi, 11 December 2026: no market data is imported by default, ever. The product list lives on its own branch
    and the page only shows the address; a family member brings the file and taps Import. 0.1.174 had already stopped
    shipping a dataset but kept the machinery for one (market.BUILT_IN, household/basedata, source=builtin and a
    first-start background import in __main__.first_lists). All of it is gone, so "imports nothing by itself" is the
    shape of the code, not an empty dictionary that could be filled again. This check fails if any of it comes back."""
    import household.__main__ as start

    for gone in ("BUILT_IN", "BASEDATA", "built_in", "import_built_in"):
        assert not hasattr(market, gone), f"market.{gone} is back: Yusri would import data without being asked"
    assert not (pathlib.Path(market.__file__).parent / "basedata").exists(), "a data folder is back in the package"
    assert not hasattr(start, "first_lists"), "the first-start import is back in __main__"
    main = pathlib.Path(start.__file__).read_text()
    for word in ("first-lists", "import_built_in", "first_lists"):
        assert word not in main, f"{word!r} is back in __main__: a start must import nothing"
    # The only two places a file can come from are a person's upload and the folder a person puts files in.
    assert MarketImportIn.model_fields["source"].metadata[0].pattern == "^(upload|folder)$"
    # No page text promises a shipped list any more, in either language.
    en, de = text_tables(page_js())
    for table in (en, de):
        assert "mk_builtin" not in table


def test_a_brand_new_home_starts_with_no_market_data(client):
    """Measured, not read: a database made from scratch answers with an empty market base and no import behind it."""
    c, folder = client
    shown = c.get("/api/market").json()
    assert shown["products"] == 0 and shown["prices"] == 0 and shown["imports"] == []
    assert market_rows(folder) == [] and market_rows(folder, "market_prices") == []


def test_a_file_packed_with_xz_is_read_and_a_bomb_is_stopped(monkeypatch):
    import lzma

    packed = lzma.compress(f"code,product_name\n{MILK},Milk\n".encode())
    assert market.read_table(packed, "list.csv.xz")[2] == [[MILK, "Milk"]]
    with pytest.raises(market.MarketError, match="market_format"):
        market.read_table(market.XZ_MAGIC + b"broken", "list.csv.xz")
    monkeypatch.setattr(market, "UNPACKED_MOST", 1000)
    with pytest.raises(market.MarketError, match="market_sheet_big"):
        market.read_table(lzma.compress(b"code,product_name\n" + b"4000000000013,Milk\n" * 1000), "big.csv.xz")
