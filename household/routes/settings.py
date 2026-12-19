# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Family-wide settings: the country and its currency, the first day of the week and the reminder days. Registered by create_app in household/server.py; see household/routes/__init__.py."""

import json

from fastapi import APIRouter, HTTPException

from .. import board_colors, db, pin
from ..details import COUNTRIES, CURRENCIES, LANGS, exponent_of, home_languages, one_language, pair_after, slot_languages
from ..receipts import CATEGORIES
from ..schemas import BoardColorIn, CountryIn, CurrencyIn, WeekStartIn
from ..server import currency_is_fixed, custom_categories, home_country, home_currency, language_is_fixed, warning_days, week_start


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db

    @router.get("/api/settings/board-color")
    def get_board_color(c: Db):
        """The signed-in household's shared-entry board color."""
        if not pin.signed_in.get():
            raise HTTPException(401, "who_needed")
        return {"board_color": board_colors.everyone_color(c)}

    @router.put("/api/settings/board-color")
    def set_board_color(body: BoardColorIn, c: Db):
        """Sets a distinct color for shared Everyone entries; admins only."""
        ctx.admin_or_403(c, body.by)
        with db.tx(c):
            if not board_colors.choose_everyone(c, body.board_color):
                raise HTTPException(409, "board_color_taken")
        return {"board_color": body.board_color}

    @router.get("/api/settings/currency")
    def get_currency(c: Db):
        """The home's currency."""
        main, second = home_languages(c)
        held = slot_languages(c)
        return {"code": home_currency(c), "fixed": currency_is_fixed(c), "week_start": week_start(c), "country": home_country(c),
                "main_language": main, "second_language": "none" if one_language(c) else second, "one_language": one_language(c),
                "slot_languages": held, "languages": list(LANGS),
                "language_fixed": language_is_fixed(c),
                "language": held["de"], "slot_language": held["de"],  # older phones: the language besides English
                "exponent": exponent_of(home_currency(c)),
                "choices": [{"code": k, "symbol": v[0], "before": v[1], "exponent": v[2]} for k, v in CURRENCIES.items()],
                "countries": [{"code": k, "currency": v[0], "language": v[1], "en": v[3], "de": v[4]} for k, v in COUNTRIES.items()]}

    @router.put("/api/settings/country")
    def set_country(body: CountryIn, c: Db):
        """Sets the home's country and second language while the home is new. The country sets the currency, the language
        receipts are read in and so the main language (another country: English); the second language is the one names
        are translated into, and can be any other shipped language. From the first person on, both are fixed: a
        country that keeps the main language (Germany, Austria, Switzerland) is still fine."""
        code = COUNTRIES[body.code][0] if body.code in COUNTRIES else (body.currency or home_currency(c))
        if code != home_currency(c) and currency_is_fixed(c):
            raise HTTPException(409, "currency_fixed")
        main_now, second_now = home_languages(c)
        shown_second = "none" if one_language(c) else second_now
        main = COUNTRIES[body.code][1] if body.code in COUNTRIES else "en"
        if language_is_fixed(c):
            if main != main_now or (body.second_language and body.second_language != shown_second):
                raise HTTPException(409, "language_fixed")  # names are stored in these languages
            main, second, none = main_now, second_now, shown_second == "none"
        else:
            want = body.second_language or shown_second
            none = want == "none"
            main, second = pair_after(main, None if none else want)
        held = {"en": "en", "de": second if main == "en" else main} if "en" in (main, second) else {"en": second, "de": main}
        at = db.now()
        with db.tx(c):
            for key, value in (("country", body.code), ("currency", code), ("main_language", main), ("second_language", "none" if none else second),
                               ("local_language", held["de"]), ("slot_language", held["de"])):
                c.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
                          "ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at", (key, value, at))
        return get_currency(c)

    @router.put("/api/settings/currency")
    def set_currency(body: CurrencyIn, c: Db):
        """Sets the home's currency."""
        if body.code != home_currency(c) and currency_is_fixed(c):
            raise HTTPException(409, "currency_fixed")
        with db.tx(c):
            c.execute("INSERT INTO settings (key, value, updated_at) VALUES ('currency', ?, ?) "
                      "ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at", (body.code, db.now()))
            if home_country(c) in COUNTRIES and COUNTRIES[home_country(c)][0] != body.code:
                c.execute("DELETE FROM settings WHERE key = 'country'")  # a currency chosen alone: the country no longer fits it
        return get_currency(c)

    @router.put("/api/settings/week-start")
    def set_week_start(body: WeekStartIn, c: Db):
        """Sets the first day of the week."""
        c.execute("INSERT INTO settings (key, value, updated_at) VALUES ('week_start', ?, ?) "
                  "ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at", (str(body.day), db.now()))
        return {"week_start": body.day}

    @router.get("/api/settings/warning-days")
    def get_warning_days(c: Db):
        """How many days before expiry a product turns amber."""
        return warning_days(c)

    @router.put("/api/settings/warning-days")
    def set_warning_days(body: dict[str, int], c: Db):
        """Changes how many days before expiry a product turns amber."""
        if set(body) - set(CATEGORIES) - set(custom_categories(c)) or any(not 0 <= v <= 365 for v in body.values()):
            raise HTTPException(422, "bad_days")
        c.execute("INSERT INTO settings (key, value, updated_at) VALUES ('warning_days', ?, ?) "
                  "ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                  (json.dumps(body), db.now()))
        return warning_days(c)

    app.include_router(router)
