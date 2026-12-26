# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A home has English and one local language (Hadi, 13 Dec 2026): French and Spanish join German. The stored name
slots keep their names (`en`, `de`); `de` is the local language's slot, so a French person reads what is in it."""

import sqlite3
from datetime import date

from household import ask, db, kids, names, receipts, waste, worded
from household.details import LANGS, slot
from shared import Translating


def test_a_language_reads_its_own_slot_or_the_local_one():
    assert [slot(x) for x in LANGS] == ["en", "de", "de", "de", "de"]


def test_a_french_person_reads_the_local_slot(client):
    c, _ = client
    c.put("/api/settings/country", json={"code": "FR", "language": "fr"})
    r = c.post("/api/people", json={"name": "Léa", "language": "fr"})
    assert r.status_code in (200, 201) and r.json()["language"] == "fr"
    assert c.post("/api/people", json={"name": "Max", "language": "es"}).status_code in (200, 201)


def test_reminders_are_worded_in_each_language():
    day = date(2026, 12, 15)  # a Tuesday
    assert waste.task_title(["Restmüll"], day, "de") == "Restmüll raus (Abholung Di 15.12.)"
    assert waste.task_title(["Bin"], day, "en") == "Put out Bin (collected Tue 15/12)"
    assert waste.task_title(["Poubelle", "Verre"], day, "fr") == "Sortir Poubelle et Verre (collecte mar. 15/12)"
    assert waste.task_title(["Basura"], day, "es") == "Sacar Basura (recogida mar 15/12)"
    assert [waste.title_language(waste.task_title(["x"], day, x)) for x in ("de", "en", "fr", "es")] == ["de", "en", "fr", "es"]


def test_a_check_up_reminder_takes_the_local_slot_for_every_local_language():
    item = {"kind": "dental", "name_en": "Dental check", "name_de": "Zahnarzt-Kontrolle"}
    assert kids.task_title([item], "Mia", "de") == "Zahnarzt-Kontrolle für Mia beim Zahnarzt buchen"
    assert kids.task_title([item], "Mia", "en") == "Book Dental check for Mia at the dentist"
    assert kids.task_title([item], "Mia", "fr") == "Réserver Zahnarzt-Kontrolle pour Mia chez le dentiste"  # the slot's own text
    assert kids.task_title([item], "Mia", "es") == "Reservar Zahnarzt-Kontrolle para Mia con el dentista"


def test_the_names_a_person_sees_follow_their_slot():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(db.MIGRATIONS[9] + "CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT, updated_at TEXT); CREATE TABLE child_checks (name_en TEXT, name_de TEXT);")
    conn.execute("INSERT INTO settings VALUES ('main_language', 'fr', 'x'), ('second_language', 'en', 'x')")
    names.remember(conn, "lait", {"language": "de", "en": "milk", "de": "lait"}, "m")  # a French home: `de` holds French
    assert [names.shown(conn, "milk", x) for x in ("en", "de", "fr", "es")] == ["milk", "lait", "lait", "lait"]
    assert names.shown(conn, "lait", "fr") == "lait" and names.shown(conn, "unknown", "fr") == "unknown"


def test_ask_answers_in_a_language_it_has_words_for():
    assert [ask.ask_language(x) for x in ("en", "de", "fr", "es", "ar", "tr")] == ["en", "de", "fr", "es", "ar", "en"]


def test_the_local_languages_prompt_names_it_and_german_keeps_its_measured_words():
    german = receipts.local_prompts("de")
    assert german == (receipts.TRANSLATE_PROMPT, receipts.SUGGEST_PROMPT) and "German" in german[0]
    french = receipts.local_prompts("fr")
    assert "French" in french[0] and "German" not in french[0] + french[1] and "Zwieblen" not in french[1]
    assert receipts.local_kw("de") == {} and receipts.local_kw("fr") == {"local": "fr", "first": "en"}
    pair = receipts.local_prompts("de", "fr")  # a home without English: French in the `en` slot, German in `de`
    assert "French" in pair[0] and "German" in pair[0] and "English" not in pair[0] + pair[1] and "Zwieblen" not in pair[1]
    assert receipts.local_kw("de", "fr") == {"local": "de", "first": "fr"}
    assert receipts.sort_prompt("fr") != receipts.sort_prompt("de") and "French" in receipts.sort_prompt("fr")


def test_a_reminder_is_reworded_for_the_reader_in_any_shipped_language():
    assert worded.in_language(None, [], "fr") == []  # nothing to word, and fr is a language it accepts


