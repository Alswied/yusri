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
