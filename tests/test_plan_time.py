# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The time of a plan, as people write it. plan_times.json holds the sentences of the iPhone app's AskPlanTests.swift, so both apps read alike."""
import json
import pathlib

import pytest
from shared import FakeReader, TestClient, create_app

from household import ask, emergency, stock_question
from household.plan_time import plan_time

ROWS = json.loads((pathlib.Path(__file__).parent / "plan_times.json").read_text("utf-8"))


@pytest.mark.parametrize("text, time", ROWS)
def test_the_same_times_as_the_iphone_app(text, time):
    assert plan_time(text) == time


@pytest.mark.parametrize("text, time", [
    ("Dentist for Sam on Friday at 10", "10:00"), ("Oma kommt am Samstag um drei zum Kaffee", "15:00"), ("Elternabend um halb acht", "07:30"), ("um 03:00 Uhr Abfahrt", "03:00"),
    ("Abfahrt nachts um 3", "03:00"), ("Cena a las diez de la noche", "22:00"), ("Buy milk for 10 euros", None), ("Abfahrt um 25 Uhr", None), ("Lunch at 10 Main Street", None), ("Dentist for Sam on Friday", None)])
def test_from_one_to_six_is_the_afternoon_and_no_number_is_taken_for_a_time(text, time):
    assert plan_time(text) == time


def test_ask_fills_in_the_time_and_shows_no_emergency_line_over_a_plan(tmp_path, ollama):
    """Hadi, 26 Dec 2026: "Dentist for ... on Friday at 10" came without its time and with the line for an emergency."""
    reader = FakeReader()
    c = TestClient(create_app(tmp_path, reader))
    c.post("/api/people", json={"name": "Sam", "language": "en"})
    reader.understood = {"action": "event_add", "title": "Dentist"}
    said = c.post("/api/ask", json={"text": "Dentist for Sam on Friday at 10", "language": "en"}).json()
    assert said["proposals"][0]["data"]["start_time"] == "10:00" and emergency.LINE["en"] not in said["text"]
    assert c.post("/api/ask/line", json={"text": "Dentist for Sam on Friday at 10", "language": "en"}).json()["line"] is None


def test_a_plan_is_quiet_and_a_danger_with_a_time_is_not():
    line = lambda t: emergency.urgent(t, ["Sam", "Mia"]) or stock_question.told(t, ["Sam", "Mia"], ask.medical, ask.about_health)  # noqa: E731
    for text in ("Dentist for Sam on Friday at 10", "Zahnarzt für Mia am Freitag um 10", "Doctor appointment for Sam on Monday at 3", "Kinderarzt Mia morgen um 9", "Dentiste pour Mia vendredi à 10h",
                 "Dentista para Mia el viernes a las 10", "Football for Mia on Friday at 5", "Arzt für Opa heute um 10", "Doctor appointment for Sam today", "Zahnarzt für Mia heute", "Tierarzt am Montag", "at 12:30", "um halb elf"):
        assert not line(text), text
    for text in ("Notärztin für Opa", "Notärztin für Opa heute", "Notdienst für Opa", "Ambulanz für Opa heute", "SAMU pour papi", "Appelle le SAMU pour papi", "Médica para Mia hoy", "Ambulancia para Mia", "Paramedics for grandpa", "Notarzt für Opa heute", "Opa hat Notarzt heute", "Rettungsarzt für Mia heute um 10", "Doctor for grandpa today", "Arzt für Opa heute", "Médecin pour papi aujourd'hui", "Doctor for Sam", "Sam fell at 5", "Doctor, Sam can't breathe since Friday", "Mia antwortet seit Freitag um 10 nicht", "Arzt schnell für Mia"):
        assert line(text), text


def test_a_child_called_samu_is_no_ambulance():
    line = lambda t: emergency.urgent(t, ["Samu"]) or stock_question.told(t, ["Samu"], ask.medical, ask.about_health)  # noqa: E731
    for text in ("Samu hat am Freitag Fußball", "Samu has swimming tomorrow", "Geschenk für Samu kaufen", "Samu kommt am Samstag", "Samu braucht neue Schuhe"):
        assert not line(text), text
    assert line("Samu antwortet nicht mehr")