def test_french_spanish_and_arabic_have_every_english_key_and_the_same_placeholders():
    import pathlib
    import re

    from household import server
    web = pathlib.Path(server.__file__).parent / "web" / "i18n"
    key = re.compile(r'(?<![\w$])([A-Za-z_][A-Za-z0-9_$]*):"((?:[^"\\]|\\.)*)"')
    table = lambda name: dict(key.findall((web / name).read_text()))  # noqa: E731
    english = table("en.js")
    holes = lambda s: sorted(re.findall(r"\{[^}]*\}", s))  # noqa: E731
    for name in ("fr.js", "es.js", "ar.js"):
        words = table(name)
        # A counted word or sentence has forms (counted() in core.js). Arabic says two, a few, many and hundreds differently, so
        # it has forms the others lack; "one" and "two" may be a word without its number. Every other gap stays.
        base = lambda k: re.sub(r"_(two|few|many|other)$", "", k)  # noqa: E731
        forms = {k for k in set(words) - set(english) if name == "ar.js" and (base(k) in english or base(k) + "_other" in english)}
        assert set(words) - forms == set(english), (name, sorted(set(english) ^ (set(words) - forms))[:5])
        like = lambda k: english[next(x for x in (k, base(k), base(k) + "_other") if x in english)]  # noqa: E731
        lost = lambda k: [h for h in holes(like(k)) if h not in holes(words[k])]  # noqa: E731
        number = lambda k: re.search(r"_(one|two)$", k) and len(lost(k)) == 1 and re.fullmatch(r"\{[nmdx]\}", lost(k)[0])  # noqa: E731
        assert [k for k in words if like(k) and (set(holes(words[k])) - set(holes(like(k))) or lost(k) and not number(k))] == [], name
        assert (web.parent / "main.js").read_text().count(f'import "./i18n/{name}";') == 1


def test_arabic_is_a_local_language_for_the_arab_countries_and_reads_right_to_left(client):
    import pathlib

    from household import server
    from household.details import COUNTRIES, CURRENCIES, LANGS, LOCALE
    assert "ar" in LANGS and "ar" not in __import__("household.details", fromlist=["DECIMAL_COMMA"]).DECIMAL_COMMA
    assert LOCALE["ar"].startswith("ar-u-nu-latn")  # Western digits, Gregorian dates
    arab = {k: v for k, v in COUNTRIES.items() if v[1] == "ar"}
    assert {"SA", "AE", "EG", "KW", "QA", "BH", "OM", "JO"} <= set(arab) and all(v[0] in CURRENCIES for v in arab.values())
    assert CURRENCIES[COUNTRIES["KW"][0]][2] == 3 and CURRENCIES[COUNTRIES["SA"][0]][2] == 2
    c, _ = client
    r = c.put("/api/settings/country", json={"code": "KW", "language": "ar"}).json()
    assert (r["code"], r["language"], r["exponent"], "ar" in r["languages"]) == ("KWD", "ar", 3, True)
    web = pathlib.Path(server.__file__).parent / "web"
    assert 'RTL_LANGS = ["ar"]' in (web / "core.js").read_text() and 'dir = RTL_LANGS.includes(lang)' in (web / "chrome.js").read_text()


def test_the_style_sheets_say_start_and_end_never_left_and_right():
    import pathlib
    import re

    from household import server
    web = pathlib.Path(server.__file__).parent / "web"
    for name in ("style.css", "appearance.css"):
        css = (web / name).read_text()
        for tail in ("/* Right to left (Arabic)", "/* Right to left, the mirror rule"):
            css = css[:css.index(tail)] if tail in css else css
        bad = re.findall(r"(?<![\w-])(?:margin|padding|border)-(?:left|right)\s*:|(?<![\w-])text-align\s*:\s*(?:left|right)\b|(?<![\w-])(?:left|right)\s*:\s*(?!50%|var\(|-9999px)", css)
        assert bad == [], (name, bad[:5])


def test_ask_answers_and_help_exist_in_french_spanish_and_arabic():
    import re

    from household import ask, help as guide
    holes = lambda s: sorted(re.findall(r"\{[^}]*\}", s))  # noqa: E731
    for lang in ("fr", "es", "ar"):
        assert ask.ask_language(lang) == lang
        assert set(ask.TEXT[lang]) == set(ask.TEXT["en"])
        assert [k for k in ask.TEXT["en"] if holes(ask.TEXT[lang][k]) != holes(ask.TEXT["en"][k])] == []
        assert set(guide.HELP[lang]) == set(guide.HELP["en"])
        assert all(len(guide.HELP[lang][t][1]) == len(guide.HELP["en"][t][1]) for t in guide.HELP["en"])
    assert ask.ask_language("tr") == "en"


