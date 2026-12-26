# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Market data a person brings as a file: products, and prices per market. Yusri fetches nothing itself.

A file is read (CSV, TSV, JSON, or one sheet of an Excel file), its columns are guessed, and a plan says how full each field is and what an
import would do: new, updated, unchanged, skipped. Nothing is saved until a person imports. Code cleans every
row; no AI is involved. The rules, all in `plan`:

- One row per item. The key is the barcode, or name + brand + pack size when there's none (less certain).
- A newer row replaces the stored one. A blank never erases a value. An older file changes nothing.
- The same item twice in one file: the fuller row is kept.
- Wrong check digits, in-store codes for weighed goods, and prices that can't be right are left out and counted.
- A price is per item, market and kind (normal or offer). An offer never replaces the normal price.
- The newest import can be taken back exactly: `market_undo` holds what it changed. Any older import can be removed:
  what only it brought goes (entries and prices no later import changed and no person corrected), the rest stays.
- The names' language (German or English) is told by an Open Food Facts file's columns, else guessed from the words,
  and a person can change it. A scan under Stock → Add puts the name into the box of its language.
- A value a person typed (`edit`) is marked in `fixed`: no import changes it, and undoing an import leaves it as typed.
"""

import csv
import io
import json
import re
import threading
import unicodedata
from collections import Counter
from datetime import date, datetime, timedelta, timezone

from . import db, names, same_name, similar
from .details import LANGS, home_exponent, slot
from .barcode import valid
from .receipts import cents, iso_date

FIELDS = ("barcode", "name", "brand", "pack", "category", "market", "price", "kind", "valid_from", "valid_to", "date")
CHOICES = ("name", "brand", "pack", "category", "price")  # what a person can leave out; the barcode is the key
STALE_DAYS = 56  # data older than this gets a hint
OLD_DAYS = 26 * 7  # older market prices are shown greyed and never count
OFFER_OPEN_DAYS = 14  # an offer without an end date counts this long from its date
FAR_OFF = 3  # a price this many times the stored one, or that fraction of it, waits for a person
MOST_CENTS = 100_000
WEIGHED = {"21", "22", "23", "24", "25", "26", "27", "28", "29"}  # German tills: price or weight in the code
OFFER_WORDS = ("offer", "angebot", "aktion", "sale", "promo", "deal", "rabatt")
OFFER_DAYS = 7  # an offer with no end date counts for one leaflet week from its date
BARCODE_PARTS = {"ean", "ean13", "gtin", "gtin13", "barcode", "upc"}  # a column named ean_barcode or gtin_code is a barcode too
WORDS = {
    "barcode": "code barcode ean gtin ean13 ean_13 gtin13 upc strichcode ean_code",
    "name": "product_name name produkt produktname artikel artikelname bezeichnung title titel product",
    "brand": "brands brand marke hersteller",
    "pack": "quantity pack pack_size menge inhalt grosse groesse size packung gebinde fullmenge",
    "category": "main_category category categories kategorie warengruppe",
    "market": "market markt store stores handler haendler retailer chain shop laden kette",
    "price": "price preis price_eur preis_eur betrag",
    "kind": "kind price_kind price_type preisart art type",
    "valid_from": "valid_from from gultig_ab gueltig_ab ab start von",
    "valid_to": "valid_to valid_until until bis gultig_bis gueltig_bis end",
    "date": "date datum price_date stand updated updated_at last_modified_t last_modified",
}
PACK = re.compile(r"(?:(\d+)\s*[x×*]\s*)?(\d+(?:[.,]\d+)?)\s*(kg|gr|g|ml|cl|dl|liter|litre|l|stück|stueck|stuck|stk|st|pcs|pc|pieces|piece)\b", re.I)
UNITS = {"gr": "g", "liter": "l", "litre": "l", "stück": "piece", "stueck": "piece", "stuck": "piece", "stk": "piece", "st": "piece",
         "pcs": "piece", "pc": "piece", "pieces": "piece"}
TO_BASE = {"g": (0.001, "kg"), "kg": (1, "kg"), "ml": (0.001, "l"), "cl": (0.01, "l"), "l": (1, "l"), "piece": (1, "piece")}
PRODUCT_COLUMNS = ("key", "barcode", "name", "plain", "brand", "pack_amount", "pack_unit", "pack_text", "category", "data_date", "import_id", "first_import_id",
                   "fixed", "fixed_by", "fixed_at", "name_import_id")
NEW = "new"  # in a planned row's name_import_id: the import being saved brought the name
EDITABLE = ("name", "brand", "pack", "category")  # what a person can correct by hand; the barcode is the key
FIELD_COLUMNS = {"name": ("name", "plain", "name_import_id"), "brand": ("brand",), "pack": ("pack_amount", "pack_unit", "pack_text"), "category": ("category",)}
PRICE_COLUMNS = ("key", "market", "kind", "price_cents", "valid_from", "valid_to", "data_date", "import_id", "first_import_id")


class MarketError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _header(text) -> str:
    plain = unicodedata.normalize("NFKD", str(text or "").casefold().replace("ß", "ss"))
    return re.sub(r"[^a-z0-9]+", "_", "".join(ch for ch in plain if not unicodedata.combining(ch))).strip("_")


# Files that come with Yusri, in household/basedata. **Yusri ships no data today** (0.1.174): the product list for
# Germany moved to its own repository, beside its own licence, so a change to a source's terms never waits for an app
# release. The machinery stays on the server side: to ship a file again, put it in household/basedata, add its entry
# below, and bring back the few lines in web/pages/market.js that drew the "Comes with Yusri" buttons. The family
# imports one like a brought file and removes it like any other import. Yusri still fetches nothing.
XZ_MAGIC = b"\xfd7zXZ\x00"
UNPACKED_MOST = 300 * 1024 * 1024  # as large as a file may be unpacked: a few KB that unpack to GBs is a bomb, not a list


def _unxz(data: bytes) -> bytes:
    """An xz file unpacked, stopping at UNPACKED_MOST, so a small file can't fill the memory."""
    import lzma

    unpacker = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
    try:
        out = unpacker.decompress(data, max_length=UNPACKED_MOST)
    except lzma.LZMAError:
        raise MarketError("market_format") from None
    if not unpacker.eof:
        raise MarketError("market_sheet_big")
    return out