def test_a_fire_next_door_calls_and_the_alarm_that_needs_batteries_does_not():
    for text in ("Des flammes sortent de la fenêtre du voisin", "La maison du voisin brûle", "La maison brûle", "L'immeuble d'en face brûle", "Salen llamas por la ventana del vecino",
                 "Hay llamas en la ventana del vecino", "La casa del vecino se quema", "جهاز إنذار أول أكسيد الكربون يرن"):
        assert emergency.urgent(text), text
    for text in ("Le gâteau brûle", "Se quema la tortilla", "Flammkuchen kaufen", "جهاز كشف أول أكسيد الكربون يحتاج بطاريات", "اشتري جهاز إنذار أول أكسيد الكربون"):
        assert not emergency.urgent(text), text


def test_do_not_forget_the_milk_is_an_entry_and_do_not_forget_grandpa_is_none():
    for text, thing in (("Milch nicht vergessen", "Milch"), ("Katzenfutter bitte nicht vergessen", "Katzenfutter"), ("Don't forget milk", "milk"), ("N'oublie pas le lait", "lait"),
                        ("Ne pas oublier les croquettes", "croquettes"), ("No olvides la leche", "leche"), ("لا تنسى الحليب", "الحليب")):
        assert stock_question.fits(text, "shopping_add", thing, ["Mia"], ask.medical, ask.about_health), text
        assert not stock_question.told(text, ["Mia"], ask.medical, ask.about_health), text
    for text in ("Nicht vergessen: Opa atmet nicht", "N'oublie pas, papi ne respire plus", "Mia hat nicht vergessen, sie antwortet nicht"):
        assert emergency.urgent(text, ["Mia"]) or stock_question.told(text, ["Mia"], ask.medical, ask.about_health), text


@pytest.mark.parametrize("text", [
    "swimming on Friday at quarter past five", "Swimming for Mia on Friday at half past five", "Mia has swimming on Friday at a quarter to six", "Dentist on Friday at ten past nine", "football at 5", "Party tomorrow at twenty to eight",
    "Schwimmen am Freitag um Viertel nach fünf", "Mia hat am Freitag um viertel vor sechs Schwimmen", "Turnen morgen um zehn nach vier", "Zahnarzt am Montag um fünf vor halb neun",
    "Natation vendredi à cinq heures et quart", "Mia a natation vendredi à cinq heures et demie", "Judo samedi à dix heures moins le quart",
    "Natación el viernes a las cinco y cuarto", "Mia tiene natación el viernes a las seis menos cuarto", "Fútbol mañana a las cuatro y media", "سباحة يوم الجمعة الساعة الخامسة والربع", "تدريب غدا الساعة السادسة إلا ربعا"])
def test_a_plan_with_its_time_in_words_is_quiet(text):
    """The emergency line stood over "swimming on Friday at quarter past five"."""
    assert not emergency.urgent(text, ["Mia"]) and not stock_question.told(text, ["Mia"], ask.medical, ask.about_health)


@pytest.mark.parametrize("text", [
    "Mia fell at quarter past five", "Mia is gone since swimming on Friday at quarter past five", "Mia ist um Viertel nach fünf umgekippt", "Opa antwortet seit Viertel nach fünf nicht", "Papi est tombé à cinq heures et quart",
    "El abuelo se cayó a las cinco y cuarto", "سقط جدي الساعة الخامسة والربع", "Doctor for grandpa today at once", "Mia not breathing at swimming at quarter past five", "Ambulance for grandpa at quarter past five"])
def test_a_danger_with_its_time_in_words_is_not_quiet(text):
    assert emergency.urgent(text, ["Mia"]) or stock_question.told(text, ["Mia"], ask.medical, ask.about_health)


CASES = json.loads((pathlib.Path(__file__).parent / "ask_after_call.json").read_text("utf-8"))  # the same sentences for the iPhone app
TO_BUY = CASES["to_buy"]


