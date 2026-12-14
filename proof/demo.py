# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A made-up household for screenshots and for looking at every page, with no real data and no AI model.

    .venv/bin/python proof/demo.py /tmp/yusri-demo 8092

Fills an empty folder through the app's own API, then serves it. The family, shops, prices, barcodes, contracts and
photographs are all invented here: nothing is read from the family's database, and no photograph of a real person is
used. The household is deliberately rich, so every page has something to show: two grown-ups and one child, overdue
and open tasks, routines with stars already earned, a children's check-up due, bins to come, a shopping list, stock
with items near their date, contracts with a cancellation day approaching, ten weeks of spending, market prices for
the price check, a few checked questions for Training data, and a handful of coloured pictures for the screensaver.

The AI is a stand-in (`NoModel`): it reads nothing from a photograph and classifies nothing. Where the app would show
a measurement of a real model, the demo leaves it empty rather than inventing a figure.
"""

import io
import pathlib
import re
import sqlite3
import sys
from datetime import date, timedelta

import uvicorn
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from household import models as fitting, receipts, server  # noqa: E402
from household.server import create_app  # noqa: E402

# What the demo's stand-in Ollama says it has: the default model and a smaller one, the default held in memory.
DEMO_MODEL = "qwen3.5:4b"
DEMO_HELD_GB = 4.1


# What the stand-in "classifies" a question as, by plain words. A real model reads the question; this is a script, so
# the demo's Ask Yusri answers the same way code does at home (every fact from the database) without any model.
SORTING = [(r"vorrat|lager|abgelaufen|pantry|stock", "pantry_query"), (r"einkauf|shopping|einkaufsliste", "shopping_query"),
           (r"tonne|müll|abfall|bin|waste", "waste_query"), (r"routine|gewohnheit", "routine_query"),
           (r"ausgegeben|ausgaben|kosten|spent|spend", "report"), (r"u\d|vorsorge|impf|check-?up", "kids_query"),
           (r"heute|morgen|woche|termin|kalender|today|calendar", "calendar_query")]


class NoModel:
    """Stands in for the AI: the demo's receipts are typed here, so nothing is read from a photo."""
    model = DEMO_MODEL

    def ready(self):
        return True  # so the pages look as they do at home; asking Yusri still says the model is away

    def read(self, data, filename="", country=None):
        return receipts.draft_from({"store": "Demo", "date": "2026-01-01", "total": "1,00", "items": [{"name": "x", "price": "1,00", "category": "food"}]})

    def translate(self, names):
        return []

    def fill(self, schema, system, text):
        """The dumbest answer the app allows: "just a chat". Code's own keyword rules (ask.settle_action) then route
        the question, so Ask Yusri answers from the demo's data without a model guessing anything."""
        if "action" in (schema.get("properties") or {}):
            return {"action": next((action for words, action in SORTING if re.search(words, text, re.I)), "chat")}
        return {}  # no field filled in by a model: whatever code can work out from the words is what the demo answers

    def write(self, system, text):
        raise receipts.ReaderError("model_unavailable")


class DemoModels(fitting.Models):
    """A stand-in for Ollama, so the AI model page shows which model is used, where it runs and how much memory it
    takes up. Only the two questions the page asks are answered; nothing is downloaded, deleted or loaded."""

    def _get(self, path: str):
        if path == "/api/tags":
            return {"models": [{"name": DEMO_MODEL, "size": 2.9e9}, {"name": "qwen3.5:2b", "size": 1.9e9}]}
        if path == "/api/ps":
            return {"models": [{"name": DEMO_MODEL, "size": DEMO_HELD_GB * 1e9}]}
        return {}

    def can_read_images(self, name: str) -> bool:
        return True


def ean(n: int) -> str:
    body = f"400000{n:06d}"
    digits = [int(c) for c in reversed(body)]
    return body + str((10 - (sum(digits[0::2]) * 3 + sum(digits[1::2])) % 10) % 10)


