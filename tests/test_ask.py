# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for ask, split from the old test_app.py (R3)."""
import json

from shared import *  # noqa: F403

from household import pin


def test_medicines_come_from_any_receipt_with_everything_else(client):
    c, _ = client
    d = scan(c)
    d["lines"][0] |= {"name": "Paracetamol", "category": "medicine", "expires_on": days_from_now(10)}
    confirm(c, d)
    assert [r["name"] for r in c.get("/api/reminders").json()] == ["Paracetamol"]
    assert {s["name"] for s in c.get("/api/stock").json()} == {"Paracetamol", "Butter"}


def test_reminders_cover_every_kind_of_product_by_its_own_warning_days(client):
    c, _ = client
    add(c, "Milk", "food", days=2)
    add(c, "Yoghurt", "food", days=5)
    add(c, "Juice", "drinks", days=6)
    add(c, "Soap", "hygiene", days=20)
    add(c, "Ibuprofen", "medicine", days=25)
    add(c, "Aspirin", "medicine", days=40)
    assert {r["name"] for r in c.get("/api/reminders").json()} == {"Milk", "Juice", "Soap", "Ibuprofen"}


def test_a_reminder_ends_once_consumed_and_only_then(client):
    c, _ = client
    r = add(c, quantity=2, days=-3)
    pid = r["product_id"]
    due = c.get("/api/reminders").json()[0]
    assert (due["quantity"], due["days_left"]) == (2, -3)
    c.post(f"/api/stock/{pid}", json={"change": -1, "reason": "used"})
    assert c.get("/api/reminders").json()[0]["quantity"] == 1  # some is left, so it stays
    c.post(f"/api/stock/{pid}", json={"change": -1, "reason": "thrown"})
    assert c.get("/api/reminders").json() == []


def test_two_dates_of_one_product_are_two_reminders(client):
    c, _ = client
    add(c, days=1)
    add(c, days=2)
    assert [r["days_left"] for r in c.get("/api/reminders").json()] == [1, 2]


def test_most_urgent_comes_first(client):
    c, _ = client
    add(c, "Later", days=3)
    add(c, "Gone", days=-5)
    assert [r["name"] for r in c.get("/api/reminders").json()] == ["Gone", "Later"]


def test_snoozing_hides_a_reminder_until_the_day_it_ends(client, monkeypatch):
    c, _ = client
    add(c, days=-1)
    act(c, c.get("/api/reminders").json()[0], "snooze", days=3)
    assert c.get("/api/reminders").json() == []
    conn = db.connect(client[1] / "household.db")
    assert len(server.due_reminders(conn, date.today() + timedelta(days=3))) == 1


def test_a_dismissed_warning_returns_when_the_item_expires(client):
    c, folder = client
    add(c, days=2)
    act(c, c.get("/api/reminders").json()[0], "dismiss")
    assert c.get("/api/reminders").json() == []
    conn = db.connect(folder / "household.db")
    assert len(server.due_reminders(conn, date.today() + timedelta(days=3))) == 1


def test_dismissing_an_expired_item_is_final(client):
    c, folder = client
    add(c, days=-1)
    act(c, c.get("/api/reminders").json()[0], "dismiss")
    assert c.get("/api/reminders").json() == []
    conn = db.connect(folder / "household.db")
    assert server.due_reminders(conn, date.today() + timedelta(days=30)) == []


def test_expiry_and_reminders_follow_the_correction(client):
    c, _ = client
    d = scan(c)
    d["lines"] = d["lines"][:1]
    d["lines"][0]["expires_on"] = days_from_now(1)
    confirm(c, d, total_cents=129)
    assert len(c.get("/api/reminders").json()) == 1
    body = as_correction(saved(c))
    body["lines"][0]["expires_on"] = days_from_now(200)
    c.put("/api/receipts/1", json=body)
    assert c.get("/api/reminders").json() == []
    assert c.get("/api/stock").json()[0]["expires_on"] == days_from_now(200)


def test_code_corrects_what_the_model_mixes_up():
    assert ask.settle_action({"action": "calendar_query"}, "was läuft diese Woche ab?", date.today())["action"] == "pantry_query"
    assert ask.settle_action({"action": "task_query"}, "what do I have to do this week?", date.today())["action"] == "calendar_query"
    assert ask.settle_action({"action": "task_query"}, "what tasks does Mia have?", date.today())["action"] == "task_query"
    assert ask.only_what_was_said("Augmentin Eye Drops 0.1%", "the eye drops went in the trash") == "Eye Drops"
    assert ask.only_what_was_said("milk", "wir haben Milch") is None
    assert ask.only_what_was_said("Eye Drops Drops Eye", "the eye drops went in the trash") == "Eye Drops"