def test_ask_understands_dates_and_questions_in_french_spanish_and_arabic():
    from datetime import date

    from household import ask, details
    today = date(2026, 12, 13)
    assert details.find_date("demain", today) == "2026-12-14" and details.find_date("pasado mañana", today) == "2026-12-15"
    assert details.find_date("غداً", today) == "2026-12-14" and details.find_date("15 ديسمبر", today) == "2026-12-15"
    assert details.find_range("3 أسابيع", today)[1] == date(2027, 1, 3) and details.find_range("semaine prochaine", today)[0] == date(2026, 12, 14)
    assert all(ask.MEDICAL.search(x) for x in ("j'ai de la fièvre", "tengo fiebre", "عندي حمى"))  # no medical advice in any language
    assert all(ask.GREETING.fullmatch(x) for x in ("Bonjour !", "hola", "مرحبا"))


def test_a_medical_question_in_any_language_is_refused_even_when_the_model_reads_it_as_stock():
    from datetime import date

    from household import ask
    for q in ("tengo fiebre, qué tomo", "j'ai de la fièvre, que prendre", "عندي حمى ماذا آخذ", "I have a fever, what should I take"):
        assert ask.settle_action({"action": "pantry_query"}, q, date(2026, 12, 13))["action"] == "advise", q
    assert ask.settle_action({"action": "pantry_query"}, "what is expiring this week", date(2026, 12, 13))["action"] == "pantry_query"


def test_the_side_menu_and_pictures_have_mirror_rules_for_right_to_left():
    import pathlib

    from household import server
    web = pathlib.Path(server.__file__).parent / "web"
    css, chrome = (web / "appearance.css").read_text(), (web / "chrome.js").read_text()
    assert "inset-inline:0 auto; width:212px" in (web / "style.css").read_text()  # the wide-screen menu sits at the start side
    assert 'html[dir="rtl"] .ui-family-hero::before' in css and "transform:scaleX(-1)" in css
    assert 'const rtl = document.documentElement.dir === "rtl"' in chrome  # the header picture finds its gap mirrored too


def test_the_second_language_is_fixed_from_the_moment_the_home_is_created(client):
    """Hadi, 19 Dec 2026: no changes to the second language once the home exists, so it cannot be changed again and again."""
    c, _ = client
    first = c.get("/api/settings/currency").json()
    assert (first["language_fixed"], first["main_language"], first["second_language"]) == (False, "de", "en")
    r = c.put("/api/settings/country", json={"code": "KW", "second_language": "fr"}).json()  # free while the home is new
    assert (r["main_language"], r["second_language"], r["slot_languages"]) == ("ar", "fr", {"en": "fr", "de": "ar"})
    assert c.put("/api/settings/country", json={"code": "KW", "second_language": "ar"}).json()["second_language"] == "en"  # = main: refused by itself
    c.put("/api/settings/country", json={"code": "US", "second_language": "es"})
    assert c.post("/api/people", json={"name": "Max", "language": "en"}).status_code in (200, 201)  # the home is created
    now = c.get("/api/settings/currency").json()
    assert (now["language_fixed"], now["main_language"], now["second_language"]) == (True, "en", "es")
    for body in ({"code": "US", "second_language": "fr"}, {"code": "DE"}, {"code": "FR", "second_language": "es"}):
        refused = c.put("/api/settings/country", json=body)
        assert refused.status_code == 409 and refused.json()["detail"] == "language_fixed", body
    assert c.put("/api/settings/country", json={"code": "GB"}).status_code == 200  # same main language: fine
    assert c.get("/api/settings/currency").json()["second_language"] == "es"


class Recording(Translating):
    """Answers like the model and notes which languages the prompt was told to use."""
    told: list

    def translate(self, names, local="de", first="en"):
        self.told = getattr(self, "told", []) + [(first, local)]
        return [{"name": n, "language": "de", "en": "lait" if first == "fr" else "milk", "de": "Milch"} for n in names if n == "Milch"]