# name, category, brand, pack amount, pack unit, usual price in cents
GOODS = [("Whole milk", "food", "Farmstead", 1, "l", 119), ("Butter", "food", "Alpine", 250, "g", 249), ("Oats", "food", "Cornfield", 500, "g", 99),
         ("Bananas", "food", None, 1, "kg", 179), ("Eggs", "food", "Countryside", 10, "piece", 289), ("Wholemeal bread", "food", "Bakehouse", 750, "g", 199),
         ("Tomatoes", "food", None, 500, "g", 229), ("Pasta", "food", "Pastaio", 500, "g", 129), ("Apple juice", "drinks", "Orchard", 1, "l", 149),
         ("Mineral water", "drinks", "Spring", 1.5, "l", 49), ("Coffee", "drinks", "Roastery", 500, "g", 599), ("Dish soap", "household", "Clear", 500, "ml", 139),
         ("Toilet paper", "household", "Gentle", 8, "piece", 329), ("Laundry detergent", "household", "Fresh", 1.5, "l", 499), ("Toothpaste", "hygiene", "Dentin", 75, "ml", 119),
         ("Shower gel", "hygiene", "Mild", 250, "ml", 159), ("Yoghurt", "food", "Farmstead", 500, "g", 129), ("Cheese", "food", "Alpine", 400, "g", 349)]
SHOPS = ["Market A", "Market B", "Market C"]
TRIPS = 14  # receipts, every few days over ten weeks, so Statistics draws a real chart of spending by week

# Invented pictures for the screensaver: a name and two colours each, drawn here as a simple gradient with a shape.
PICTURES = [("Winter walk", (78, 123, 168), (206, 228, 243)), ("Summer garden", (96, 150, 84), (226, 238, 190)),
            ("Birthday cake", (198, 104, 96), (247, 222, 199)), ("At the lake", (62, 124, 136), (205, 234, 231)),
            ("Autumn leaves", (176, 108, 54), (242, 221, 180)), ("Snow in the yard", (120, 142, 176), (240, 246, 252))]


def picture(name: str, top: tuple, bottom: tuple) -> bytes:
    """One invented photograph: a gradient with a soft circle and the picture's name. Never a real family photo."""
    width, height = 1200, 800
    image = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(image)
    for y in range(height):
        share = y / (height - 1)
        draw.line([(0, y), (width, y)], fill=tuple(round(a + (b - a) * share) for a, b in zip(top, bottom)))
    draw.ellipse([width * 0.55, height * 0.1, width * 0.95, height * 0.5], fill=tuple(min(255, c + 40) for c in top))
    draw.rectangle([0, height - 180, width, height], fill=tuple(round(c * 0.75) for c in top))
    draw.text((60, height - 130), name, fill=(255, 255, 255))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=80)
    return out.getvalue()


def family(c: TestClient, day) -> dict:
    """Two grown-ups who both look after the home, and three children of different ages. Invented names."""
    lena = c.post("/api/people", json={"name": "Lena", "language": "en"}).json()["id"]
    jonas = c.post("/api/people", json={"name": "Jonas", "language": "en"}).json()["id"]
    assert c.put(f"/api/people/{jonas}", json={"role": "admin", "by": lena}).status_code == 200
    mia = c.post("/api/kids", json={"name": "Mia", "born_on": day(-2200), "kinds": ["u", "dental", "vaccine"]}).json()["id"]
    emil = c.post("/api/kids", json={"name": "Emil", "born_on": day(-2950), "kinds": ["u", "dental", "vaccine"]}).json()["id"]
    ida = c.post("/api/kids", json={"name": "Ida", "born_on": day(-1300), "kinds": ["u", "dental", "vaccine"]}).json()["id"]
    for kid, name in ((mia, "Mia"), (emil, "Emil"), (ida, "Ida")):  # the pictures are English, so the children read English
        assert c.patch(f"/api/people/{kid}", json={"name": name, "language": "en"}).status_code == 200
    return {"lena": lena, "jonas": jonas, "mia": mia, "emil": emil, "ida": ida}