def read_table(data: bytes, filename: str = "", sheet: str | None = None) -> tuple[str, list[str], list[list]]:
    """The file as a header and rows, whatever it was: comma, semicolon, tab or bar separated, JSON, or an Excel sheet.
    A table packed with xz (as Yusri's built-in product base is) is unpacked first, up to UNPACKED_MOST."""
    if data[:6] == XZ_MAGIC:
        data, filename = _unxz(data), filename.removesuffix(".xz")
    if data[:2] == b"PK" and filename.lower().endswith((".xlsx", ".xlsm")):
        return ("xlsx", *_from_xlsx(data, sheet))
    if data[:2] == b"PK" or data[:4] == b"%PDF" or data[:2] == b"\x1f\x8b" or data[:4] == b"\xd0\xcf\x11\xe0" or filename.lower().endswith(
            (".xlsx", ".xlsm", ".xls", ".ods", ".pdf", ".zip", ".gz")):
        raise MarketError("market_format")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")  # what older German spreadsheets save
    start = text.lstrip()[:1]
    if start in ("[", "{"):
        return ("json", *_from_json(text))
    first = next((line for line in text.splitlines() if line.strip()), "")
    delimiter = max("\t;,|", key=first.count)
    if not first.count(delimiter):
        raise MarketError("market_format")
    csv.field_size_limit(10_000_000)
    rows = _rows(text, delimiter)
    if len(rows) < 2:
        raise MarketError("market_empty")
    headers, body = _one_name([h.strip() for h in rows[0]], rows[1:])
    return ("tsv" if delimiter == "\t" else "csv", headers, body)


def _rows(text: str, delimiter: str) -> list[list[str]]:
    """The file's rows. Some tab files from open data carry stray quote marks, so a quote there is just a letter; others
    (Open Food Facts' downloads) quote a field with a line break in it. A tab file is read both ways, and quotes count only
    when they leave fewer rows that aren't as wide as the header, so a product is never cut in two."""
    def read(quoting):
        return [row for row in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, quoting=quoting) if any(cell.strip() for cell in row)]
    if delimiter != "\t":
        return read(csv.QUOTE_MINIMAL)
    plain = read(csv.QUOTE_NONE)
    try:
        quoted = read(csv.QUOTE_MINIMAL)
    except csv.Error:
        return plain
    broken = lambda rows: sum(len(r) != len(rows[0]) for r in rows[1:]) if rows else 0  # noqa: E731
    return quoted if len(quoted) > 1 and broken(quoted) < broken(plain) else plain


NAME_IN = re.compile(r"^product_name_([a-z]{2})$", re.I)


def _one_name(headers: list[str], rows: list[list[str]]) -> tuple[list[str], list[list[str]]]:
    """A file with a name per language only (product_name_de, product_name_en, as Open Food Facts gives) gets one Name
    column: the most filled language first, the others for products named only in another language."""
    if any(_header(h) == "product_name" for h in headers):
        return headers, rows
    langs = [i for i, h in enumerate(headers) if NAME_IN.match(h.strip())]
    if not langs:
        return headers, rows
    langs.sort(key=lambda i: -sum(1 for r in rows if i < len(r) and r[i].strip()))
    width = len(headers)  # the new column goes after the last, so short rows are padded first
    named = [(r + [""] * width)[:width] + [next((r[i].strip() for i in langs if i < len(r) and r[i].strip()), "")] for r in rows]
    return headers + ["product_name"], named


LANGUAGES = ("de", "en")
# Plain words that say which language a list of food names is in, written without accents (see `_plain_words`).
GERMAN = set("""und mit ohne vollmilch milch kase brot brotchen wurst schinken sahne joghurt quark saft wasser bier wein kaffee
tee zucker mehl nudeln reis eier apfel apfelsaft kartoffeln tomaten gurke gurken zwiebeln hahnchen huhn rind schwein fleisch
fisch lachs schokolade keks kekse gebaeck honig marmelade konfituere senf essig ol salz pfeffer gemuse obst bananen erdbeer
erdbeeren frisch fettarm natur stuck packung dose flasche tafel getrank gewurz suss sauer scheiben vollkorn weizen roggen
hafer haferflocken mineralwasser sprudel limonade fruchte frucht kirsche kirschen pfirsich birne birnen""".split())
ENGLISH = set("""and with without milk cheese bread sausage ham cream yogurt yoghurt juice water beer wine coffee tea sugar flour
pasta noodles rice egg eggs apple apples potatoes tomatoes cucumber onions chicken beef pork meat fish salmon chocolate
cookies cookie biscuits honey jam mustard vinegar oil salt pepper vegetables fruit fruits bananas strawberry strawberries
fresh organic semi skimmed whole drink sweet sour slices wholemeal wheat rye oats sparkling lemonade cherry cherries peach
pear pears""".split())


def _plain_words(text: str) -> list[str]:
    plain = unicodedata.normalize("NFKD", text.casefold().replace("ß", "ss"))
    return re.findall(r"[a-z]+", "".join(ch for ch in plain if not unicodedata.combining(ch)))


def name_language(headers: list[str], rows: list[list], at: int | None, fallback: str) -> str:
    """The language of the names in column `at`: "de" or "en". An Open Food Facts file says it (product_name_de, or for
    one name per product the language column most of its names came from); otherwise the words tell, and when they
    don't, `fallback` (the app's language)."""
    fallback = slot(fallback) if fallback in LANGS else "en"  # a French, Spanish or Arabic page reads the local slot
    if at is None or at >= len(headers):
        return fallback
    told = NAME_IN.match(headers[at].strip())
    if told:
        return told[1].casefold() if told[1].casefold() in LANGUAGES else fallback
    per_language = [(i, m[1].casefold()) for i, h in enumerate(headers) if i != at and (m := NAME_IN.match(h.strip()))]
    if per_language:  # the merged name, or a file with product_name beside product_name_de: where most names came from
        votes = Counter()
        for row in rows[:20_000]:
            name = row[at].strip() if at < len(row) else ""
            found = next((lang for i, lang in per_language if name and i < len(row) and row[i].strip() == name), None)
            if found:
                votes[found] += 1
        if votes:
            top = votes.most_common(1)[0][0]
            return top if top in LANGUAGES else fallback
    german = english = 0
    for row in rows[:5_000]:
        name = row[at] if at < len(row) else ""
        if not name or not name.strip():
            continue
        german += 2 * sum(ch in "äöüÄÖÜß" for ch in name)
        for word in _plain_words(name):
            german += word in GERMAN
            english += word in ENGLISH
    if german >= 3 and german >= 1.5 * english:
        return "de"
    if english >= 3 and english >= 1.5 * german:
        return "en"
    return fallback


def _from_json(text: str) -> tuple[list[str], list[list]]:
    try:
        loaded = json.loads(text)
    except ValueError:
        try:
            loaded = [json.loads(line) for line in text.splitlines() if line.strip()]  # one object per line
        except ValueError:
            raise MarketError("market_format") from None
    if isinstance(loaded, dict):
        loaded = next((v for v in loaded.values() if isinstance(v, list)), [loaded])
    items = [x for x in loaded if isinstance(x, dict)] if isinstance(loaded, list) else []
    if not items:
        raise MarketError("market_empty")
    headers = list(dict.fromkeys(k for item in items[:500] for k in item))
    cell = lambda v: "" if v is None else ", ".join(map(str, v)) if isinstance(v, list) else str(v)
    return headers, [[cell(item.get(h)) for h in headers] for item in items]


# An Excel file is a zip of XML parts, and one someone else made may be built to hurt: a few KB that unpack to GBs, a
# million columns, a formula. So the parts are measured before anything is unpacked, the file is opened read-only
# for values only (the numbers Excel saved; no formula is worked out, no macro runs, no link is followed), and rows
# and columns stop at Excel's own limits and SHEET_COLUMNS.
SHEET_ROWS = 1_048_576  # Excel's own most
SHEET_COLUMNS = 200  # a product list has a dozen; open-data exports about 200
SHEET_UNPACKED = 1024 * 1024 * 1024  # all the parts together, unpacked
SHEET_SQUEEZE = 200  # a part that unpacks to more than this many times its size is a zip bomb, not a price list


