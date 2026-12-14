# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the tests of every feature share: the fake reader, fixtures and helpers (R3). The fixtures reach every
test file through conftest.py; helpers are imported with `from shared import *`."""
import ctypes
import csv
import io
import json
import math
import pathlib
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone

import httpx
import numpy as np
import pytest
import zxingcpp
from fastapi.testclient import TestClient as _TestClient
import pypdfium2
import pypdfium2.raw as pdfium_raw
from PIL import Image, ImageFilter

from household import analytics, ask, backups, barcode, calendar, db, details, help as app_help, kids, market, models, names, receipts, routines, server, shopping, waste
from household.server import create_app



WEB = pathlib.Path(server.__file__).parent / "web"


def page_scripts() -> list[str]:
    """The page's files, in the order main.js brings them in (T-7: they are ES modules now, so index.html loads
    main.js alone and each file says for itself what it takes from the others)."""
    main = (WEB / "main.js").read_text()
    return re.findall(r'import (?:\{[^}]*\} from )?"\./([^"]+)"', main)


def page_js(encoding: str = "utf-8") -> str:
    """All of the page's JavaScript as one text, in load order: what the tests used to read from app.js."""
    return "\n".join(plain_js((WEB / name).read_text(encoding)) for name in page_scripts())


def plain_js(src: str) -> str:
    """One file's code with its module lines taken off: an `import` line is the file's list of what it takes from
    elsewhere, not code these tests are about, and `export` is only a mark saying other files may take a name.
    Taking both off leaves exactly the code as it runs, so a test looking for `^async function choosePerson()`
    still finds it (T-7, ES modules)."""
    no_imports = re.sub(r"^import [^\n]*;\n", "", src, flags=re.M)
    return re.sub(r"^export (?=const |let |var |function |async |class )", "", no_imports, flags=re.M)


def text_tables(js: str) -> tuple[str, str]:
    """The English and German word tables (i18n/en.js and de.js), as the language tests read them."""
    return js[js.index("  en: {"):js.index("TEXT.de = {")], js[js.index("TEXT.de = {"):js.index("TEXT.fr = {")]

class TestClient(_TestClient):
    """Comes for localhost: the server answers only home addresses, and Starlette's default name is `testserver`."""
    __test__ = False

    def __init__(self, app, base_url="http://localhost", **kw):
        super().__init__(app, base_url=base_url, **kw)


class FakeReader:
    model = "fake"
    wrote = "Use the Tee you have."

    def write(self, system, text):
        self.system, self.written_for = system, text
        return self.wrote
    understood = {"action": "out_of_scope"}

    def __init__(self):
        self.answer = {"store": "REWE", "date": "14.10.2026", "total": "3,78", "items": [
            {"name": "BIO VOLLM 1,5%", "quantity": 1, "price": "1,29 B", "category": "food"},
            {"name": "ZWI.SUMME", "price": "1,29", "category": "other"},
            {"name": "Butter", "price": "2,49", "category": "food"}]}

    def ready(self):
        return True

    def read(self, data, filename="", country=None):
        assert data
        self.country = country
        return receipts.draft_from(self.answer, bool((country or {}).get("day_first")))

    booklet = {"child_name": "Muster, Nora", "born_on": "", "rows": [
        {"code": "U3", "window_from": "", "window_until": "", "done_on": "12.02.26", "vaccines": [], "marks": ""},
        {"code": "U4", "window_from": "15.06.2026", "window_until": "15.08.2026", "done_on": "", "vaccines": [], "marks": ""},
        {"code": "", "window_from": "", "window_until": "", "done_on": "20.2.2026", "vaccines": ["Hexyon", "Vaxneuvance"], "marks": ""},
        {"code": "", "window_from": "", "window_until": "", "done_on": "20.02.2026", "vaccines": [], "marks": "B"},
        {"code": "", "window_from": "", "window_until": "", "done_on": "2.3.2026", "vaccines": ["Priorix-Tetra"], "marks": ""},
        {"code": "", "window_from": "", "window_until": "", "done_on": "", "vaccines": ["Rotarix"], "marks": ""}]}

    def read_booklet(self, data, filename="", country=None):
        assert data
        self.booklet_country = country
        return self.booklet

    waste_seen = {"rows": [{"date": "7", "bins": ["grey"]}]}
    waste_hints: list = []

    def read_waste(self, data, filename="", hint=""):
        assert data
        self.waste_hints = self.waste_hints + [hint]
        return self.waste_seen

    plan_answer: dict | None = None  # None: answers with a row for each date it was given
    plan_photo = {"rows": []}
    plan_pages: list = []

    def read_plan(self, text):
        self.plan_pages = self.plan_pages + [text]
        if self.plan_answer is not None:
            return self.plan_answer
        listed = [line[2:].split(": ", 1) for line in text.split("\n\nThe page:")[0].split("\n")[1:] if line.startswith("- ")]
        return {"rows": [{"title": line.split("  ")[0][:40], "starts_on": when.split(" to ")[0], "ends_on": (when.split(" to ") + [""])[1],
                          "kind": "event", "line": line} for when, line in listed]}

    def read_plan_photo(self, data, filename=""):
        assert data
        return self.plan_photo

    def fill(self, schema, system, text):
        """The AI's two steps: the action, then the action's fields."""
        if self.understood is None:
            raise receipts.ReaderError("model_unavailable")
        if "action" in schema["properties"]:
            return {"action": self.understood["action"]}
        return {k: v for k, v in self.understood.items() if k != "action"}


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(tmp_path, FakeReader())), tmp_path


