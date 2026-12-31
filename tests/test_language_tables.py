# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every text the server writes exists in every language Yusri ships (14 Dec 2026).

An Arabic home found it: asking about the bins crashed, and Yusri's own reminders read in English. The first test
walks every table in the package, so the next table that forgets a language fails here by name."""

import importlib
import json
import pathlib
import pkgutil
import re
import subprocess
from datetime import date

import pytest

import household
from household import aisetup, ask, db, feeds, imports, kids, market, waste
from household.details import COUNTRIES, LANGS, country_name
from household.routes import push
from shared import *  # noqa: F403

# Tables that rightly hold fewer: the extra languages' half of a table that is merged into the full one, and the two
# stored name slots the AI is asked to fill (household/details.py, slot).
BY_DESIGN = ("household.ask.TEXT_EXTRA", "household.ask_languages.HELP_EXTRA", "household.receipts.SUGGEST_SCHEMA")
ARABIC = re.compile(r"[؀-ۿ]")
NEXT = date.today().year + 1
BINS = {"en": "when are the bins collected next?", "de": "wann wird die Tonne das nächste Mal abgeholt?",
        "fr": "quand est la prochaine collecte des poubelles ?", "es": "¿cuándo es la próxima recogida de basura?",
        "ar": "متى موعد جمع النفايات القادم؟"}


def holes(text: str) -> list[str]:
    return sorted(re.findall(r"\{[^}]*\}", text))


def language_tables():
    seen = set()

    def walk(value, path, depth=0):
        if depth > 4 or id(value) in seen:
            return
        seen.add(id(value))
        if isinstance(value, dict):
            keys = {k for k in value if isinstance(k, str)}
            if len(keys & set(LANGS)) >= 2 and keys <= set(LANGS):
                yield path, value
            for key, inner in value.items():
                yield from walk(inner, f"{path}[{key!r}]", depth + 1)
        elif isinstance(value, (list, tuple)):
            for n, inner in enumerate(value[:50]):
                yield from walk(inner, f"{path}[{n}]", depth + 1)

    for module in pkgutil.walk_packages(household.__path__, "household."):
        if not module.name.endswith("__main__"):
            for name, value in vars(importlib.import_module(module.name)).items():
                if not name.startswith("__"):
                    yield from walk(value, f"{module.name}.{name}")


def test_no_table_in_the_package_lacks_a_language():
    missing = {path: sorted(set(LANGS) - set(table)) for path, table in language_tables()
               if set(table) != set(LANGS) and not path.startswith(BY_DESIGN)}
    assert missing == {}


@pytest.mark.parametrize("table", [feeds.WORDS, push.WORDS, imports.REMINDER_TITLE, aisetup.TEXT], ids=["feed", "push", "imports", "aisetup"])
def test_each_language_has_every_key_with_the_same_places_to_fill(table):
    for lang in LANGS:
        assert set(table[lang]) == set(table["en"]), lang
        assert [k for k in table["en"] if holes(table[lang][k]) != holes(table["en"][k])] == [], lang
    assert all(ARABIC.search(text) for text in table["ar"].values() if re.sub(r"\{[^}]*\}", "", text).strip())  # "{h} {t}" has no words


@pytest.mark.parametrize("language", LANGS)
def test_a_bin_reminder_is_worded_and_recognised_in_every_language(language):
    title = waste.task_title(["X", "Y"], date(2026, 12, 15), language)
    assert waste.title_language(title) == language
    assert title.startswith("Put out") == (language == "en") and bool(ARABIC.search(title)) == (language == "ar")


def test_the_arabic_bin_reminder_reads_in_arabic():
    assert waste.task_title(["Biotonne", "Papier"], date(2026, 12, 15), "ar") == "إخراج Biotonne و Papier (موعد الجمع الثلاثاء 15/12)"


@pytest.mark.parametrize("language", LANGS)
def test_asking_about_the_bins_answers_in_every_language(asked, language):
    c, reader, _ = asked
    c.post("/api/waste/pickups", json={"rows": [{"day": f"{NEXT}-01-14", "bin": "bio"}], "language": language})
    reader.understood = {"action": "waste_query"}
    r = c.post("/api/ask", json={"text": BINS[language], "language": language})
    assert r.status_code == 200, r.text
    assert waste.WEEKDAY_NAMES[language][date(NEXT, 1, 14).weekday()] in json.dumps(r.json(), ensure_ascii=False)


@pytest.mark.parametrize("word", ["الحاويات", "الحاوية", "النفايات"])
def test_ask_knows_the_bins_by_the_word_of_the_arabic_bin_page_and_by_the_old_ones(asked, word):
    """The page says الحاويات, and Ask's own example question does too since 27 Dec 2026; people still type the older words."""
    c, reader, _ = asked
    how, when = f"كيف يعمل جمع {word}؟", f"متى موعد جمع {word}؟"
    assert ask.settle_help({"action": "app_help", "topic": "general"}, how)["topic"] == "waste"
    c.post("/api/waste/pickups", json={"rows": [{"day": f"{NEXT}-01-14", "bin": "bio"}], "language": "ar"})
    reader.understood = {"action": "chat"}  # the model took it for talk: the words decide
    r = c.post("/api/ask", json={"text": when, "language": "ar"})
    assert waste.WEEKDAY_NAMES["ar"][date(NEXT, 1, 14).weekday()] in json.dumps(r.json(), ensure_ascii=False)