def _xlsx_book(data: bytes):
    import zipfile

    try:
        parts = zipfile.ZipFile(io.BytesIO(data)).infolist()
    except (zipfile.BadZipFile, ValueError):
        raise MarketError("market_format") from None
    if not any(p.filename == "xl/workbook.xml" for p in parts):
        raise MarketError("market_format")  # another kind of zip (an .ods, a folder)
    if sum(p.file_size for p in parts) > SHEET_UNPACKED or any(p.file_size > 1024 * 1024 and p.file_size > SHEET_SQUEEZE * max(p.compress_size, 1) for p in parts):
        raise MarketError("market_sheet_big")
    import openpyxl

    try:
        return openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True, keep_links=False, keep_vba=False)
    except MarketError:
        raise
    except Exception:  # a broken or hostile file says nothing about itself
        raise MarketError("market_format") from None


def sheets(data: bytes) -> list[str]:
    """The names of an Excel file's sheets, in their order."""
    book = _xlsx_book(data)
    try:
        return [ws.title for ws in book.worksheets]
    finally:
        book.close()


def _sheet_cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, float):
        if v.is_integer():
            return str(int(v))  # a barcode or a count Excel keeps as a number
        return f"{v:.2f}" if abs(v * 100 - round(v * 100)) < 1e-6 else repr(v)  # 1.5 € is "1.50", read as 150 cents
    if isinstance(v, datetime):
        return v.date().isoformat() if not (v.hour or v.minute or v.second) else v.isoformat(sep=" ")
    if isinstance(v, date):
        return v.isoformat()
    return str(v).strip()


def _from_xlsx(data: bytes, sheet: str | None = None) -> tuple[list[str], list[list]]:
    """One sheet (the first, or the one a person picked) as a header row and rows of text."""
    book = _xlsx_book(data)
    try:
        if not book.worksheets:
            raise MarketError("market_empty")
        ws = next((w for w in book.worksheets if w.title == sheet), book.worksheets[0])
        rows = []
        try:
            for n, values in enumerate(ws.iter_rows(max_col=SHEET_COLUMNS, values_only=True)):
                if n >= SHEET_ROWS:
                    raise MarketError("market_sheet_big")
                row = [_sheet_cell(v) for v in values]
                if any(row):
                    rows.append(row)
        except MarketError:
            raise
        except Exception:
            raise MarketError("market_format") from None
    finally:
        book.close()
    if len(rows) < 2:
        raise MarketError("market_empty")
    headers = rows[0]
    while headers and not headers[-1]:
        headers.pop()  # empty columns at the right edge
    if not headers:
        raise MarketError("market_empty")
    width = len(headers)
    return headers, [(r + [""] * width)[:width] for r in rows[1:]]


def columns(headers: list[str], mapping: dict | None = None) -> dict[str, int]:
    """Which column holds which field: guessed from the header's words, then whatever a person set."""
    plain = [_header(h) for h in headers]
    found: dict[str, int] = {}
    for field in FIELDS:
        for word in WORDS[field].split():
            if word in plain and plain.index(word) not in found.values():
                found[field] = plain.index(word)
                break
    if "barcode" not in found:  # ean_barcode, gtin_code: one of its words says barcode
        part = next((i for i, h in enumerate(plain) if BARCODE_PARTS & set(h.split("_")) and i not in found.values()), None)
        if part is not None:
            found["barcode"] = part
    for field, header in (mapping or {}).items():
        if field not in FIELDS:
            continue
        found.pop(field, None)
        if header in headers:
            found = {f: i for f, i in found.items() if i != headers.index(header)} | {field: headers.index(header)}
    return found


def by_barcode(conn, code) -> dict | None:
    """What an imported product list says about a barcode, for filling in the Add form: its name and that name's language,
    the first brand of a list ("Goldähren, Aldi"), its pack size, and which file and date it came from. None when no list
    has it. A name a person corrected by hand has no known language (it goes into the main box, as typed)."""
    key = canonical(code)
    if not key:
        return None
    # The name's language is that of the import that last brought the name; for entries saved before that was kept, the
    # newest import's, else the first one's.
    row = conn.execute("SELECT p.name, p.brand, p.pack_amount, p.pack_unit, p.data_date, p.fixed, i.filename, "
                       "COALESCE(n.name_language, i.name_language, f.name_language) AS name_language FROM market_products p "
                       "JOIN market_imports i ON i.id = p.import_id LEFT JOIN market_imports f ON f.id = p.first_import_id "
                       "LEFT JOIN market_imports n ON n.id = p.name_import_id "
                       "WHERE p.barcode = ? AND p.name IS NOT NULL", (key,)).fetchone()
    if not row:
        return None
    brand = (row["brand"] or "").split(",")[0].strip() or None
    language = None if "name" in fixed(row) else row["name_language"]
    return {"name": row["name"], "brand": brand, "pack_amount": row["pack_amount"], "pack_unit": row["pack_unit"],
            "data_date": row["data_date"], "source": row["filename"], "name_language": language}


PRICE_HINTS = 6


def prices_for(conn, code, today: date) -> list[dict]:
    """The imported prices for a barcode, newest first, as hints under the Add form's price: offers that ended are left out.
    Each is the price of one pack, with the list's pack size when it has one."""
    key = canonical(code)
    if not key:
        return []
    return [dict(r) for r in conn.execute(
        "SELECT r.market, r.kind, r.price_cents, r.data_date, r.valid_to, p.pack_amount, p.pack_unit FROM market_prices r JOIN market_products p ON p.key = r.key "
        "WHERE p.barcode = ? AND (r.kind = 'normal' OR r.valid_to IS NULL OR r.valid_to >= ?) "
        "ORDER BY r.data_date DESC, r.kind = 'normal', r.market COLLATE NOCASE LIMIT ?", (key, today.isoformat(), PRICE_HINTS))]


def canonical(code) -> str | None:
    """One spelling per barcode: spaces and leading zeros don't make a second item. None if the check digit is wrong."""
    digits = re.sub(r"[\s\-.']", "", str(code or ""))
    if not digits.isdigit() or not digits.strip("0") or len(digits.lstrip("0")) > 14:
        return None
    core = digits.lstrip("0")
    padded = core.zfill(8) if len(core) <= 8 else core.zfill(13) if len(core) <= 13 else core
    return padded if valid(padded) else None


def in_store(code: str) -> bool:
    """Codes a shop prints itself on weighed goods, with the price or weight inside. They mean something else each time.
    Codes starting with 20 and short 8-digit codes stay: discounters print them on their own brands, with no price inside,
    and they're what a phone scans at home."""
    return len(code) == 13 and (code[:2] in WEIGHED or code[:2] == "02")