@pytest.fixture
def asked(tmp_path):
    reader = FakeReader()
    return TestClient(create_app(tmp_path, reader)), reader, tmp_path


PHOTO = {"file": ("r.jpg", b"secret-photo-bytes", "image/jpeg")}


def scan(c):
    return c.post("/api/scan", files=PHOTO).json()


def confirm(c, draft, **changes):
    body = {"store": draft["store"], "date": draft["date"], "total_cents": draft["total_cents"], "lines": draft["lines"]} | changes
    return c.post(f"/api/drafts/{draft['id']}/confirm", json=body)


ITEM = {"name": "Vollmilch", "quantity": 1, "category": "food"}


def ean_photo(code):
    bars = zxingcpp.create_barcode(code, zxingcpp.BarcodeFormat.EAN13)
    picture = np.array(zxingcpp.write_barcode_to_image(bars, scale=4))
    canvas = Image.new("L", (1200, 900), 245)
    canvas.paste(Image.fromarray(picture).rotate(6, expand=True, fillcolor=245), (250, 250))
    out = io.BytesIO()
    canvas.filter(ImageFilter.GaussianBlur(0.8)).convert("RGB").save(out, "JPEG", quality=80)
    return out.getvalue()


class FakeModels:
    def __init__(self, tags=("qwen3.5:4b", "gemma4:e2b"), vision=True):
        self.tags, self.vision, self.memory, self.deleted = list(tags), vision, {"qwen3.5:4b": 3.1}, []

    def handler(self, request):
        path = request.url.path
        if path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": n} for n in self.tags]})
        if path == "/api/ps":
            return httpx.Response(200, json={"models": [{"name": n, "size": int(s * 1e9)} for n, s in self.memory.items()]})
        if path == "/api/show":
            return httpx.Response(200, json={"capabilities": ["vision"] if self.vision else ["completion"]})
        if path == "/api/generate":
            self.memory.pop(json.loads(request.content)["model"], None)
            return httpx.Response(200, json={})
        if path == "/api/delete":
            name = json.loads(request.content)["model"]
            assert name not in self.memory, "still in memory when deleted"
            self.deleted.append(name)
            return httpx.Response(200)
        return httpx.Response(404)


@pytest.fixture
def ollama(monkeypatch):
    fake = FakeModels()
    real = httpx.Client
    transport = httpx.MockTransport(fake.handler)
    def call(method):
        def go(url, **kw):
            kw.pop("timeout", None)
            with real(transport=transport) as x:
                return x.request(method, url, **kw)
        return go
    monkeypatch.setattr(httpx, "get", call("GET"))
    monkeypatch.setattr(httpx, "post", call("POST"))
    monkeypatch.setattr(httpx, "request", lambda method, url, **kw: call(method)(url, **kw))
    return fake