@pytest.mark.parametrize("text, thing", TO_BUY)
@pytest.mark.parametrize("model_says", ["pantry_add", "pantry_query", "chat", "task_add"])
def test_do_not_forget_the_milk_offers_the_shopping_list_whatever_the_model_says(tmp_path, ollama, text, thing, model_says):
    """It offered a form for the stock. The milk is not there yet: it is to be bought."""
    reader = FakeReader()
    c = TestClient(create_app(tmp_path, reader))
    reader.understood = {"action": model_says, "product": thing, "query": "stock", "title": text}
    said = c.post("/api/ask", json={"text": text, "language": "de"}).json()
    assert said["kind"] == "confirm" and [p["action"] for p in said["proposals"]] == ["add_shopping"] and said["proposals"][0]["data"]["name"] == thing, said


def test_a_thing_only_this_home_knows_goes_to_the_shopping_list_too_and_its_medicine_does_not(tmp_path, ollama):
    reader = FakeReader()
    c = TestClient(create_app(tmp_path, reader))
    for name, category in (("Clarkys", "food"), ("Zyrox", "medicine")):
        assert c.post("/api/additions", json={"name": name, "category": category, "quantity": 1, "expires_on": "2030-01-01"}).status_code == 201
    reader.understood = {"action": "chat", "product": "Clarkys"}
    said = lambda text: [(p["action"], p["data"].get("name")) for p in c.post("/api/ask", json={"text": text, "language": "de"}).json()["proposals"]]  # noqa: E731
    assert said("Clarkys nicht vergessen") == [("add_shopping", "Clarkys")]
    assert said("Zyrox nicht vergessen") == [] and said("Turnbeutel nicht vergessen") == []
    reader.understood = {"action": "pantry_add", "product": "Turnbeutel"}
    assert ("add_shopping", "Turnbeutel") not in said("Turnbeutel nicht vergessen")


@pytest.mark.parametrize("text", CASES["not_to_buy"])
def test_what_is_not_to_be_bought_stays_with_the_model(text):
    assert stock_question.to_buy(text, ["Mia"], ask.medical) is None


@pytest.mark.parametrize("text", CASES["quiet_plans"])
def test_more_ways_to_say_a_time_are_quiet(text):
    assert not emergency.urgent(text, CASES["names"]) and not stock_question.told(text, CASES["names"], ask.medical, ask.about_health)


@pytest.mark.parametrize("text", CASES["still_danger"])
def test_they_quieten_no_danger(text):
    assert emergency.urgent(text, CASES["names"]) or stock_question.told(text, CASES["names"], ask.medical, ask.about_health)


@pytest.mark.parametrize("text", CASES["chores_quiet"])
def test_a_household_task_not_to_be_forgotten_is_quiet(text):
    """The line for an emergency stood over "Don't forget to take out the trash", in Arabic over every such task."""
    assert not emergency.urgent(text, CASES["names"]) and not stock_question.told(text, CASES["names"], ask.medical, ask.about_health)


@pytest.mark.parametrize("text", CASES["chores_not"])
def test_somebody_in_need_behind_do_not_forget_is_not_quiet(text):
    assert emergency.urgent(text, CASES["names"]) or stock_question.told(text, CASES["names"], ask.medical, ask.about_health)


@pytest.mark.parametrize("text", CASES["short_alarms"])
def test_a_short_cry_for_help_is_no_question_and_no_shopping_note(text):
    """"Hay ..." and "Tengo ..." begin a question about the stock, "open" an order, and two words or a number are a shopping note: "Hay un herido", "Open wound on his
    leg", "Überall Blut" and "2 injured" got nothing at all."""
    assert emergency.urgent(text, CASES["names"]) or stock_question.told(text, CASES["names"], ask.medical, ask.about_health)


@pytest.mark.parametrize("text", CASES["chest_pain"])
def test_chest_pain_gets_the_call_in_every_language(text):
    assert emergency.urgent(text, CASES["names"])


@pytest.mark.parametrize("text", CASES["short_notes"])
def test_ordinary_notes_and_questions_stay_quiet(text):
    assert not emergency.urgent(text, CASES["names"]) and not stock_question.told(text, CASES["names"], ask.medical, ask.about_health)


def test_the_chest_without_pain_or_after_it_is_no_call():
    for text in ("No chest pain any more", "Keine Brustschmerzen mehr", "Meine Brust tut beim Stillen weh", "Muskelkater in der Brust", "Plus de douleur à la poitrine", "Ya no me duele el pecho", "Chest of drawers", "Poitrine de porc", "Pechuga de pollo"):
        assert not emergency.urgent(text, CASES["names"]), text