def pack(text: str) -> tuple[float | None, str | None]:
    """ "6 x 1,5 l" is 9 l, "500g" is 500 g, "5pcs" is 5 pieces. What can't be read stays as text only."""
    m = PACK.search(text or "")
    if not m:
        return None, None
    amount, unit = float(m[2].replace(",", ".")) * int(m[1] or 1), m[3].casefold()
    unit = UNITS.get(unit, unit)
    if unit == "dl":
        amount, unit = amount * 100, "ml"
    return (round(amount, 3), unit) if amount > 0 else (None, None)


def when(text: str, today: date) -> str | None:
    """A date as ISO, also from seconds since 1970. A date in the future counts as today, so it can't block later files."""
    t = (text or "").strip()
    found = None
    if t.isdigit() and 9 <= len(t) <= 10:
        found = datetime.fromtimestamp(int(t), timezone.utc).date().isoformat()
    elif t:
        found = iso_date(t)
    try:
        return min(date.fromisoformat(found), today).isoformat() if found else None
    except ValueError:
        return None


def per_base(price_cents: int, amount: float | None, unit: str | None) -> tuple[int, str] | None:
    """Cents per kg, litre or piece."""
    if not amount or unit not in TO_BASE:
        return None
    factor, base = TO_BASE[unit]
    return round(price_cents / (amount * factor)), base


def plan(conn, headers: list[str], rows: list[list], options: dict, today: date) -> dict:
    """What an import of these rows would do. Reads the database, writes nothing. `apply` saves a plan."""
    cols = columns(headers, options.get("mapping"))
    chosen = set(options.get("fields") or CHOICES) & set(CHOICES)
    require = set(options.get("require") or ()) & set(FIELDS)
    priced = "price" in cols and "price" in chosen
    file_date = when(options.get("data_date") or "", today) or today.isoformat()
    default_market = (options.get("market") or "").strip()
    unusual_ok = bool(options.get("include_unusual"))
    skip_no_price = bool(options.get("skip_no_price"))  # ticked: such a row is left out whole, as before
    named = "name" in cols and "name" in chosen
    language = (options.get("name_language") if options.get("name_language") in LANGUAGES else
                name_language(headers, rows, cols.get("name"), options.get("app_language") or "en")) if named else None
    filled, skipped, no_price, complete, uncertain = Counter(), Counter(), Counter(), 0, 0
    products: dict[str, tuple] = {}
    prices: dict[tuple, tuple] = {}
    at = {f: cols.get(f, -1) for f in FIELDS}
    # A row is complete when every field the file has is filled. A price list needs no names: the barcode says which item.
    no_name, no_brand, no_pack = (priced and f not in cols for f in ("name", "brand", "pack"))

    for row in rows:
        n = len(row)
        get = lambda f: row[at[f]].strip() if 0 <= at[f] < n and row[at[f]] else ""  # noqa: E731
        raw_code, name, brand, pack_raw, category = get("barcode"), get("name"), get("brand"), get("pack"), get("category")
        price_raw, market = get("price"), get("market") or default_market
        amount, unit = pack(pack_raw)
        code = canonical(raw_code) if raw_code else None
        for field, value in (("barcode", code), ("name", name), ("brand", brand), ("pack", amount), ("category", category),
                             ("price", price_raw), ("market", market)):
            filled[field] += bool(value)
        complete += bool(code and (name or no_name) and (brand or no_brand) and (amount or no_pack) and (not priced or (price_raw and market)))
        if raw_code and not code:
            skipped["bad_barcode"] += 1
            continue
        if code and in_store(code):
            skipped["in_store"] += 1
            continue
        if "name" not in chosen:
            name = ""
        if "brand" not in chosen:
            brand = ""
        if "category" not in chosen:
            category = ""
        if "pack" not in chosen:
            pack_raw, amount, unit = "", None, None
        plain = similar.plain(name) if name else ""
        if code:
            key = "b" + code
        elif len(plain) >= 3:
            key = f"n:{plain}|{similar.plain(brand) if brand else ''}|{amount or ''}{unit or ''}"
        else:
            skipped["no_key"] += 1
            continue
        present = {"barcode": code, "name": name, "brand": brand, "pack": amount, "category": category, "price": price_raw, "market": market}
        if any(not present.get(f) for f in require):
            skipped["incomplete"] += 1
            continue
        day = when(get("date"), today) or file_date
        price, priced_row = None, priced
        if priced:
            # A price that can't be used leaves out only the price: the product is still kept with its barcode and name.
            price = cents(price_raw, home_exponent(conn)) if price_raw else None
            valid_from, valid_to = when(get("valid_from"), date.max), when(get("valid_to"), date.max)
            # An offer by its own column, or, in a file without one, by its category ("Angebot · Obst", as marktguru marks it).
            said = get("kind") if "kind" in cols else get("category")
            kind = "offer" if valid_to or any(w in said.casefold() for w in OFFER_WORDS) else "normal"
            if kind == "offer" and not valid_to:  # an offer without an end ends a leaflet week after its date
                valid_to = (date.fromisoformat(day) + timedelta(days=OFFER_DAYS)).isoformat()
            why = ("bad_price" if price_raw else "no_price") if price is None or price <= 0 else "no_market" if not market \
                else "expired" if valid_to and valid_to < today.isoformat() else None
            if why and skip_no_price:
                skipped[why] += 1
                continue
            if why:
                no_price[why] += 1
                priced_row = False
        score = bool(name) + bool(brand) + bool(amount) + bool(category)
        new = (code, name or None, plain or None, brand or None, amount, unit, (pack_raw[:40] or None) if not amount else None, category or None, day, score)
        old = products.get(key)
        if old is None:
            uncertain += not code
            products[key] = new
        elif (new[9], new[8]) >= (old[9], old[8]):
            products[key] = new
        if priced_row:
            slot = (key, market.casefold(), kind)
            before = prices.get(slot)
            if before is not None:
                skipped["duplicate"] += 1
            if before is None or day >= before[4]:
                prices[slot] = (market, price, valid_from, valid_to, day)
        elif old is not None and not priced:
            skipped["duplicate"] += 1

    counts, writes = Counter(), {"products": [], "prices": []}
    some = conn.execute("SELECT 1 FROM market_products LIMIT 1").fetchone() is not None
    product_counts = Counter()
    for key, new in products.items():
        stored = conn.execute("SELECT * FROM market_products WHERE key = ?", (key,)).fetchone() if some else None
        result = _merge_product(key, new, stored)
        product_counts[result[0]] += 1
        if result[1]:
            writes["products"].append((result[1], dict(stored) if stored else None))
        elif stored is not None:  # in this file too, unchanged or older: it's this import's now as well, so removing an older import keeps it
            writes["products"].append((dict(stored), dict(stored)))
    if priced:
        for (key, _, kind), (market, price, valid_from, valid_to, day) in prices.items():
            stored = conn.execute("SELECT * FROM market_prices WHERE key = ? AND market = ? AND kind = ?", (key, market, kind)).fetchone()
            far = stored and not (stored["price_cents"] / FAR_OFF <= price <= stored["price_cents"] * FAR_OFF)
            if stored and day < stored["data_date"]:
                counts["older"] += 1
                writes["prices"].append((dict(stored), dict(stored)))  # kept as it is, but this file has it too
            elif (far or price > MOST_CENTS) and not unusual_ok:
                skipped["unusual"] += 1
            else:
                row = {"key": key, "market": stored["market"] if stored else market, "kind": kind, "price_cents": price,
                       "valid_from": valid_from, "valid_to": valid_to, "data_date": day}
                same = stored and all(stored[k] == row[k] for k in ("price_cents", "valid_from", "valid_to"))
                counts["unchanged" if same else "updated" if stored else "new"] += 1
                # The same price on the same date is written again unchanged: only its import moves to this one.
                writes["prices"].append((row if not same or day > stored["data_date"] else dict(stored), dict(stored) if stored else None))
    else:
        counts = product_counts
    total = len(rows)
    return {
        "kind": "prices" if priced else "products", "rows": total, "data_date": file_date, "name_language": language,
        "columns": [{"header": h, "field": next((f for f, i in cols.items() if i == n), None)} for n, h in enumerate(headers)],
        "fields": {f: {"filled": filled[f], "percent": round(filled[f] * 100 / total) if total else 0, "mapped": f in cols or (f == "market" and bool(default_market))}
                   for f in ("barcode", "name", "brand", "pack", "category", "price", "market")},
        "complete": complete, "complete_percent": round(complete * 100 / total) if total else 0, "uncertain": uncertain,
        "counts": {"new": counts["new"], "updated": counts["updated"], "unchanged": counts["unchanged"] + counts["older"], "older": counts["older"],
                   "skipped": sum(skipped.values())},
        "skipped": dict(skipped), "products": {"new": product_counts["new"], "updated": product_counts["updated"]},
        "no_price": dict(no_price),  # kept as products, their price left out (an offer that ended, a price that can't be read)
        "samples": [{"barcode": p[0], "name": p[1], "brand": p[3], "pack_amount": p[4], "pack_unit": p[5], "category": p[7]} for p in list(products.values())[:5]],
        "writes": writes,
    }