def days_from_now(n):
    return (date.today() + timedelta(days=n)).isoformat()


def add(c, name="Milk", category="food", quantity=1, days=1):
    return c.post("/api/additions", json={"name": name, "category": category, "quantity": quantity, "expires_on": days_from_now(days)}).json()


def act(c, due, action, **more):
    return c.post("/api/reminders", json={"product_id": due["product_id"], "expires_on": due["expires_on"], "action": action, **more})


def history(folder, name="Bread", uses=7, every=2, amount=1, stock=1, category="food", expires=None):
    """A product used regularly up to today, with `stock` left."""
    conn = db.connect(folder / "household.db")
    pid = conn.execute("INSERT INTO products (name, category, buying, reorder_at, created_at) VALUES (?, ?, 'regular', 0, 'x')", (name, category)).lastrowid
    total = uses * amount + stock
    noon = datetime.combine(date.today(), datetime.min.time().replace(hour=12)).astimezone(timezone.utc)  # never near midnight or a clock change
    start = noon - timedelta(days=every * uses + 1)
    add_id = conn.execute("INSERT INTO additions (product_id, category, quantity, expires_on, at) VALUES (?, ?, ?, ?, ?)",
                          (pid, category, total, expires, start.isoformat())).lastrowid
    conn.execute("INSERT INTO stock_events (product_id, addition_id, change, reason, at) VALUES (?, ?, ?, 'bought', ?)",
                 (pid, add_id, total, start.isoformat()))
    for n in range(uses):
        at = noon - timedelta(days=every * (uses - n))
        conn.execute("INSERT INTO stock_events (product_id, change, reason, at) VALUES (?, ?, 'used', ?)", (pid, -amount, at.isoformat()))
    return pid


def set_trip_in(c, days):
    day = (date.today() + timedelta(days=days)).weekday()
    c.put("/api/settings/shopping", json={"day": day, "buffer_days": 1.5})


def mia(c):
    return c.post("/api/people", json={"name": "Mia"}).json()["id"]


def on(c, first, last=None, **params):
    return c.get("/api/agenda", params={"first": first, "last": last or first, **params}).json()


def find(c, q, **params):
    return c.get("/api/agenda/search", params={"q": q, **params}).json()


def receipt(c, store, day, lines, branch=None):
    d = scan(c)
    d["lines"] = [{"raw_name": None, "name": n, "quantity": q, "price_cents": p, "category": cat} | extra for n, q, p, cat, extra in lines]
    assert confirm(c, d, store=store, date=day, total_cents=sum(x[2] for x in lines), branch=branch).status_code == 201