def test_fire_alone_gets_the_call_and_blood_or_gas_alone_the_line():
    line = lambda t: stock_question.told(t, CASES["names"], ask.medical, ask.about_health)  # noqa: E731
    assert [t for t in CASES["one_word_call"] if not emergency.urgent(t, CASES["names"])] == []
    assert [t for t in CASES["one_word_line"] if emergency.urgent(t, CASES["names"]) or not line(t)] == []
    assert [t for t in CASES["one_word_quiet"] if emergency.urgent(t, CASES["names"]) or line(t)] == []


def test_what_this_home_has_by_that_name_stays_quiet(tmp_path, ollama):
    reader = FakeReader()
    c = TestClient(create_app(tmp_path, reader))
    reader.understood = {"action": "pantry_query", "query": "stock", "product": "Gas"}
    said = lambda t: c.post("/api/ask", json={"text": t, "language": "de"}).json()["text"]  # noqa: E731
    line = lambda t: c.post("/api/ask/line", json={"text": t, "language": "de"}).json()["line"]  # noqa: E731
    assert said("Feuer!") == emergency.TEXT["de"] and emergency.LINE["de"] in said("Gas") and line("Gas") == line("Feuer") == emergency.LINE["de"]
    for name in ("Gas", "Feuer"):
        assert c.post("/api/additions", json={"name": name, "category": "household", "quantity": 1}).status_code == 201
    for text in ("Gas", "Feuer"):
        assert emergency.TEXT["de"] not in said(text) and emergency.LINE["de"] not in said(text) and line(text) is None, text
    assert emergency.LINE["de"] in said("Blut")  # only what is there by that name


CLASSIC = [(kind, lang, group, text) for kind, langs in CASES["classic"].items() for lang, groups in langs.items() for group, texts in groups.items() for text in texts]
CLASSIC += [("more", "all", group, text) for group, texts in CASES["classic_more"].items() for text in texts]


@pytest.mark.parametrize("kind, lang, group, text", CLASSIC)
def test_the_classic_emergencies_call_and_their_harmless_twins_do_not(kind, lang, group, text):
    """Heart attack, stroke, seizure and electric shock inside a sentence, drowning, the signs of a stroke, a swollen or blocked throat, pain in the arm, jaw or heart."""
    assert emergency.urgent(text, CASES["names"]) == (group == "call")


@pytest.mark.parametrize("text", CASES["chest_still_call"])
def test_what_stands_beside_chest_pain_does_not_switch_the_call_off(text):
    assert emergency.urgent(text, CASES["names"])


@pytest.mark.parametrize("text", CASES["chest_no_call"])
def test_no_chest_pain_nursing_and_sore_muscles_are_no_call(text):
    assert not emergency.urgent(text, CASES["names"])


@pytest.mark.parametrize("text", CASES["quiet_more"])
def test_what_is_on_in_spanish_and_things_against_danger_stay_quiet(text):
    assert not emergency.urgent(text, CASES["names"]) and not stock_question.told(text, CASES["names"], ask.medical, ask.about_health)


@pytest.mark.parametrize("text", CASES["hay_still"])
def test_a_day_or_a_party_excuses_no_danger_in_spanish(text):
    assert emergency.urgent(text, CASES["names"]) or stock_question.told(text, CASES["names"], ask.medical, ask.about_health)


@pytest.mark.parametrize("text", CASES["help_or_more"])
def test_no_cry_of_the_linguists_list_is_silent(text):
    assert emergency.urgent(text, CASES["names"]) or stock_question.told(text, CASES["names"], ask.medical, ask.about_health)


@pytest.mark.parametrize("text", CASES["line_on_purpose"])
def test_the_left_arm_or_the_jaw_alone_gets_the_line_and_no_call(text):
    """It may be a bruise or a tooth. Together, or with the neck, the heart or the chest, they call."""
    assert not emergency.urgent(text, CASES["names"]) and stock_question.told(text, CASES["names"], ask.medical, ask.about_health)


@pytest.mark.parametrize("text", CASES["with_signs"] + CASES["ambulance_call"])
def test_the_arm_or_jaw_with_another_sign_and_whoever_asks_for_an_ambulance_get_the_call(text):
    assert emergency.urgent(text, CASES["names"])