def test_a_new_home_translates_from_the_main_into_the_second_language_whatever_the_pair(tmp_path):
    """Germany with French second: no English in the home. French sits in the `en` slot, German (main) in `de`, and the
    prompt names those two languages, never English. The old "English only" choice, which told the model
    "English or English", is gone."""
    from shared import TestClient

    from household.server import create_app
    reader = Recording()
    c = TestClient(create_app(tmp_path, reader))
    r = c.put("/api/settings/country", json={"code": "DE", "second_language": "fr"}).json()
    assert (r["main_language"], r["second_language"], r["slot_languages"]) == ("de", "fr", {"en": "fr", "de": "de"})
    assert c.post("/api/scan/translate", json={"name": "Milch", "to": "en"}).json() == {"name": "lait", "by": "ai"}  # the second language's box
    assert reader.told == [("fr", "de")]
    assert c.post("/api/scan/translate", json={"name": "Quark", "to": "en"}).status_code == 503  # nothing came back: the page says so
    c.put("/api/settings/country", json={"code": "US", "second_language": "es"})
    assert c.get("/api/settings/currency").json()["slot_languages"] == {"en": "en", "de": "es"}  # English keeps its own slot


def test_a_home_from_before_the_rework_keeps_the_pair_its_names_are_in():
    """The family's home: Germany, German in the `de` slot, English in `en`, nothing ever chosen. A French home keeps
    French as main and English second. Neither is changed: the pair is read from what is stored."""
    from household import db
    from household.details import home_languages, slot_languages

    def home(*rows):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.executescript(db.MIGRATIONS[9] + "CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT, updated_at TEXT); "
                           "CREATE TABLE child_checks (name_en TEXT, name_de TEXT);")
        for sql in rows:
            conn.execute(sql)
        return conn
    german = home("INSERT INTO names (en, de, source, updated_at) VALUES ('Bread', 'Brot', 'model', 'x')")
    before = german.execute("SELECT * FROM names").fetchall()
    assert home_languages(german) == ("de", "en") and slot_languages(german) == {"en": "en", "de": "de"}
    assert [tuple(r) for r in german.execute("SELECT * FROM names")] == [tuple(r) for r in before]  # nothing was written
    french = home("INSERT INTO settings VALUES ('local_language', 'fr', 'x'), ('slot_language', 'fr', 'x'), ('country', 'DE', 'x')")
    assert home_languages(french) == ("fr", "en") and slot_languages(french) == {"en": "en", "de": "fr"}
    english_only = home("INSERT INTO settings VALUES ('local_language', 'en', 'x'), ('country', 'GB', 'x')")
    assert home_languages(english_only) == ("en", "de")  # English is the main language of a British home, German second


def test_a_failed_translation_is_shown_on_the_check_screen_not_swallowed():
    """The two calls to /api/scan/translate used to catch their error and do nothing, so a name the model could not
    translate left the box empty or copied (Hadi saw it on a small model). Each now tells the line (checked by hand in a
    browser against a server that refused the model with 503)."""
    import pathlib

    from household import server
    scan = (pathlib.Path(server.__file__).parent / "web" / "pages" / "scan.js").read_text()
    assert scan.count("catch { if (asked === l.asked) l.translated?.(\"failed\")") == 1 and scan.count("catch { missed += 1; l.translated?.(\"failed\")") == 1
    assert 'role: "status"' in scan and 't("translate_failed"' in scan


# --- found 19 Dec 2026 with the real model, after the rework went live -------------------------------------------------

def test_the_translate_fields_are_named_by_the_real_languages_not_en_and_de():
    """A German and Arabic home sent the model a schema with fields `en` and `de`: the 4b model filled `en` with English
    and the 2b model copied the German. The fields are named by the languages the slots hold, and the answer is put back
    under the slots. German with English keeps its measured schema, unchanged."""
    from household import receipts as R
    assert R.pair_schema(R.TRANSLATE_SCHEMA, "de", "en") is R.TRANSLATE_SCHEMA
    item = R.pair_schema(R.TRANSLATE_SCHEMA, "de", "ar")["properties"]["lines"]["items"]
    assert set(item["properties"]) == {"number", "language", "ar", "de"} and item["required"] == ["number", "language", "ar", "de"]
    assert item["properties"]["language"]["enum"] == ["ar", "de"]
    back = R.slot_answer({"number": 0, "language": "de", "ar": "حليب", "de": "Milch"}, "de", "ar")
    assert (back["en"], back["de"], back["language"]) == ("حليب", "Milch", "de")
    swapped = R.pair_schema(R.SUGGEST_SCHEMA, "fr", "de")  # a French home with German second: the `en` slot holds German
    assert set(swapped["properties"]) == {"de", "fr"}
    assert R.slot_answer({"de": "Milch", "fr": "lait"}, "fr", "de") == {"en": "Milch", "de": "lait"}