def test_a_translated_name_comes_back_in_the_words_typed():
    fill, schemas = replies({"action": "shopping_add"}, {"product": "Wasser", "quantity": 1}, {"product": "water"})
    form = ask.understand(fill, "Add water to the shopping list", [], date.today())
    assert form["product"] == "water"
    assert "water" in schemas[-1]["properties"]["product"]["enum"] and "Wasser" not in schemas[-1]["properties"]["product"]["enum"]

    fill, _ = replies({"action": "shopping_add"}, {"product": "milk"}, {"product": "Hafermilch"})
    assert ask.understand(fill, "Hafermilch auf die Liste", [], date.today())["product"] == "Hafermilch"


def test_a_name_in_the_typed_words_is_not_asked_for_twice():
    fill, schemas = replies({"action": "shopping_add"}, {"product": "water"})
    assert ask.understand(fill, "Add water to the shopping list", [], date.today())["product"] == "water"
    assert len(schemas) == 2


def test_word_runs_keep_umlauts_numbers_and_stay_in_order():
    runs = ask.word_runs("füge Ibuprofen 400 hinzu!")
    assert "Ibuprofen 400" in runs and "füge" in runs and "hinzu" in runs and "hinzu!" not in runs
    assert ask.word_runs("?!") == []


def test_the_model_being_off_is_reported(asked):
    c, reader, _ = asked
    reader.understood = None
    r = c.post("/api/ask", json={"text": "what expires?"})
    assert r.status_code == 503 and r.json()["detail"] == "model_unavailable"


def test_a_medicine_can_be_confirmed_only_with_an_expiry(asked):
    c, reader, _ = asked
    r = asks(c, reader, "add ibuprofen", action="medicine_add", product="ibuprofen", quantity=20)
    p = r["proposals"][0]
    refused = c.post("/api/ask/confirm", json={"action": p["action"], "data": p["data"]})
    assert refused.status_code == 422 and refused.json()["detail"] == "medicine_needs_expiry"
    assert c.post("/api/ask/confirm", json={"action": p["action"], "data": p["data"] | {"expires_on": days_from_now(90)}}).status_code == 201


def test_a_changed_form_is_recorded(asked):
    c, reader, folder = asked
    r = asks(c, reader, "add milk", action="pantry_add", product="milk")
    p = r["proposals"][0]
    c.post("/api/ask/confirm", json={"request_id": r["request_id"], "action": p["action"], "data": p["data"] | {"quantity": 3}})
    assert db.connect(folder / "household.db").execute("SELECT outcome FROM requests").fetchone()[0] == "changed"


def test_a_task_and_an_event_get_the_family_member_and_date_from_code(asked):
    c, reader, _ = asked
    mia = c.post("/api/people", json={"name": "Mia"}).json()["id"]
    p = asks(c, reader, "Mia has the dentist tomorrow at 3 pm", action="event_add", title="Dentist")["proposals"][0]
    assert p["data"] == {"title": "Dentist", "person_id": mia, "starts_on": days_from_now(1), "start_time": "15:00"}
    assert c.post("/api/ask/confirm", json={"action": p["action"], "data": p["data"]}).status_code == 201
    p = asks(c, reader, "book a dentist appointment for Mia", action="task_add", title="Book dentist")["proposals"][0]
    assert p["data"]["person_id"] == mia and p["data"]["due_on"] is None
    c.post("/api/ask/confirm", json={"action": p["action"], "data": p["data"]})
    r = asks(c, reader, "what does Mia have coming up?", action="calendar_query")  # the next 7 days, so a Sunday test still holds
    assert {"Dentist", "Book dentist"} <= {x["text"] for x in r["rows"]}
    assert [x["text"] for x in asks(c, reader, "what tasks does Mia have?", action="task_query")["rows"]] == ["Book dentist"]


def test_a_request_cant_do_what_a_screen_cant(asked):
    c, reader, _ = asked
    r = c.post("/api/ask/confirm", json={"action": "delete_everything", "data": {}})
    assert r.status_code == 422
    r = c.post("/api/ask/confirm", json={"action": "add_stock", "data": {"name": " ", "quantity": 1, "category": "food"}})
    assert r.status_code == 422