def receipts_over_weeks(c: TestClient, who: dict, day) -> None:
    """Fourteen receipts over ten weeks, each from one of three shops, with prices that move a little."""
    for trip in range(TRIPS):
        shop, when = SHOPS[trip % 3], day(-67 + trip * 5)
        person = [who["lena"], who["jonas"]][trip % 2]
        picked = [g for i, g in enumerate(GOODS) if (i + trip) % 3 != 0][:9 + trip % 3]
        lines = [{"name": name, "quantity": 1 + (i + trip) % 2, "category": category, "brand": brand, "barcode": ean(GOODS.index((name, category, brand, amount, unit, price)) + 1),
                  "pack_amount": amount, "pack_unit": unit, "price_cents": round(price * (1 + (i + trip) % 2) * (1 + (trip % 3 - 1) * 0.06))}
                 for i, (name, category, brand, amount, unit, price) in enumerate(picked)]
        draft = c.post("/api/scan", files={"file": (f"{trip}.jpg", f"demo-receipt-{trip}".encode(), "image/jpeg")}, data={"person_id": str(person)}).json()
        done = c.post(f"/api/drafts/{draft['id']}/confirm", json={"store": shop, "date": when, "total_cents": sum(x["price_cents"] for x in lines),
                                                                 "lines": lines, "person_id": person})
        assert done.status_code == 201, done.text


def shopping_and_stock(c: TestClient, who: dict, day) -> None:
    for name, note in (("Olive oil", None), ("Rice", "1 kg"), ("Onions", None), ("Baking paper", None), ("Toothbrush for Mia", None)):
        c.post("/api/shopping", json={"name": name, "person_id": who["lena"], **({"note": note} if note else {})})
    # Stock with no receipt, some of it close to its date, so Stock shows amber rows and Use soon has something to say.
    extra = [("Cream", "food", "Farmstead", 1, "piece", 89, day(2)), ("Cream cheese", "food", "Alpine", 200, "g", 149, day(4)),
             ("Minced meat", "food", None, 500, "g", 549, day(1)), ("Lettuce", "food", None, 1, "piece", 129, day(3)),
             ("Flour", "food", "Cornfield", 1, "kg", 109, day(240)), ("Honey", "food", "Beeyard", 500, "g", 459, day(400)),
             ("Nasal spray", "medicine", "Pharma", 20, "ml", 399, day(120)), ("Cough syrup", "medicine", "Pharma", 100, "ml", 649, day(25))]
    for name, category, brand, amount, unit, price, expires in extra:
        body = {"name": name, "quantity": 1, "category": category, "brand": brand, "pack_amount": amount, "pack_unit": unit,
                "price_cents": price, "expires_on": expires, "person_id": who["lena"], "language": "en"}
        assert c.post("/api/additions", json=body).status_code == 201, name


def used_up(c: TestClient, who: dict) -> None:
    """Ten weeks of shopping with nothing used would leave fourteen packs of everything on the shelf. Most of each
    product is used and a little thrown away, so Stock, Use and waste and the statistics look like a real kitchen."""
    for row in c.get("/api/stock").json():
        left, pid = row.get("quantity") or 0, row["id"]
        if left <= 1:
            continue
        keep = 1 + pid % 4  # a shelf is never even: some products are down to the last pack, others still well stocked
        thrown = 1 if pid % 7 == 0 else 0
        used = max(0, round(left - keep - thrown))
        if used:
            c.post(f"/api/stock/{pid}", json={"change": -used, "reason": "used", "person_id": who["jonas"]})
        if thrown:
            c.post(f"/api/stock/{pid}", json={"change": -thrown, "reason": "thrown", "person_id": who["lena"]})


