# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The home's country (HH-DATA-08, HH-REC-13): one choice in Household that sets the currency and the language receipts
are read in, with their date order. A home that never chose one reads receipts as it always did."""
import pytest
from shared import *  # noqa: F403

from household import ask, receipts


class Counting(Translating):
    """Notes every batch of names the scan asked to translate."""
    asked: list

    def translate(self, names):
        self.asked = getattr(self, "asked", []) + [list(names)]
        return super().translate(names)


def setting(c):
    return c.get("/api/settings/currency").json()


def test_a_home_that_never_chose_stays_as_it_was(client):
    c, _ = client
    assert setting(c)["country"] == "DE"  # a € home has always read German receipts
    c.put("/api/settings/currency", json={"code": "SEK"})
    assert setting(c)["country"] == "other"  # any other currency: another country, receipts read as printed
    countries = {x["code"]: x for x in setting(c)["countries"]}
    assert countries["GB"] == {"code": "GB", "currency": "GBP", "language": "en", "en": "United Kingdom", "de": "Vereinigtes Königreich"}


def test_the_country_sets_the_currency_too(client):
    c, _ = client
    r = c.put("/api/settings/country", json={"code": "GB"}).json()
    assert (r["country"], r["code"]) == ("GB", "GBP")
    r = c.put("/api/settings/country", json={"code": "other", "currency": "SEK"}).json()
    assert (r["country"], r["code"]) == ("other", "SEK")
    r = c.put("/api/settings/country", json={"code": "CH"}).json()
    assert (r["country"], r["code"]) == ("CH", "CHF")
    assert c.put("/api/settings/country", json={"code": "XX"}).status_code == 422
    assert c.put("/api/settings/country", json={"code": "other", "currency": "XXX"}).status_code == 422


def test_once_prices_are_saved_only_the_same_currency_fits(client):
    c, _ = client
    confirm(c, scan(c))
    assert setting(c)["fixed"] is True
    assert c.put("/api/settings/country", json={"code": "GB"}).status_code == 409  # would relabel saved € as £
    assert setting(c)["code"] == "EUR" and setting(c)["country"] == "DE"
    assert c.put("/api/settings/country", json={"code": "AT"}).json()["country"] == "AT"  # also €
    assert c.put("/api/settings/country", json={"code": "IE"}).json()["code"] == "EUR"
    assert c.put("/api/settings/country", json={"code": "other"}).json()["code"] == "EUR"  # keeps the home's currency
    assert c.put("/api/settings/country", json={"code": "other", "currency": "USD"}).status_code == 409


def test_a_currency_chosen_alone_no_longer_keeps_a_country_that_doesnt_fit(client):
    c, _ = client
    c.put("/api/settings/country", json={"code": "GB"})
    c.put("/api/settings/currency", json={"code": "EUR"})
    assert setting(c)["country"] == "DE"


def test_the_reader_gets_the_country_and_dates_follow_it(tmp_path):
    reader = Counting()
    c = TestClient(create_app(tmp_path, reader))
    reader.answer = reader.answer | {"date": "07/11/2026"}
    assert scan(c)["date"] == "2026-11-07"  # a € home is Germany, where the day comes first
    c.put("/api/settings/country", json={"code": "other", "currency": "SEK"})
    assert scan(c)["date"] == "2026-07-11"  # another country: as before, month first
    assert reader.country == {"code": "other", "language": None, "day_first": False, "exponent": 2}
    c.put("/api/settings/country", json={"code": "GB"})
    assert scan(c)["date"] == "2026-11-07"  # a British till writes the day first
    assert reader.country == {"code": "GB", "language": "en", "day_first": True, "exponent": 2}
    c.put("/api/settings/country", json={"code": "US"})
    assert scan(c)["date"] == "2026-07-11" and reader.country["day_first"] is False
    c.put("/api/settings/country", json={"code": "DE"})
    d = scan(c)
    assert d["date"] == "2026-11-07" and d["currency"] == "EUR" and reader.country["language"] == "de"


def test_german_receipts_stay_german_for_an_english_reader(tmp_path):
    """Hadi, 10 Dec 2026: a German receipt is checked in German whatever the reader's language, with no translation
    while reading; the English box is filled on the check screen (tests/test_receipts.py)."""
    reader = Counting()
    reader.answer = {"store": "REWE", "date": "14.10.2026", "total": "1,29", "items": [{"name": "Milch", "price": "1,29"}]}
    c = TestClient(create_app(tmp_path, reader))
    for language in ("en", "de"):
        assert c.post("/api/scan", files=PHOTO, data={"language": language}).json()["lines"][0]["name"] == "Milch"
    assert getattr(reader, "asked", []) == []


def test_english_receipts_stay_english_for_a_german_reader(tmp_path):
    reader = Counting()
    reader.answer = {"store": "Tesco", "date": "14/10/2026", "total": "1.29", "items": [{"name": "water", "price": "1.29"}]}
    c = TestClient(create_app(tmp_path, reader))
    c.put("/api/settings/country", json={"code": "GB"})
    d = c.post("/api/scan", files=PHOTO, data={"language": "de"}).json()
    assert d["lines"][0]["name"] == "water" and d["lines"][0]["raw_name"] == "water" and d["currency"] == "GBP"
    assert d["date"] == "2026-10-14" and getattr(reader, "asked", []) == []
    c.post("/api/scan/translate", json={"name": "water", "to": "de"})  # the check screen's second box
    assert reader.asked == [["water"]]


def test_the_german_sorting_prompt_is_the_measured_one():
    old = ("Sort these product lines from a German shopping receipt. For each line give its number and a category.\n"
           "food: things to eat.")
    assert receipts.sort_prompt("de").startswith(old)
    assert receipts.sort_prompt("en").startswith("Sort these product lines from an English shopping receipt. For each")
    assert receipts.sort_prompt(None).startswith("Sort these product lines from a shopping receipt. For each")


@pytest.mark.parametrize("printed,day_first,iso", [
    ("07/11/2026", True, "2026-11-07"), ("07/11/2026", False, "2026-07-11"), ("25/11/2026", False, "2026-11-25"),
    ("11/25/2026", True, "2026-11-25"), ("07/11/26", True, "2026-11-07"), ("31/31/2026", True, None)])
def test_slashed_dates_follow_the_country(printed, day_first, iso):
    assert receipts.iso_date(printed, day_first) == iso


def test_only_an_admin_changes_the_country(tmp_path):
    app = create_app(tmp_path, FakeReader())
    admin, member = TestClient(app), TestClient(app)
    first = admin.post("/api/people", json={"name": "Alex"}).json()["id"]
    second = admin.post("/api/people", json={"name": "Robin"}).json()["id"]
    admin.post(f"/api/people/{first}/pin", json={"pin": "2468", "by": first})
    admin.post("/api/session", json={"person_id": first, "pin": "2468"})
    member.post("/api/session", json={"person_id": second})
    assert member.put("/api/settings/country", json={"code": "GB"}).status_code == 403
    assert admin.put("/api/settings/country", json={"code": "AT"}).status_code == 200
    assert member.get("/api/settings/currency").json()["country"] == "AT"  # everyone sees it, on My profile


COUNTRY_QUESTIONS = [("en", "Which country is our home set to?", {"action": "chat"}, ["Germany", "German", "€"]),
                     ("en", "In which language are receipts read?", {"action": "app_help", "topic": "receipts"}, ["German"]),
                     ("en", "What currency do we use?", {"action": "report"}, ["€"]),
                     ("de", "Welches Land ist eingestellt?", {"action": "chat"}, ["Deutschland", "Deutsch", "€"]),
                     ("de", "In welcher Sprache werden Kassenbons gelesen?", {"action": "app_help", "topic": "receipts"}, ["Deutsch"]),
                     ("de", "Welche Währung haben wir?", {"action": "pantry_query", "query": "stock"}, ["€"])]


@pytest.mark.parametrize("lang,text,pick,shown", COUNTRY_QUESTIONS)
def test_yusri_says_the_homes_country(asked, lang, text, pick, shown):
    c, reader, _ = asked
    r = asks(c, reader, text, language=lang, **pick)
    assert r["kind"] == "answer" and all(s in r["text"] for s in shown), (text, r)


def test_another_country_is_said_too(asked):
    c, reader, _ = asked
    c.put("/api/settings/country", json={"code": "other", "currency": "SEK"})
    r = asks(c, reader, "Welches Land ist eingestellt?", language="de", action="chat")
    assert "anderes Land" in r["text"] and "kr" in r["text"]
    c.put("/api/settings/country", json={"code": "GB"})
    r = asks(c, reader, "Which country is set?", action="chat")
    assert "United Kingdom" in r["text"] and "English" in r["text"] and "£" in r["text"]


def test_how_to_change_it_is_the_guide_even_when_the_model_chats():
    text = "Wie kann ich das Land ändern?"  # the real model chatted "there's no such setting" (2026-11-29)
    assert ask.settle_help(ask.settle_action({"action": "chat"}, text, date.today()), text) == {"action": "app_help", "topic": "settings"}


def test_how_to_change_it_stays_the_guide():
    form = ask.settle_action({"action": "app_help", "topic": "settings"}, "How do I change the country?", date.today())
    assert form["action"] == "app_help"
    form = ask.settle_action({"action": "app_help", "topic": "settings"}, "Wie kann ich die Währung ändern?", date.today())
    assert form["action"] == "app_help"


def test_the_picker_offers_every_country_the_server_knows(client):
    """Hadi, 11 December 2026: the page offered Germany alone from 0.1.127 while the server always answered with all
    seven, so a family anywhere else could not say where they shop. The card must take the server's list as it comes,
    never a code of its own."""
    import re

    c, _ = client
    card = re.search(r"^(?:export )?function countryCard\(.*?^\}$", page_js(), re.M | re.S)[0]
    assert "home.countries || []" in card, "the card no longer takes the server's list"
    assert not re.search(r'=== *"[A-Z]{2}"', card), f"the card picks a country by code again: {card}"
    served = [x["code"] for x in c.get("/api/settings/currency").json()["countries"]]
    assert len(served) >= 7 and "DE" in served and "GB" in served
    # Once a price is saved the currency is fixed and the server refuses the rest (409), so the card hides them
    # rather than offering a choice that cannot be made. Both user guides promise exactly this.
    assert 'home.fixed ? all.filter((x) => x.currency === home.code || x.code === home.country) : all' in card


def test_the_country_sets_the_main_language_and_the_second_is_chosen(client):
    """Hadi, 19 Dec 2026: the country decides the main language (Another country: English); the second language is any
    other shipped language. English is not special any more. A language Yusri doesn't ship is refused."""
    c, _ = client
    assert (setting(c)["main_language"], setting(c)["second_language"], setting(c)["languages"]) == ("de", "en", ["en", "de", "fr", "es", "ar"])
    r = c.put("/api/settings/country", json={"code": "FR", "second_language": "de"}).json()
    assert (r["country"], r["code"], r["main_language"], r["second_language"]) == ("FR", "EUR", "fr", "de")
    r = c.put("/api/settings/country", json={"code": "ES"}).json()
    assert (r["main_language"], r["second_language"]) == ("es", "de")  # left out: the second stays
    assert c.put("/api/settings/country", json={"code": "ES", "second_language": "tr"}).status_code == 422
    r = c.put("/api/settings/country", json={"code": "other", "currency": "SEK"}).json()
    assert (r["main_language"], r["second_language"]) == ("en", "de")  # another country: English is main, German stays second


def test_the_two_stored_name_slots_follow_the_language():
    from household.details import priced, slot
    assert [slot(x) for x in ("en", "de", "fr", "es")] == ["en", "de", "de", "de"]
    assert priced(1234, "EUR", "fr") == "12,34 €" and priced(1234, "EUR", "en") == "12.34 €"