def test_several_items_become_separate_forms():
    FORM = {"action": "shopping_add", "product": "butter", "quantity": None}
    def fill(schema, system, text):
        if "action" in schema["properties"]:
            return {"action": "shopping_add"}
        json.dumps(schema)  # it goes to the model as JSON: a regex here once made every "milk and eggs" fail
        if "items" in schema["properties"]:
            assert "cheese" in schema["properties"]["items"]["items"]["properties"]["product"]["enum"]
            return {"items": [{"product": "butter", "quantity": 2}, {"product": "cheese", "quantity": None}, {"product": "Butter", "quantity": 1}]}
        return FORM
    forms = ask.each_item(fill, FORM, "we need 2 kg butter and cheese")
    assert [(f["product"], f["quantity"]) for f in forms] == [("butter", 2), ("cheese", None)]
    assert forms[0]["part"] == "we need 2 kg butter " and forms[1]["part"] == " cheese"


def test_one_item_stays_one_form():
    form = {"action": "medicine_add", "product": "ibuprofen 400", "quantity": 20}
    fill, _ = replies({"items": [{"product": "ibuprofen 400", "quantity": 20}]})
    assert ask.each_item(fill, form, "add ibuprofen 400, 20 tablets, expires March 2027") == [form]
    other, schemas = replies()
    assert ask.each_item(other, {"action": "shopping_add", "product": "milk"}, "add milk") == [{"action": "shopping_add", "product": "milk"}]
    assert ask.each_item(other, {"action": "report", "product": "rice"}, "rice and pasta prices") == [{"action": "report", "product": "rice"}]
    assert schemas == []


def test_each_item_is_answered_and_logged_on_its_own(tmp_path):
    class Several(FakeReader):
        def fill(self, schema, system, text):
            if "action" in schema["properties"]:
                return {"action": "shopping_add"}
            if "items" in schema["properties"]:
                return {"items": [{"product": "butter", "quantity": 1}, {"product": "cheese", "quantity": 3}]}
            return {"product": "butter", "quantity": None}
    c = TestClient(create_app(tmp_path, Several()))
    r = c.post("/api/ask", json={"text": "we need butter and cheese", "language": "en"}).json()
    assert r["kind"] == "several" and [p["proposals"][0]["data"]["name"] for p in r["parts"]] == ["butter", "cheese"]
    first, second = r["parts"]
    assert first["request_id"] != second["request_id"]
    p = second["proposals"][0]
    assert c.post("/api/ask/confirm", json={"request_id": second["request_id"], "action": p["action"], "data": p["data"]}).status_code == 201
    assert [i["name"] for i in c.get("/api/shopping").json()["items"]] == ["cheese"]
    conn = sqlite3.connect(tmp_path / "household.db")
    assert sorted(r[0] for r in conn.execute("SELECT outcome FROM requests")) == ["confirmed", "proposed"]


def test_a_question_naming_a_routine_is_about_that_routine():
    assert ask.settle_action({"action": "report"}, "how much did I do at the gym?", date.today(), ["Gym"])["action"] == "routine_query"
    assert ask.settle_action({"action": "report"}, "how much did we spend?", date.today(), ["Gym"])["action"] == "report"
    assert ask.settle_action({"action": "pantry_add", "product": "gym"}, "add gym socks", date.today(), ["Gym"])["action"] == "pantry_add"


def test_help_comes_from_written_text_in_both_languages(asked):
    c, reader, _ = asked
    reader.wrote = "NOT_IN_GUIDE"  # the guide's paragraphs don't answer it: the topic and its nearest step, the rest folded
    r = asks(c, reader, "wie kann ich der app nutzen um mich routine zu entwickeln", "de", action="app_help", topic="routines")
    assert r["kind"] == "answer" and r["open"] == "routines"
    assert r["text"].startswith(app_help.HELP["de"]["routines"][0]) and "Routine hinzufügen" in r["text"] + r["rows"][1]["text"]
    assert asks(c, reader, "how does this app work?", action="app_help", topic="nonsense")["text"].startswith(app_help.HELP["en"]["general"][0])
    # The bin calendar is found by its words, even when the model picks the calendar.
    r = asks(c, reader, "Wie lese ich den Entsorgungskalender von ALBA ein?", "de", action="app_help", topic="calendar")
    assert r["open"] == "waste" and r["text"].startswith(app_help.HELP["de"]["waste"][0])


def test_every_help_topic_exists_in_both_languages():
    assert set(app_help.HELP["en"]) == set(app_help.HELP["de"]) == set(app_help.TOPICS)
    for topic in app_help.TOPICS:
        assert len(app_help.HELP["en"][topic][1]) == len(app_help.HELP["de"][topic][1]), topic


