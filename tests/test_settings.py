# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for settings, split from the old test_app.py (R3)."""
from shared import *  # noqa: F403


def test_warning_days_can_be_changed_per_category(client):
    c, _ = client
    add(c, days=10)
    assert c.get("/api/reminders").json() == []
    days = c.get("/api/settings/warning-days").json() | {"food": 14}
    assert c.put("/api/settings/warning-days", json=days).json()["food"] == 14
    assert len(c.get("/api/reminders").json()) == 1
    assert c.put("/api/settings/warning-days", json={"food": -1}).status_code == 422
    assert c.put("/api/settings/warning-days", json={"cars": 1}).status_code == 422


def test_own_categories_get_reminders_and_can_set_their_warning(client):
    c, _ = client
    c.post("/api/additions", json={"name": "Seeds", "quantity": 1, "category": "Garden", "expires_on": days_from_now(5)})
    assert c.get("/api/settings/warning-days").json()["Garden"] == 7
    assert [r["name"] for r in c.get("/api/reminders").json()] == ["Seeds"]
    days = c.get("/api/settings/warning-days").json() | {"Garden": 2}
    assert c.put("/api/settings/warning-days", json=days).status_code == 200
    assert c.get("/api/reminders").json() == []


def test_the_family_chooses_the_first_day_of_the_week(client):
    c, _ = client
    assert c.get("/api/settings/currency").json()["week_start"] == 1  # Monday, until someone chooses
    assert c.put("/api/settings/week-start", json={"day": 0}).json() == {"week_start": 0}
    assert c.get("/api/settings/currency").json()["week_start"] == 0
    assert c.put("/api/settings/week-start", json={"day": 7}).status_code == 422


# Home currency, separate items and names in both languages


def test_currency_can_be_chosen_until_money_is_saved(client):
    c, _ = client
    assert c.get("/api/settings/currency").json()["code"] == "EUR"
    r = c.put("/api/settings/currency", json={"code": "USD"}).json()
    assert r["code"] == "USD" and r["fixed"] is False
    assert c.put("/api/settings/currency", json={"code": "XXX"}).status_code == 422
    d = c.post("/api/scan", files=PHOTO).json()
    assert d["currency"] == "USD"
    confirm(c, d, currency="EUR")  # a receipt can't bring its own currency: one home, one currency
    assert c.get("/api/settings/currency").json()["fixed"] is True
    assert c.put("/api/settings/currency", json={"code": "GBP"}).status_code == 409
    assert c.put("/api/settings/currency", json={"code": "USD"}).status_code == 200
    assert "USD" in c.get("/api/export/purchases.csv").text