def _merge_product(key: str, new: tuple, stored) -> tuple[str, dict | None]:
    """(what happens, the row to save or None). A blank never erases what's stored; an older row changes nothing."""
    code, name, plain, brand, amount, unit, pack_text, category, day, _ = new
    if stored is None:
        return "new", {"key": key, "barcode": code, "name": name, "plain": plain, "brand": brand, "pack_amount": amount, "pack_unit": unit,
                       "pack_text": pack_text, "category": category, "data_date": day, "fixed": None, "fixed_by": None, "fixed_at": None,
                       "name_import_id": NEW if name else None}
    if day < stored["data_date"]:
        return "older", None
    merged = {"key": key, "barcode": code or stored["barcode"], "name": name or stored["name"], "plain": plain if name else stored["plain"],
              "brand": brand or stored["brand"], "category": category or stored["category"], "data_date": day,
              "name_import_id": NEW if name else stored["name_import_id"]}
    size = (amount, unit, pack_text) if amount or pack_text else (stored["pack_amount"], stored["pack_unit"], stored["pack_text"])
    if stored["pack_amount"] and not amount:  # text that couldn't be read doesn't replace a size that could
        size = (stored["pack_amount"], stored["pack_unit"], stored["pack_text"])
    merged |= {"pack_amount": size[0], "pack_unit": size[1], "pack_text": size[2]}
    merged = _keep_typed(merged, stored)
    same = all(merged[k] == stored[k] for k in merged if k not in ("data_date", "name_import_id"))
    if same and day == stored["data_date"]:
        return "unchanged", None
    return ("unchanged" if same else "updated"), merged


def fixed(row) -> set[str]:
    """The fields a person typed on this entry."""
    return set(filter(None, ((row["fixed"] if row is not None else None) or "").split(",")))


def _keep_typed(row: dict, current) -> dict:
    """`row` with every value a person typed on `current` kept as typed, and who typed it."""
    typed = fixed(current)
    if not typed:
        return row | {"fixed": None, "fixed_by": None, "fixed_at": None}
    kept = {col: current[col] if col in current.keys() else None for f in typed for col in FIELD_COLUMNS.get(f, ())}  # saved before a column existed: none
    return row | kept | {"fixed": current["fixed"], "fixed_by": current["fixed_by"], "fixed_at": current["fixed_at"]}


def apply(conn, planned: dict, filename: str, sha256: str, person_id: int | None, at: str) -> int:
    """Save a plan. All of it or none of it. What it replaces is kept, so this import can be taken back."""
    counts = planned["counts"]
    with db.tx(conn):
        conn.execute("DELETE FROM market_undo")  # only the newest import can be taken back
        details = {"skipped": planned["skipped"], "products": planned["products"], "uncertain": planned["uncertain"]}
        import_id = conn.execute(
            "INSERT INTO market_imports (filename, sha256, kind, data_date, rows_total, rows_new, rows_updated, rows_unchanged, rows_skipped, details, person_id, created_at, "
            "name_language) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (filename[:200], sha256, planned["kind"], planned["data_date"], planned["rows"], counts["new"], counts["updated"], counts["unchanged"],
             counts["skipped"], json.dumps(details), person_id, at, planned.get("name_language"))).lastrowid
        for table, names_, key in (("products", PRODUCT_COLUMNS, "market_products"), ("prices", PRICE_COLUMNS, "market_prices")):
            writes = planned["writes"][table]
            conn.executemany("INSERT INTO market_undo (import_id, tbl, old) VALUES (?, ?, ?)",
                             ((import_id, table, json.dumps(old)) for _, old in writes if old))
            conn.executemany(f"INSERT OR REPLACE INTO {key} ({', '.join(names_)}) VALUES ({', '.join('?' * len(names_))})",
                             (tuple({**row, "import_id": import_id, "first_import_id": old["first_import_id"] if old else import_id,
                                     "name_import_id": import_id if row.get("name_import_id") == NEW else row.get("name_import_id")}[c] for c in names_)
                              for row, old in writes))
        conn.execute("DELETE FROM market_prices WHERE kind = 'offer' AND valid_to < ?", ((date.fromisoformat(at[:10]) - timedelta(days=STALE_DAYS)).isoformat(),))
    return import_id


def undo(conn, import_id: int, at: str) -> dict:
    """Take an import back. The newest one exactly: what it added goes, what it changed is as before. Any older one is
    removed: what only it brought goes (entries and prices it added that no later import changed and no person
    corrected); what a later import changed or a person typed stays. Only market data changes: the family's own
    products, receipts, stock and spending are other tables, and nothing here touches them."""
    row = conn.execute("SELECT id, undone_at, (SELECT MAX(id) FROM market_imports) AS newest FROM market_imports WHERE id = ?", (import_id,)).fetchone()
    if row is None:
        raise MarketError("not_found")
    if row["undone_at"]:
        raise MarketError("market_no_undo")
    with db.tx(conn):
        if row["id"] == row["newest"]:
            gone = _undo_newest(conn, import_id)
        else:
            gone = {"products": conn.execute("DELETE FROM market_products WHERE first_import_id = ? AND import_id = ? AND fixed IS NULL",
                                             (import_id, import_id)).rowcount,
                    "prices": conn.execute("DELETE FROM market_prices WHERE first_import_id = ? AND import_id = ?", (import_id, import_id)).rowcount}
        conn.execute("UPDATE market_imports SET undone_at = ? WHERE id = ?", (at, import_id))
    return gone