def test_a_how_to_question_goes_to_the_right_place():
    assert ask.settle_help({"action": "app_help", "topic": "general"}, "how do I bake bread?")["action"] == "chat"
    assert ask.settle_help({"action": "app_help", "topic": "calendar"}, "wie füge ich einen Kassenbon hinzu?")["topic"] == "receipts"
    assert ask.settle_help({"action": "app_help", "topic": "general"}, "how do I change the language?")["topic"] == "settings"
    assert ask.MEDICAL.search("how do I treat a cold?") and not ask.MEDICAL.search("how do I bake bread?")


def test_a_week_answer_shows_only_the_kinds_asked_for(asked):
    """13 Dec 2026: every question about the week came back with all the routines. Appointments, tasks, routines and
    bin days are shown only when asked for, and "other than routines" leaves just routines out."""
    c, reader, _ = asked
    me = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    today = date.today().isoformat()
    c.post("/api/tasks", json={"title": "Call school", "due_on": today})
    c.post("/api/events", json={"title": "Dentist", "starts_on": today, "start_time": "09:00"})
    c.post("/api/routines", json={"name": "Gym", "days": list(range(7)), "person_id": me})
    c.post("/api/waste/pickups", json={"rows": [{"day": today, "bin": "bio"}], "language": "en"})

    def shown(text, language="en", chosen="calendar_query"):
        reader.understood = {"action": chosen}
        r = c.post("/api/ask", json={"text": text, "language": language, "person_id": me}).json()
        return {row["text"] for row in r["rows"]}

    assert {"Call school", "Dentist"} <= shown("what do I have this week?") and "Routine: Gym" in shown("what do I have this week?")
    for text, chosen, want in (
            ("what do I have this week other than routines?", "routine_query", {"Call school", "Dentist"}),
            ("what do I have this week excluding routines", "calendar_query", {"Call school", "Dentist"}),
            ("show only tasks this week", "task_query", {"Call school"}),
            ("what do I have as appointments this week?", "calendar_query", {"Dentist"}),
            ("what tasks do I have this week, no routines", "task_query", {"Call school"})):
        got = shown(text, chosen=chosen)
        assert want <= got and not ({"Call school", "Dentist"} - want) & got and "Routine: Gym" not in got, (text, got)
    assert "Gym" in shown("what routines do I have this week?", chosen="routine_query")  # asked for, still answered
    for text, want in (("Welche Termine habe ich diese Woche?", {"Dentist"}), ("Was habe ich diese Woche ohne Routinen?", {"Call school", "Dentist"}),
                       ("Zeig nur Aufgaben diese Woche", {"Call school"})):
        got = shown(text, "de")
        assert want <= got and not any(x.startswith("Routine") for x in got), (text, got)
        assert ("Dentist" in got) == ("Dentist" in want) and ("Call school" in got) == ("Call school" in want), (text, got)


def test_every_page_of_the_app_is_known_to_the_ai():
    """A new page in the app must tell the AI about itself, or this fails."""
    pages = re.search(r"const TAB_CHOICES = \[([^\]]*)\]", page_js())[1]
    tabs = re.findall(r'"(\w+)"', pages)
    assert sorted(tabs + ["photos"]) == sorted(ask.FACT_PAGES)  # photo library is a standalone settings page
    assert all(callable(getattr(ask.Answers, f"facts_{page}", None)) for page in ask.FACT_PAGES)


def test_today_shows_tasks_routines_and_bins_together(asked):
    c, reader, _ = asked
    me = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    today = date.today().isoformat()
    c.post("/api/tasks", json={"title": "Call school", "due_on": today})
    c.post("/api/routines", json={"name": "Gym", "days": list(range(7)), "person_id": me})
    c.post("/api/waste/pickups", json={"rows": [{"day": today, "bin": "bio"}], "language": "de"})
    for text, chosen in (("was von routine und aufgaben habe ich heute", "routine_query"), ("was habe ich heute", "calendar_query")):
        reader.understood = {"action": chosen}
        r = c.post("/api/ask", json={"text": text, "language": "de", "person_id": me}).json()
        shown = [row["text"] for row in r["rows"]]
        assert "Call school" in shown and "Routine: Gym" in shown and "Müllabfuhr: Biotonne" in shown, (text, shown)
        assert next(row for row in r["rows"] if row["text"] == "Routine: Gym")["sub"].endswith("noch offen")
    features = asks(c, reader, "was kannst du?", "de", action="chat")
    assert features["text"].startswith("Das alles kann Yusri") and len(features["rows"]) == len(ask.FEATURE_TOPICS)