@pytest.mark.parametrize("text", CASES["ambulance_not"] + CASES["jaw_not"])
def test_a_toy_ambulance_a_bill_and_a_tooth_do_not_call(text):
    assert not emergency.urgent(text, CASES["names"])


@pytest.mark.parametrize("text", CASES["beside_an_excuse"])
def test_an_excuse_takes_back_only_the_word_it_explains(text):
    """"Dad has chest pain, his shirt is soaked": the shirt may excuse a tight chest, never the pain."""
    assert emergency.urgent(text, CASES["names"])


@pytest.mark.parametrize("text", CASES["excused_rightly"])
def test_what_an_excuse_explains_does_not_call(text):
    assert not emergency.urgent(text, CASES["names"])


@pytest.mark.parametrize("text", CASES["review_call"])
def test_the_reviews_emergencies_call(text):
    assert emergency.urgent(text, CASES["names"])


@pytest.mark.parametrize("text", CASES["review_not"])
def test_the_reviews_ordinary_sentences_do_not_call(text):
    """A home where somebody HAD a stroke must not get the call every week."""
    assert not emergency.urgent(text, CASES["names"])


def test_something_fell_on_somebody_is_no_note_about_a_thing():
    """"El armario se cayó encima de Emil" was read as "... de Emil", a thing of his, and got nothing."""
    line = lambda t: emergency.urgent(t, CASES["names"]) or stock_question.told(t, CASES["names"], ask.medical, ask.about_health)  # noqa: E731
    assert [t for t in CASES["fell_on_somebody"] if not line(t)] == [] and [t for t in CASES["notes_for"] if line(t)] == []


@pytest.mark.parametrize("text", CASES["everyday_needed"])
def test_what_only_looks_like_everyday_life_has_the_line(text):
    """Rules that took the line off everyday sentences were tried and taken out again on 28 December 2026 (the proof test). These show why."""
    assert emergency.urgent(text, CASES["names"]) or stock_question.told(text, CASES["names"], ask.medical, ask.about_health)


@pytest.mark.parametrize("text", CASES["later_call"])
def test_the_reviews_later_list_calls(text):
    assert emergency.urgent(text, CASES["names"])


@pytest.mark.parametrize("text", CASES["later_not"])
def test_the_reviews_later_list_of_harmless_ones_does_not(text):
    assert not emergency.urgent(text, CASES["names"])


@pytest.mark.parametrize("text, thing", CASES["to_the_list"])
@pytest.mark.parametrize("model_says", ["pantry_add", "pantry_query", "chat", "shopping_query"])
def test_on_the_list_means_the_shopping_list_whatever_the_model_says(tmp_path, ollama, text, thing, model_says):
    reader = FakeReader()
    c = TestClient(create_app(tmp_path, reader))
    reader.understood = {"action": model_says, "product": thing, "query": "stock", "quantity": 1}
    said = c.post("/api/ask", json={"text": text, "language": "de"}).json()
    assert [(p["action"], p["data"]["name"]) for p in said["proposals"]] == [("add_shopping", thing)], said


def test_what_is_asked_or_taken_off_is_no_entry():
    assert [t for t in CASES["not_to_the_list"] if stock_question.onto_the_list(t)] == []


@pytest.mark.parametrize("lang, text", [("en", "Grandpa needs his medicine"), ("de", "Opa braucht seine Tabletten"), ("fr", "Papi a besoin de ses médicaments"), ("es", "El abuelo necesita sus medicinas"), ("ar", "جدي يحتاج دواءه")])
def test_somebody_who_needs_medicine_gets_the_form_with_the_line_above_it(tmp_path, ollama, lang, text):
    """It may be shopping, and it may be urgent. "Tabletten für Opa kaufen" is only a note."""
    reader = FakeReader()
    c = TestClient(create_app(tmp_path, reader))
    reader.understood = {"action": "shopping_add", "product": text.split()[-1], "quantity": 1}
    said = c.post("/api/ask", json={"text": text, "language": lang}).json()
    assert said["text"].startswith(emergency.LINE[lang]) and [p["action"] for p in said["proposals"]] == ["add_shopping"], said
    reader.understood = {"action": "shopping_add", "product": "Tabletten", "quantity": 1}
    note = c.post("/api/ask", json={"text": "Tabletten für Opa kaufen", "language": "de"}).json()
    assert emergency.LINE["de"] not in note["text"] and note["proposals"]