def _undo_newest(conn, import_id: int) -> dict:
    # An entry this import added goes, unless a person corrected it since: what they typed stays, as typed.
    gone = {"products": conn.execute("DELETE FROM market_products WHERE first_import_id = ? AND fixed IS NULL", (import_id,)).rowcount,
            "prices": conn.execute("DELETE FROM market_prices WHERE first_import_id = ?", (import_id,)).rowcount}
    removed = {r["id"] for r in conn.execute("SELECT id FROM market_imports WHERE undone_at IS NOT NULL")}
    for table, names_, key in (("products", PRODUCT_COLUMNS, "market_products"), ("prices", PRICE_COLUMNS, "market_prices")):
        olds = [json.loads(r["old"]) for r in conn.execute("SELECT old FROM market_undo WHERE import_id = ? AND tbl = ?", (import_id, table))]
        # What an import removed since had brought alone doesn't come back: before this import it was gone already. An
        # entry a person corrected stays, as typed.
        alone = lambda old: old.get("import_id") in removed and old.get("first_import_id") == old.get("import_id")  # noqa: E731
        for old in filter(alone, olds):
            if table == "products":
                gone["products"] += conn.execute("DELETE FROM market_products WHERE key = ? AND fixed IS NULL", (old["key"],)).rowcount
            else:
                gone["prices"] += conn.execute("DELETE FROM market_prices WHERE key = ? AND market = ? AND kind = ?", (old["key"], old["market"], old["kind"])).rowcount
        olds = [old for old in olds if not alone(old)]
        if table == "products":  # back as before the import, but a value typed since stays as typed
            olds = [_keep_typed({c: old.get(c) for c in names_}, conn.execute("SELECT * FROM market_products WHERE key = ?", (old["key"],)).fetchone() or old)
                    for old in olds]
        conn.executemany(f"INSERT OR REPLACE INTO {key} ({', '.join(names_)}) VALUES ({', '.join('?' * len(names_))})",
                         (tuple(old.get(c) for c in names_) for old in olds))
    conn.execute("DELETE FROM market_undo")
    return gone


ENTRY_SHOWS = ("all", "fixed", "no_name", "no_pack")
ENTRY_LIMIT = 100


def entries(conn, q: str = "", show: str = "all", limit: int = ENTRY_LIMIT) -> dict:
    """Stored entries for the page: a search by name, brand or barcode, and one filter. At most `limit`, newest first."""
    where, args = [], []
    words = similar.plain(q) if q else ""
    if q.strip():
        like = "%" + q.strip().replace("\\", "").replace("%", "").replace("_", "") + "%"
        where.append("(name LIKE ? OR brand LIKE ? OR barcode LIKE ? OR plain LIKE ?)")
        args += [like, like, like, f"%{words}%" if words else like]
    where += {"all": [], "fixed": ["fixed IS NOT NULL"], "no_name": ["(name IS NULL OR name = '')"], "no_pack": ["pack_amount IS NULL"]}[show if show in ENTRY_SHOWS else "all"]
    sql = " WHERE " + " AND ".join(where) if where else ""
    total = conn.execute(f"SELECT COUNT(*) FROM market_products{sql}", args).fetchone()[0]
    rows = [_entry(r) for r in conn.execute(f"SELECT * FROM market_products{sql} ORDER BY data_date DESC, key LIMIT ?", (*args, limit))]
    return {"entries": rows, "total": total, "limit": limit}


def _entry(r) -> dict:
    return {"key": r["key"], "barcode": r["barcode"], "name": r["name"], "brand": r["brand"], "pack_amount": r["pack_amount"], "pack_unit": r["pack_unit"],
            "pack_text": r["pack_text"], "category": r["category"], "data_date": r["data_date"], "fixed": sorted(fixed(r)), "fixed_at": r["fixed_at"]}


def entry(conn, key: str) -> dict | None:
    row = conn.execute("SELECT * FROM market_products WHERE key = ?", (key,)).fetchone()
    if row is None:
        return None
    prices = [dict(p) for p in conn.execute("SELECT market, kind, price_cents, valid_to, data_date FROM market_prices WHERE key = ? ORDER BY market, kind", (key,))]
    return _entry(row) | {"prices": prices}


def edit(conn, key: str, changes: dict, release: bool, person_id: int | None, at: str) -> dict:
    """A person's own correction of one entry. Each field they changed is marked, so no later import changes it.
    `release` lets files change every field again (the values stay until a newer file brings others)."""
    with db.tx(conn):
        row = conn.execute("SELECT * FROM market_products WHERE key = ?", (key,)).fetchone()
        if row is None:
            raise MarketError("not_found")
        typed = set() if release else fixed(row)
        new = {}
        for f in EDITABLE:
            if f not in changes or changes[f] is None:
                continue
            text = " ".join(str(changes[f]).split())
            if f == "pack":
                amount, unit = pack(text)
                value = {"pack_amount": amount, "pack_unit": unit, "pack_text": (text[:40] or None) if not amount else None}
                was = {c: row[c] for c in FIELD_COLUMNS["pack"]}
                if amount and row["pack_amount"] and (amount, unit) == (row["pack_amount"], row["pack_unit"]):
                    value = was  # the same size, written another way
            elif f == "name":
                value = {"name": text or None, "plain": similar.plain(text) if text else None}
            else:
                value = {f: text or None}
            if any(value[c] != row[c] for c in value):
                new |= value
                typed.add(f)
        saved = {"fixed": ",".join(sorted(typed)) or None,
                 "fixed_by": person_id if typed else None, "fixed_at": at if typed else None}
        if not new and saved["fixed"] == row["fixed"]:
            return entry(conn, key)
        new |= saved
        conn.execute(f"UPDATE market_products SET {', '.join(c + ' = ?' for c in new)} WHERE key = ?", (*new.values(), key))
    return entry(conn, key)


def overview(conn, today: date) -> dict:
    """What market data is stored, how fresh it is, and the last imports."""
    products = conn.execute("SELECT COUNT(*) AS n, MAX(data_date) AS newest, MIN(data_date) AS oldest, COUNT(fixed) AS fixed FROM market_products").fetchone()
    stale = (today - timedelta(days=STALE_DAYS)).isoformat()
    markets = [dict(r) | {"stale": r["newest"] < stale} for r in conn.execute(
        "SELECT market, COUNT(*) AS prices, MAX(data_date) AS newest FROM market_prices GROUP BY market ORDER BY market")]
    newest = conn.execute("SELECT MAX(id) AS id FROM market_imports").fetchone()["id"]
    # Every import can be taken back once: the newest exactly (Undo), an older one by removing what only it brought (Remove).
    imports = [dict(r) | {"details": json.loads(r["details"]), "can_undo": not r["undone_at"], "newest": r["id"] == newest} for r in conn.execute(
        "SELECT id, filename, kind, data_date, rows_total, rows_new, rows_updated, rows_unchanged, rows_skipped, details, created_at, undone_at, name_language "
        "FROM market_imports ORDER BY id DESC LIMIT 10")]
    return {"products": products["n"], "fixed": products["fixed"], "newest": products["newest"], "oldest": products["oldest"], "stale_days": STALE_DAYS,
            "products_stale": bool(products["newest"] and products["newest"] < stale),
            "prices": sum(m["prices"] for m in markets), "markets": markets, "imports": imports}


