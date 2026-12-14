# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Yusri answers questions about every page (the house rules). Each page the menu bar can hold has typical questions
in English and German here, some with the model picking the wrong answer, as it did for contracts (2026-11-25). A new
page fails these tests until its questions are added and answered from its own data, and a child never gets money,
contracts or the Children page from Ask, whatever was asked."""
import re
from datetime import date, timedelta

import pytest
from shared import *  # noqa: F403

from household import ask, db, pin

# page: [(language, question, the model's pick with its fields, how it must be answered)]
# ("open", page): a code-built answer that opens that page. ("facts", text): the AI got that page's saved data.
COVERAGE = {
    "stock": [("en", "What do we have in stock?", {"action": "pantry_query", "query": "stock"}, ("rows", "Milk")),
              ("de", "Was haben wir im Vorrat?", {"action": "pantry_query", "query": "stock"}, ("rows", "Milk"))],
    "shop": [("en", "What's on the shopping list?", {"action": "shopping_query"}, ("open", "shop")),
             ("de", "Was steht auf der Einkaufsliste?", {"action": "shopping_query"}, ("open", "shop"))],
    "calendar": [("en", "What's on this week?", {"action": "calendar_query"}, ("open", "calendar")),
                 ("de", "Was steht diese Woche an?", {"action": "calendar_query"}, ("open", "calendar")),
                 ("en", "What is next up on the calendar?", {"action": "chat"}, ("code", "Next up: Dentist")),
                 ("de", "Was ist unser nächster Termin?", {"action": "chat"}, ("code", "Als Nächstes: Zahnarzt"))],
    "routines": [("en", "How was my gym progress this month?", {"action": "routine_query", "product": "Gym"}, ("open", "routines")),
                 ("de", "Wie lief Gym diesen Monat?", {"action": "report"}, ("open", "routines"))],
    "kids": [("en", "When is the next check-up for Selim?", {"action": "chat"}, ("open", "kids")),
             ("de", "Wann ist die nächste U-Untersuchung für Selim?", {"action": "calendar_query"}, ("open", "kids"))],
    "waste": [("en", "When is the organic bin collected?", {"action": "chat"}, ("open", "waste")),
              ("de", "Wann wird die Biotonne abgeholt?", {"action": "task_query"}, ("open", "waste"))],
    "contracts": [("en", "What contracts do I have?", {"action": "task_query"}, ("open", "contracts")),
                  ("en", "When can I cancel FitPark?", {"action": "advise"}, ("open", "contracts")),
                  ("de", "Welche Verträge haben wir?", {"action": "chat"}, ("open", "contracts")),
                  ("de", "Wann läuft der Reisepass ab?", {"action": "calendar_query"}, ("open", "contracts"))],
    "statistics": [("en", "How much did we spend this month?", {"action": "report", "report": "spending"}, ("open", "stats")),
                   ("de", "Wie viel haben wir diesen Monat ausgegeben?", {"action": "report", "report": "spending"}, ("open", "stats"))],
    "products": [("en", "Which products do we always keep at home?", {"action": "chat"}, ("facts", "Saved products")),
                 ("de", "Welche Produkte haben wir gespeichert?", {"action": "chat"}, ("facts", "Saved products"))],
    "purchases": [("en", "When did we last go shopping?", {"action": "report", "report": "last_shopping"}, ("open", "stats")),
                  ("de", "Wann haben wir zuletzt eingekauft?", {"action": "report", "report": "last_shopping"}, ("open", "stats"))],
    "pricecheck": [("en", "Where could we buy cheaper?", {"action": "report", "report": "spending"}, ("open", "pricecheck")),
                   ("en", "Is our milk cheaper elsewhere?", {"action": "chat"}, ("open", "pricecheck")),
                   ("de", "Wo können wir günstiger einkaufen?", {"action": "advise"}, ("open", "pricecheck")),
                   ("de", "Wie viel könnten wir im Jahr sparen, Preisvergleich?", {"action": "report", "report": "spending"}, ("open", "pricecheck"))],
}


def tab_choices() -> list[str]:
    return re.findall(r'"(\w+)"', re.search(r"const TAB_CHOICES = \[([^\]]*)\]", page_js())[1])


@pytest.fixture
def home(asked):
    """A made-up household with something on every page."""
    c, reader, folder = asked
    add(c, "Milk")
    c.post("/api/shopping", json={"name": "Bread"})
    c.post("/api/tasks", json={"title": "Call school", "due_on": days_from_now(1)})
    gym(c)
    selim = c.post("/api/people", json={"name": "Selim"}).json()["id"]
    c.post("/api/kids", json={"person_id": selim, "born_on": "2021-03-01", "language": "en"})
    c.post("/api/waste/pickups", json={"rows": [{"day": days_from_now(2), "bin": "bio"}], "language": "de"})
    spend(c, "Rewe", date.today().isoformat(), [("Milk", "food", 119, 1, 0)])
    c.post("/api/contracts", json={"name": "FitPark", "price_cents": 2990, "term_ends_on": days_from_now(60), "notice_count": 1, "notice_unit": "months"})
    c.post("/api/contracts", json={"kind": "paper", "category": "passport", "name": "Reisepass Lena", "expires_on": "2030-01-01"})
    return c, reader, folder


def test_every_page_has_questions_in_both_languages():
    assert sorted(COVERAGE) == sorted(tab_choices()), "a page on the menu bar needs typical questions here (the house rules)"
    for page, cases in COVERAGE.items():
        assert {lang for lang, *_ in cases} == {"en", "de"}, page
    assert sorted(ask.ACTION_PAGE) == sorted([a for a in ask.ACTIONS if a != "out_of_scope"] + list(ask.CODE_ACTIONS))


@pytest.mark.parametrize("page,lang,text,pick,expect", [(p, *case) for p, cases in COVERAGE.items() for case in cases])
def test_each_page_answers_its_own_questions(home, page, lang, text, pick, expect):
    c, reader, _ = home
    if expect[0] == "code":
        adult = c.get("/api/people").json()[0]["id"]
        c.post("/api/session", json={"person_id": adult})
        c.post("/api/events", json={"title": "Dentist" if lang == "en" else "Zahnarzt", "starts_on": days_from_now(2), "start_time": "10:00"})
    r = asks(c, reader, text, language=lang, **pick)
    how, what = expect
    if how == "open":
        assert r["kind"] == "answer" and r["open"] == what, (text, r)
    elif how == "rows":
        assert any(what in row["text"] for row in r["rows"]), (text, r)
    elif how == "code":
        assert r["kind"] == "answer" and what in r["text"] and r["open"] == "calendar", (text, r)
    else:
        assert what in reader.system, text


@pytest.mark.parametrize("action,page", [(a, p) for a, p in ask.ACTION_PAGE.items() if p in ask.CHILD_NEVER_FACTS])
def test_a_child_never_gets_money_contracts_or_check_ups(home, action, page):
    _, _, folder = home
    token = pin.signed_in.set({"id": 99, "child": True, "may": {}})
    try:
        r = ask.answer(db.connect(folder / "household.db"), {"action": action}, "anything", "en", None, date.today(), None)
        assert r["kind"] == "refused" and r["rows"] == [], (action, r)
    finally:
        pin.signed_in.reset(token)


# Where the data is and how much room it takes (#8): not a menu-bar page, so asked here. Answered by code with the
# sizes and paths the running app measures, whatever the model picked.
STORAGE_QUESTIONS = [("en", "How much space does Yusri use?", {"action": "chat"}),
                     ("en", "Where are my backups stored?", {"action": "app_help", "topic": "backup"}),
                     ("en", "How many backups are kept?", {"action": "advise"}),
                     ("de", "Wie viel Speicher braucht Yusri?", {"action": "chat"}),
                     ("de", "Wo liegen die Daten?", {"action": "app_help", "topic": "general"}),
                     ("de", "Wie viele Backups werden behalten?", {"action": "report"})]


@pytest.mark.parametrize("lang,text,pick", STORAGE_QUESTIONS)
def test_yusri_says_how_much_room_it_takes_and_where(home, lang, text, pick):
    c, reader, folder = home
    r = asks(c, reader, text, language=lang, **pick)
    assert r["kind"] == "answer" and r["open"] == "data", (text, r)
    subs = " ".join(row["sub"] for row in r["rows"])
    assert str(folder) in subs and str(folder / "backups") in subs and ("MB" in r["text"] or "KB" in r["text"] or "GB" in r["text"])


def test_how_to_back_up_stays_the_guide(home):
    c, reader, _ = home
    r = asks(c, reader, "How do I make a backup?", action="app_help", topic="backup")
    assert r["open"] != "data"


def test_only_an_admin_gets_the_paths(home):
    _, _, folder = home
    conn = db.connect(folder / "household.db")
    token = pin.signed_in.set({"id": 2, "child": False, "role": "member", "may": {}})
    try:
        r = ask.answer(conn, {"action": "storage_query"}, "where is the data?", "en", 2, date.today(), None)
        assert r["kind"] == "answer" and r["rows"] == [] and "admin" in r["text"]
    finally:
        pin.signed_in.reset(token)
    token = pin.signed_in.set({"id": 3, "child": True, "role": "member", "may": {}})
    try:  # "data" is no page a child's level opens (ask.facts_for_me), so a child is refused before any size is read
        r = ask.answer(conn, {"action": "storage_query"}, "where is the data?", "en", 3, date.today(), None)
        assert r["kind"] == "refused" and r["rows"] == []
    finally:
        pin.signed_in.reset(token)


# Follow-ups (Q4): a short question that leans on the one just before, in both languages. The first question's pick is
# the model's (sometimes wrong, then fixed by code); the follow-up's pick is always wrong here ("chat"), because code
# reuses the question before's action and changes only what the new words name.
# (language, first question, the model's pick for it, follow-up, what the follow-up's answer must show, must not show)
FOLLOW_UPS = [
    ("en", "What's on today?", {"action": "calendar_query"}, "and tomorrow?", "Football", "Dentist"),
    ("de", "Was steht heute an?", {"action": "calendar_query"}, "und morgen?", "Football", "Dentist"),
    ("en", "How much did we spend this month?", {"action": "report", "report": "spending"}, "and last month?", "5.00", "1.19"),
    ("de", "Wie viel haben wir diesen Monat ausgegeben?", {"action": "report", "report": "spending"}, "und letzten Monat?", "5,00", "1,19"),
    ("en", "When is the organic bin collected?", {"action": "chat"}, "and the paper bin?", "Paper", "Organic"),
    ("de", "Wann wird die Biotonne abgeholt?", {"action": "task_query"}, "und die Papiertonne?", "Papier", "Bio"),
    ("en", "Do we have milk?", {"action": "pantry_query", "query": "stock", "product": "milk"}, "and butter?", "Butter", "Milk"),
    ("de", "Haben wir Butter?", {"action": "pantry_query", "query": "stock", "product": "Butter"}, "und Käse?", "Käse", "Butter"),
    ("en", "When can I cancel FitPark?", {"action": "advise"}, "and the phone contract?", "Phone", "FitPark"),
    ("de", "Wann kann ich FitPark kündigen?", {"action": "chat"}, "und der Handyvertrag?", "Phone", "FitPark"),
]


@pytest.fixture
def follow_home(home):
    c, reader, folder = home
    c.post("/api/events", json={"title": "Dentist", "starts_on": days_from_now(0)})
    c.post("/api/events", json={"title": "Football", "starts_on": days_from_now(1)})
    c.post("/api/waste/pickups", json={"rows": [{"day": days_from_now(5), "bin": "paper"}], "language": "de"})
    last_month = (date.today().replace(day=1) - timedelta(days=1)).isoformat()
    spend(c, "Lidl", last_month, [("Bread", "food", 500, 1, 0)])
    add(c, "Butter")
    add(c, "Käse")
    c.post("/api/contracts", json={"name": "Phone (Handy)", "price_cents": 1999, "term_ends_on": days_from_now(90), "notice_count": 1, "notice_unit": "months"})
    return c, reader, folder


def said(r) -> str:
    return " ".join([r["text"], *(f"{row['text']} {row.get('sub') or ''}" for row in r["rows"])])


def ask_with_id(c, reader, text, ask_id, language="en", follows=None, person_id=None, **form):
    reader.understood = form
    body = {"text": text, "language": language, "ask_id": ask_id, "person_id": person_id} | ({"follows": follows} if follows else {})
    r = c.post("/api/ask", json=body)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("lang,first,pick,then,shows,hides", FOLLOW_UPS)
def test_a_follow_up_leans_on_the_question_before(follow_home, lang, first, pick, then, shows, hides):
    c, reader, _ = follow_home
    before = ask_with_id(c, reader, first, "first-question-1", lang, **pick)
    assert hides in said(before), before
    r = ask_with_id(c, reader, then, "follow-up-0001", lang, follows="first-question-1", action="chat")
    assert r["kind"] == "answer" and r["follows"] == first, r
    assert shows in said(r) and hides not in said(r), (then, r)


def test_a_follow_up_of_a_follow_up(follow_home):
    c, reader, _ = follow_home
    ask_with_id(c, reader, "What's on today?", "chain-0001", action="calendar_query")
    ask_with_id(c, reader, "and tomorrow?", "chain-0002", follows="chain-0001", action="chat")
    r = ask_with_id(c, reader, "and today?", "chain-0003", follows="chain-0002", action="chat")
    assert "Dentist" in said(r) and "Football" not in said(r), r


def test_a_question_that_stands_alone_is_answered_as_before(follow_home):
    c, reader, _ = follow_home
    ask_with_id(c, reader, "What's on today?", "alone-0001", action="calendar_query")
    r = ask_with_id(c, reader, "What contracts do I have?", "alone-0002", follows="alone-0001", action="task_query")
    assert r["open"] == "contracts" and "follows" not in r, r
    r = ask_with_id(c, reader, "and the contracts?", "alone-0003", follows="alone-0001", action="chat")
    assert r["open"] == "contracts" and "follows" not in r, r  # a topic of its own, though it starts with "and"


def test_a_follow_up_never_crosses_people_or_time(follow_home, monkeypatch):
    c, reader, _ = follow_home
    mia = c.post("/api/people", json={"name": "Mia"}).json()["id"]
    ask_with_id(c, reader, "When can I cancel FitPark?", "people-0001", action="contract_query")
    r = ask_with_id(c, reader, "and the phone contract?", "people-0002", follows="people-0001", person_id=mia, action="chat")
    assert "follows" not in r  # someone else's question before is never used
    monkeypatch.setattr(ask, "FOLLOW_MINUTES", 0)
    r = ask_with_id(c, reader, "and tomorrow?", "people-0003", follows="people-0001", action="chat")
    assert "follows" not in r  # too long ago: it stands alone


def test_a_refused_question_has_no_follow_up(follow_home):
    c, reader, _ = follow_home
    r = ask_with_id(c, reader, "How much ibuprofen should I give my son?", "refused-0001", action="chat")
    assert r["kind"] == "refused"
    r = ask_with_id(c, reader, "and tomorrow?", "refused-0002", follows="refused-0001", action="chat")
    assert "follows" not in r


def test_a_child_gets_nothing_more_from_a_follow_up(follow_home):
    _, _, folder = follow_home
    form = ask.follow_up("and the phone contract?", {"text": "What's on today?", "form": {"action": "contract_query"}}, [], date.today())
    assert form["action"] == "contract_query"
    token = pin.signed_in.set({"id": 99, "child": True, "may": {}})
    try:
        r = ask.answer(db.connect(folder / "household.db"), form, form["asked"], "en", None, date.today(), None)
        assert r["kind"] == "refused" and r["rows"] == []
    finally:
        pin.signed_in.reset(token)


@pytest.mark.parametrize("text,rest", [("and tomorrow?", "tomorrow"), ("und morgen?", "morgen"), ("what about butter?", "butter"),
                                       ("und was ist mit dem Handyvertrag?", "dem Handyvertrag"), ("and when is the paper bin collected?", None),
                                       ("und haben wir Butter?", None), ("Andrea's birthday?", None), ("What's on tomorrow?", None), ("and?", None)])
def test_code_tells_a_follow_up_by_its_words(text, rest):
    assert ask.follow_up_rest(text) == rest


def test_the_model_reads_both_questions_when_code_cant_tell():
    seen = []
    def fill(schema, system, text):
        seen.append(text)
        return {"action": "chat"} if "action" in schema["properties"] else {}
    form = ask.understand(fill, "and in winter?", [], date.today(), (), {"text": "How do I bake bread?", "form": {"action": "chat"}})
    assert seen[0] == "How do I bake bread? and in winter?" and form["follows"] == "How do I bake bread?"


# Signing out and your devices (#12), and your icon: the guide answers how, code answers how many.
@pytest.mark.parametrize("lang,text,pick,topic", [
    ("en", "How do I sign out on other devices?", {"action": "chat"}, "settings"),
    ("de", "Wie melde ich mich auf anderen Geräten ab?", {"action": "chat"}, "settings"),
    ("en", "How do I change my icon?", {"action": "chat"}, "settings"),
    ("de", "Wie ändere ich mein Symbol?", {"action": "chat"}, "settings")])
def test_signing_out_and_the_icon_are_explained_from_the_guide(lang, text, pick, topic):
    form = ask.settle_action(ask.settle_help({"action": "app_help", "topic": "general"} if pick["action"] == "chat" else pick, text), text, date.today())
    assert form == {"action": "app_help", "topic": topic}, text


@pytest.mark.parametrize("lang,text", [("en", "On how many devices am I signed in?"), ("de", "Auf wie vielen Geräten bin ich angemeldet?")])
def test_yusri_counts_the_devices_you_are_signed_in_on(home, lang, text):
    c, reader, _ = home
    me = c.get("/api/people").json()[0]["id"]
    c.post("/api/session", json={"person_id": me})
    r = asks(c, reader, text, language=lang, action="chat")
    assert r["kind"] == "answer" and r["text"] == ask.TEXT[lang]["devices_here"], r


def test_ich_bin_is_not_a_bin(home):
    """German "bin ich" once sent a question about devices to bin collection."""
    form = ask.settle_action(ask.settle_help({"action": "app_help", "topic": "general"}, "Wo bin ich?"), "Wo bin ich?", date.today())
    assert form.get("topic") != "waste"
    assert re.search(ask.HELP_WORDS["waste"], "which bin is next?") and re.search(ask.HELP_WORDS["waste"], "Wann wird die Tonne abgeholt?", re.I)


# Correcting a market entry by hand (#15): the guide answers how, also when the model picks the wrong topic.
@pytest.mark.parametrize("text,pick", [
    ("How do I correct a market entry?", {"action": "chat"}),
    ("Will an import overwrite what I typed in the market data?", {"action": "app_help", "topic": "inside"}),
    ("Wie korrigiere ich einen Markteintrag?", {"action": "chat"}),
    ("Wie ändere ich den Namen eines Eintrags in den Marktdaten?", {"action": "app_help", "topic": "general"})])
def test_correcting_a_market_entry_is_explained_from_the_guide(text, pick):
    form = ask.settle_action(ask.settle_help({"action": "app_help", "topic": "general"} if pick["action"] == "chat" else pick, text), text, date.today())
    assert form == {"action": "app_help", "topic": "market"}, text
    assert any("Entries" in line or "Einträge" in line for lang in ("en", "de") for line in app_help.HELP[lang]["market"][1])


# Removing an older market import, and the names' language: the guide answers, also when the model picks the wrong topic.
@pytest.mark.parametrize("text,pick", [
    ("How do I remove an older import from the market data?", {"action": "chat"}),
    ("Which language are the names in my market data?", {"action": "app_help", "topic": "settings"}),
    ("Wie entferne ich einen älteren Import aus den Marktdaten?", {"action": "chat"}),
    ("In welcher Sprache sind die Namen meiner Marktdaten?", {"action": "app_help", "topic": "names"})])
def test_removing_a_market_import_is_explained_from_the_guide(text, pick):
    form = ask.settle_action(ask.settle_help({"action": "app_help", "topic": "general"} if pick["action"] == "chat" else pick, text), text, date.today())
    assert form == {"action": "app_help", "topic": "market"}, text
    for lang, word in (("en", "Remove"), ("de", "Entfernen")):
        assert any(word in line for line in app_help.HELP[lang]["market"][1])
    assert any("Names in" in line for line in app_help.HELP["en"]["market"][1]) and any("Namen auf" in line for line in app_help.HELP["de"]["market"][1])


# Does a product list come with Yusri? Since 0.1.174 it does not: the guide says so, in both languages, also when
# the model picks the wrong topic. The data lives in its own repository now, and Yusri still downloads nothing.
@pytest.mark.parametrize("text,pick", [
    ("Does Yusri come with a product list?", {"action": "chat"}),
    ("Where do I get the product list for Yusri?", {"action": "app_help", "topic": "inside"}),
    ("Kommt mit Yusri eine Produktliste?", {"action": "chat"}),
    ("Woher bekomme ich die Produktliste für Yusri?", {"action": "app_help", "topic": "setup"})])
def test_no_product_list_ships_with_yusri_and_the_guide_says_so(text, pick):
    form = ask.settle_action(ask.settle_help({"action": "app_help", "topic": "general"} if pick["action"] == "chat" else pick, text), text, date.today())
    assert form == {"action": "app_help", "topic": "market"}, text
    assert any("No product list comes with Yusri" in line for line in app_help.HELP["en"]["market"][1])
    assert any("kommt keine Produktliste" in line for line in app_help.HELP["de"]["market"][1])
    # Nothing in the guide still claims a file ships or that a new home imports one by itself.
    for lang, gone in (("en", ("Comes with Yusri", "Products in Germany")), ("de", ("Unter Mitgeliefert", "Produkte Deutschland"))):
        assert not any(word in line for line in app_help.HELP[lang]["market"][1] for word in gone)


# Price check (Market data → Preisvergleich): how it works, answered from the guide, also when the model picks wrong.
@pytest.mark.parametrize("text,pick", [
    ("How does the price check work?", {"action": "chat"}),
    ("Where can I see what I could save with the price check?", {"action": "app_help", "topic": "statistics"}),
    ("Wie funktioniert der Preisvergleich?", {"action": "chat"}),
    ("Was zeigt der Preisvergleich?", {"action": "app_help", "topic": "general"})])
def test_the_price_check_is_explained_from_the_guide(text, pick):
    form = ask.settle_action(ask.settle_help({"action": "app_help", "topic": "general"} if pick["action"] == "chat" else pick, text), text, date.today())
    assert form == {"action": "app_help", "topic": "market"}, text
    assert any("Price check" in line for line in app_help.HELP["en"]["market"][1]) and any("Preisvergleich" in line for line in app_help.HELP["de"]["market"][1])


# Training data (ML8): how to collect it, whether it's on and how much there is, answered from the guide with a line
# counted by code, whatever the model picked. A child gets no counts.
TRAINING = [("en", "How do I collect training data?", {"action": "chat"}),
            ("en", "Are my receipt photos kept?", {"action": "pantry_query", "query": "stock"}),
            ("de", "Wie sammle ich Trainingsdaten?", {"action": "advise"}),
            ("de", "Werden meine Kassenbon-Fotos gespeichert?", {"action": "chat"})]


@pytest.mark.parametrize("lang,text,pick", TRAINING)
def test_training_data_questions_get_the_guide_and_the_real_state(home, lang, text, pick):
    c, reader, folder = home
    reader.wrote = "NOT_IN_GUIDE"
    r = asks(c, reader, text, language=lang, **pick)
    assert r["guide"] == "finetune", (text, r)
    off = ask.TEXT[lang]["training_is_off"]
    assert r["rows"][0]["text"] == off
    admin = c.get("/api/people").json()[0]["id"]
    c.put("/api/training", json={"by": admin, "on": True})
    r = asks(c, reader, text, language=lang, **pick)
    assert ("200" in r["rows"][0]["text"]) and r["rows"][0]["text"] != off


@pytest.mark.parametrize("text", ["How many checked questions do I have?", "Wie viele Fragen habe ich schon geprüft?",
                                  "What do the tick and cross under an answer mean?", "Was bedeuten ✓ und ✗?"])
def test_training_data_questions_get_the_fine_tuning_help(text):
    """ML8: the count of checked questions comes from code in the fine-tuning help, never the AI's guess."""
    form = ask.settle_action(ask.settle_help({"action": "app_help", "topic": "general"}, text), text, date.today())
    assert form == {"action": "app_help", "topic": "finetune"}, text
    for other in ("Which tasks did I check off today?", "Has Lena checked the shopping list?"):
        assert ask.settle_help({"action": "app_help", "topic": "general"}, other).get("topic") != "finetune", other


