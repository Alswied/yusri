# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Market data from Excel files (#16). Every file is made here, in the test: no real price list is committed."""
import io
import zipfile
from datetime import datetime

import openpyxl

from shared import *  # noqa: F403

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def book(*sheets) -> bytes:
    """An .xlsx with the given sheets, each (title, rows)."""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for title, rows in sheets:
        ws = wb.create_sheet(title)
        for row in rows:
            ws.append(row)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def send(c, data: bytes, name="preise.xlsx", **options):
    return c.post("/api/market/preview", files={"file": (name, data, XLSX)}, data={"options": json.dumps(options)})


def test_an_excel_sheet_is_read_like_a_csv_file():
    data = book(("Preise", [["EAN", "Bezeichnung", "Inhalt", "Markt", "Preis", "Stand", None],
                            [int(MILK), "Vollmilch", "1 l", "Rewe", 1.5, datetime(2026, 11, 20), None],
                            [None, None, None, None, None, None, None],
                            [BUTTER, "Butter", "250 g", "Aldi", 2, None, None]]))
    kind, headers, rows = market.read_table(data, "preise.xlsx")
    assert kind == "xlsx" and headers == ["EAN", "Bezeichnung", "Inhalt", "Markt", "Preis", "Stand"]
    assert rows == [[MILK, "Vollmilch", "1 l", "Rewe", "1.50", "2026-11-20"], [BUTTER, "Butter", "250 g", "Aldi", "2", ""]]  # the empty row is gone
    assert market.columns(headers) == {"barcode": 0, "name": 1, "pack": 2, "market": 3, "price": 4, "date": 5}


def test_only_the_values_excel_saved_are_read_never_a_formula():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["code", "name", "price"])
    ws.append([MILK, "Milk", "=1+1"])  # never worked out again: openpyxl saves no value for it, so it reads as empty
    ws.append([BUTTER, '=HYPERLINK("http://example.com","Butter")', 1.29])
    out = io.BytesIO()
    wb.save(out)
    rows = market.read_table(out.getvalue(), "f.xlsx")[2]
    assert rows == [[MILK, "Milk", ""], [BUTTER, "", "1.29"]]


def test_a_person_picks_the_sheet_and_the_first_is_read_until_then(client):
    c, folder = client
    data = book(("Notes", [["just", "words"], ["nothing", "here"]]), ("Prices", [["code", "name", "market", "price"], [MILK, "Milk", "Rewe", 1.19]]))
    assert market.sheets(data) == ["Notes", "Prices"]
    first = send(c, data).json()
    assert first["format"] == "xlsx" and first["sheets"] == ["Notes", "Prices"] and first["sheet"] == "Notes" and first["rows"] == 1
    picked = send(c, data, sheet="Prices").json()
    assert picked["sheet"] == "Prices" and picked["kind"] == "prices" and picked["fields"]["price"]["filled"] == 1
    assert send(c, data, sheet="Gone").json()["sheet"] == "Notes"  # a name that isn't there reads the first
    done = c.post("/api/market/import", json={"source": "upload", "name": "preise.xlsx", "options": {"sheet": "Prices"}}).json()
    assert done["counts"]["new"] == 1 and [(p["market"], p["price_cents"]) for p in market_rows(folder, "market_prices")] == [("Rewe", 119)]
    assert not (folder / "import" / ".uploads" / "preise.xlsx").exists()
    one = send(c, book(("Only", [["code", "name"], [MILK, "Milk"]]))).json()
    assert one["sheets"] == ["Only"] and one["sheet"] == "Only"
    csv_seen = market_file(c, f"code,name\n{MILK},Milk\n").json()
    assert csv_seen["sheets"] == [] and csv_seen["sheet"] is None


def test_an_excel_file_in_the_import_folder_is_read_and_stays(client):
    c, folder = client
    (folder / "import").mkdir(exist_ok=True)
    (folder / "import" / "liste.xlsx").write_bytes(book(("A", [["code", "name"], [MILK, "Milk"]])))
    seen = c.post("/api/market/preview", data={"source": "folder", "name": "liste.xlsx", "options": "{}"}).json()
    assert seen["format"] == "xlsx" and seen["counts"]["new"] == 1
    c.post("/api/market/import", json={"source": "folder", "name": "liste.xlsx", "options": {}})
    assert (folder / "import" / "liste.xlsx").exists()