def test_a_feature_list_names_every_feature_from_the_help(asked):
    c, reader, _ = asked
    # Every help topic is a feature, except the overview and installing.
    assert sorted(ask.FEATURE_TOPICS) == sorted(t for t in app_help.TOPICS if t not in ("general", "setup", "finetune"))  # done by hand, not in the app
    for text, lang, chosen in (("make a list of all features you have", "de", "chat"), ("Welche Funktionen hat die App?", "de", "app_help"),
                               ("what can you do?", "en", "advise")):
        r = asks(c, reader, text, lang, action=chosen, topic="general")
        assert [row["text"] for row in r["rows"]] == [app_help.HELP[lang][t][0] for t in ask.FEATURE_TOPICS], text
    assert any("Müllabfuhr" in row["text"] for row in asks(c, reader, "list your features", "de", action="chat")["rows"])


def test_every_page_explains_itself_and_links_to_yusris_help(asked):
    """Each page's i shows a line in both languages and asks Yusri about its help topic, with no model."""
    js = page_js()
    topics = dict(re.findall(r"(\w+): \"(\w+)\"", re.search(r"const PAGE_TOPICS = \{([^}]*)\}", js)[1]))
    called = set(re.findall(r'^  page\("(\w+)"\);$', js, re.M))
    assert called == set(topics) and len(called) >= 21
    english, german = text_tables(js)
    for key, topic in topics.items():
        assert topic in app_help.TOPICS
        for strings in (english, german):
            assert f"about_{key}:" in strings and f"askq_{topic}:" in strings, (key, topic)
    c, reader, _ = asked
    reader.understood = {"action": "chat"}  # the model would get it wrong; it isn't asked
    r = c.post("/api/ask", json={"text": "Wie sichere ich alles und ziehe auf einen neuen Computer um?", "language": "de", "topic": "backup"}).json()
    assert r["text"] == app_help.HELP["de"]["backup"][0] and any("household.db" in row["text"] for row in r["rows"])
    assert c.post("/api/ask", json={"text": "x", "topic": "nothing"}).status_code == 422


def test_yusri_explains_name_suggestions(asked):
    c, reader, _ = asked
    reader.wrote = "NOT_IN_GUIDE"  # the guide's paragraphs don't answer it: the topic and its nearest step, the rest folded
    r = asks(c, reader, "Wie korrigiere ich eine falsche Übersetzung?", "de", action="app_help", topic="settings")
    assert r["text"].startswith(app_help.HELP["de"]["names"][0]) and any("Übersetzen-Schaltfläche" in x for x in [r["text"], *(row["text"] for row in r["rows"])])


def test_yusri_explains_market_data(asked):
    c, reader, _ = asked
    reader.wrote = "NOT_IN_GUIDE"  # the guide's paragraphs don't answer it: the topic and its nearest step, the rest folded
    r = asks(c, reader, "Wie importiere ich eine Preisliste als CSV?", "de", action="app_help", topic="general")  # the model picked the wrong topic
    assert r["text"].startswith(app_help.HELP["de"]["market"][0])


def test_a_confirmed_request_is_all_or_nothing(asked):
    c, reader, folder = asked
    r = asks(c, reader, "add milk to the list", action="shopping_add", product="milk", quantity=1)
    p = r["proposals"][0]
    all_or_nothing(folder, "UPDATE ON requests", "1",
                   lambda: c.post("/api/ask/confirm", json={"request_id": r["request_id"], "action": p["action"], "data": p["data"]}))


def test_a_how_or_why_question_is_answered_from_the_guide_only(asked):
    """The model words the answer, but only from the guide's matching paragraphs, which are shown under it."""
    c, reader, _ = asked
    reader.wrote = "Open More, then AI model, and set up an AI server: a faster computer reads receipts in under a minute."
    r = asks(c, reader, "Warum dauert das Lesen eines Kassenbons so lange?", "de", action="app_help", topic="receipts")
    assert r["text"] == reader.wrote and r["rows"][0]["text"].startswith("Von der KI aus Yusris Hilfe") and r["sources"]
    assert any("Grafikchip" in row["text"] for row in r["rows"][1:])  # the paragraph it came from
    assert "Grafikchip" in reader.system and "NOT_IN_GUIDE" in reader.system  # only the guide went to the model


def test_an_answer_with_a_number_the_guide_lacks_falls_back_to_the_guide(asked):
    c, reader, _ = asked
    reader.wrote = "Reading takes 37 minutes."
    r = asks(c, reader, "why is reading so slow?", action="app_help", topic="ai")
    assert r["text"].startswith(app_help.HELP["en"]["ai"][0]) and "37" not in r["text"] and r["guide"] == "ai"