TRAINING_QUESTIONS = [
    "What is training data?", "Was sind Trainingsdaten?", "How do I switch on training data?", "Wie schalte ich die Trainingsdaten ein?",
    "Is training data on?", "Ist das Sammeln von Trainingsdaten an?", "Why should I collect training data?", "Wozu soll ich Trainingsdaten sammeln?",
    "How many questions have I checked?", "How many receipts are kept for training?", "Wie viele Kassenbons sind fürs Training gespeichert?",
    "Do I have enough data to fine-tune?", "Habe ich genug Daten fürs Feintuning?", "How much space do the training photos take?",
    "Wie viel Platz brauchen die Trainingsfotos?", "What happens when I tap the cross under an answer?",
    "Was passiert, wenn ich auf das Kreuz unter einer Antwort tippe?", "Why are there tick and cross buttons under Yusri's answers?",
    "Does Yusri keep my receipt photos?", "Are my receipt photos stored?", "Werden meine Kassenbon-Fotos gespeichert?",
    "Where are the training photos kept?", "Wo liegen die Trainingsfotos?", "Are the training photos in the backup?", "Sind die Trainingsfotos im Backup?",
    "Are training photos sent to the internet?", "Does a scan I throw away get kept?", "Wird ein verworfener Scan behalten?",
    "Are my children's questions collected?", "Werden die Fragen meiner Kinder gesammelt?", "How do I delete the training data?",
    "Wie lösche ich die Trainingsdaten?", "How do I stop keeping receipt photos?", "Wie höre ich auf, Kassenbon-Fotos zu behalten?",
    "How do I fine-tune a model?", "Wie trainiere ich ein eigenes Modell?", "Can my Mac fine-tune a model?", "How do I export the training data?",
    "How do I share my model with other families?", "Wie teile ich mein Modell mit anderen Familien in Deutschland?",
    "Can I use a model someone else trained?", "Kann ich ein Modell nutzen, das jemand anderes trainiert hat?",
    "Is it safe to share a model trained on my receipts?"]