def imported_before(conn, sha256: str) -> str | None:
    row = conn.execute("SELECT created_at FROM market_imports WHERE sha256 = ? AND undone_at IS NULL ORDER BY id DESC LIMIT 1", (sha256,)).fetchone()
    return row["created_at"] if row else None


def matched_keys(conn, product_id: int, barcode) -> tuple[list[str], dict]:
    """The market entries that are this product: the same barcode unless a person said it isn't, and every entry a
    person said is the same. Also every answer given, {key: same}."""
    decided = {r["key"]: r["same"] for r in conn.execute("SELECT key, same FROM market_matches WHERE product_id = ?", (product_id,))}
    keys = [k for k, same in decided.items() if same]
    code = canonical(barcode)
    if code and "b" + code not in decided:
        keys.append("b" + code)
    return keys, decided


# The suggestions are worked out once for a price list and a product's names, not on every opening of the page: a list can
# hold very many entries. Kept in memory only, per database; a new import, a correction by hand, a new day (offers end) or
# a new printed name works it out again, for the products it concerns.
_NEAR: dict[str, dict] = {}
_NEAR_LOCK = threading.Lock()
NEAR_KEPT = 12  # best ones kept per product, so more can be asked when some were answered


def priced(conn, today: date) -> list:
    """Every entry with a price that still counts, for asking whether it is one of ours: an old price or an ended offer
    would lead to nothing."""
    old, open_end = ((today - timedelta(days=d)).isoformat() for d in (OLD_DAYS, OFFER_OPEN_DAYS))
    return conn.execute(
        "SELECT key, barcode, name, plain, brand, pack_amount, pack_unit, pack_text, data_date, fixed FROM market_products WHERE name IS NOT NULL AND key IN "
        "(SELECT key FROM market_prices WHERE data_date >= ? AND (kind = 'normal' OR (COALESCE(valid_from, '') <= ? AND CASE WHEN valid_to IS NULL "
        "THEN data_date >= ? ELSE valid_to >= ? END)))", (old, today.isoformat(), open_end, today.isoformat())).fetchall()


def _state(conn, today: date) -> tuple:
    return (today, *conn.execute("SELECT COALESCE(MAX(id), 0), COUNT(undone_at) FROM market_imports").fetchone(),
            conn.execute("SELECT MAX(fixed_at) FROM market_products WHERE fixed IS NOT NULL").fetchone()[0])


def _our_names(conn, products: list) -> dict[int, tuple]:
    """Every way each product is written: its name in both languages, and as receipts printed it."""
    printed: dict[int, list[str]] = {}
    for r in conn.execute("SELECT product_id, raw_name FROM aliases UNION SELECT product_id, raw_name FROM purchases WHERE raw_name IS NOT NULL"):
        printed.setdefault(r["product_id"], []).append(r["raw_name"])
    return {p["id"]: tuple(sorted({*names.spellings(conn, p["name"]), *printed.get(p["id"], [])})) + ((p["brand"] or ""),) for p in products}


def _with_size(conn, products: list) -> list[dict]:
    """The products, one without its own pack size with that of its newest purchase that had one."""
    bought = {r["product_id"]: r for r in conn.execute(
        "SELECT u.product_id, u.pack_amount, u.pack_unit, MAX(r.purchased_on) FROM purchases u JOIN receipts r ON r.id = u.receipt_id "
        "WHERE u.pack_amount > 0 AND r.voided_at IS NULL GROUP BY u.product_id")}
    return [{k: p[k] for k in ("id", "name", "brand", "pack_amount", "pack_unit")}
            | ({k: bought[p["id"]][k] for k in ("pack_amount", "pack_unit")} if not p["pack_amount"] and p["id"] in bought else {}) for p in products]


def near(conn, products: list, today: date) -> dict[int, list[dict]]:
    """For each product (rows with id, name, brand, pack), the list entries that may be the same thing, best first. Only a
    question for a person: nothing here counts in a price. The brand and pack size move an entry up or down, and a
    different size is said (`size`), never hidden."""
    file = conn.execute("PRAGMA database_list").fetchone()["file"]
    products = _with_size(conn, products)
    ours = _our_names(conn, products)
    with _NEAR_LOCK:
        state = _state(conn, today)
        kept = _NEAR.get(file)
        if not kept or kept["state"] != state:
            kept = _NEAR[file] = {"state": state, "found": {}}
        waiting = {pid: written for pid, written in ours.items() if written not in kept["found"]}
        if waiting:
            _look(conn, waiting, kept["found"], today)
        found = {pid: kept["found"][written] for pid, written in ours.items()}
        kept["found"] = {w: f for w, f in kept["found"].items() if len(kept["found"]) < 5000 or w in ours.values()}
    out = {}
    for p in products:
        size = per_base(1000, p["pack_amount"], p["pack_unit"])
        rows = []
        for score, entry in found[p["id"]]:
            theirs = per_base(1000, entry["pack_amount"], entry["pack_unit"])
            same = None if not size or not theirs else size[1] == theirs[1] and abs(size[0] - theirs[0]) <= max(1, 0.02 * size[0])
            rows.append((-(score + (0.05 if same else -0.03 if same is False else 0)), entry["name"].casefold(), entry["brand"] or "", entry["key"],
                         entry | {"size": None if same is None else "same" if same else "other"}))
        out[p["id"]] = [r[-1] for r in sorted(rows, key=lambda r: r[:4])]
    return out


def _look(conn, waiting: dict[int, tuple], found: dict, today: date) -> None:
    """One pass over the list for all the products that wait, holding a name only against products with a word that
    begins alike."""
    groups = {written: ([same_name.Name(n) for n in written[:-1]], frozenset(same_name.letters(written[-1]).split())) for written in set(waiting.values())}
    starts: dict[str, set] = {}
    for written, (forms, _) in groups.items():
        found[written] = []
        for form in forms:
            for start in form.starts:
                starts.setdefault(start, set()).add(written)
    entries = priced(conn, today)
    wanted = [(e, same_name.Name(e["name"])) for e in entries]
    known = frozenset(w for _, theirs in wanted for w in theirs.words)
    for e, theirs in wanted:
        meet = set().union(*(starts.get(start, ()) for start in theirs.starts))
        if not meet:
            continue
        brand = frozenset(same_name.letters(e["brand"] or "").split())
        for written in meet:
            forms, own_brand = groups[written]
            score = max(same_name.closeness(form, theirs, brand, known) for form in forms)
            if score and own_brand and brand and not own_brand & brand:
                score -= 0.1  # another brand: asked last, or not at all
            if score >= same_name.ENOUGH:
                found[written].append((score, dict(e)))
    for written in groups:
        found[written] = sorted(found[written], key=lambda x: (-x[0], x[1]["name"].casefold(), x[1]["brand"] or "", x[1]["key"]))[:NEAR_KEPT]