def month_ago(n, day=10):
    today = date.today()
    index = today.year * 12 + today.month - 1 - n
    return date(index // 12, index % 12 + 1, day).isoformat()


@pytest.fixture
def shopped(client):
    c, folder = client
    receipt(c, "REWE", month_ago(0), [("Milk", 1, 100, "food", {}), ("Soap", 1, 300, "hygiene", {})])
    receipt(c, "Lidl", month_ago(1), [("Milk", 1, 120, "food", {}), ("Rabatt", 1, -20, "food", {"in_stock": False})])
    receipt(c, "REWE", month_ago(7), [("Wine", 1, 900, "drinks", {})])
    return c, folder


def saved(c, rid=1):
    return c.get(f"/api/receipts/{rid}").json()


def as_correction(r, **changes):
    lines = [{"purchase_id": x["id"], "raw_name": x["raw_name"], "name": x["name"], "quantity": x["quantity"], "price_cents": x["price_cents"],
              "category": x["category"], "in_stock": x["in_stock"], "expires_on": x["expires_on"]} for x in r["lines"]]
    return {"store": r["store"], "date": r["purchased_on"], "total_cents": r["total_cents"], "lines": lines} | changes


def two_lines(c):
    confirm(c, scan(c))
    return saved(c)


def asks(c, reader, text, language="en", **form):
    reader.understood = form
    r = c.post("/api/ask", json={"text": text, "language": language})
    assert r.status_code == 200, r.text
    return r.json()


def replies(*answers):
    """A model that answers each step in turn, and shows what it was allowed to say."""
    left, schemas = list(answers), []

    def fill(schema, system, text):
        schemas.append(schema)
        return left.pop(0)
    return fill, schemas


def big_photo(code, width_px, size=(3024, 4032), fmt="JPEG", angle=3):
    """A code small inside a large photo, like one picked from a phone's gallery."""
    bars = np.array(zxingcpp.write_barcode_to_image(zxingcpp.create_barcode(code, zxingcpp.BarcodeFormat.EAN13), scale=3))
    picture = Image.fromarray(bars)
    picture = picture.resize((width_px, width_px * picture.height // picture.width))
    canvas = Image.new("L", size, 205)
    canvas.paste(picture.rotate(angle, expand=True, fillcolor=205), (size[0] // 3, size[1] // 2))
    out = io.BytesIO()
    canvas.filter(ImageFilter.GaussianBlur(1)).convert("RGB").save(out, fmt, quality=82)
    return out.getvalue()


class Translating(FakeReader):
    words = {"water": ("en", "water", "Wasser"), "Milch": ("de", "milk", "Milch"), "Butter": ("de", "butter", "Butter")}

    def translate(self, names):
        return [{"name": n, "language": self.words[n][0], "en": self.words[n][1], "de": self.words[n][2]} for n in names if n in self.words]


@pytest.fixture
def named(tmp_path):
    return TestClient(create_app(tmp_path, Translating()))


def added(c, **fields):
    c.post("/api/additions", json={"name": "Milch", "quantity": 3, "category": "food", "price_cents": 100} | fields)
    return next(s for s in c.get("/api/stock").json() if s["name"] == fields.get("name", "Milch"))


def used_up(c, name, category="household", **fields):
    item = next(s for s in added_all(c, name, category, **fields) if s["name"] == name)
    c.post(f"/api/stock/{item['id']}", json={"change": -item["quantity"], "reason": "used"})
    return item


def added_all(c, name, category, **fields):
    c.post("/api/additions", json={"name": name, "quantity": 1, "category": category, "price_cents": 100} | fields)
    return c.get("/api/stock").json()


def listed(c):
    return [i["name"] for i in c.post("/api/shopping/generate").json()["items"]]


def bought(c, **fields):
    return c.post("/api/additions", json={"name": "Milch", "quantity": 3, "category": "food", "price_cents": 300} | fields).json()["id"]


def row(c, name="Milch"):
    return next(r for r in c.get("/api/purchases").json() if r["name"] == name)


def fix(c, aid, **fields):
    return c.put(f"/api/additions/{aid}", json={"name": "Milch", "quantity": 3, "category": "food", "price_cents": 300} | fields)


class NoTranslating(FakeReader):
    def translate(self, names):
        raise AssertionError("names written by a person must not be translated")


def gym(c, **fields):
    return c.post("/api/routines", json={"name": "Gym", "days": [0, 2], "starts_on": "2026-01-05"} | fields).json()["id"]


def plan_of(**fields):
    return {"starts_on": "2026-01-05", "ends_on": None, "days": "0,2", "weeks": "all", "duration_minutes": None, "slots": None, "start_time": None} | fields


FIVE_TIMES = [{"name": n} for n in ("One", "Two", "Three", "Four", "Five")]


class Steps(receipts.Reader):
    """The real reader with the model's answers set out in advance."""

    def __init__(self, savings, codes):
        super().__init__()
        self.savings, self.codes = savings, codes

    def ask(self, schema, messages, longest=-1):
        if schema is receipts.SAVINGS_SCHEMA:
            return {"savings": self.savings}
        return {"lines": self.codes}


def draft_of(total="3,00", prices=("1,00", "2,00")):
    return receipts.draft_from({"store": "x", "total": total, "items": [{"name": f"Line {i}", "price": p} for i, p in enumerate(prices)]})


def rossmann_lines():
    items = [("KATJES GRUN", None, "1,39"), ("KATJES YOGHURT", None, "1,39"), ("GP WASSER", None, "0,49"), ("EINWEGPFAND - 19 %", None, "0,25"), ("DOMOL WC-REINIGER", None, "1,35"),
             ("FACELLE ULTRA BIND", 3, "2,67"), ("SOS DESINFEKTIONSS", None, "1,95"), ("ISANA NFB PFINGSTR", None, "0,99"), ("H&S SH ANTI-SCHUPP", 2, "13,90"), ("H & S CITRUS FRESH", None, "6,95"),
             ("Coupon 2+1 Head&Shoulde", None, "-6,95"), ("Coupon 20% SOS Desinfek", None, "-0,39"), ("10% COUPONAKTION", None, "-2,37")]
    return receipts.draft_from({"total": "21,62", "items": [{"name": n, "quantity": q, "price": p} for n, q, p in items]})


def filled_routines(c):
    a = c.post("/api/people", json={"name": "Mia"}).json()["id"]
    rid = gym(c, name="Stretching", person_id=a, slots=[{"name": "Morning", "time": "07:00"}, {"name": "Evening"}], duration_minutes=10, note="slowly")
    c.put(f"/api/routines/{rid}/days/2026-01-05", json={"done": True, "slot": "Morning", "person_id": a})
    gone = gym(c, name="Old one")
    c.put(f"/api/routines/{gone}/days/2026-01-05", json={"done": True})
    c.delete(f"/api/routines/{gone}")
    return rid


def spend(c, store, day, lines, person=None):
    """A saved receipt with exact lines: (name, category, cents, quantity, discount)."""
    d = c.post("/api/scan", files=PHOTO).json()
    body = {"store": store, "date": day, "person_id": person, "total_cents": sum(x[2] for x in lines),
            "lines": [{"name": n, "category": k, "price_cents": p, "quantity": q, "discount_cents": o, "raw_name": n + store + day} for n, k, p, q, o in lines]}
    assert c.post(f"/api/drafts/{d['id']}/confirm", json=body).status_code == 201


def query(c, first="2026-10-01", last="2026-10-31", **extra):
    r = c.get("/api/analytics", params={"first": first, "last": last, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def scanned_page(mode="RGB"):
    image = Image.new(mode, (800, 400), "white")
    image.paste("black", (0, 0, 400, 400))  # the left half is dark, so a turned image would show
    return image


def scoring():
    sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "proof"))
    import scoring as module
    return module


def details_of(*rows):
    return [{"number": n, "barcode": code, "digit": digit} for n, code, digit in rows]


GREY, YELLOW, GREEN, BLUE = (133, 149, 157), (255, 205, 0), (63, 165, 53), (0, 159, 227)


def calendar_pdf(year: int, months: list[int], bins_on: dict) -> bytes:
    """A small calendar drawn like ALBA's: a column per month, a row per day, a coloured picture for each bin."""
    pdf = pypdfium2.PdfDocument.new()
    page = pdf.new_page(842, 595)

    def text(words, x, y, size=10):
        obj = pdfium_raw.FPDFPageObj_NewTextObj(pdf.raw, b"Helvetica", ctypes.c_float(size))
        units = words.encode("utf-16-le")
        chars = [units[i] | units[i + 1] << 8 for i in range(0, len(units), 2)] + [0]
        pdfium_raw.FPDFText_SetText(obj, (ctypes.c_ushort * len(chars))(*chars))
        pdfium_raw.FPDFPageObj_Transform(obj, 1, 0, 0, 1, x, y)
        pdfium_raw.FPDFPage_InsertObject(page.raw, obj)
    text(f"Entsorgungskalender {year}", 35, 540, 16)
    names = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
    for col, month in enumerate(months):
        x = 35 + col * 130
        text(names[month - 1], x, 492, 12)
        for d in range(1, 32):
            try:
                day = date(year, month, d)
            except ValueError:
                break
            y = 476 - (d - 1) * 14.6
            text(str(d), x + 4, y)
            text(["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"][day.weekday()], x + 20, y)
            for k, colour in enumerate(bins_on.get((month, d), [])):
                image = pypdfium2.PdfImage.new(pdf)
                image.set_bitmap(pypdfium2.PdfBitmap.from_pil(Image.new("RGBA", (16, 20), colour + (255,))))
                image.set_matrix(pypdfium2.PdfMatrix().scale(8, 10).translate(x + 55 + k * 30, y - 1))
                page.insert_obj(image)
    page.gen_content()
    out = io.BytesIO()
    pdf.save(out)
    return out.getvalue()


def text_pdf(pages: list[list[str]]) -> bytes:
    """A made-up PDF with text: one list of lines per page. A page with no lines has no text, like a scan."""
    pdf = pypdfium2.PdfDocument.new()
    for lines in pages:
        page = pdf.new_page(595, 842)
        for n, words in enumerate(lines):
            obj = pdfium_raw.FPDFPageObj_NewTextObj(pdf.raw, b"Helvetica", ctypes.c_float(11))
            units = words.encode("utf-16-le")
            chars = [units[i] | units[i + 1] << 8 for i in range(0, len(units), 2)] + [0]
            pdfium_raw.FPDFText_SetText(obj, (ctypes.c_ushort * len(chars))(*chars))
            pdfium_raw.FPDFPageObj_Transform(obj, 1, 0, 0, 1, 40, 800 - n * 18)
            pdfium_raw.FPDFPage_InsertObject(page.raw, obj)
        if not lines:  # a scan: only a picture
            image = pypdfium2.PdfImage.new(pdf)
            image.set_bitmap(pypdfium2.PdfBitmap.from_pil(Image.new("RGBA", (40, 40), (90, 90, 90, 255))))
            image.set_matrix(pypdfium2.PdfMatrix().scale(200, 200).translate(100, 400))
            page.insert_obj(image)
        page.gen_content()
    out = io.BytesIO()
    pdf.save(out)
    return out.getvalue()


NEXT = date.today().year + 1
CALENDAR = {(1, 7): [GREY, YELLOW], (1, 14): [GREEN], (1, 20): [(200, 30, 200)], (5, 4): [GREEN, YELLOW], (5, 31): [BLUE]}


# Market data: files a person brings. Milk 4000000000013 and butter 4000000000020 are made-up codes with right check digits.
MILK, BUTTER = "4000000000013", "4000000000020"


def market_file(c, text, name="list.csv", **options):
    return c.post("/api/market/preview", files={"file": (name, text.encode(), "text/csv")}, data={"options": json.dumps(options)})


def market_in(c, text, name="list.csv", **options):
    seen = market_file(c, text, name, **options)
    assert seen.status_code == 200, seen.text
    return c.post("/api/market/import", json={"source": "upload", "name": seen.json()["name"], "options": options}).json()


def market_rows(folder, table="market_products"):
    conn = db.connect(folder / "household.db")
    rows = [dict(r) for r in conn.execute(f"SELECT * FROM {table} ORDER BY key")]
    conn.close()
    return rows


# Transactions: a write with several steps saves all of them or none. Each test makes one later write fail inside the
# database, as a full disk or a bug would, and checks that the database is exactly as it was before the request.
def everything(folder) -> dict:
    conn = sqlite3.connect(folder / "household.db")
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
    found = {t: sorted(conn.execute(f"SELECT * FROM {t}").fetchall(), key=repr) for t in tables}
    conn.close()
    return found


def fail_on(folder, event: str, when: str = "1") -> None:
    """event is like 'UPDATE ON tasks'; when may use NEW or OLD."""
    conn = sqlite3.connect(folder / "household.db")
    conn.execute(f"CREATE TRIGGER made_to_fail BEFORE {event} WHEN {when} BEGIN SELECT RAISE(ABORT, 'made_to_fail'); END")
    conn.close()


def unfail(folder) -> None:
    conn = sqlite3.connect(folder / "household.db")
    conn.execute("DROP TRIGGER made_to_fail")
    conn.close()


def all_or_nothing(folder, event, when, request, error=sqlite3.Error):
    """The request fails at `event`, and nothing it wrote before that is left."""
    fail_on(folder, event, when)
    before = everything(folder)
    if isinstance(error, int):
        assert request().status_code == error
    else:
        with pytest.raises(error, match="made_to_fail"):
            request()
    assert everything(folder) == before
    unfail(folder)



@pytest.fixture
def berlin(monkeypatch):
    """Run as a family in Germany: calendar files with UTC or named zones are turned into this local time."""
    import time
    monkeypatch.setenv("TZ", "Europe/Berlin")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()