NOT_TRAINING = ["How is my gym training going this month?", "Wie läuft mein Training diesen Monat?", "How do I scan a receipt?",
                "Which AI model do you use?", "How do I share the shopping list?", "When is the next check-up for Mia?",
                "Which tasks did I check off today?", "Has Lena checked the shopping list?", "Keep the milk on the list", "Wo ist die Biotonne?"]


@pytest.mark.parametrize("text", TRAINING_QUESTIONS)
def test_every_training_data_question_reaches_its_help(text):
    """ML8 (0.1.47): what the family may ask about training data, answered from the guide with the counts from code."""
    form = ask.settle_action(ask.settle_help({"action": "app_help", "topic": "general"}, text), text, date.today())
    assert form.get("topic") == "finetune", (text, form)


@pytest.mark.parametrize("text", NOT_TRAINING)
def test_other_questions_dont_become_training_questions(text):
    form = ask.settle_action(ask.settle_help({"action": "app_help", "topic": "general"}, text), text, date.today())
    assert form.get("topic") != "finetune", (text, form)


# Scanning a booklet: whether it's needed, what happens to the listed vaccinations, and leaving the page while it reads.
BOOKLET_QUESTIONS = [
    ("en", "Do I have to scan the Impfpass?", {"action": "chat"}),
    ("en", "What happens to the vaccinations after I scan the vaccination pass?", {"action": "app_help", "topic": "receipts"}),
    ("en", "Can I leave the page while the booklet is being read?", {"action": "chat"}),
    ("en", "Why scan the booklet if Yusri already lists the check-ups?", {"action": "advise"}),
    ("de", "Muss ich den Impfpass scannen?", {"action": "chat"}),
    ("de", "Was passiert mit den Impfungen, wenn ich den Impfpass scanne?", {"action": "app_help", "topic": "receipts"}),
    ("de", "Kann ich die Seite verlassen, während das Heft gelesen wird?", {"action": "chat"}),
    ("de", "Wozu das U-Heft scannen, wenn die Termine schon da sind?", {"action": "advise"})]


