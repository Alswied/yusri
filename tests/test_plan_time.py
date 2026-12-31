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