def zipped(parts: dict[str, bytes], level=zipfile.ZIP_DEFLATED) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", level) as z:
        for name, body in parts.items():
            z.writestr(name, body)
    return out.getvalue()


def test_a_hostile_or_broken_excel_file_is_refused_unread(client, monkeypatch):
    c, _ = client
    good = book(("A", [["code", "name"], [MILK, "Milk"]]))
    # A zip bomb: a few KB that would unpack to far more than any price list. Measured before anything is unpacked.
    bomb = zipped({"xl/workbook.xml": b"<workbook/>", "xl/sharedStrings.xml": b"\0" * (20 * 1024 * 1024)})
    assert len(bomb) < 100_000
    with pytest.raises(market.MarketError, match="market_sheet_big"):
        market.read_table(bomb, "bomb.xlsx")
    assert send(c, bomb).json()["detail"] == "market_sheet_big"
    monkeypatch.setattr(market, "SHEET_UNPACKED", 1000)
    with pytest.raises(market.MarketError, match="market_sheet_big"):
        market.read_table(good, "a.xlsx")
    monkeypatch.undo()
    # More rows than Excel itself holds: reading stops there.
    monkeypatch.setattr(market, "SHEET_ROWS", 2)
    with pytest.raises(market.MarketError, match="market_sheet_big"):
        market.read_table(book(("A", [["code"], [MILK], [BUTTER]])), "a.xlsx")
    monkeypatch.undo()
    # Columns stop at SHEET_COLUMNS, however wide a sheet says it is.
    wide = market.read_table(book(("A", [[f"c{i}" for i in range(500)], list(range(500))])), "a.xlsx")
    assert len(wide[1]) == market.SHEET_COLUMNS and len(wide[2][0]) == market.SHEET_COLUMNS
    # Other zips, broken parts, old .xls and an .xlsx with nothing in it say what to do instead.
    for bad, name in ((zipped({"content.xml": b"<x/>"}), "a.ods"), (zipped({"content.xml": b"<x/>"}), "a.xlsx"),
                      (zipped({"xl/workbook.xml": b"not xml"}), "a.xlsx"), (b"PK\x03\x04broken", "a.xlsx"),
                      (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 100, "a.xls"), (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 100, "a.csv")):
        assert send(c, bad, name).json()["detail"] == "market_format", name
    assert send(c, book(("A", [["code", "name"]]))).json()["detail"] == "market_empty"
    # An entity that would expand a billion times, inside the sheet itself: Python's XML reader refuses it, never expands it.
    entities = b'<!DOCTYPE worksheet [<!ENTITY a "aaaaaaaaaa">' + b"".join(
        f'<!ENTITY {chr(98 + i)} "{("&" + chr(97 + i) + ";") * 10}">'.encode() for i in range(8)) + b"]>"
    hurt = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(good)) as src, zipfile.ZipFile(hurt, "w", zipfile.ZIP_DEFLATED) as out:
        for item in src.infolist():
            body = src.read(item)
            if item.filename == "xl/worksheets/sheet1.xml":
                assert b"Milk" in body
                body = entities + body.replace(b"Milk", b"&i;")
            out.writestr(item, body)
    with pytest.raises(market.MarketError, match="market_format"):
        market.read_table(hurt.getvalue(), "a.xlsx")
    import xml.etree.ElementTree as ET
    with pytest.raises(ET.ParseError, match="amplification"):  # the reason, so this test can't pass for another one
        ET.fromstring(zipfile.ZipFile(hurt).read("xl/worksheets/sheet1.xml"))
    assert send(c, hurt.getvalue()).json()["detail"] == "market_format"


def test_the_size_limit_is_checked_before_an_excel_file_is_read(client, monkeypatch):
    c, _ = client
    monkeypatch.setattr(market, "_from_xlsx", lambda *a: pytest.fail("read a file over the limit"))
    import household.routes.market as routes
    monkeypatch.setitem(routes.register.__globals__, "MAX_MARKET_FILE", 100)
    assert send(c, book(("A", [["code"], [MILK]]))).status_code == 413
