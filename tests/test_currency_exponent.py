# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Money has an exponent (Hadi, 13 Dec 2026): 0 decimals for yen, 2 for euro, 3 for the Kuwaiti dinar. Every stored
`*_cents` amount is a whole number of the currency's smallest unit, so nothing is lost and nothing is rounded."""

from shared import *  # noqa: F403

from household import receipts
from household.details import CURRENCIES, exponent_of, minor, minor_sql, priced


def test_every_currency_says_its_exponent_and_the_old_ones_come_first():
    assert len(CURRENCIES) > 140 and all(v[2] in (0, 2, 3) for v in CURRENCIES.values())
    assert list(CURRENCIES)[:14] == "EUR USD GBP CHF CAD AUD SEK NOK DKK PLN CZK TRY AED SAR".split()
    assert (exponent_of("EUR"), exponent_of("JPY"), exponent_of("KRW"), exponent_of("KWD"), exponent_of("BHD"), exponent_of("OMR")) == (2, 0, 0, 3, 3, 3)
    assert minor("JPY") == 1 and minor("EUR") == 100 and minor("KWD") == 1000 and exponent_of("???") == 2


def test_an_amount_is_written_with_the_currencys_own_decimals():
    assert priced(1234, "EUR", "en") == "12.34 €" and priced(1234, "EUR", "fr") == "12,34 €"
    assert priced(1500, "JPY", "en") == "¥1500" and priced(1250, "KWD", "de") == "1,250 KWD"
    assert priced(-5, "KWD", "en") == "-0.005 KWD"


def test_the_receipt_reader_parses_money_by_the_exponent():
    c = receipts.cents
    assert (c("1,29 B"), c("-1,00"), c("1.234,56"), c("12")) == (129, -100, 123456, 1200)  # euros as ever
    assert (c("1.234", 0), c("¥ 1,234", 0), c("1500", 0), c("-300", 0)) == (1234, 1234, 1500, -300)
    assert (c("1,250", 3), c("1.250 KD", 3), c("12,345", 3), c("1.234,567", 3)) == (1250, 1250, 12345, 1234567)
    draft = receipts.draft_from({"items": [{"name": "Reis", "price": "1.250"}], "total": "1.250"}, exponent=0)
    assert (draft["lines"][0]["price_cents"], draft["total_cents"]) == (1250, 1250)
    draft = receipts.draft_from({"items": [{"name": "Rice", "price": "1,250"}], "total": "1,250"}, exponent=3)
    assert (draft["lines"][0]["price_cents"], draft["total_cents"]) == (1250, 1250)


def test_the_settings_say_each_currencys_exponent_and_the_homes_own(client):
    c, _ = client
    r = c.get("/api/settings/currency").json()
    assert r["exponent"] == 2 and {x["code"]: x["exponent"] for x in r["choices"]}["JPY"] == 0
    r = c.put("/api/settings/country", json={"code": "other", "currency": "JPY"}).json()
    assert (r["code"], r["exponent"]) == ("JPY", 0)
    r = c.put("/api/settings/country", json={"code": "other", "currency": "KWD"}).json()
    assert (r["code"], r["exponent"]) == ("KWD", 3)
    assert c.put("/api/settings/country", json={"code": "other", "currency": "XXX"}).status_code == 422


def test_the_sync_answer_carries_the_currency_and_exponent(client):
    c, _ = client
    c.put("/api/settings/country", json={"code": "other", "currency": "KWD"})
    answer = c.post("/api/sync", json={"device": "phone-test-0001", "since": 0, "ops": []}).json()
    assert (answer["currency"], answer["exponent"]) == ("KWD", 3)


def test_a_csv_export_divides_each_row_by_its_own_currency():
    sql = minor_sql("v.currency")
    assert "WHEN 'JPY' THEN 1 " in sql and "WHEN 'KWD' THEN 1000" in sql and sql.endswith("ELSE 100 END")


def test_the_page_turns_money_to_and_from_smallest_units_by_the_exponent():
    import pathlib

    from household import server
    js = (pathlib.Path(server.__file__).parent / "web" / "core.js").read_text()
    assert "(cents / 10 ** exponent()).toFixed(exponent())" in js and "Math.round(n * 10 ** exponent())" in js
    assert 'exponent() === 0 ? plain.replace(' in js  # yen: a point or comma is only a thousands sign