def test_the_suggested_bin_question_uses_the_bin_pages_word_and_ask_finds_it():
    text = (pathlib.Path(household.__file__).parent / "web/i18n/ar.js").read_text(encoding="utf-8")
    asked_for = re.search(r'askq_waste:"([^"]+)"', text)[1]
    assert "الحاويات" in asked_for and ask.WASTE_WORDS.search(asked_for)


@pytest.mark.parametrize("language", LANGS)
def test_every_kind_of_check_up_reminder_is_worded_in_every_language(language):
    for kind in ("u", "dental", "vaccine", "own"):
        item = {"kind": kind, "name_en": "Line", "name_de": "Zeile"}
        title = kids.task_title([item], "Mia", language)
        assert "Mia" in title
        if kind != "own":
            assert kids.title_language(title) == language, title
            assert title.startswith("Book") == (language == "en") and bool(ARABIC.search(title)) == (language == "ar")


@pytest.mark.parametrize("made", LANGS)
def test_a_check_up_reminder_keeps_the_language_it_was_made_in(client, made):
    """It used to know German and English only, so a French reminder turned German when another phone looked."""
    c, folder = client
    c.post("/api/people", json={"name": "Hanna", "language": "de"})
    selim = c.post("/api/people", json={"name": "Selim", "language": "de"}).json()["id"]
    c.post("/api/kids", json={"person_id": selim, "born_on": "2025-01-10", "language": made})
    conn = db.connect(folder / "household.db")
    titles = lambda: [r[0] for r in conn.execute("SELECT t.title FROM tasks t JOIN child_checks k ON k.task_id = t.id WHERE t.status = 'open' ORDER BY k.id")]  # noqa: E731
    before = titles()
    assert before and {kids.title_language(t) for t in before} == {made}
    for other in LANGS:
        c.get(f"/api/kids?language={other}")
        assert titles() == before, other


@pytest.mark.parametrize("language", LANGS)
def test_the_calendar_feed_writes_every_language(client, language):
    c, folder = client
    c.post("/api/waste/pickups", json={"rows": [{"day": f"{NEXT}-01-14", "bin": "bio"}], "language": language})
    conn = db.connect(folder / "household.db")
    person = c.post("/api/people", json={"name": "Hanna", "language": language}).json()["id"]
    text = feeds.build(conn, person, language=language, today=date(NEXT, 1, 1)).replace("\r\n ", "")
    assert feeds.WORDS[language]["bins"].split("{")[0] in text


@pytest.mark.parametrize("language", LANGS)
def test_an_imported_reminder_is_titled_in_every_language(language):
    for kind in ("closed", "bring", "other"):
        title = imports.reminder_title(kind, "X", language)
        assert "X" in title and bool(ARABIC.search(title)) == (language == "ar")
        assert title.startswith("Reminder") == (language == "en" and kind == "other")


@pytest.mark.parametrize("language", LANGS)
def test_every_country_has_a_name_in_every_language(language):
    for code in [*COUNTRIES, "other"]:
        name = country_name(code, language)
        assert name and bool(ARABIC.search(name)) == (language == "ar"), (code, name)


@pytest.mark.parametrize("language", LANGS)
def test_the_ai_server_steps_open_in_every_language(client, language):
    """The page sends its own language: French, Spanish and Arabic were refused."""
    c, _ = client
    r = c.get(f"/api/ai-server/steps?system=linux&language={language}", headers={"host": "192.168.0.10:8080"})
    assert r.status_code == 200, r.text
    assert r.json()["steps"][0]["title"] == aisetup.TEXT[language]["install_title"]


@pytest.mark.parametrize("language", LANGS)
def test_a_market_file_opens_from_a_page_in_every_language(client, language):
    """The page sends its own language as the guess for the names' language: French, Spanish and Arabic were refused."""
    c, _ = client
    options = json.dumps({"app_language": language})
    r = c.post("/api/market/preview", files={"file": ("m.csv", b"barcode,name\n4006381333931,Xyz\n", "text/csv")}, data={"options": options})
    assert r.status_code == 200, r.text
    assert r.json()["name_language"] in ("en", "de")
    assert market.name_language([], [], None, language) == ("en" if language == "en" else "de")


def test_the_home_assistant_card_has_words_for_every_language():
    source = (pathlib.Path(household.__file__).parent / "web" / "pages" / "extras.js").read_text()  # noqa: F405
    block = source[source.index("const HA_WORDS"):source.index("function haCardYaml")]
    tables = dict(re.findall(r"^  (\w\w): \{(.*?)\},?$", block, re.M | re.S))
    keys = {lang: set(re.findall(r"(\w+): \"", body)) for lang, body in tables.items()}
    assert set(keys) == set(LANGS) and all(k == keys["en"] for k in keys.values()), keys


def test_the_name_in_arabic_is_always_written_with_its_damma():
    """Hadi, 14 Dec 2026: يُسري, with the damma on the first letter, wherever the name is written."""
    root = pathlib.Path(household.__file__).parent.parent  # noqa: F405
    plain = "".join(("ي", "سري"))  # built from pieces, so this test doesn't find itself
    files = subprocess.check_output(["git", "ls-files"], cwd=root, text=True).split("\n")
    wrong = [f for f in files if f.endswith((".py", ".js", ".md", ".html", ".json", ".webmanifest", ".css", ".swift"))
             and (root / f).exists() and plain in (root / f).read_text(encoding="utf-8")]
    assert wrong == []