def _who(key: str, row) -> tuple:
    """What an entry is, apart from its key: name, brand and size. A new list may bring the same thing under another key, with
    a barcode now or without its brand."""
    if key.startswith("n:"):
        plain, brand, size = (key[2:].split("|") + ["", ""])[:3]
        return plain, brand, size
    return ((row["plain"] or "") if row else "", similar.plain(row["brand"]) if row and row["brand"] else "",
            f"{row['pack_amount'] or ''}{row['pack_unit'] or ''}" if row else "")


def refused(conn, decided: dict) -> list[tuple]:
    """What a person said is not the product, by name, brand and size, so a new price list does not ask again (P3)."""
    keys = [k for k, same in decided.items() if not same]
    if not keys:
        return []
    rows = {r["key"]: r for r in conn.execute(f"SELECT key, plain, brand, pack_amount, pack_unit FROM market_products WHERE key IN ({', '.join('?' * len(keys))})", keys)}
    return [who for k in keys if (who := _who(k, rows.get(k)))[0]]


def ask_about(conn, products: list, today: date) -> dict[int, list[dict]]:
    """The open questions per product, at most three: an entry already answered, or one like it that was refused, is left out."""
    out = {}
    for pid, entries in near(conn, products, today).items():
        decided = {r["key"]: r["same"] for r in conn.execute("SELECT key, same FROM market_matches WHERE product_id = ?", (pid,))}
        no = refused(conn, decided)
        alike = lambda e: any(who[0] == mine[0] and all(not a or not b or a == b for a, b in zip(who[1:], mine[1:])) for mine in (_who(e["key"], e),) for who in no)  # noqa: E731, B023
        rows = [e for e in entries if e["key"] not in decided and not alike(e)][:same_name.MOST]
        if rows:
            out[pid] = [{k: e[k] for k in ("key", "barcode", "name", "brand", "pack_amount", "pack_unit", "pack_text", "data_date", "fixed", "size")} for e in rows]
    return out


def carry_answers(conn, old_product: int, new_product: int) -> None:
    """A product that turned out to be another one of ours, by a correction, takes its answers along, once nothing bought
    is left on it. An answer the other product already has stays."""
    if old_product == new_product or conn.execute(
            "SELECT EXISTS (SELECT 1 FROM purchases WHERE product_id = ? AND receipt_id NOT IN (SELECT id FROM receipts WHERE voided_at IS NOT NULL)) "
            "OR EXISTS (SELECT 1 FROM additions WHERE product_id = ? AND id NOT IN (SELECT addition_id FROM additions_voided))", (old_product, old_product)).fetchone()[0]:
        return
    conn.execute("INSERT OR IGNORE INTO market_matches (product_id, key, same, person_id, at) SELECT ?, key, same, person_id, at FROM market_matches WHERE product_id = ?",
                 (new_product, old_product))
    from . import price_levels  # it reads this file
    for product, key in price_levels.scanned(conn):
        if product == old_product and conn.execute("SELECT same FROM market_matches WHERE product_id = ? AND key = ?", (new_product, key)).fetchone()[0]:
            price_levels.say_scanned(conn, new_product, key, True)


def compare(conn, product_id: int, today: date) -> dict | None:
    """One of the family's products against the market data: what was paid last, and each market's price.

    The same barcode is the same item. A near name is only a suggestion, at most three, until a person says same or not.
    """
    product = conn.execute("SELECT id, name, brand, barcode, pack_amount, pack_unit FROM products WHERE id = ?", (product_id,)).fetchone()
    if product is None:
        return None
    keys, decided = matched_keys(conn, product_id, product["barcode"])
    marks = ", ".join("?" * len(keys))
    matched = [dict(r) for r in conn.execute(f"SELECT key, barcode, name, brand, pack_amount, pack_unit, pack_text, category, data_date, fixed FROM market_products WHERE key IN ({marks})", keys)]
    known = {m["key"] for m in matched}
    suggestions = [e for e in ask_about(conn, [product], today).get(product_id, []) if e["key"] not in known]
    no = [k for k, same in decided.items() if not same]  # shown with a way to take the answer back
    not_same = [dict(r) for r in conn.execute(f"SELECT key, barcode, name, brand, pack_amount, pack_unit, pack_text, data_date, fixed FROM market_products "
                                              f"WHERE key IN ({', '.join('?' * len(no))}) ORDER BY name COLLATE NOCASE, key", no)]
    last = conn.execute("SELECT store, purchased_on, cents_per_unit, base_unit, cents_per_base_unit FROM v_price_history WHERE product_id = ? "
                        "ORDER BY purchased_on DESC LIMIT 1", (product_id,)).fetchone()
    stale = (today - timedelta(days=STALE_DAYS)).isoformat()
    rows = []
    for m in matched:
        size = (m["pack_amount"], m["pack_unit"]) if m["pack_amount"] else (product["pack_amount"], product["pack_unit"]) if m["key"][0] == "b" else (None, None)
        for p in conn.execute("SELECT market, kind, price_cents, valid_to, data_date FROM market_prices WHERE key = ? AND (kind = 'normal' OR valid_to IS NULL OR valid_to >= ?) "
                              "AND (valid_from IS NULL OR valid_from <= ?)", (m["key"], today.isoformat(), today.isoformat())):
            base = per_base(p["price_cents"], *size)
            rows.append({"market": p["market"], "kind": p["kind"], "price_cents": p["price_cents"], "valid_to": p["valid_to"], "data_date": p["data_date"],
                         "per_cents": base[0] if base else None, "per": base[1] if base else None, "stale": p["data_date"] < stale,
                         "weeks": (today - date.fromisoformat(p["data_date"])).days // 7})
    # Per kg, litre or piece when every row and the last purchase share that unit; otherwise the price of one pack.
    unit = last["base_unit"] if last and last["cents_per_base_unit"] and rows and all(r["per"] == last["base_unit"] for r in rows) else None
    for r in rows:
        r["value"] = r["per_cents"] if unit else r["price_cents"]
    rows.sort(key=lambda r: (r["value"], r["market"].casefold()))
    paid = None
    if last:
        paid = {"store": last["store"], "on": last["purchased_on"], "value": last["cents_per_base_unit"] if unit else last["cents_per_unit"]}
    return {"product": dict(product), "matched": matched, "suggestions": suggestions, "not_same": not_same, "paid": paid, "prices": rows, "unit": unit,
            "lowest": rows[0]["value"] if rows else None, "newest": max((r["data_date"] for r in rows), default=None) or max((m["data_date"] for m in matched), default=None),
            "stale_markets": sorted({r["market"] for r in rows if r["stale"]})}