def test_the_reader_asks_with_the_real_languages_and_room_for_a_longer_answer():
    """The model call itself, not a stand-in for it: the schema sent names the real languages, the answer comes back under
    the slots, and a pair that isn't German and English gets more room (at 60 tokens a name the last of four was cut off
    in French and Arabic, and the page got nothing)."""
    import json as _json

    from household import receipts as R
    sent = []

    def fake(body):
        sent.append(body)
        return {"message": {"content": _json.dumps({"lines": [{"number": 0, "language": "de", "fr": "lait", "de": "Milch"}]})}}
    reader = R.Reader("http://nowhere", "m")
    reader.send = fake
    out = reader.translate(["Milch"], local="de", first="fr")
    assert out[0]["en"] == "lait" and out[0]["de"] == "Milch" and out[0]["name"] == "Milch"
    asked = sent[0]
    assert set(asked["format"]["properties"]["lines"]["items"]["properties"]) == {"number", "language", "fr", "de"}
    assert asked["options"]["num_predict"] == 280
    reader.translate(["Milch"], local="de", first="en")
    assert sent[1]["options"]["num_predict"] == 120 and "en" in sent[1]["format"]["properties"]["lines"]["items"]["properties"]


def test_a_copied_name_is_not_an_answer_the_page_says_it_could_not_translate(tmp_path):
    """qwen3.5:2b with German receipts and a French second language wrote the German name into the French box and gave
    no error, so nothing told the person. A name of several words that comes back unchanged is a failed translation. One
    word alone may be a brand that is the same in both languages."""
    from shared import TestClient

    from household.server import create_app

    class Copying(Translating):
        def translate(self, names, local="de", first="en"):
            return [{"name": n, "language": "de", "en": n, "de": n} for n in names]
    c = TestClient(create_app(tmp_path, Copying()))
    c.put("/api/settings/country", json={"code": "DE", "second_language": "fr"})
    assert c.post("/api/scan/translate", json={"name": "Basmati Reis 1kg", "to": "en"}).status_code == 503
    assert c.post("/api/scan/translate", json={"name": "Nutella", "to": "en"}).json() == {"name": "Nutella", "by": "ai"}


# --- "None" as the second language (Hadi, 19 Dec 2026) -------------------------------------------------------------------

def test_a_home_can_choose_no_second_language_and_nothing_is_translated(tmp_path):
    """A German home that doesn't want English: one name per product. The country sets the main language, the second one
    is "none", the pair behind it still works (so the stored slots do), and every route that translates says so
    instead of calling the model. The choice is fixed once a person exists, like the other one."""
    from shared import TestClient

    from household.server import create_app

    class Boom(Translating):
        def translate(self, names, local="de", first="en"):
            raise AssertionError("the model must not be asked in a one-language home")

        def suggest_name(self, *a, **k):
            raise AssertionError("the model must not be asked in a one-language home")
    c = TestClient(create_app(tmp_path, Boom()))
    r = c.put("/api/settings/country", json={"code": "DE", "second_language": "none"}).json()
    assert (r["main_language"], r["second_language"], r["one_language"]) == ("de", "none", True)
    assert c.get("/api/settings/currency").json()["slot_languages"]["de"] == "de"  # slots keep working
    assert c.post("/api/scan/translate", json={"name": "Basmati Reis 1kg", "to": "en"}).status_code == 409
    assert c.post("/api/names/fill").json() == {"filled": 0}  # and the background filler never reaches the model
    c.post("/api/people", json={"name": "Testa Beispiel", "nickname": "Testa"})
    assert c.put("/api/settings/country", json={"code": "DE", "second_language": "fr"}).status_code == 409  # fixed now
    assert c.put("/api/settings/country", json={"code": "DE", "second_language": "none"}).json()["one_language"] is True
    assert c.put("/api/settings/country", json={"code": "FR"}).status_code == 409  # the main language is fixed too


def test_a_home_with_a_second_language_is_not_a_one_language_home(tmp_path):
    from shared import TestClient

    from household.server import create_app
    c = TestClient(create_app(tmp_path, Translating()))
    r = c.put("/api/settings/country", json={"code": "DE", "second_language": "fr"}).json()
    assert (r["second_language"], r["one_language"]) == ("fr", False)
    r = c.put("/api/settings/country", json={"code": "DE", "second_language": "none"}).json()  # a new home may still change its mind
    assert (r["second_language"], r["one_language"]) == ("none", True)
    r = c.put("/api/settings/country", json={"code": "FR"}).json()  # and the country moves the main language, not the choice
    assert (r["main_language"], r["second_language"]) == ("fr", "none")