def test_a_why_question_about_yusri_is_help_not_general_chat():
    assert ask.settle_help({"action": "chat"}, "why does the AI server not answer?") == {"action": "app_help", "topic": "ai"}
    assert ask.settle_help({"action": "chat"}, "warum ist das Lesen so langsam?")["topic"] == "ai"
    assert ask.settle_help({"action": "chat"}, "how do I bake bread?")["action"] == "chat"
    assert ask.guide_passages("en", "how do I switch off the AI server", "general")[0][0] == "ai"


def test_ask_names_each_items_market_and_lists_one_market_when_asked(asked):
    c, reader, folder = asked
    receipt(c, "Lidl", month_ago(1), [("Milk", 1, 100, "food", {})])
    receipt(c, "Bizim Market", month_ago(0), [("Bulgur", 1, 200, "food", {})])
    for name in ("Milk", "Bulgur", "Batteries"):
        c.post("/api/shopping", json={"name": name, "quantity": 1})
    whole = asks(c, reader, "what's on the shopping list?", action="shopping_query")
    assert {"text": "Milk", "sub": "1 · Lidl"} in whole["rows"]
    lidl = asks(c, reader, "what do I buy at Lidl?", action="shopping_query")
    assert lidl["text"] == "At Lidl:" and [r["text"] for r in lidl["rows"]] == ["Milk", "Batteries"]  # and what has no market yet
    bizim = asks(c, reader, "was kaufe ich bei Bizim?", "de", action="shopping_query")
    assert bizim["text"] == "Bei Bizim Market:" and bizim["rows"][0]["text"] == "Bulgur"
    general = asks(c, reader, "what do I need from the market?", action="shopping_query")
    assert len(general["rows"]) >= 3  # "market" alone names no market


def test_this_week_in_ask_starts_on_the_familys_first_day():
    from household.details import find_past_range, find_range
    wednesday = date(2026, 11, 18)
    assert find_range("this week", wednesday) == (wednesday, date(2026, 11, 22))  # Monday start: ends Sunday
    assert find_range("this week", wednesday, 0) == (wednesday, date(2026, 11, 21))  # Sunday start: ends Saturday
    assert find_range("next week", wednesday, 0) == (date(2026, 11, 22), date(2026, 11, 28))
    assert find_past_range("last week", wednesday, 6) == (date(2026, 11, 7), date(2026, 11, 13))  # Saturday start


def test_a_question_asked_again_with_its_id_is_answered_once(asked):
    """iOS drops a question still waiting when you switch apps; back in Yusri the page asks again with the same id and
    gets the answer made meanwhile, without the AI asked twice (0.1.8)."""
    c, reader, folder = asked
    c.post("/api/shopping", json={"name": "Milk", "quantity": 1})
    reader.understood = {"action": "shopping_query"}
    body = {"text": "what's on the shopping list?", "language": "en", "ask_id": "q-1234567890"}
    first = c.post("/api/ask", json=body).json()
    again = c.post("/api/ask", json=body).json()
    assert first == again and "Milk" in str(first["rows"])
    conn = db.connect(folder / "household.db")
    assert conn.execute("SELECT COUNT(*) FROM requests").fetchone()[0] == 1  # one question, one answer
    conn.close()
    assert c.post("/api/ask", json=body | {"ask_id": "bad id!"}).status_code == 422


@pytest.mark.parametrize("text", ["Hi!", "hallo", "Hallo Yusri", "Guten Morgen!", "hey 👋", "Moin"])
def test_a_greeting_alone_gets_yusris_own_words_not_the_ais(text):
    def no_model(*_):
        raise AssertionError("a greeting never goes to the AI")
    assert ask.understand(no_model, text, [], date(2026, 11, 24)) == {"action": "chat", "greeting": True}


@pytest.mark.parametrize("text", ["Hi, what expires?", "Hallo, was steht heute an?", "Natürlich", "Hilfe"])
def test_a_question_that_starts_with_hi_is_still_a_question(text):
    assert not ask.GREETING.fullmatch(text)


def test_the_greeting_is_the_same_every_time(asked):
    c, reader, _ = asked
    reader.understood = None  # even with the model off
    first = c.post("/api/ask", json={"text": "Hi!"})
    assert first.status_code == 200 and first.json()["text"].startswith("Hi") and "Yusri" in first.json()["text"]
    assert c.post("/api/ask", json={"text": "hi"}).json()["text"] == first.json()["text"]
    # Signed in, the greeting names the person (this once failed with a server error for anyone signed in).
    me = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    named = c.post("/api/ask", json={"text": "Hallo", "language": "de", "person_id": me})
    assert named.status_code == 200 and "Hanna" in named.json()["text"]