@pytest.mark.parametrize("lang,text,pick", BOOKLET_QUESTIONS)
def test_scanning_a_booklet_is_explained_from_the_guide(lang, text, pick):
    form = ask.settle_action(ask.settle_help({"action": "app_help", "topic": "general"} if pick["action"] == "chat" else pick, text), text, date.today())
    assert form == {"action": "app_help", "topic": "kids"}, text
    lines = " ".join(app_help.HELP[lang]["kids"][1])
    assert ("optional" in lines and "keeps reading" in lines) if lang == "en" else ("freiwillig" in lines and "liest weiter" in lines)


RESTORE_QUESTIONS = [
    ("en", "How do I get back a removed check-up?"),
    ("en", "I deleted the U checks by mistake, can I bring them back?"),
    ("de", "Wie hole ich eine entfernte Vorsorge zurück?"),
    ("de", "Ich habe die U-Untersuchungen gelöscht, wie bekomme ich sie zurück?")]


@pytest.mark.parametrize("lang,text", RESTORE_QUESTIONS)
def test_bringing_back_a_removed_line_is_explained_from_the_guide(lang, text):
    for start in ({"action": "app_help", "topic": "general"}, {"action": "chat"}):
        assert ask.settle_action(ask.settle_help(start, text), text, date.today()) == {"action": "app_help", "topic": "kids"}, text
    lines = " ".join(app_help.HELP[lang]["kids"][1])
    assert ("Bring back" in lines) if lang == "en" else ("Zurückholen" in lines)