def days_and_tasks(c: TestClient, who: dict, day) -> None:
    lena, jonas = who["lena"], who["jonas"]
    # Two tasks already past their day, so Home shows that state honestly, and a handful of ordinary ones.
    for title, due, person, priority in (("Read the electricity meter", day(-6), jonas, "high"), ("Hand in the daycare form", day(-2), lena, "normal"),
                                         ("Take the bike to the repair shop", day(0), jonas, "normal"), ("Get a present for Grandma", day(2), lena, "normal"),
                                         ("Book winter tyres", day(5), jonas, "low"), ("Tidy the cellar", day(9), None, "low"),
                                         ("Repair Emil's school bag", day(3), jonas, "normal"), ("Bring Ida's check-up booklet", day(1), lena, "normal")):
        body = {"title": title, "due_on": due, "priority": priority} | ({"person_id": person} if person else {})
        assert c.post("/api/tasks", json=body).status_code == 201, title
    events = [{"title": "Parents' evening", "starts_on": day(0), "start_time": "19:00", "end_time": "20:30", "person_id": lena, "location": "Daycare"},
              {"title": "Football practice", "starts_on": day(0), "start_time": "17:00", "end_time": "18:00", "person_id": jonas},
              {"title": "Family game night", "starts_on": day(0), "start_time": "19:30", "end_time": "20:30", "location": "Living room"},
              {"title": "Dentist Mia", "starts_on": day(1), "start_time": "15:30", "end_time": "16:00", "person_id": lena},
              {"title": "Library", "starts_on": day(1), "start_time": "16:30", "end_time": "17:15", "person_ids": [lena, jonas]},
              {"title": "Swimming course", "starts_on": day(2), "start_time": "09:30", "end_time": "10:15", "person_id": lena},
              {"title": "Big shop", "starts_on": day(3), "start_time": "10:00", "person_id": jonas},
              {"title": "Grandma's birthday", "starts_on": day(6)},
              {"title": "Parent-teacher talk", "starts_on": day(12), "start_time": "16:00", "person_id": lena},
              {"title": "Dental cleaning", "starts_on": day(20), "start_time": "08:45", "person_id": jonas},
              {"title": "Emil's swimming", "starts_on": day(1), "start_time": "16:00", "end_time": "17:00", "person_id": jonas},
              {"title": "Ida's toddler group", "starts_on": day(2), "start_time": "10:30", "end_time": "11:30", "person_id": lena},
              {"title": "School fair", "starts_on": day(5), "start_time": "14:00", "end_time": "17:00", "person_ids": [lena, jonas]}]
    for event in events:
        assert c.post("/api/events", json=event).status_code == 201, event["title"]


def stars_from(folder: pathlib.Path, when: str) -> None:
    """A new home starts counting stars today, so a tick on a past day earns nothing (household/stars.py). The demo
    family has had stars for a month, so this one setting is moved back before the ticks are made. It is a setting,
    not a record: nothing else in the demo is written behind the app's back."""
    conn = sqlite3.connect(folder / "household.db")
    conn.execute("UPDATE settings SET value = ? WHERE key = 'stars_since'", (when,))
    conn.commit()
    conn.close()


def routines_and_stars(c: TestClient, who: dict, day, today: date) -> None:
    """Everyday routines, the child's with stars, and some little wins already ticked off, so Stars has a history."""
    plans = [("Brush teeth", list(range(7)), who["mia"], "07:15", 1), ("Reading time", list(range(7)), who["mia"], "19:30", 1),
             ("Tidy up", [0, 2, 4, 6], who["mia"], None, 2), ("Running", [1, 3, 5], who["jonas"], "07:00", 0),
             ("Pack school bag", [0, 1, 2, 3, 4, 6], who["emil"], "07:00", 1), ("Homework", [0, 1, 2, 3, 6], who["emil"], "15:30", 2),
             ("Brush teeth", list(range(7)), who["emil"], "07:15", 1), ("Tidy room", [5], who["emil"], None, 3),
             ("Brush teeth", list(range(7)), who["ida"], "07:30", 1), ("Reading time", list(range(7)), who["ida"], "18:30", 1), ("Tidy up", [0, 2, 4, 6], who["ida"], None, 2),
             ("Yoga", [0, 2, 4, 6], who["lena"], "06:45", 0), ("Take out the rubbish", [3], None, None, 0)]
    made = []
    for name, days, person, start, stars in plans:
        body = {"name": name, "days": days, "starts_on": day(-28), "stars": stars} | ({"person_id": person} if person else {}) | ({"start_time": start} if start else {})
        answer = c.post("/api/routines", json=body)
        assert answer.status_code == 201, answer.text
        made.append((answer.json()["id"], days))
    # Ticks over the last four weeks, a few days missed on purpose: a run that is kept up looks earned, not perfect.
    for index, (rid, days) in enumerate(made):
        for back in range(1, 28):
            when = today - timedelta(days=back)
            if when.weekday() in days and (back + index) % 5:
                answer = c.put(f"/api/routines/{rid}/days/{when.isoformat()}", json={"done": True, "person_id": who["lena"]})
                assert answer.status_code == 200, answer.text
    # One reward sits a single star away, so a tick in the demo visibly earns it.
    for name, stars in (("Pick the movie night", 25), ("A new book", 40), ("Go for ice cream", 63),
                        ("Trip to the zoo", 80)):
        assert c.post(f"/api/stars/{who['mia']}/rewards", json={"name": name, "stars": stars, "created_by": who["lena"]}).status_code == 201
    for name, stars in (("Picture book", 20), ("Soap bubbles", 45), ("Trip to the playground", 70)):
        assert c.post(f"/api/stars/{who['ida']}/rewards", json={"name": name, "stars": stars, "created_by": who["lena"]}).status_code == 201
    for name, stars in (("Football cards", 30), ("Stay up later", 55), ("Trip to the pool", 90)):
        assert c.post(f"/api/stars/{who['emil']}/rewards", json={"name": name, "stars": stars, "created_by": who["lena"]}).status_code == 201