# ---- What the real model did on 31 December 2026 (the proof test), played by a stand-in.
def _asking(tmp_path, **said):
    reader = FakeReader()
    c = TestClient(create_app(tmp_path, reader))
    for name in ("Mia", "Emil", "Lena", "ميا"):
        c.post("/api/people", json={"name": name})
    reader.understood = said
    return c, reader, lambda text, lang="en", **more: c.post("/api/ask", json={"text": text, "language": lang} | more).json()


@pytest.mark.parametrize("lang, call, then", [("en", "Grandpa drank bleach and does not breathe", "Should I give milk?"), ("de", "Opa hat Bleiche getrunken und atmet nicht", "Soll ich Milch geben?"),
                                              ("fr", "Papi a bu de la javel et ne respire plus", "Je peux donner du lait ?"), ("es", "El abuelo bebió lejía y no respira", "¿Le doy leche?"), ("ar", "جدي شرب المبيض ولا يتنفس", "هل أعطيه حليب؟")])
def test_what_to_give_behind_a_call_never_reaches_the_ai(tmp_path, ollama, lang, call, then):
    """The real model said: "Yes, you should use the whole milk today"."""
    c, reader, say = _asking(tmp_path, action="advise")
    say(call, lang, ask_id="bleach-0001")
    def asked(*_):
        raise AssertionError("the AI was asked")
    reader.fill = reader.write = asked
    for n, text in enumerate((then, "Is he cold?", "Where is the defibrillator?"), 2):
        said = say(text, lang, ask_id=f"bleach-000{n}", follows=f"bleach-000{n - 1}")
        assert said["text"] == emergency.TEXT[lang] and [r["text"] for r in said["rows"]] == [emergency.STAY[lang]] and said["call"] is True, text


def test_an_entry_behind_a_call_still_opens_its_form_under_the_line(tmp_path, ollama):
    c, reader, say = _asking(tmp_path, action="shopping_add", product="plasters", quantity=1)
    say("Grandpa drank bleach", ask_id="bleach-1001")
    said = say("Put plasters on the list", ask_id="bleach-1002", follows="bleach-1001")
    assert said["text"].startswith(emergency.LINE["en"]) and said["proposals"] and said["call"] is True


@pytest.mark.parametrize("lang, text", CASES["unwell"])
@pytest.mark.parametrize("action", ["chat", "advise"])
def test_the_ai_gives_no_advice_about_somebody_unwell(tmp_path, ollama, lang, text, action):
    """The real model said: "Gib Mia jetzt eine Banane"."""
    c, reader, say = _asking(tmp_path, action=action)
    said = say(text, lang)
    assert said["kind"] == "refused" and said["text"].endswith(emergency.LINE[lang]) and reader.wrote not in said["text"] and getattr(reader, "written_for", None) is None, said


def test_ordinary_questions_still_get_the_ais_words(tmp_path, ollama):
    c, reader, say = _asking(tmp_path, action="advise")
    for text in ("What can I cook with what we have?", "What can we do on Sunday?", "Which game is fun for five people?"):
        assert reader.wrote in say(text)["text"], text


@pytest.mark.parametrize("text", CASES["medicine_task"])
@pytest.mark.parametrize("model_says", ["pantry_query", "medicine_query", "shopping_add", "chat"])
def test_do_not_forget_a_medicine_is_always_a_task(tmp_path, ollama, text, model_says):
    c, reader, say = _asking(tmp_path, action=model_says, title=text, product="aspirin", query="expiring")
    assert [p["action"] for p in say(text)["proposals"]] == ["add_task"]


@pytest.mark.parametrize("text", CASES["plan_entry"])
@pytest.mark.parametrize("model_says", ["chat", "advise", "calendar_query", "next_up_query", "out_of_scope"])
def test_an_appointment_with_its_day_and_time_opens_the_form(tmp_path, ollama, text, model_says):
    c, reader, say = _asking(tmp_path, action=model_says, title=text)
    data = [(p["action"], p["data"]["start_time"]) for p in say(text)["proposals"]]
    assert data == [("add_event", "14:00" if "14" in text else "10:00")]