FAMILY_QUESTIONS = [  # asked by the family on 2026-11-25, with the action the model picked then
    ("which market i buy from the most?", "shopping_query", {"action": "report", "report": "spending_by_store"}),
    ("In welchem Markt kaufe ich am meisten?", "chat", {"action": "report", "report": "spending_by_store"}),
    ("when did i do last shopping?", "shopping_query", {"action": "report", "report": "last_shopping"}),
    ("Wann habe ich zuletzt eingekauft?", "shopping_query", {"action": "report", "report": "last_shopping"}),
    ("did i miss a task this week", "calendar_query", {"action": "calendar_query", "missed": True}),
    ("Habe ich diese Woche eine Aufgabe verpasst?", "task_query", {"action": "calendar_query", "missed": True}),
    ("what do i have for the kids this week", "pantry_query", {"action": "kids_query"}),
    ("Was steht diese Woche für die Kinder an?", "chat", {"action": "kids_query"}),
    ("what is most important to do now?", "chat", {"action": "calendar_query", "span": "today"}),
    ("Was ist heute am wichtigsten?", "advise", {"action": "calendar_query", "span": "today"}),
    ("how is yusri's answers generated", "chat", {"action": "app_help", "topic": "inside"}),
    ("what is the use of llm if yusri not using internet", "chat", {"action": "app_help", "topic": "inside"}),
    ("how does yusri learn from my receipts?", "chat", {"action": "app_help", "topic": "inside"}),
    ("Wie funktioniert Yusri Schritt für Schritt bei einem Kassenbon?", "app_help", {"action": "app_help", "topic": "inside"}),
    ("can yusri fine-tune the AI on our data?", "chat", {"action": "app_help", "topic": "finetune"}),
    ("how do I train our own model on family data?", "chat", {"action": "app_help", "topic": "finetune"}),
    ("Wie mache ich ein Feintuning auf dem Mac?", "app_help", {"action": "app_help", "topic": "finetune"}),
    ("which model should I fine-tune on windows?", "chat", {"action": "app_help", "topic": "finetune"}),
    ("does yusri send my receipts to the internet?", "chat", {"action": "app_help", "topic": "inside"}),
    ("Lernt Yusri aus meinen Korrekturen?", "chat", {"action": "app_help", "topic": "inside"}),
    ("why is my milk shown as two products?", "pantry_query", {"action": "app_help", "topic": "stock"}),
]


@pytest.mark.parametrize("text, picked, settled", FAMILY_QUESTIONS)
def test_the_familys_own_questions_reach_the_right_answer(text, picked, settled):
    """Code knows these by their words, whatever the model picked: a shop ranking was answered with the shopping list,
    a missed task with the whole week, and how Yusri answers with the AI's guess about itself."""
    form = ask.settle_help(ask.settle_action({"action": picked}, text, date.today()), text)
    assert {k: form.get(k) for k in settled} == settled


def test_doing_something_is_never_turned_into_a_question():
    """The rules above change only questions: adding a task about the kids stays adding it."""
    for text, action in (("remind me to book the kids dentist this week", "task_add"), ("we need milk for the kids", "shopping_add")):
        assert ask.settle_action({"action": action}, text, date.today())["action"] == action


def test_where_we_shop_most_and_the_last_shopping_come_from_the_receipts(asked):
    c, reader, _ = asked
    for store in ("Netto", "Netto", "Lidl"):
        d = scan(c)
        d["lines"] = d["lines"][:1]
        confirm(c, d, store=store)
    r = asks(c, reader, "which market i buy from the most?", action="chat")
    assert r["text"].startswith("You shop most at Netto: 2 receipts") and [x["text"] for x in r["rows"]] == ["Netto", "Lidl"]
    r = asks(c, reader, "when did i do last shopping?", action="shopping_query")
    assert r["text"].startswith("Your last shopping:") and r["text"].endswith("Before that:") and len(r["rows"]) == 2


def test_missed_tasks_are_only_those_past_their_day(asked):
    c, reader, _ = asked
    today = date.today()
    c.post("/api/tasks", json={"title": "Long ago", "due_on": (today - timedelta(days=40)).isoformat()})
    c.post("/api/tasks", json={"title": "Still to come", "due_on": (today + timedelta(days=2)).isoformat()})
    r = asks(c, reader, "did I miss a task?", action="calendar_query")
    assert r["text"] == "Tasks past their day, still open:" and [x["text"] for x in r["rows"]] == ["Long ago"]
    r = asks(c, reader, "did i miss a task this week", action="calendar_query")
    assert "Still to come" not in str(r) and "Long ago" not in [x["text"] for x in r["rows"]]
    if today.weekday() != 0:  # on a Monday the week has no past day yet
        assert r["text"].startswith("Nothing missed from") and r["text"].endswith("1 older task is still open too.")