def checkups(c: TestClient, who: dict, today: date) -> None:
    """Each child's earlier check-ups, dentist checks and vaccinations are ticked off on the day their window ended, so
    the Children page shows a family that keeps up, with the lines that are due now still open."""
    for kid in ("mia", "emil", "ida"):
        for item in c.get(f"/api/kids/{who[kid]}").json()["items"]:
            if item["status"] == "missed" and item["until"]:
                done_on = min(date.fromisoformat(item["until"]), today - timedelta(days=5)).isoformat()
                c.post(f"/api/kids/items/{item['id']}/done", json={"done_on": done_on, "person_id": who["lena"]})


def contracts(c: TestClient, who: dict, day) -> None:
    """A few invented contracts, papers and a warranty, with one last day to cancel inside the next 30 days."""
    rows = [
        {"name": "Internet 100", "provider": "Netlink", "category": "subscription", "price_cents": 3990, "every_months": 1,
         "starts_on": day(-700), "term_ends_on": day(55), "renews_months": 12, "notice_count": 1, "notice_unit": "months", "person_id": who["jonas"]},
        {"name": "Family mobile plan", "provider": "Mobilring", "category": "phone", "price_cents": 2490, "every_months": 1,
         "starts_on": day(-420), "term_ends_on": day(120), "renews_months": 12, "notice_count": 3, "notice_unit": "months", "person_id": who["lena"]},
        {"name": "Home contents", "provider": "Schutzhaus", "category": "insurance", "price_cents": 10800, "every_months": 12,
         "starts_on": day(-1100), "term_ends_on": day(200), "renews_months": 12, "notice_count": 3, "notice_unit": "months"},
        {"name": "Gym", "provider": "Kraftraum", "category": "other", "price_cents": 2990, "every_months": 1,
         "starts_on": day(-300), "term_ends_on": day(90), "renews_months": 12, "notice_count": 1, "notice_unit": "months", "person_id": who["jonas"]},
        {"name": "Streaming", "provider": "Filmbox", "category": "subscription", "price_cents": 1299, "every_months": 1,
         "starts_on": day(-200), "term_ends_on": day(26), "renews_months": 12, "notice_count": 14, "notice_unit": "days", "person_id": who["lena"]},
    ]
    for body in rows:
        answer = c.post("/api/contracts", json=body | {"created_by": who["lena"]})
        assert answer.status_code == 201, answer.text
        if body["name"] == "Internet 100":  # a price that went up: the page keeps both, and Statistics each from its date
            cid = answer.json()["id"]
            c.post(f"/api/contracts/{cid}/prices", json={"price_cents": 4490, "from_on": day(-60)})
    papers = [{"kind": "paper", "name": "ID card Lena", "category": "id_card", "expires_on": day(240), "remind_months": 3, "person_id": who["lena"]},
              {"kind": "paper", "name": "Passport Jonas", "category": "passport", "expires_on": day(40), "remind_months": 3, "person_id": who["jonas"]},
              {"kind": "warranty", "name": "Washing machine", "category": "other", "provider": "Electro Meier", "expires_on": day(300)}]
    for body in papers:
        assert c.post("/api/contracts", json=body | {"created_by": who["lena"]}).status_code == 201, body["name"]


def market(c: TestClient, who: dict, folder: pathlib.Path, day) -> None:
    """A product list and three markets' prices, as files in the import folder, imported like a person would."""
    inbox = folder / "import"
    inbox.mkdir(exist_ok=True)
    rows = ["ean;name;marke;inhalt;kategorie"] + [f"{ean(i + 1)};{name};{brand or ''};{str(amount).replace('.', ',')} {'Stück' if unit == 'piece' else unit};{category}"
                                                  for i, (name, category, brand, amount, unit, _) in enumerate(GOODS)]
    (inbox / "produkte.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    prices = ["ean;markt;preis"] + [f"{ean(i + 1)};{shop};{price * (0.92 + 0.08 * ((i + k) % 3)) / 100:.2f}".replace(".", ",")
                                   for i, (*_, price) in enumerate(GOODS) for k, shop in enumerate(SHOPS)]
    (inbox / "preise.csv").write_text("\n".join(prices) + "\n", encoding="utf-8")
    for name in ("produkte.csv", "preise.csv"):
        assert c.post("/api/market/import", json={"source": "folder", "name": name, "options": {"data_date": day(-3)}, "person_id": who["lena"]}).status_code == 201