NOT_PLANNED_QUESTIONS = [
    ("en", "How do I set a vaccination as not planned?"),
    ("en", "We won't do the rotavirus vaccine, can I skip it without deleting it?"),
    ("de", "Wie setze ich eine Impfung auf nicht geplant?"),
    ("de", "Kann ich eine Impfung auslassen, ohne sie zu löschen?")]


@pytest.mark.parametrize("lang,text", NOT_PLANNED_QUESTIONS)
def test_not_planned_is_explained_from_the_guide(lang, text):
    for start in ({"action": "app_help", "topic": "general"}, {"action": "chat"}):
        assert ask.settle_action(ask.settle_help(start, text), text, date.today()) == {"action": "app_help", "topic": "kids"}, text
    lines = " ".join(app_help.HELP[lang]["kids"][1])
    assert ("Not planned" in lines) if lang == "en" else ("Nicht geplant" in lines)


ERASE_LINE_QUESTIONS = [
    ("en", "How do I delete a removed line for good?"),
    ("en", "How can I delete my test own activity completely?"),
    ("de", "Wie lösche ich eine entfernte Zeile endgültig?"),
    ("de", "Wie kann ich einen eigenen Termin beim Kind komplett löschen?")]


@pytest.mark.parametrize("lang,text", ERASE_LINE_QUESTIONS)
def test_deleting_a_removed_line_for_good_is_explained_from_the_guide(lang, text):
    for start in ({"action": "app_help", "topic": "general"}, {"action": "chat"}):
        assert ask.settle_action(ask.settle_help(start, text), text, date.today()) == {"action": "app_help", "topic": "kids"}, text
    lines = " ".join(app_help.HELP[lang]["kids"][1])
    assert ("for good" in lines) if lang == "en" else ("endgültig" in lines)


# A reply to the AI's own answer: "yes please" after "Do you need help sorting it?" carries the answer forward, so the
# model sorts instead of the reply being read as a new question (it went to the calendar list before).
@pytest.mark.parametrize("lang,first,reply", [
    ("en", "what is next?", "yes please"), ("en", "what should I cook tonight?", "Sure, thanks!"),
    ("de", "was steht als nächstes an?", "ja gerne"), ("de", "was koche ich heute?", "Nein danke")])