def test_the_kids_week_shows_their_own_entries(asked):
    c, reader, _ = asked
    c.post("/api/people", json={"name": "Hanna"})  # the first person is the admin, and a child isn't one
    selim = c.post("/api/people", json={"name": "Selim"}).json()["id"]
    assert c.post("/api/kids", json={"person_id": selim, "born_on": "2022-01-10", "language": "en"}).status_code == 201
    c.post("/api/events", json={"title": "Kita dentist", "starts_on": date.today().isoformat(), "person_id": selim})
    c.post("/api/events", json={"title": "Parents evening", "starts_on": date.today().isoformat()})
    r = asks(c, reader, "what do i have for the kids this week", action="pantry_query")
    assert r["text"].startswith("For the children,") and "Kita dentist (Selim)" in [x["text"] for x in r["rows"]]
    assert "Parents evening" not in str(r["rows"])


@pytest.mark.parametrize("text", ["which model are you", "What AI model is running?", "Welches Modell bist du?", "Wo läuft die KI?", "which AI do you use"])
def test_which_model_and_where_come_from_the_settings(asked, text):
    """The AI can't know its own name or where it runs: code answers from the AI model page's settings, with no AI."""
    c, reader, folder = asked
    reader.understood = None  # the model is never asked
    r = c.post("/api/ask", json={"text": text, "language": "en"}).json()
    assert r["text"].startswith("I'm Yusri. My AI model is fake, running on this computer.")
    conn = db.connect(folder / "household.db")
    with db.tx(conn):
        for key, value in (("ai_where", "other"), ("ai_other", "http://192.168.1.20:11434"), ("model_other", "qwen3.5:9b")):
            conn.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, '2026-11-25')", (key, value))
    r = c.post("/api/ask", json={"text": text, "language": "de"}).json()
    assert r["text"].startswith("Ich bin Yusri. Mein KI-Modell ist qwen3.5:9b und läuft auf dem KI-Server unter 192.168.1.20:11434.")


def test_buying_a_model_kit_is_not_a_question_about_the_ai():
    assert ask.WHICH_MODEL.search("which model are you") and not ask.understand(lambda *a: {"action": "shopping_add"}, "we need to buy a model kit", [], date.today()).get("model_info")
    form = ask.understand(lambda *a: {"action": "chat"}, "which model should I fine-tune on windows?", [], date.today())
    assert not form.get("model_info") and form["topic"] == "finetune"


def test_a_child_asking_never_gives_the_ai_money_or_check_ups(asked):
    """House rule 6c: a child never sees money or the Children page, not even in the facts Ask gives the AI."""
    hanna, reader, _ = asked
    selim = TestClient(hanna.app)
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "en"}).json()["id"] for n in ("Hanna", "Selim")}
    hanna.post("/api/kids", json={"person_id": ids["Selim"], "born_on": "2022-01-10", "language": "en"})
    confirm(hanna, scan(hanna))  # a receipt: spending, prices and saved products
    hanna.post("/api/shopping", json={"name": "Milk"})
    hanna.post("/api/session", json={"person_id": ids["Hanna"]})
    selim.post("/api/session", json={"person_id": ids["Selim"]})
    money = ("Spending by", "Latest receipts", "3,78", "3.78", "€")

    asks(hanna, reader, "tell me about our home", action="chat")
    grown = reader.system
    assert all(m in grown for m in ("Spending by month", "Latest receipts", "Saved products", "Child Selim"))

    asks(selim, reader, "tell me about our home", action="chat")
    child = reader.system
    assert not any(m in child for m in money), child
    assert "Child Selim" not in child and "to book or due" not in child  # the Children page's check-ups
    assert "Saved products" not in child  # Products starts hidden for a child
    assert "On the shopping list" in child  # what a child may see still helps

    url = f"/api/people/{ids['Selim']}/may"
    hanna.put(url, json={"by": ids["Hanna"], "may": {"shopping": "hidden", "products": "see"}})
    asks(selim, reader, "tell me about our home", action="chat")
    assert "shopping list" not in reader.system and "Saved products" in reader.system  # the parent's choice decides
    assert not any(m in reader.system for m in money)


def test_every_page_of_the_ai_facts_says_what_a_child_gets():
    """A new page must be sorted: never for a child, or by the level a parent chose. Unsorted pages stay out."""
    assert set(ask.FACT_PAGES) == ask.CHILD_NEVER_FACTS | set(ask.FACT_LEVEL_PAGE)
    assert all(level in pin.LEVELS for level in ask.FACT_LEVEL_PAGE.values())