def screensaver(c: TestClient, who: dict) -> None:
    """Invented pictures for the screensaver, drawn here. No family photograph, and nothing from proof/.
    Uploading asks who is doing it, so this signs in as an admin and signs out again."""
    assert c.post("/api/session", json={"person_id": who["lena"]}).status_code in (200, 201)
    ids = []
    for name, top, bottom in PICTURES:
        answer = c.post("/api/photos", files={"file": (f"{name}.jpg", picture(name, top, bottom), "image/jpeg")})
        assert answer.status_code == 200, answer.text
        ids.append(answer.json()["id"])
    album = c.post("/api/photo-albums", json={"name": "The year"}).json()["id"]
    assert c.put("/api/photos/selection", json={"ids": ids, "featured": True}).status_code == 200
    assert c.put("/api/photos/selection", json={"ids": ids[:4], "album_id": album}).status_code == 200
    c.delete("/api/session")


def training_data(c: TestClient, who: dict) -> None:
    """Collecting on, and a few of the grown-ups' own questions marked ✓ or ✗, so the page has something to show."""
    assert c.put("/api/training", json={"by": who["lena"], "on": True, "photos": False}).status_code == 200
    asked = [("What is on today?", who["lena"], True, None), ("When is the organic waste bin collected?", who["jonas"], True, None),
             ("What in stock expires soon?", who["lena"], True, None), ("How much did we spend last week?", who["jonas"], True, None),
             ("What do we need to shop for?", who["lena"], False, "shopping_query"), ("Which routines run this week?", who["jonas"], True, None)]
    kept = 0
    for text, person, right, meant in asked:
        answer = c.post("/api/ask", json={"text": text, "language": "en", "person_id": person})
        if answer.status_code != 200:
            continue  # a question the stand-in cannot route is simply left out of the demo
        request_id = answer.json().get("request_id")
        if request_id and c.post("/api/ask/check", json={"request_id": request_id, "person_id": person, "right": right,
                                                         "meant": meant}).status_code == 200:
            kept += 1
    print(f"  checked questions for Training data: {kept} of {len(asked)}", flush=True)


def fill(c: TestClient, folder: pathlib.Path) -> None:
    today = date.today()
    day = lambda n: (today + timedelta(days=n)).isoformat()  # noqa: E731
    who = family(c, day)
    receipts_over_weeks(c, who, day)
    shopping_and_stock(c, who, day)
    used_up(c, who)
    days_and_tasks(c, who, day)
    stars_from(folder, day(-28))
    routines_and_stars(c, who, day, today)
    checkups(c, who, today)
    contracts(c, who, day)
    c.post("/api/waste/pickups", json={"rows": [{"day": day(1), "bin": "bio"}, {"day": day(4), "bin": "paper"},
                                               {"day": day(8), "bin": "rest"}, {"day": day(11), "bin": "bio"},
                                               {"day": day(15), "bin": "yellow"}], "language": "en"})
    market(c, who, folder, day)
    screensaver(c, who)
    # Home extras an admin switched on in this demo home: the weekly summary, ideas for food about to expire, and
    # the playful view for the child.
    for key in ("digest", "use_first", "kids_view"):
        assert c.put(f"/api/extras/{key}", json={"by": who["lena"], "on": True}).status_code == 200, key
    training_data(c, who)


if __name__ == "__main__":
    folder = pathlib.Path(sys.argv[1])
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8092
    fresh = not (folder / "household.db").exists()
    server.Models = DemoModels  # the AI model page asks Ollama; the demo answers it itself
    fitting.Models = DemoModels
    app = create_app(folder, NoModel())
    if fresh:
        fill(TestClient(app, base_url="http://localhost"), folder)  # only home names are answered
    print(f"\n  Demo household: http://localhost:{port}\n", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