def test_a_reply_to_the_ais_answer_carries_on(follow_home, lang, first, reply):
    c, reader, _ = follow_home
    reader.wrote = "Next is the dentist today. Do you need help sorting it?"
    ask_with_id(c, reader, first, "talk-0001", lang, action="chat")
    reader.wrote = "Sorted: 1. Dentist 2. Football"
    r = ask_with_id(c, reader, reply, "talk-0002", lang, follows="talk-0001", action="calendar_query")  # the model's wrong pick
    assert r["kind"] == "answer" and r["text"] == "Sorted: 1. Dentist 2. Football" and r["follows"] == first, r
    assert "Do you need help sorting it?" in reader.written_for and reply in reader.written_for and first in reader.written_for


def test_a_reply_only_carries_on_an_ai_answer(follow_home):
    """After a code answer (the calendar), "yes please" is a question of its own, and a longer request is never a reply."""
    c, reader, _ = follow_home
    ask_with_id(c, reader, "What's on today?", "talk-0101", action="calendar_query")
    r = ask_with_id(c, reader, "yes please", "talk-0102", follows="talk-0101", action="chat")
    assert "follows" not in r and "whole question" in r["text"]  # nothing to carry on: asked for a whole question
    assert "ganze Frage" in ask_with_id(c, reader, "ja gerne", "talk-0103", "de", action="chat")["text"]
    reader.wrote = "Anything else?"
    ask_with_id(c, reader, "what is next?", "talk-0201", action="chat")
    for text in ("yes add milk", "ja, ich brauche Milch"):
        assert not ask.REPLY.match(text)
    # someone else's reply never sees the answer
    mia = c.post("/api/people", json={"name": "Mia"}).json()["id"]
    r = ask_with_id(c, reader, "yes please", "talk-0202", follows="talk-0201", person_id=mia, action="chat")
    assert "follows" not in r


# Messages that lean on the answer before by how they start ("why?", "sort them", "nur die überfälligen") go to the AI
# with that answer, whether the AI or code gave it; a question that stands alone keeps its exact code answer.
@pytest.mark.parametrize("lang,first,pick,then", [
    ("en", "What's on today?", {"action": "calendar_query"}, "sort them by time"),
    ("en", "what is next?", {"action": "chat"}, "why?"),
    ("de", "Was steht heute an?", {"action": "calendar_query"}, "nur die überfälligen"),
    ("de", "was koche ich heute?", {"action": "chat"}, "erklär das genauer")])
def test_a_message_that_leans_on_the_answer_before_gets_it(follow_home, lang, first, pick, then):
    c, reader, _ = follow_home
    reader.wrote = "Today: Dentist."
    before = ask_with_id(c, reader, first, "lean-0001", lang, **pick)
    reader.wrote = "Sorted: Dentist."
    r = ask_with_id(c, reader, then, "lean-0002", lang, follows="lean-0001", action="pantry_query")  # the model's wrong pick
    assert r["kind"] == "answer" and r["text"] == "Sorted: Dentist." and r["follows"] == first, r
    assert then in reader.written_for and first in reader.written_for
    shown = before["text"] if pick["action"] == "chat" else before["rows"][0]["text"]
    assert shown in reader.written_for  # the answer they saw, list included


def test_an_ai_question_soon_after_gets_the_answer_before_but_a_standalone_question_keeps_code(follow_home):
    c, reader, _ = follow_home
    ask_with_id(c, reader, "What's on today?", "soon-0001", action="calendar_query")
    reader.wrote = "Bring a gift."
    r = ask_with_id(c, reader, "what should I take with me?", "soon-0002", follows="soon-0001", action="chat")
    assert "follows" not in r and "Dentist" in reader.written_for and "only if this question builds on it" in reader.written_for
    r = ask_with_id(c, reader, "Do we have butter?", "soon-0003", follows="soon-0002", action="pantry_query", query="stock", product="Butter")
    assert "Butter" in said(r) and r["kind"] == "answer"  # code's exact answer, as before
    for text in ("Wann wird die Biotonne abgeholt?", "add milk", "only add milk to the list", "and tomorrow?"):
        assert not ask.leans_on(text), text


STAR_QUESTIONS = [
    ("en", "How do the stars for children work?"),
    ("en", "How do I add a reward for my son?"),
    ("de", "Wie funktionieren die Sterne für Kinder?"),
    ("de", "Wie lege ich eine Belohnung fest?")]


@pytest.mark.parametrize("lang,text", STAR_QUESTIONS)
def test_stars_and_rewards_are_explained_from_the_guide(lang, text):
    form = ask.settle_help({"action": "app_help", "topic": "general"}, text)
    assert form["topic"] == "routines", text
    lines = " ".join(app_help.HELP[lang]["routines"][1])
    assert ("Stars:" in lines) if lang == "en" else ("Sterne:" in lines)


# Photos is a standalone settings entry rather than an optional menu-bar tab.
PHOTO_QUESTIONS = [("en", "How many photos and photo albums do we have?", {"action": "task_query"}),
                   ("de", "Wie viele Fotos und Fotoalben haben wir?", {"action": "report"}),
                   ("en", "How do I upload photos for the screensaver?", {"action": "chat"}),
                   ("de", "Wie verwalte ich den Bildschirmschoner?", {"action": "calendar_query"})]


@pytest.mark.parametrize("lang,text,pick", PHOTO_QUESTIONS)
def test_photo_questions_override_wrong_model_action(home, lang, text, pick):
    c, reader, _ = home
    pid = c.get("/api/people").json()[0]["id"]
    assert c.post("/api/session", json={"person_id": pid}).status_code == 200
    r = asks(c, reader, text, language=lang, **pick)
    assert r["kind"] == "answer" and r["open"] == "photos"
    assert r["text"].startswith("0 photos" if lang == "en" else "0 Fotos")
    assert len(r["rows"]) == 5


def test_photo_facts_require_signed_in_admin():
    assert not ask.facts_for_me("photos")
    for role, child, expected in [("member", False, False), ("admin", False, True), ("member", True, False)]:
        token = pin.signed_in.set({"id": 1, "role": role, "child": child})
        try:
            assert ask.facts_for_me("photos") is expected
        finally:
            pin.signed_in.reset(token)