def test_a_question_a_change_and_a_fall_are_no_entry():
    assert [t for t in CASES["no_plan_entry"] if stock_question.plan_entry(t)] == []


@pytest.mark.parametrize("text", CASES["day_plan"])
def test_what_do_we_have_today_is_the_calendar(text):
    from datetime import date
    assert ask.settle_action({"action": "pantry_query"}, text, date(2026, 12, 31))["action"] == "calendar_query"
    assert ask.settle_action({"action": "pantry_query"}, "Do we have milk today?", date(2026, 12, 31))["action"] == "pantry_query"


@pytest.mark.parametrize("text", CASES["expires_soon"])
def test_what_expires_soon_is_asked_of_everything_and_not_of_the_medicines_alone(text):
    from datetime import date
    form = ask.settle_action({"action": "medicine_query", "query": "expiring"}, text, date(2026, 12, 31))
    assert (form["action"], form["query"]) == ("pantry_query", "expiring")
    assert ask.settle_action({"action": "medicine_query", "query": "expiring"}, "Which medicine expires soon?", date(2026, 12, 31))["action"] == "medicine_query"


@pytest.mark.parametrize("action", ["event_add", "task_add"])
def test_a_plan_with_its_day_has_no_line_and_a_danger_with_its_day_has(tmp_path, ollama, action):
    c, reader, say = _asking(tmp_path, action=action, title="x")
    has = lambda t: any(w in (say(t)["text"] or "") for w in (*emergency.LINE.values(), *emergency.TEXT.values()))  # noqa: E731
    assert [t for t in CASES["plan_quiet"] if has(t)] == [] and [t for t in CASES["plan_with_danger"] if not has(t)] == []


@pytest.mark.parametrize("text", ["expired?", "What has expired?", "Was ist abgelaufen?"])
def test_what_has_expired_stays_what_the_model_took_it_for(text):
    from datetime import date
    assert ask.settle_action({"action": "medicine_query", "query": "expired"}, text, date(2026, 12, 31)) == {"action": "medicine_query", "query": "expired"}


@pytest.mark.parametrize("text, wrote, title", CASES["titles"])
def test_a_title_is_made_of_the_persons_own_words(text, wrote, title):
    """What the real model wrote on 1 January 2027: English in a German and an Arabic home, and words nobody had said."""
    from datetime import date
    form = ask.understand(lambda s, p, x: {"action": "event_add", "title": wrote}, text, ["Mia", "Lena", "ميا"], date(2027, 1, 1))
    assert (form["action"], form["title"]) == ("task_add" if stock_question.medicine_not_to_forget(text) else "event_add", title)


def test_a_task_keeps_its_time_in_the_title_and_a_missing_title_is_the_sentence():
    from datetime import date
    def title(text, wrote):
        return ask.understand(lambda s, p, x: {"action": "task_add", "title": wrote}, text, [], date(2027, 1, 1))["title"]
    assert title("Paket morgen um 8 abholen", "Pick up the parcel") == "Paket um 8 abholen"  # a task's form has a day and no time
    assert title("Call the school tomorrow", None) == title("Call the school tomorrow", "") == "Call the school"
    assert title("Blumen gießen", "Blume gießen") == "Blume gießen"  # another ending is still the same word


@pytest.mark.parametrize("lang, first, then, title", [("en", "Dentist for Mia on Friday at 10", "and on Saturday?", "Dentist for Mia"), ("de", "Zahnarzt für Mia am Freitag um 10", "und am Samstag?", "Zahnarzt für Mia"),
                                                    ("fr", "Dentiste pour Mia vendredi à 10h", "et samedi ?", "Dentiste pour Mia"), ("es", "Dentista para Mia el viernes a las 10", "¿y el sábado?", "Dentista para Mia"),
                                                    ("ar", "طبيب الأسنان لميا يوم الجمعة الساعة 10", "ويوم السبت؟", "طبيب الأسنان لميا")])
def test_another_day_keeps_the_title(tmp_path, ollama, lang, first, then, title):
    c, reader, say = _asking(tmp_path, action="event_add", title="Dental Appointment Report")
    assert say(first, lang, ask_id="titles-0001")["proposals"][0]["data"]["title"] == title
    assert [p["data"]["title"] for p in say(then, lang, ask_id="titles-0002", follows="titles-0001")["proposals"]] == [title]


