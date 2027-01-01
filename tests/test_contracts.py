# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""C1–C7: contracts, papers and warranties. The last day to cancel is plain date arithmetic on the family's own data,
costs keep their price history and stay apart from receipt spending, a child never sees any of it, deleting a child
keeps the family's costs right, and a scan keeps only what stands in the page's text."""
import json
import pathlib
import sqlite3
from datetime import date, timedelta

import pytest
from shared import *  # noqa: F403

from household import backups, contracts, db, feeds
from household.contracts import add_months, before, deadline

TODAY = date(2026, 11, 25)


def row(**fields):
    base = {"kind": "contract", "status": "running", "cancel_by": None, "term_ends_on": None, "notice_count": None, "notice_unit": None,
            "renews_months": 0, "ends_on": None, "expires_on": None, "remind_months": None}
    return base | fields


# --- C1: the date arithmetic --------------------------------------------------------------------------------------

def test_months_keep_the_day_or_take_the_months_last_day():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)  # a leap year
    assert add_months(date(2026, 3, 31), -1) == date(2026, 2, 28)
    assert add_months(date(2026, 12, 15), 1) == date(2027, 1, 15)
    assert before(date(2026, 12, 31), 2, "weeks") == date(2026, 12, 17)
    assert before(date(2026, 12, 31), 14, "days") == date(2026, 12, 17)


def test_the_last_day_is_the_term_end_minus_the_notice():
    d = deadline(row(term_ends_on="2026-12-31", notice_count=1, notice_unit="months"), TODAY)
    assert d["cancel_by"] == "2026-11-30" and not d["missing"] and not d["passed"]
    d = deadline(row(term_ends_on="2028-03-31", notice_count=1, notice_unit="months"), TODAY)
    assert d["cancel_by"] == "2028-02-29"


def test_a_renewing_contract_rolls_on_to_its_next_term():
    gym = row(term_ends_on="2025-12-31", notice_count=1, notice_unit="months", renews_months=12)
    assert deadline(gym, TODAY)["cancel_by"] == "2026-11-30" and deadline(gym, TODAY)["term_ends_on"] == "2026-12-31"
    assert deadline(gym, date(2026, 12, 1))["cancel_by"] == "2027-11-30"
    monthly = row(term_ends_on="2024-01-31", notice_count=1, notice_unit="months", renews_months=1)
    assert deadline(monthly, TODAY)["cancel_by"] == "2026-11-30"  # 31 Dec minus a month


def test_nothing_is_guessed():
    assert deadline(row(), TODAY)["missing"] == ["term_ends_on", "notice"] and deadline(row(), TODAY)["cancel_by"] is None
    assert deadline(row(term_ends_on="2026-12-31"), TODAY)["missing"] == ["notice"]
    over = deadline(row(term_ends_on="2026-01-31", notice_count=1, notice_unit="months"), TODAY)  # no renewal: it has passed
    assert over["passed"] and over["cancel_by"] == "2025-12-31"
    typed = deadline(row(cancel_by="2027-03-01"), TODAY)  # the family's own day wins, with nothing else needed
    assert typed["cancel_by"] == "2027-03-01" and not typed["missing"]
    assert deadline(row(status="cancelled", term_ends_on="2026-12-31", notice_count=1, notice_unit="months"), TODAY)["cancel_by"] is None


# --- C1, C3, C4, C5: the API ------------------------------------------------------------------------------------

def gym(c, **fields):
    body = {"name": "FitPark", "category": "subscription", "price_cents": 2990, "every_months": 1, "starts_on": "2025-01-01",
            "term_ends_on": (date.today() + timedelta(days=40)).isoformat(), "notice_count": 1, "notice_unit": "months", "renews_months": 1} | fields
    r = c.post("/api/contracts", json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_totals_count_running_contracts_at_todays_price(client):
    c, _ = client
    gym(c)
    gym(c, name="Liability", category="insurance", price_cents=7500, every_months=12)
    data = c.get("/api/contracts").json()
    assert data["per_month_cents"] == 2990 + 625 and data["per_year_cents"] == (2990 + 625) * 12
    one = data["items"][0]
    assert one["cancel_by"] and one["monthly_cents"] in (2990, 625)


def test_a_price_change_counts_from_its_own_date(client):
    c, _ = client
    cid = gym(c, starts_on="2025-01-01", price_cents=3000)
    assert c.post(f"/api/contracts/{cid}/prices", json={"price_cents": 3600, "from_on": "2025-07-01"}).status_code == 201
    year = c.get("/api/contracts/year/2025").json()
    assert year["cents"] == 6 * 3000 + 6 * 3600
    view = c.get(f"/api/contracts/{cid}").json()
    assert [p["price_cents"] for p in view["prices"]] == [3000, 3600] and view["price_cents"] == 3600
    csv_text = c.get("/api/export/contracts.csv?year=2025").text
    assert "FitPark" in csv_text and "396.00" in csv_text


def test_cancelled_stays_counted_until_its_end_then_leaves(client):
    c, _ = client
    cid = gym(c)
    end = (date.today() + timedelta(days=10)).isoformat()
    assert c.put(f"/api/contracts/{cid}/cancelled", json={"cancelled_on": date.today().isoformat(), "cancelled_how": "email", "ends_on": end}).status_code == 200
    item = c.get(f"/api/contracts/{cid}").json()
    assert item["status"] == "cancelled" and item["cancel_by"] is None and not item["confirmed"]
    assert c.get("/api/contracts").json()["per_month_cents"] == 2990  # still paid until it ends
    gone = contracts.listing(db.connect(client[1] / "household.db"), date.today() + timedelta(days=11))
    assert gone["items"][0]["status"] == "ended" and gone["per_month_cents"] == 0
    assert c.put(f"/api/contracts/{cid}/cancelled", json={"cancelled_on": date.today().isoformat(), "ends_on": "2020-01-01"}).json()["detail"] == "ends_before"
    assert c.put(f"/api/contracts/{cid}/cancelled", json={"cancelled_on": date.today().isoformat(), "cancelled_how": "letter"}).status_code == 422  # only the listed ways
    c.delete(f"/api/contracts/{cid}/cancelled")
    assert c.get(f"/api/contracts/{cid}").json()["status"] == "running"


def test_home_shows_only_what_is_coming(client):
    c, _ = client
    soon = gym(c, term_ends_on=(date.today() + timedelta(days=40)).isoformat(), renews_months=0)  # last day in about 10 days
    gym(c, name="Far", term_ends_on=(date.today() + timedelta(days=400)).isoformat(), renews_months=0)
    c.post("/api/contracts", json={"kind": "paper", "category": "passport", "name": "Passport Lena", "expires_on": (date.today() + timedelta(days=60)).isoformat(), "remind_months": 3})
    c.post("/api/contracts", json={"kind": "paper", "category": "id_card", "name": "ID Hanna", "expires_on": (date.today() + timedelta(days=900)).isoformat()})
    coming = c.get("/api/contracts/coming").json()
    assert [x["name"] for x in coming] == ["FitPark", "Passport Lena"] and coming[0]["id"] == soon


def test_papers_and_warranties_need_an_expiry_and_carry_no_price(client):
    c, _ = client
    assert c.post("/api/contracts", json={"kind": "paper", "category": "passport", "name": "Pass"}).json()["detail"][0]["msg"].endswith("needs_expiry")
    assert c.post("/api/contracts", json={"kind": "paper", "category": "gym", "name": "Pass", "expires_on": "2030-01-01"}).status_code == 422
    pid = c.post("/api/contracts", json={"kind": "paper", "category": "passport", "name": "Pass", "expires_on": "2030-01-01", "price_cents": 500}).json()["id"]
    assert c.get(f"/api/contracts/{pid}").json()["price_cents"] is None and c.get("/api/contracts").json()["per_month_cents"] == 0
    assert c.post(f"/api/contracts/{pid}/prices", json={"price_cents": 1, "from_on": "2026-01-01"}).json()["detail"] == "bad_kind"


def test_a_warranty_links_its_receipt_line_and_isnt_counted_twice(client):
    c, folder = client
    spend(c, "MediaMarkt", "2026-10-10", [("Kettle", "household", 4999, 1, 0)])
    before = c.get("/api/analytics", params={"first": "2026-10-01", "last": "2026-10-31"}).json()["now"]["spent"]
    line = db.connect(folder / "household.db").execute("SELECT id, receipt_id FROM purchases").fetchone()
    wid = c.post("/api/contracts", json={"kind": "warranty", "name": "Kettle", "expires_on": "2028-10-10", "purchase_id": line["id"]}).json()["id"]
    item = c.get(f"/api/contracts/{wid}").json()
    assert item["receipt_id"] == line["receipt_id"] and item["remind_on"] is None  # a warranty reminds only when asked
    assert c.get("/api/analytics", params={"first": "2026-10-01", "last": "2026-10-31"}).json()["now"]["spent"] == before
    assert c.post("/api/contracts", json={"kind": "warranty", "name": "X", "expires_on": "2028-01-01", "purchase_id": 999}).json()["detail"] == "unknown_purchase"
    assert c.post("/api/contracts", json={"kind": "contract", "name": "X", "purchase_id": line["id"]}).json()["detail"] == "unknown_purchase"


def test_contract_costs_stay_apart_from_spending(client):
    c, _ = client
    spend(c, "Rewe", date.today().replace(day=1).isoformat(), [("Milk", "food", 100, 1, 0)])
    first, last = date.today().replace(day=1).isoformat(), date.today().isoformat()
    before = c.get("/api/analytics", params={"first": first, "last": last}).json()["now"]
    gym(c, starts_on="2020-01-01")
    after = c.get("/api/analytics", params={"first": first, "last": last}).json()["now"]
    assert after == before
    assert c.get("/api/contracts/costs", params={"first": first, "last": last}).json() == {"cents": 2990}


def test_removed_contracts_leave_every_list(client):
    c, _ = client
    cid = gym(c)
    c.delete(f"/api/contracts/{cid}")
    assert c.get("/api/contracts").json()["items"] == [] and c.get(f"/api/contracts/{cid}").status_code == 404


# --- Children, feeds, Ask, erase, backups -------------------------------------------------------------------------

@pytest.fixture
def family(tmp_path, ollama):
    app = create_app(tmp_path, FakeReader())
    hanna, selim = TestClient(app), TestClient(app)
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "de"}).json()["id"] for n in ("Hanna", "Selim")}
    hanna.post("/api/kids", json={"person_id": ids["Selim"], "born_on": "2018-04-15", "language": "de"})
    return app, hanna, selim, ids, tmp_path


def test_a_child_never_reaches_contracts(family):
    _, hanna, selim, ids, _ = family
    hanna.post("/api/session", json={"person_id": ids["Hanna"]})
    cid = gym(hanna)
    selim.post("/api/session", json={"person_id": ids["Selim"]})
    for method, path in [("GET", "/api/contracts"), ("GET", "/api/contracts/coming"), ("GET", f"/api/contracts/{cid}"), ("GET", "/api/contracts/costs?first=&last=2026-12-31"),
                         ("POST", "/api/contracts"), ("PUT", f"/api/contracts/{cid}"), ("DELETE", f"/api/contracts/{cid}"), ("GET", "/api/contracts/year/2026"),
                         ("GET", "/api/export/contracts.csv")]:
        assert selim.request(method, path, json={}).status_code == 403, path


def test_the_feed_holds_the_last_day_for_grown_ups_only(family):
    _, hanna, _, ids, folder = family
    gym(hanna, name="FitPark", person_id=ids["Hanna"])
    hanna.post("/api/contracts", json={"kind": "paper", "category": "passport", "name": "Passport Selim", "person_id": ids["Selim"],
                                      "expires_on": (date.today() + timedelta(days=60)).isoformat(), "remind_months": 3})
    conn = db.connect(folder / "household.db")
    grown = feeds.build(conn, ids["Hanna"], language="de", contracts=True)
    assert "Letzter Tag zum Kündigen: FitPark" in grown and "Passport Selim läuft am" in grown
    assert "FitPark" not in feeds.build(conn, ids["Selim"], language="de")  # the default, as for a child's link
    for f in ({"person_id": ids["Hanna"], "by": ids["Hanna"]}, {"person_id": ids["Selim"], "by": ids["Hanna"]}):
        url = hanna.post("/api/feeds", json=f).json()["url"]
        text = hanna.get(url[url.index("/cal/"):]).text
        assert ("FitPark" in text) == (f["person_id"] == ids["Hanna"])


def test_ask_knows_contracts_but_never_tells_a_child(family):
    app, hanna, selim, ids, folder = family
    gym(hanna)
    conn = db.connect(folder / "household.db")
    tools = type("Tools", (), {"currency": staticmethod(lambda: "EUR")})()
    worker = ask.Answers(conn, {}, "", "en", ids["Hanna"], date.today(), tools)
    assert any("FitPark" in line for line in worker.facts_contracts())
    from household import pin
    token = pin.signed_in.set({"id": ids["Selim"], "child": True, "may": {}})
    try:
        assert worker.facts_contracts() == []
    finally:
        pin.signed_in.reset(token)


def test_deleting_a_child_keeps_their_costs_and_drops_their_papers(family):
    _, hanna, _, ids, folder = family
    phone = gym(hanna, name="Selim's phone", person_id=ids["Selim"], created_by=ids["Selim"])
    hanna.post("/api/contracts", json={"kind": "paper", "category": "passport", "name": "Passport Selim", "person_id": ids["Selim"], "expires_on": "2030-01-01"})
    assert hanna.get(f"/api/kids/{ids['Selim']}/erase").json()["papers"] == 1
    assert hanna.post(f"/api/kids/{ids['Selim']}/erase", json={"by": ids["Hanna"], "name": "Selim"}).status_code == 200
    items = hanna.get("/api/contracts").json()["items"]
    assert [(i["id"], i["person_id"], i["created_by"]) for i in items] == [(phone, None, None)]  # the whole family's now
    conn = db.connect(folder / "household.db")
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_backups_hold_contracts(client):
    c, folder = client
    gym(c)
    copy = backups.make(folder)
    kept = sqlite3.connect(copy)
    assert kept.execute("SELECT name FROM contracts").fetchall() == [("FitPark",)] and kept.execute("SELECT COUNT(*) FROM contract_prices").fetchone()[0] == 1
    kept.close()
    assert "FitPark" in c.get("/api/export/contracts.csv").text


# --- C2: scanning -------------------------------------------------------------------------------------------------

PAGE = """FitPark GmbH, Musterstraße 1
Mitgliedsvertrag Nr. FP-48213
Beitrag: 29,90 EUR monatlich
Vertragsbeginn: 01.01.2025, Mindestlaufzeit bis 31.12.2026
Kündigungsfrist: 1 Monat zum Laufzeitende. Danach verlängert sich der Vertrag um 1 Monat."""


def test_a_scan_keeps_only_what_stands_in_the_text():
    found = contracts.parse_read({"text": PAGE, "name": "Fitness studio", "provider": "FitPark GmbH", "number": "FP-48213", "price": "29,90",
                                  "every_months": 1, "starts_on": "01.01.2025", "term_ends_on": "31.12.2026", "notice_count": 1, "notice_unit": "months", "renews_months": 1})
    assert found == {"name": "Fitness studio", "provider": "FitPark GmbH", "number": "FP-48213", "price_cents": 2990, "every_months": 1,
                     "starts_on": "2025-01-01", "term_ends_on": "2026-12-31", "notice_count": 1, "notice_unit": "months", "renews_months": 1}
    made_up = contracts.parse_read({"text": PAGE, "name": "Gym", "provider": "Other AG", "number": "X-1", "price": "39,90", "every_months": 12,
                                    "starts_on": "02.01.2025", "term_ends_on": "", "notice_count": 3, "notice_unit": "months", "renews_months": 12})
    assert made_up["provider"] is None and made_up["number"] is None and made_up["price_cents"] is None and made_up["starts_on"] is None
    assert made_up["notice_count"] is None and made_up["renews_months"] is None and made_up["term_ends_on"] is None


def test_the_scan_route_reads_in_memory_and_saves_nothing(tmp_path, ollama):
    reader = FakeReader()
    reader.read_contract = lambda data, filename="": {"text": PAGE, "name": "Gym", "provider": "FitPark GmbH", "number": "", "price": "29,90", "every_months": 1,
                                                        "starts_on": "", "term_ends_on": "31.12.2026", "notice_count": 1, "notice_unit": "months", "renews_months": 0}
    c = TestClient(create_app(tmp_path, reader))
    found = c.post("/api/contracts/read", files=PHOTO).json()
    assert found["price_cents"] == 2990 and found["term_ends_on"] == "2026-12-31" and found["provider"] == "FitPark GmbH"
    assert c.get("/api/contracts").json()["items"] == []
    reader.read_contract = lambda data, filename="": {"text": "nothing here", "name": "", "provider": "", "number": "", "price": "", "every_months": 0,
                                                        "starts_on": "", "term_ends_on": "", "notice_count": 0, "notice_unit": "", "renews_months": 0}
    assert c.post("/api/contracts/read", files=PHOTO).json()["detail"] == "nothing_found"


def test_the_familys_own_dates_stay_as_typed(client):
    c, _ = client
    cid = gym(c, term_ends_on="2024-12-31", renews_months=12)
    item = c.get(f"/api/contracts/{cid}").json()
    assert item["term_ends_on"] == "2024-12-31" and item["next_term_ends_on"] > "2026-01-01" and item["typed_cancel_by"] is None
    assert item["cancel_by"]  # worked out, but never stored as if the family had typed it


# --- Ask: contract questions are answered by code from what the family saved ------------------------------------

def test_ask_lists_contracts_from_code_whatever_the_model_picked(asked):
    c, reader, _ = asked
    gym(c, name="FitPark Fitness")
    c.post("/api/contracts", json={"kind": "paper", "category": "passport", "name": "Passport Lena", "expires_on": "2030-05-01"})
    for action in ("task_query", "chat", "advise", "calendar_query"):  # the model sent it to the task list once (2026-11-25)
        r = asks(c, reader, "what contracts do i have?", action=action)
        assert r["kind"] == "answer" and r["open"] == "contracts" and r["text"].startswith("Your contracts cost 29.90"), (action, r)
        assert [row["text"] for row in r["rows"]] == ["FitPark Fitness", "Passport Lena"]
    one = asks(c, reader, "Wann kann ich FitPark kündigen?", language="de", action="chat")
    assert [row["text"] for row in one["rows"]] == ["FitPark Fitness"] and "letzter Tag zum Kündigen" in one["rows"][0]["sub"]
    assert asks(c, reader, "how do contracts work?", action="app_help", topic="contracts")["kind"] != "refused"  # how-to stays help


def test_ask_says_what_is_missing_and_tells_a_child_nothing(asked):
    c, reader, _ = asked
    c.post("/api/contracts", json={"name": "Streaming", "price_cents": 1399})
    r = asks(c, reader, "Welche Verträge haben wir?", language="de", action="task_query")
    assert "trag Laufzeitende und Frist ein" in r["rows"][0]["sub"]
    from household import pin
    token = pin.signed_in.set({"id": 9, "child": True, "may": {}})
    try:
        worker = ask.Answers(db.connect(asked[2] / "household.db"), {"action": "contract_query"}, "Welche Verträge?", "de", None, date.today(),
                             type("Tools", (), {"currency": staticmethod(lambda: "EUR")})())
        assert worker.contract_query()["kind"] == "refused"
    finally:
        pin.signed_in.reset(token)


def test_the_notice_period_takes_whole_numbers_only(client):
    c, _ = client
    page = (pathlib.Path(__file__).parent.parent / "household/web/pages/contracts.js").read_text()
    assert 'field(t("con_notice"), { type: "number", min: 0, max: 999, step: 1' in page and 'toast(t("con_notice_number"))' in page
    assert c.post("/api/contracts", json={"name": "X", "notice_count": "drei", "notice_unit": "months"}).status_code == 422
    assert c.post("/api/contracts", json={"name": "X", "notice_count": 1.5, "notice_unit": "months"}).status_code == 422


def test_the_statistics_figure_for_contracts_is_one_row_that_opens_contracts():
    """One card, one row: icon, words, the figure and an arrow, lit on hover like the tiles; it opens Contracts with a way back."""
    page = (pathlib.Path(__file__).parent.parent / "household/web/pages/stats.js").read_text()
    assert 'el("button", { class: "card link-card"' in page and 'onclick: () => { setBackTo({ go: viewStats, label: "statistics" }); viewContracts(); } }' in page
    assert ".link-card:hover { border-color:var(--brand); }" in (pathlib.Path(__file__).parent.parent / "household/web/style.css").read_text()
    assert '[el("p", { class: "small" }, t("no_period_data")), contractsCard()]' in page  # shown with no receipts too
    assert 'show(backTo ? backLink() : backToMore("contracts")' in (pathlib.Path(__file__).parent.parent / "household/web/pages/contracts.js").read_text()


# --- What a contract costs (1 January 2027): the real model looked for a routine called gym, and explained Yusri for the internet.
COSTS = json.loads((pathlib.Path(__file__).parent / "ask_after_call.json").read_text("utf-8"))


def _paid(c):
    for name, provider, category, cents in (("Gym", "Kraftraum", "other", 2990), ("Internet 100", "Netlink", "subscription", 3990), ("Family mobile plan", "Mobilring", "phone", 2490), ("Strom Basis", "Stadtwerk", "energy", 8100)):
        assert c.post("/api/contracts", json={"name": name, "provider": provider, "category": category, "price_cents": cents}).status_code == 201
    c.post("/api/people", json={"name": "Mia"})


@pytest.mark.parametrize("action", ["routine_query", "app_help", "chat", "report"])
def test_what_a_contract_costs_is_told_by_code(asked, action):
    from household import cost_question
    c, reader, _ = asked
    _paid(c)
    asks_of = {"gym": ("Gym", "29.90"), "internet": ("Internet 100", "39.90"), "power": ("Strom Basis", "81.00"), "phone": ("Family mobile plan", "24.90")}
    for text in COSTS["contract_cost"]:
        name, price = asks_of[cost_question.kind(text, ["Mia"])]
        r = asks(c, reader, text, action=action, topic="inside", product="gym")
        assert r["text"].startswith(f"{name}: {price}") and r["open"] == "contracts", (text, r)
    for text, name in (("How much is Kraftraum?", "Gym"), ("Was kostet Netlink?", "Internet 100")):
        assert asks(c, reader, text, action=action)["text"].startswith(f"{name}: "), text


def test_other_costs_routines_and_yusris_price_go_their_old_way(asked):
    from household import ask, cost_question
    c, reader, folder = asked
    _paid(c)
    paid = ask.paid_for(db.connect(folder / "household.db"), date.today())
    assert len(paid) == 4 and [t for t in COSTS["no_contract_cost"] if cost_question.which(t, ["Mia"], paid) or cost_question.kind(t, ["Mia"])] == []
    c.post("/api/contracts", json={"name": "Milk delivery", "provider": "Farm", "price_cents": 900})  # milk is still the thing one buys
    assert not cost_question.which("How much is the milk?", [], ask.paid_for(db.connect(folder / "household.db"), date.today()))


def test_a_cost_without_its_contract_is_no_routine_and_no_lesson_about_yusri(asked):
    c, reader, _ = asked
    c.post("/api/contracts", json={"name": "Streaming", "price_cents": 1299})
    for text, action in (("How much is the gym?", "routine_query"), ("What does the internet cost us?", "app_help")):
        r = asks(c, reader, text, action=action, topic="inside", product="gym")
        assert r["open"] == "contracts" and [x["text"] for x in r["rows"]] == ["Streaming"], r
    reader.wrote = "I do not know."
    assert "I do not know." in asks(c, reader, "How much is the gym?", action="chat")["text"]


def test_a_child_hears_the_same_whether_there_is_such_a_contract_or_not(asked):
    from household import ask, pin
    c, reader, folder = asked
    def nobody(*_):
        raise AssertionError("the AI was asked")
    conn, said = db.connect(folder / "household.db"), []
    for _ in range(2):
        token = pin.signed_in.set({"id": 9, "child": True, "may": {}})
        try:
            for text in ("How much is the gym?", "What does the internet cost us?"):
                form = ask.understand(nobody, text, [], date.today(), paid=ask.paid_for(conn, date.today()))
                said.append(ask.answer(conn, form, text, "en", None, date.today(), None))
        finally:
            pin.signed_in.reset(token)
        _paid(c)
    assert said[:2] == said[2:] and all(s["kind"] == "refused" and s["text"] == ask.TEXT["en"]["child_never"] and not s["rows"] for s in said)


@pytest.mark.parametrize("action", ["chat", "advise"])
def test_an_amount_the_ai_made_up_is_not_shown(asked, action):
    c, reader, _ = asked
    _paid(c)
    for wrote in ("The gym is about 45 € a month.", "You pay $7 a week.", "Das kostet 1.250,00 Euro.", "يكلف ٤٥ يورو."):
        reader.wrote = wrote
        assert wrote not in asks(c, reader, "Which sport is good for us?", action=action)["text"], wrote
    for wrote in ("Your gym costs 29,90 € a month.", "You pay €39.90 for it.", "Swimming is good for everybody."):
        reader.wrote = wrote
        assert wrote in asks(c, reader, "Which sport is good for us?", action=action)["text"], wrote


def test_the_same_amount_written_another_way_is_known():
    from household import ask
    assert not ask.invented_money("It is 29,9 € or EUR 1.234,50", "29.90 and 1234.50") and ask.invented_money("It is 30 €", "29.90") and not ask.invented_money("In 30 days", "")