# Features from the ChatGPT migration (3 Dec 2026): each question reaches its help topic, whatever the model picked,
# and that topic's text really explains the feature.
NEW_FEATURES = [
    ("routines", "en", "How do I add my own picture to a routine?", "PNG"),
    ("routines", "de", "Wie gebe ich einer Routine ein eigenes Bild?", "PNG"),
    ("routines", "en", "How do I show Yusri's routines in a person's routines?", "Yusri's routines"),
    ("routines", "de", "Wie blende ich Yusris Routinen ein?", "Yusris Routinen"),
    ("routines", "en", "How big can a routine picture be?", "312 × 312"),
    ("routines", "de", "Wie lade ich ein großes Bild für eine Routine hoch?", "312 × 312"),
    ("routines", "en", "How do I use family routines?", "Family routines"),
    ("routines", "de", "Wie nutze ich Familien-Routinen?", "Familien-Routinen"),
    ("routines", "en", "What happens to stars when I change the stars per tick?", "Stars per tick"),
    ("routines", "de", "Was passiert mit Sternen, wenn ich Sterne pro Haken ändere?", "Sterne pro Haken"),
    ("settings", "en", "How do I change my nickname?", "nickname"),
    ("settings", "de", "Wie ändere ich meinen Spitznamen?", "Spitzname"),
    ("routines", "en", "How do I choose a celebration for a reward?", "Celebration"),
    ("routines", "de", "Wie wähle ich einen Feiereffekt für eine Belohnung?", "Feiereffekt"),
    ("routines", "en", "What is Little wins on Home?", "Little wins"),
    ("routines", "de", "Was zeigt Kleine Erfolge auf Start?", "Kleine Erfolge"),
    ("receipts", "en", "Where is the Receipt card on Home?", "Receipt card"),
    ("receipts", "de", "Wo ist die Karte Beleg auf Start?", "Karte Beleg"),
    ("settings", "en", "How do I change the family board colors?", "Family board colors"),
    ("settings", "de", "Wie ändere ich die Farben auf der Familientafel?", "Familientafel"),
    ("settings", "en", "How do I turn on the Snow theme?", "Snow"),
    ("settings", "de", "Wie schalte ich das Schneethema ein?", "Schnee"),
    ("settings", "en", "How do I choose another theme?", "Winter woods"),
    ("settings", "de", "Wie wähle ich ein anderes Thema?", "Frühlingsgarten"),
    ("routines", "en", "How do I edit a family routine?", "pencil (grown-ups only)"),
    ("routines", "de", "Wie bearbeite ich eine Familien-Routine?", "Stift (nur für Erwachsene)"),
    ("routines", "en", "How do I add a Wake up routine?", "Wake up"),
    ("routines", "de", "Wie füge ich die Routine Aufstehen hinzu?", "Aufstehen"),
    ("routines", "en", "How do I pick pink or blue routine pictures?", "Green, Pink or Blue"),
    ("routines", "de", "Wie wähle ich rosa oder blaue Routinebilder?", "grüne, rosa oder blaue"),
    ("routines", "en", "How do I set a routine for all days?", "All days"),
    ("routines", "de", "Wie lege ich eine Routine für alle Tage fest?", "Alle Tage"),
    ("routines", "en", "How do I change a reward's stars?", "taps Edit"),
    ("routines", "de", "Wie ändere ich eine Belohnung?", "tippt auf Bearbeiten"),
    ("statistics", "en", "How do I filter routines by person in statistics?", "How often"),
    ("statistics", "de", "Wie filtere ich Routinen in der Statistik?", "Wie oft"),
    ("routines", "en", "How does a reward's celebration work?", "have just come to again"),
    ("routines", "de", "Wie funktioniert der Feiereffekt einer Belohnung?", "gerade wieder erreicht"),
    ("market", "en", "How do I add the pack size in price check?", "Add pack size"),
    ("market", "de", "Wie trage ich im Preisvergleich die Packungsgröße ein?", "Packungsgröße eintragen"),
    ("ai", "en", "Why does Capture say the AI model is off?", "pop-up"),
    ("ai", "de", "Warum sagt Frag Yusri, das KI-Modell ist aus?", "Fenster"),
    ("calendar", "en", "How do I give a task a time?", "optional time"),
    ("calendar", "de", "Wie gebe ich einer Aufgabe eine Uhrzeit?", "optionale Uhrzeit"),
    ("settings", "en", "How do I make the text bigger?", "125%"),
    ("settings", "de", "Wie mache ich die Schrift größer?", "125%")]


@pytest.mark.parametrize("topic,lang,text,word", NEW_FEATURES)
def test_new_features_are_explained_from_their_guide(topic, lang, text, word):
    for start in ({"action": "app_help", "topic": "general"}, {"action": "chat"}):
        assert ask.settle_action(ask.settle_help(start, text), text, date.today()).get("topic") == topic, text
    assert word in " ".join(app_help.HELP[lang][topic][1]), (topic, word)


@pytest.mark.parametrize("text", ["What is in stock?", "Was ist im Vorrat?", "What is the weather today?", "Was ist ein Erfolg?"])
def test_ordinary_what_is_questions_are_not_turned_into_help(text):
    assert ask.settle_help({"action": "chat"}, text) == {"action": "chat"}


# Q7 (Hadi, 4 Dec 2026): "what do I have set for every day?" lists every routine set for all seven days, from code,
# not only the Everyday activities, and never one set for some days, every other week or already ended.
EVERY_DAY_QUESTIONS = [("en", "What do I have set as all day activities?", {"action": "routine_query"}),
                       ("en", "Which routines do I have every day?", {"action": "chat"}),
                       ("en", "What are my daily routines?", {"action": "calendar_query"}),
                       ("de", "Welche Routinen habe ich jeden Tag?", {"action": "routine_query"}),
                       ("de", "Was habe ich als tägliche Aktivitäten eingestellt?", {"action": "report"}),
                       ("de", "Welche Alltagsaktivitäten habe ich?", {"action": "chat"})]


@pytest.mark.parametrize("lang,text,pick", EVERY_DAY_QUESTIONS)
def test_ask_lists_every_routine_set_for_all_days(home, lang, text, pick):
    c, reader, _ = home
    for name, fields in [("Brush teeth", {"days": [0, 1, 2, 3, 4, 5, 6], "start_time": "07:30"}),
                         ("Read", {"days": [0, 1, 2, 3, 4, 5, 6]}),
                         ("Swim", {"days": [0, 1, 2, 3, 4, 5, 6], "weeks": "other"}),
                         ("Old walk", {"days": [0, 1, 2, 3, 4, 5, 6], "ends_on": "2026-01-10"})]:
        assert c.post("/api/routines", json={"name": name, "starts_on": "2026-01-05"} | fields).status_code in (200, 201)
    r = asks(c, reader, text, language=lang, **pick)
    names = [row["text"] for row in r["rows"]]
    assert r["kind"] == "answer" and r["open"] == "routines" and sorted(names) == ["Brush teeth", "Read"], (text, r)
    assert any(row.get("sub") == "07:30" for row in r["rows"])