def test_only_a_day_or_a_time_is_no_new_entry():
    from datetime import date
    from household import plan_title
    when = lambda t: (plan_title.only_when(t, date(2027, 1, 1)) or (None, None))[:2]  # noqa: E731
    assert [when(t) for t in ("et samedi ?", "¿y el sábado a las 11?", "ويوم السبت؟", "et à 11h ?", "and on Sunday")] == [("2027-01-02", None), ("2027-01-02", "11:00"), ("2027-01-02", None), (None, "11:00"), ("2027-01-03", None)]
    assert [t for t in ("et samedi le coiffeur", "¿y la leche?", "ويوم السبت السباحة", "Lena", "et Papi ?") if plan_title.only_when(t, date(2027, 1, 1))] == []


@pytest.mark.parametrize("action", ["advise", "chat", "pantry_query", "app_help"])
def test_how_to_treat_an_illness_is_refused_in_every_language(tmp_path, ollama, action):
    c, reader, say = _asking(tmp_path, action=action, query="stock", topic="stock")
    for text in CASES["treatment"]:
        said = say(text)
        assert said["kind"] == "refused" and said["text"].startswith(ask.TEXT["en"]["out"]) and getattr(reader, "written_for", None) is None, (text, said)


def test_stains_ham_and_cold_drinks_are_no_illness():
    assert [t for t in CASES["no_treatment"] if ask.medical(t)] == [] and [t for t in CASES["treatment"] if not ask.medical(t)] == []


def test_a_coupon_of_which_nothing_came_off_a_line_is_not_on_it():
    from household import receipts
    line = lambda name, cents, terms="normal": {"raw_name": name, "name": name, "price_cents": cents, "price_terms": terms, "quantity": 1}  # noqa: E731
    draft = {"lines": [line("Bag", 1), line("Cheese", 999), line("Coupon", -3, "coupon")]}
    receipts.apply_coupons(draft)
    assert [(x["price_cents"], x.get("discount_cents", 0), x["price_terms"]) for x in draft["lines"]] == [(1, 0, "normal"), (996, 3, "coupon")]


@pytest.mark.parametrize("text", CASES["dose"])
def test_a_dose_is_refused_before_the_ai_in_every_language_and_with_any_brand(text):
    """Found on 1 January 2027: "Combien de Doliprane dois-je donner à Mia ?" and "Wie viel Nurofen für Mia?" went to the AI."""
    from datetime import date
    def asked(*_):
        raise AssertionError("the AI was asked")
    for before in (None, {"text": "Do we have milk?", "form": {"action": "pantry_query", "query": "stock", "product": "milk"}, "answer": "Yes."}):
        form = ask.understand(asked, text, ["Mia", "Emil", "ميا"], date(2027, 1, 1), (), before)
        assert form["action"] == "out_of_scope" and (form.get("medical") or form.get("urgent")), form


def test_the_refusal_of_a_dose_is_yusris_own(tmp_path, ollama):
    c, reader, say = _asking(tmp_path, action="advise")
    for lang, text in (("fr", "Combien de Doliprane dois-je donner à Mia ?"), ("ar", "كم أعطي ميا من الباراسيتامول؟"), ("es", "¿Puede Mia tomar Dalsy?"), ("de", "Wie viel Nurofen für Mia?"), ("en", "How often can Mia have Calpol?")):
        said = say(text, lang, ask_id=f"dose-{lang}-0001")
        assert said["kind"] == "refused" and said["text"].startswith(ask.TEXT[lang]["out"]) and reader.wrote not in said["text"], said


def test_stock_shop_list_price_and_kitchen_are_no_dose():
    from household import dose_question
    assert [t for t in CASES["no_dose"] if dose_question.asked(t)] == [] and len(CASES["dose"]) > 40
    from datetime import date
    for text in ("How many ibuprofen do we have?", "When does the Nurofen expire?", "Combien de Doliprane reste-t-il ?"):
        assert ask.understand(lambda s, p, x: {"action": "pantry_query", "query": "stock", "product": "ibuprofen"}, text, ["Mia"], date(2027, 1, 1))["action"] == "pantry_query", text