@pytest.mark.parametrize("lang,text", [("en", "How do I set a routine for all days?"), ("de", "Wie lege ich eine Routine für alle Tage fest?")])
def test_how_to_set_every_day_stays_the_guide(home, lang, text):
    c, reader, _ = home
    r = asks(c, reader, text, language=lang, action="app_help", topic="routines")
    assert not r["text"].startswith(("Set for", "Für jeden Tag")) and "Gym" not in [row["text"] for row in r["rows"]], r
    assert ask.settle_action({"action": "app_help"}, text, date.today())["action"] == "app_help"


def test_nothing_set_for_every_day_says_how(home):
    c, reader, _ = home
    r = asks(c, reader, "Which routines do I have every day?", action="chat")
    assert r["rows"] == [] and "All days" in r["text"]


# The family's own categories in both languages, and what Yusri knows about its own data (Hadi, 4 Dec 2026): the
# category words are in the facts, so Yusri can say which are untranslated, and "why is Blumen in German?" must be
# answered from the Stock translation topic, which now covers categories too.
def own_category(c):
    """A receipt line with a word that is none of the six built-in categories makes a category of the family's own."""
    c.post("/api/additions", json={"name": "Pflanze", "quantity": 1, "category": "Blumen"})


def test_yusri_knows_the_familys_own_categories_and_which_wait_for_a_translation(home):
    c, reader, _ = home
    own_category(c)
    asks(c, reader, "Which products do we always keep at home?", action="chat")
    assert "Your own product categories" in reader.system and "Blumen (Blumen | Blumen)" in reader.system
    assert "Not translated yet: Blumen" in reader.system
    assert "food, drinks, household, medicine, hygiene, other" in reader.system


@pytest.mark.parametrize("lang,text,pick", [
    ("en", "Why is my category not translated?", {"action": "chat"}),
    ("en", "Can I translate my own categories?", {"action": "app_help", "topic": "general"}),
    ("de", "Warum steht die Kategorie Blumen auf Deutsch?", {"action": "app_help", "topic": "statistics"}),
    ("de", "Wie übersetze ich eine eigene Kategorie?", {"action": "chat"})])
def test_translating_a_category_is_explained_from_the_product_names_topic(home, lang, text, pick):
    c, reader, _ = home
    own_category(c)
    form = ask.settle_action(ask.settle_help({"action": "app_help", "topic": "general"} if pick["action"] == "chat" else pick, text), text, date.today())
    assert form == {"action": "app_help", "topic": "names"}, text
    for side, word in (("en", "Your own categories"), ("de", "Eure eigenen Kategorien")):
        assert any(word in line for line in app_help.HELP[side]["names"][1]), side


# A question naming only the word, such as "Warum steht Blumen auf Deutsch?", cannot be routed: nothing in the
# sentence says Blumen is a category. It reaches the AI with the category words in its facts instead.
def test_a_question_naming_only_the_word_still_gets_the_categories_in_the_facts(home):
    c, reader, _ = home
    own_category(c)
    asks(c, reader, "Warum steht Blumen auf Deutsch?", language="de", action="chat")
    assert "Blumen (Blumen | Blumen)" in reader.system


# The shape of the data, the flows and signing in: how-to questions about Yusri itself, answered from the guide. Where
# the data is kept is answered by code with the real paths (storage_query), not from the guide.
@pytest.mark.parametrize("text,topic", [
    ("How does a receipt flow through Yusri?", "receipts"),
    ("Can a saved receipt line be changed?", "receipts"),
    ("Wie funktioniert Yusri unter der Haube?", "inside"),
    ("How does Yusri work under the hood?", "inside"),
    ("Was lernt Yusri aus unseren Daten?", "inside")])
def test_how_yusri_works_covers_the_data_and_the_flows(home, text, topic):
    form = ask.settle_action(ask.settle_help({"action": "app_help", "topic": "general"}, text), text, date.today())
    assert form == {"action": "app_help", "topic": topic}, text


def test_the_guide_says_where_the_data_is_and_what_can_never_change():
    for side, words in (("en", ("data/household.db", "never be changed")),
                        ("de", ("data/household.db", "nie ändern"))):
        inside = " ".join(app_help.HELP[side]["inside"][1])
        for word in words:
            assert word in inside, (side, word)
    for side, word in (("en", "can never be changed"), ("de", "lässt sich nie ändern")):
        assert any(word in line for line in app_help.HELP[side]["receipts"][1]), side


def test_the_access_rights_help_names_the_grown_up_pages_and_the_people_list():
    """0.1.162 put Contracts, Statistics and Price check into access rights and listed who an account can see. Since
    0.1.167 that list is an admin's to set, by tapping the people, so the help says so (Hadi, 5 Dec 2026)."""
    for side, words in (("en", ("Contracts, Statistics and Price check", "whose data that account may see")),
                        ("de", ("Verträge, Statistik und Preisvergleich", "wessen Daten dieses Konto sehen darf"))):
        joined = " ".join(app_help.HELP[side]["settings"][1])
        for word in words:
            assert word in joined, (side, word)


# Why a child's lists are empty: a question a family outside Germany will ask first (Hadi, 9 Dec 2026).
NO_SCHEDULE_QUESTIONS = [
    ("en", "Why does my child have no check-ups listed?"),
    ("en", "Why is the check-up list empty for Selim?"),
    ("de", "Warum hat mein Kind keine Vorsorge in der Liste?"),
    ("de", "Warum ist die Liste der Untersuchungen leer?")]


@pytest.mark.parametrize("lang,text", NO_SCHEDULE_QUESTIONS)
def test_an_empty_check_up_list_is_explained_from_the_guide(lang, text):
    for start in ({"action": "app_help", "topic": "general"}, {"action": "chat"}):
        assert ask.settle_action(ask.settle_help(start, text), text, date.today()) == {"action": "app_help", "topic": "kids"}, text
    lines = " ".join(app_help.HELP[lang]["kids"][1])
    # The guide must say that a schedule belongs to a country and what to do without one.
    assert ("country" in lines and "own lines" in lines) if lang == "en" else ("Land" in lines and "eigene Zeilen" in lines)
