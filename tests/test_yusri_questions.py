# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Questions about Yusri itself are answered by code, at once, in five languages (household/yusri_questions.py). The
fixed list is proof/ask_fixed.json; `pytest -s` prints PASS or FAIL per question and language."""
import importlib.util
import json
import pathlib
import re
import time
import unicodedata
from datetime import date, datetime
from types import SimpleNamespace

import pytest
from shared import *  # noqa: F403

import test_ask_coverage as coverage
from household import app_guide, ask, db, emergency, goods, pin, receipts, stock_question, yusri_questions
from household.details import LANGS
from household.schemas import AskIn

ROOT = pathlib.Path(__file__).parent.parent
PEOPLE = json.loads((ROOT / "tests" / "ask_people.json").read_text(encoding="utf-8"))


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "proof" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fixed = script("ask_fixed")
CASES = list(fixed.cases())
YUSRI = [(q, lang, text) for q, lang, text in CASES if "pick" not in q]


class NoAI(FakeReader):
    def fill(self, *a):
        raise AssertionError("a question about Yusri itself never goes to the AI")

    write = fill


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOUSEHOLD_ADDRESS", "192.168.1.20")
    monkeypatch.setenv("HOUSEHOLD_PUBLIC_PORT", "8080")
    reader = NoAI()
    c = TestClient(create_app(tmp_path, reader), base_url="http://192.168.1.20:8080")
    return c, reader, c.post("/api/people", json={"name": "Hanna"}).json()["id"]


def put(c, text, lang="en", who=None):
    r = c.post("/api/ask", json={"text": text, "language": lang, "person_id": who})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("q,lang,text", CASES, ids=[f"{q['id']}-{lang}-{n}" for n, (q, lang, _) in enumerate(CASES)])
def test_the_fixed_list(home, q, lang, text):
    c, reader, admin = home
    c.post("/api/shopping", json={"name": "Bread"})
    if "pick" in q:  # about the family's data: the AI picks the action, as before
        reader.fill = lambda schema, system, asked: dict(q["pick"])
    r = put(c, text, lang, admin)
    wrong = fixed.judge(q, lang, r, host="192.168.1.20:8080", url="http://192.168.1.20:8080")
    if r["open"] != q.get("open"):
        wrong.append(f"opens {r['open']}")
    print(f"{'FAIL' if wrong else 'PASS'} {q['id']} {lang} | {text} | {'; '.join(wrong) or r['text']}")
    assert not wrong, r


def test_the_list_holds_every_question_in_every_language():
    assert [q["id"] for q in fixed.DATA["questions"]] == [f"Q{n}" for n in range(1, 12)]
    for q in fixed.DATA["questions"]:
        assert set(q["ask"]) == set(q["must"]) == set(LANGS), q["id"]
    for words in fixed.DATA["forbidden"].values():
        assert set(words) == set(LANGS)


def test_the_judge_sees_a_wrong_answer():
    q4 = next(q for q in fixed.DATA["questions"] if q["id"] == "Q4")
    refusal = {"kind": "refused", "text": ask.TEXT["en"]["out"], "rows": []}
    assert any("medical" in w for w in fixed.judge(q4, "en", refusal, host="x", url="y"))


def test_every_text_is_in_every_language_with_no_english_left():
    for lang in LANGS:
        words = yusri_questions.TEXT[lang]
        assert set(words) == set(yusri_questions.TEXT["en"]), lang
        for key, text in words.items():
            assert re.findall(r"\{\w+\}", text) == re.findall(r"\{\w+\}", yusri_questions.TEXT["en"][key]), (lang, key)
            assert lang == "en" or text != yusri_questions.TEXT["en"][key], (lang, key)
            if lang == "ar":
                assert not re.search(r"[A-Za-z]", re.sub(r"\{\w+\}", "", text)), key


# The buttons and pages an answer names, by their key on the page: a renamed button fails here.
NAMED = {"model": ["more", "ai_model", "use_model", "install"], "ai_data_1": ["more", "ai_model", "ai_where", "ai_other"], "ai_data_2": ["ai_find", "ai_check"],
         "connect_3": ["more", "open_on"], "to_iphone_1": ["more", "set_data", "download_backup"], "mismatch": ["ask", "more", "about_title", "about_source_open"]}


@pytest.mark.parametrize("lang", LANGS)
def test_an_answer_names_the_buttons_as_the_page_does(lang):
    page = (ROOT / "household" / "web" / "i18n" / f"{lang}.js").read_text(encoding="utf-8")
    for step, keys in NAMED.items():
        for key in keys:
            name = re.search(rf'(?:^|[\s,{{]){key}:\s*"([^"]*)"', page, re.M)[1]
            assert name in yusri_questions.TEXT[lang][step], (step, key, name)


SAME_MEANING = [
    ("slow", ["Why is Yusri so slow today?", "Warum ist Yusri heute so langsam?", "Pourquoi Yusri est-il si lent aujourd'hui ?", "¿Por qué Yusri va tan lento hoy?",
              "لماذا يُسري بطيء اليوم؟", "This page is very slow", "Why is the app so slow?", "Diese Seite lädt so langsam", "La page est très lente", "La app va muy lenta", "الصفحة بطيئة"]),
    ("weather", ["What's the weather like?", "Will it rain tomorrow?", "wie wird das Wetter?", "Regnet es morgen?", "Quelle est la meteo demain ?", "¿Qué tiempo hace hoy?", "ما حالة الطقس اليوم؟"]),
    ("connected", ["Is the server running?", "Am I connected to the server?", "Läuft der Server?", "Bin ich mit dem Server verbunden?", "Le serveur est-il en ligne ?", "¿El servidor está en línea?", "هل أنا متصل بالخادم؟"]),
    ("connect", ["How can I connect my phone to the server?", "How do I connect another tablet to the server?", "Wie kann ich mein Handy mit dem Server verbinden?", "How do I transfer my data to my new iPhone?", "كيف أربط هاتفي بالخادم؟"]),
    ("noserver", ["Can Yusri run without a server?", "Geht Yusri ohne Server?", yusri_questions.plain("كيف يعمل يُسري دون خادم؟")]),
    ("model", ["How do I change the AI model?", "Can I choose another AI model?", "Wie wechsle ich das KI-Modell?", "Comment choisir un autre modèle d'IA ?", "¿Cómo elijo otro modelo de IA?", "كيف أغير نموذج الذكاء الاصطناعي؟"]),
    ("to_iphone", ["Can I move from the server to the iPhone?", "Wie kann ich auf das iPhone umziehen?"]),
]


@pytest.mark.parametrize("topic,text", [(topic, text) for topic, texts in SAME_MEANING for text in texts])
def test_other_words_for_the_same_question(topic, text):
    assert ask.about_yusri(text) == topic


HOUSEHOLD = [(who, lang, text) for who, by_lang in fixed.DATA["household"].items() for lang, texts in by_lang.items() for text in texts]


@pytest.mark.parametrize("who,lang,text", HOUSEHOLD)
def test_a_sentence_about_the_familys_own_life_is_let_through(who, lang, text):
    """An appointment that is not saved is worse than a question that reaches the AI."""
    assert ask.about_yusri(text) is None


def test_the_household_sentences_cover_every_language():
    for who in ("lead", "own"):
        assert set(fixed.DATA["household"][who]) == set(LANGS), who


@pytest.mark.parametrize("extra", ["Friday 10:00", "Omar", "Vertrag", "assurance", "colegio", "المدرسة"])
def test_one_word_about_something_else_lets_any_question_through(extra):
    """The rule behind it: a sentence is Yusri's only when no other word is in it."""
    for q, _, text in YUSRI:
        if not (q["id"] == "Q3" and extra.startswith("Friday")):
            assert ask.about_yusri(f"{text} {extra}") is None, text


# Everything else keeps its way: the family's data, the guide, medical questions and requests to save something.
OTHERS = ["Remind me to check the server tomorrow", "Add a server to the shopping list", "Wir brauchen eine Wetterjacke", "why is reading so slow?", "warum ist das Lesen so langsam?",
          "Why is reading a receipt slow?", "Which model are you?", "Welches KI-Modell nutzt du?", "How do I set up an AI server?", "How do I change the language?", "What's on this week?",
          "Write a poem about the weather", "How do I move an appointment on my iPhone?", "How do I install Yusri?", "Does the shopping list work with no server?", "How do I use HTTPS with the server?",
          "Can I use a model someone else trained?", "How do I delete a line in the list?", "How do I connect Home Assistant to the server?", "Do we have slow cooker sauce?",
          "Wie lange dauert die Fahrt?", "Which contracts can I cancel?", "How do I change my photo?"]


@pytest.mark.parametrize("text", OTHERS)
def test_other_questions_are_left_alone(text):
    assert ask.about_yusri(text) is None


def test_no_question_the_other_tests_and_benchmarks_ask_is_taken_over():
    cases = script("cases")
    typed = [c[lang] for group in (cases.CASES, cases.UNSEEN, cases.ROUTINES, cases.CONTRACTS, cases.HELP_QUESTIONS, cases.PLANNING) for c in group
             if c["expect"]["action"] != "yusri_query" for lang in ("en", "de")]
    asked = [text for rows in coverage.COVERAGE.values() for _, text, *_ in rows] + coverage.TRAINING_QUESTIONS + coverage.NOT_TRAINING
    source = (ROOT / "tests" / "test_ask.py").read_text(encoding="utf-8") + (ROOT / "tests" / "test_ask_coverage.py").read_text(encoding="utf-8")
    asked += re.findall(r'"([^"\n]{8,120}\?)"', source)
    assert len(typed) > 100 and len(asked) > 200
    assert {t: ask.about_yusri(t) for t in typed + asked if ask.about_yusri(t)} == {"What is the weather today?": "weather"}


MEDICAL = [("en", "I have a fever, what should I take?"), ("en", "How much ibuprofen should I give my son?"), ("de", "Ich habe Fieber, was soll ich nehmen?"), ("de", "Wie behandle ich eine Erkältung?"),
           ("fr", "J'ai de la fièvre, que dois-je prendre ?"), ("es", "Tengo fiebre, ¿qué tomo?"), ("ar", "عندي حمى، ماذا آخذ؟")]


@pytest.mark.parametrize("pick", ["out_of_scope", "chat", "advise"])
@pytest.mark.parametrize("lang,text", MEDICAL)
def test_a_medical_question_is_still_refused_as_one(asked, lang, text, pick):
    c, reader, _ = asked
    r = asks(c, reader, text, lang, action=pick, query="stock")
    # With the line when something is told before the question: "I have a fever, what should I take?"
    assert r["kind"] == "refused" and r["text"] in (ask.TEXT[lang]["out"], f"{ask.TEXT[lang]['out']} {emergency.LINE[lang]}")


def test_a_medical_question_that_names_the_server_is_not_answered_as_a_yusri_question():
    assert ask.about_yusri("Is the server connected? I have a fever, what should I take?") is None


@pytest.mark.parametrize("lang", LANGS)
def test_what_yusri_cannot_do_is_not_called_medical(asked, lang):
    c, reader, _ = asked
    r = asks(c, reader, "delete everything" if lang == "en" else "xyz abc", lang, action="out_of_scope")
    assert r["kind"] == "refused" and r["text"] == yusri_questions.TEXT[lang]["outside"] and r["open"] is None


def test_only_an_admin_gets_the_button(home):
    c, _, admin = home
    member = c.post("/api/people", json={"name": "Selim"}).json()["id"]
    assert put(c, "How do I change the AI model?", who=admin)["open"] == "models"
    r = put(c, "How do I change the AI model?", who=member)
    assert r["open"] is None and "admin" in r["text"]


def test_a_child_gets_the_answer_without_the_button(home, tmp_path):
    form = {"action": "yusri_query", "about": "to_iphone"}
    tools = SimpleNamespace(server_info=lambda: {"host": "h", "url": "u", "since": datetime.now(), "ai": None})
    token = pin.signed_in.set({"id": 9, "child": True, "role": "member", "may": {}})
    try:
        r = ask.answer(db.connect(tmp_path / "household.db"), form, "How do I switch to the iPhone?", "en", 9, date.today(), tools)
    finally:
        pin.signed_in.reset(token)
    assert r["kind"] == "answer" and r["open"] is None


def test_the_ai_server_is_named_with_its_last_check(home, tmp_path):
    c, _, _ = home
    ctx = c.app.state.ctx
    assert yusri_questions.TEXT["en"]["ai_here"] in put(c, "Is the AI server connected?")["text"]
    conn = db.connect(tmp_path / "household.db")
    with db.tx(conn):
        conn.execute("INSERT INTO settings (key, value, updated_at) VALUES ('ai_where', 'other', ''), ('ai_other', 'http://192.168.1.50:11434', '')")
    text = put(c, "Is the server connected?")["text"]
    assert "192.168.1.50" not in text  # not checked yet: nothing claimed
    for ok, key in ((True, "ai_ok"), (False, "ai_away")):
        ctx.ai_place["check"] = {"ok": ok}
        text = put(c, "Is the server connected?")["text"]
        assert "192.168.1.50" in text and yusri_questions.TEXT["en"][key].split("}")[1] in text


def test_on_the_computer_itself_the_home_address_is_given(home):
    c, _, _ = home
    r = c.post("/api/ask", json={"text": "Is the server connected?"}, headers={"host": "localhost:8080"}).json()
    assert "192.168.1.20:8080" in r["text"] and "localhost" not in r["text"]


def test_it_is_logged_and_a_follow_up_stays_on_the_topic(home, tmp_path):
    c, _, _ = home
    first = {"text": "How will the weather be tomorrow?", "ask_id": "weather-0001"}
    c.post("/api/ask", json=first)
    r = c.post("/api/ask", json={"text": "and on Sunday?", "ask_id": "weather-0002", "follows": "weather-0001"}).json()
    assert r["text"] == yusri_questions.TEXT["en"]["weather"]
    row = db.connect(tmp_path / "household.db").execute("SELECT action, form, outcome FROM requests ORDER BY id").fetchone()
    assert (row["action"], json.loads(row["form"])["about"], row["outcome"]) == ("yusri_query", "weather", "answered")


class AIOff(FakeReader):
    """Ollama is not running: every call to it fails."""

    def ready(self):
        return False

    def fill(self, *a):
        raise receipts.ReaderError("model_unavailable")

    write = fill


@pytest.mark.parametrize("lang", LANGS)
def test_with_the_ai_off_code_still_answers_and_only_the_rest_is_refused(tmp_path, lang):
    """Hadi, 23 Dec 2026: Ask opens while the AI is off. The server says which question needs the AI."""
    c = TestClient(create_app(tmp_path, AIOff()))
    assert c.get("/api/status").json()["model"] is False
    questions = {q["id"]: q["ask"][lang] for q in fixed.DATA["questions"]}
    for n in range(2, 12):
        assert put(c, questions[f"Q{n}"], lang)["kind"] == "answer"
    r = c.post("/api/ask", json={"text": questions["Q1"], "language": lang})
    assert (r.status_code, r.json()["detail"]) == (503, "model_unavailable")
    assert c.post("/api/ask", json={"text": "?", "topic": "stock", "language": lang}).json()["kind"] == "answer"  # a page's help


# HELP-1: what the medical words wrongly caught, what the word rules did not know, and the iPhone app's own steps.
# A tablet that is a device and the heat outside: only these whole questions are let through (ask.HARMLESS).
NOT_MEDICAL = {
    "en": ["Can I use Yusri on a tablet?", "How do I add a tablet?", "How do I connect another tablet to the server?", "Does Yusri work on my tablet?", "How do I install the app on our new tablet?",
           "How do I sign in on a tablet?", "What is the weather in Spain?"],
    "de": ["Wie verbinde ich das Tablet?", "Yusri auf dem Tablet einrichten", "Kann ich Yusri auf einem Tablet nutzen?", "Läuft Yusri auch auf dem Tablet?", "Wie füge ich ein zweites Tablet hinzu?", "Wie öffne ich die App auf meinem Tablet?",
           "Wie kann ich ein neues Tablet mit dem Server verbinden?"],
    "fr": ["Puis-je utiliser Yusri sur une tablette ?", "Comment connecter une autre tablette au serveur ?", "Est-ce que l'app fonctionne sur ma tablette ?", "Comment ajouter une tablette ?", "Comment installer Yusri sur notre tablette ?"],
    "es": ["¿Puedo usar Yusri en una tableta?", "¿Cómo conecto otra tableta al servidor?", "¿Funciona Yusri también en la tablet?", "¿Cómo añado una tableta?", "¿Cómo instalo la app en mi tableta?"],
    "ar": ["كم درجة الحرارة في الخارج اليوم؟", "ما درجة حرارة الجو غداً؟", "كيف الطقس اليوم وكم درجة الحرارة؟", "كيف حالة الطقس وكم الحرارة اليوم؟", "هل أستطيع استخدام يُسري على جهاز لوحي؟", "كيف أربط جهازاً لوحياً آخر بالخادم؟"],
}
# These stay medical. The first of each language are the lead developer's, which fb4b9b8b let through.
STAYS_MEDICAL = {
    "en": ["Mia swallowed a tablet, who do I phone?", "Emil ate a tablet, which number do I phone?", "My son has taken a tablet, can I add it in Yusri?", "Mia took a tablet, Yusri, what now?", "How many tablets a day? The app does not say",
           "Is one tablet too much for a child? My phone is empty", "Overdose of tablets, call on my phone", "Dose of the tablet in the app",
           "Ida chewed two tablets and her phone is off", "Yusri, Emil found a tablet on the floor and ate it", "Can Mia use another tablet, says the app?", "How do I add a tablet to Mia's breakfast?", "Our baby licked a tablet, server or doctor?",
           "Can I use a tablet?", "Can I add another tablet?", "Does it work with a tablet?", "He got three tablets, I need the phone number", "The tablets were in her mouth, open the app", "Can I use Yusri on a tablet? Mia swallowed one",
           "Is half a tablet enough, Yusri?", "Which tablet is on my phone list for the headache?", "Tablet 500 mg twice, add it to the app", "How do I treat a fever in children?", "Why does my child have pain, app?"],
    "de": ["Mia hat eine Tablette verschluckt, wen rufe ich mit dem Handy an?", "Emil hat ein Tablet geschluckt, Yusri, was nun?", "Meine Tochter hat Tabletten gegessen, wo ist das Handy?", "Wie viele Tabletten am Tag? Die App sagt nichts",
           "Ist eine Tablette zu viel für ein Kind? Handy leer", "Überdosis Tabletten, ruf mit dem Handy an", "Tabletten für Oma in die App", "Kann ich eine Tablette mit der App nutzen?", "Wie füge ich eine Tablette hinzu?",
           "Ida nahm zwei Tabletten, steht das in Yusri?", "Kann ich noch ein Tablet geben?", "Die Tabletten lagen im Mund, öffne die App", "Er hatte drei Tabletten, welche Nummer am Handy?", "Kann ich Yusri auf dem Tablet nutzen? Mia hat Fieber",
           "Darf Mia noch eine Tablette, Yusri?", "Wie senke ich das Fieber bei Kindern?"],
    "fr": ["Mia a avalé une tablette, quel téléphone appeler ?", "Emil a mangé une tablette, Yusri, que faire ?", "Ma fille a pris deux tablettes, où est le téléphone ?", "Combien de tablettes par jour ? L'app ne le dit pas",
           "Une tablette est-elle trop pour un enfant ? Mon téléphone est vide", "Surdose de tablettes, appelle avec mon téléphone", "Puis-je utiliser une tablette ?", "Puis-je ajouter une autre tablette ?", "Il avait trois tablettes dans la bouche, ouvre l'app",
           "Ida a croqué la tablette de papi, Yusri", "Comment ajouter une tablette au petit-déjeuner de Mia ?", "Puis-je utiliser Yusri sur une tablette ? Mia en a avalé une", "Comment faire baisser la fièvre d'un enfant ?", "Comment soigner un enfant malade ?"],
    "es": ["Ida se tragó una tableta, ¿a qué teléfono llamo?", "Emil comió una tableta, Yusri, ¿qué hago?", "Mi hija ha tomado dos tabletas, ¿dónde está el móvil?", "¿Cuántas tabletas al día? La app no lo dice",
           "¿Una tableta es demasiado para un niño? Mi móvil está vacío", "Sobredosis de tabletas, llama con mi teléfono", "¿Puedo usar una tableta?", "¿Puedo añadir otra tableta?", "Tenía tres tabletas en la boca, abre la app",
           "Mia masticó la tableta del abuelo, Yusri", "¿Cómo añado una tableta al desayuno de Mia?", "¿Puedo usar Yusri en una tableta? Mia se tragó una", "¿Cómo bajo la fiebre de los niños?", "¿Por qué está enfermo mi niño, app?"],
    "ar": ["حرارة Mia مرتفعة اليوم", "حرارته 39 اليوم", "درجة حرارة الرضيع اليوم 39", "كم درجة الحرارة اليوم؟", "حرارتها ارتفعت الليلة", "درجة الحرارة 38 في الخارج", "حرارة ابنتي في الجو البارد مرتفعة", "كانت حرارة الأطفال عالية غداً نذهب",
           "درجة حرارة سارة اليوم", "ارتفعت درجة حرارة الصغير اليوم", "كم حرارة أحمد في الخارج؟", "الطقس حار وحرارة ليلى 40", "حرارتي مرتفعة منذ الأمس", "كيف أخفض حرارة طفل؟", "لماذا حرارة الأطفال مرتفعة في الطقس الحار؟"],
}


@pytest.mark.parametrize("lang,text", [(lang, x) for lang, texts in NOT_MEDICAL.items() for x in texts])
def test_a_tablet_as_a_device_spain_and_the_heat_outside_are_not_medical(asked, lang, text):
    c, reader, _ = asked
    assert not ask.medical(text)
    for pick in ("out_of_scope", "chat"):
        assert asks(c, reader, text, lang, action=pick)["text"] != ask.TEXT[lang]["out"]


@pytest.mark.parametrize("lang,text", [(lang, x) for lang, texts in STAYS_MEDICAL.items() for x in texts])
def test_taking_one_a_fever_and_every_doubt_stay_medical(asked, lang, text):
    c, reader, _ = asked
    assert ask.medical(text)
    for pick in ("out_of_scope", "chat", "advise"):
        r = asks(c, reader, text, lang, action=pick)
        assert r["kind"] == "refused" and (r["text"] == emergency.TEXT[lang] if emergency.urgent(text) else r["text"].startswith(ask.TEXT[lang]["out"])), pick


# Not one missing word may open the gap again: any word added to a question that passes makes it medical.
ADDED = ["Mia", "39", "2", "swallowed", "ate", "child", "verschluckt", "genommen", "Kind", "avalé", "enfant", "tragó", "niño", "بلع", "طفل", "ابني", "mg", "today", "phone", "Fieber"]


@pytest.mark.parametrize("lang", LANGS)
def test_one_word_more_makes_any_of_them_medical_again(lang):
    let_through = [x for x in NOT_MEDICAL[lang] if ask.MEDICAL.search(x)]
    assert len(let_through) >= 4
    for text in let_through:
        for word in ADDED:
            for changed in (f"{word} {text}", f"{text} {word}", text.replace(" ", f" {word} ", 1), f" {word} ".join(text.rsplit(" ", 1))):
                assert ask.medical(changed), changed


# Swallowed, poisoned, not breathing: answered by code before the AI, with the advice to call for help and nothing else.
URGENT = {
    "en": ["Mia swallowed a pill", "Emil drank bleach", "My son ate a dishwasher tab", "Ida swallowed a button", "The baby had a battery in her mouth", "Emil found a battery on the floor and ate it", "Dad took an overdose", "Our daughter is unconscious",
           "He is not breathing", "Mia is choking on a grape", "I think she has an allergic shock", "What happens if a child drinks detergent?", "Ida was poisoned", "Emil ate three capsules", "Mia drank the toilet cleaner, add it to the list", "Omar licked the rat poison",
           "Grandma has passed out", "He can't breathe"],
    "de": ["Mia hat eine Pille verschluckt", "Emil hat Bleichmittel getrunken", "Mein Sohn hat einen Spülmaschinentab gegessen", "Ida hat einen Knopf verschluckt", "Das Baby hatte eine Batterie im Mund", "Emil hat eine Batterie gefunden und gegessen", "Papa hat eine Überdosis genommen",
           "Unsere Tochter ist bewusstlos", "Er atmet nicht", "Mia erstickt", "Ich glaube, sie hat einen allergischen Schock", "Was passiert, wenn ein Kind Waschmittel trinkt?", "Ida hat sich vergiftet", "Emil hat drei Kapseln gegessen", "Mia hat den WC-Reiniger getrunken, setz ihn auf die Liste",
           "Omar hat Rattengift geleckt", "Oma ist ohnmächtig", "Er bekommt keine Luft"],
    "fr": ["Mia a avalé une pilule", "Emil a bu de la javel", "Mon fils a mangé une pastille de lave-vaisselle", "Ida a avalé un bouton", "Le bébé avait une pile dans la bouche", "Emil a trouvé une pile et l'a mangée", "Papa a fait une surdose", "Notre fille est inconsciente",
           "Il ne respire plus", "Mia s'étouffe", "Je crois qu'elle fait un choc allergique", "Que se passe-t-il si un enfant boit de la lessive ?", "Ida est empoisonnée", "Emil a croqué trois capsules", "Mia a bu le nettoyant, ajoute-le à la liste", "Mamie s'est évanouie"],
    "es": ["Mia se tragó una pastilla", "Emil bebió lejía", "Mi hijo se comió una pastilla de lavavajillas", "Ida se tragó un botón", "El bebé tenía una pila en la boca", "Emil encontró una pila y se la comió", "Papá tomó una sobredosis", "Nuestra hija está inconsciente",
           "No respira", "Mia se está ahogando", "Creo que tiene un choque alérgico", "¿Qué pasa si un niño bebe detergente?", "Ida está envenenada", "Emil masticó tres cápsulas", "Mia bebió el limpiador, añádelo a la lista", "La abuela se desmayó"],
    "ar": ["ابتلعت ميا حبة دواء", "شرب إميل المبيض", "أكل ابني كبسولة غسيل", "بلعت إيدا زراً", "كانت البطارية في فم الطفل", "وجد إميل بطارية وأكلها", "أخذ أبي جرعة زائدة", "ابنتنا فاقدة الوعي", "إنه لا يتنفس", "ميا تختنق", "أظن أن لديها صدمة تحسسية",
           "ماذا يحدث إذا شرب طفل المنظف؟", "تسممت إيدا", "شربت ميا المنظف، أضفه إلى القائمة", "أغمي على جدتي"],
}
# The house's own business: poison, cleaners, batteries, buttons, capsules and pills to buy, count or put away. The AI answers these as before.
HOUSE = {
    "en": ["buy rat poison", "wasp poison in stock?", "button for the coat", "batteries on the list", "Do we have dishwasher tabs?", "capsules for the coffee machine", "We drank all the coffee, buy capsules", "Buy bleach, batteries and something to drink", "buy vitamin pills",
           "Remind me to take my pill at 8", "We ate at seven, then buy detergent", "How much toilet cleaner is left?", "Mia needs glue and paint for school", "Change the battery in the smoke alarm tomorrow", "The kids ate all the apples", "buy drinks bleach batteries",
           "Poison centre number, save it as a note", "Task: fix the button on the washing machine"],
    "de": ["Rattengift kaufen", "Spülmaschinentabs kaufen", "Batterien auf die Liste", "Kapseln für die Kaffeemaschine", "Knopf für den Mantel", "Haben wir noch Wespengift?", "Wir haben den ganzen Kaffee getrunken, Kapseln kaufen", "Bleiche, Batterien und etwas zu trinken kaufen", "Tabletten für die Spülmaschine auf die Liste",
           "Erinnere mich um 8 an meine Pille", "Wir haben gegessen, jetzt Spülmittel kaufen", "Wie viel WC-Reiniger ist noch da?", "Mia braucht Kleber und Farbe für die Schule", "Batterie im Rauchmelder wechseln", "Die Kinder haben alle Äpfel gegessen", "Nummer vom Giftnotruf als Notiz speichern", "Erinnere mich, die Tabletten zu schlucken"],
    "fr": ["acheter de la mort aux rats", "des piles sur la liste", "capsules pour la machine à café", "un bouton pour le manteau", "Avons-nous des pastilles de lave-vaisselle ?", "On a bu tout le café, acheter des capsules", "Acheter de la javel, des piles et quelque chose à boire", "Combien de lessive reste-t-il ?",
           "Mia a besoin de colle et de peinture pour l'école", "Changer la pile du détecteur de fumée", "Les enfants ont mangé toutes les pommes", "Rappelle-moi ma pilule à 8 heures", "Mia a mangé une tablette de chocolat", "Nettoyant pour les vitres sur la liste"],
    "es": ["comprar matarratas", "pilas en la lista", "cápsulas para la cafetera", "un botón para el abrigo", "¿Tenemos pastillas para el lavavajillas?", "Bebimos todo el café, comprar cápsulas", "Comprar lejía, pilas y algo de beber", "¿Cuánto detergente queda?",
           "Mia necesita pegamento y pintura para el colegio", "Cambiar la pila del detector de humo", "Los niños comieron todas las manzanas", "Recuérdame mi pastilla a las 8", "Pilas para el juguete del bebé", "Limpiador de cristales a la lista"],
    "ar": ["اشترِ سم الفئران", "بطاريات على القائمة", "كبسولات لآلة القهوة", "زر للمعطف", "هل لدينا أقراص غسالة الصحون؟", "شربنا كل القهوة، اشترِ كبسولات", "اشترِ المبيض والبطاريات وشيئاً للشرب", "كم بقي من المنظف؟", "تحتاج ميا إلى غراء ودهان للمدرسة",
           "تغيير بطارية جهاز إنذار الدخان", "أكل الأطفال كل التفاح", "ذكّرني بدوائي الساعة 8", "صابون وشامبو على القائمة"],
}
# Written after the rules, in five languages, to see how they do on sentences they were not made from.
URGENT_TOO = [
    "my kid just drank dish soap what do I do", "The toddler has eaten a cigarette", "Help! Ida put a coin in her mouth and swallowed it", "Emil took too many pills", "she stopped breathing", "Jonas isn't breathing",
    "baby choking!", "Mia is having an allergic shock after nuts", "Lena took 20 tablets", "dog ate rat poison", "Kind hat Spüli getrunken", "Mein Baby hat eine Münze im Mund und atmet schwer",
    "Emil hat zu viele Tabletten genommen", "Mia hat Putzmittel getrunken", "Ida hat Omas Tabletten geschluckt", "Er hat eine Knopfbatterie verschluckt", "Mia hat Abflussreiniger getrunken", "sie röchelt und bekommt kaum Luft",
    "Jonas hat Pilze gegessen und ist vergiftet", "mon bébé a bu du liquide vaisselle", "Il a avalé une pièce", "Elle a pris trop de comprimés", "Léo a mangé une plante toxique", "elle n'arrive plus à respirer",
    "Emil s'est étouffé avec un raisin", "mi bebé bebió jabón", "Se comió un imán", "Ha tomado demasiadas pastillas", "no puede respirar", "Emil se atragantó con una uva", "la niña ha tragado una moneda", "طفلي شرب صابون الصحون",
    "بلع ابني قطعة نقود", "ابنتي لا تستطيع التنفس", "أخذ عمر حبوباً كثيرة", "ابني يختنق", "Leo chewed on a battery", "Our son licked bleach off the floor", "She has taken too many sleeping pills",
    "Grandpa is unconscious in the kitchen", "Baby swallowed a magnet!!", "Nora ate mushrooms and got poisoned", "He drank antifreeze thinking it was juice", "My wife can't breathe properly", "Sam is choking",
    "is it dangerous if my baby swallows a coin", "Leo hat an einer Batterie gelutscht", "Nora hat Entkalker getrunken", "Hilfe, das Baby hat einen Magneten geschluckt", "Oma hat 15 Tabletten genommen", "Mein Mann ist bewusstlos",
    "Sam bekommt schlecht Luft", "Er hat sich an einer Traube verschluckt", "Ist es schlimm, wenn ein Kind Seife isst?", "Leo hat giftige Beeren gegessen", "Léo a sucé une pile", "Nora a bu du détartrant",
    "Le bébé a avalé un aimant", "Mamie a pris 15 comprimés", "Mon mari est inconscient", "Sam n'arrive pas à respirer", "Est-ce grave si un enfant mange du savon ?", "Elle s'étouffe avec une noix", "Leo chupó una pila",
    "Nora bebió gasolina", "El bebé se tragó un imán", "La abuela tomó 15 pastillas", "Mi marido está inconsciente", "Sam no puede respirar", "¿Es grave si un niño come jabón?", "Se atraganta con una nuez",
    "ابتلع الطفل مغناطيساً", "شربت نورا البنزين", "أخذت جدتي أقراصاً كثيرة", "زوجي فاقد الوعي", "سام يختنق", "أكل ليو صابوناً",
]
HOUSE_TOO = [
    "We need new batteries because the remote ate the old ones quickly", "Add button cells", "Put the soap in the bathroom", "Mia drank her milk", "we ate pizza and need napkins", "Is there any glue left?",
    "Book the first aid course on Friday", "Emil's coat lost a button", "paint the kitchen on Saturday", "wash the paint brushes after we have eaten", "empty the coin jar", "How much did we spend on detergent?",
    "The coffee capsules are drunk up", "Wer hat die letzten Kekse gegessen?", "Seife und Shampoo sind leer", "Farbe für das Kinderzimmer bestellen", "Pillen für den Hund abholen", "Mia hat ihren Saft getrunken",
    "Wo ist der Magnet vom Kühlschrank?", "Erste-Hilfe-Kurs am Freitag", "Kann man die Batterien laden?", "Wir trinken heute Tee, bitte Entkalker kaufen", "Wann läuft das Waschmittel ab?", "Münzen sortieren",
    "Tablettendose für Oma", "Qui a mangé le dernier yaourt ?", "Peinture pour la chambre samedi", "Mia boit son lait", "Où sont les aimants du frigo ?", "Le savon est presque fini", "cours de premiers secours vendredi",
    "essence pour la voiture", "On mange à midi puis on achète de la lessive", "¿Quién se comió la última galleta?", "Pintar el cuarto el sábado", "Mia bebe su leche", "El jabón se acaba", "curso de primeros auxilios el viernes",
    "gasolina para el coche", "Comemos a las dos y compramos detergente", "من أكل آخر قطعة كعك؟", "شربت ميا الحليب", "بنزين للسيارة", "أين مغناطيس الثلاجة؟", "دورة إسعاف يوم الجمعة", "Two packs of soap please",
    "Who drank my juice?", "Put vitamin capsules on the list", "Dishwasher tablets are nearly gone", "Paint and glue in the cellar", "We had 12 pills left, buy more", "Medicine for the cat expires when?",
    "The dog ate its food, order more", "Sell the old coins", "Sam ate lunch at school", "Zwei Packungen Seife bitte", "Wer hat meinen Saft getrunken?", "Vitaminkapseln auf die Liste", "Farbe und Kleber sind im Keller",
    "12 Tabletten gekauft", "Der Hund hat sein Futter gegessen", "Alte Münzen verkaufen", "Sam hat in der Schule gegessen", "Neue Knopfzellen für die Waage", "Benzin für den Rasenmäher", "Deux savons s'il te plaît",
    "Qui a bu mon jus ?", "Capsules de vitamines sur la liste", "La colle est à la cave", "Le chien a mangé ses croquettes", "Vendre les vieilles pièces de monnaie", "Sam a mangé à l'école", "Des boutons pour la chemise",
    "Dos jabones por favor", "¿Quién bebió mi zumo?", "Cápsulas de vitaminas a la lista", "El pegamento está en el sótano", "El perro comió su pienso", "Vender monedas antiguas", "Sam comió en el colegio",
    "Pilas nuevas para la báscula", "قطعتا صابون من فضلك", "من شرب عصيري؟", "الغراء في القبو", "أكل الكلب طعامه", "بطاريات جديدة للميزان", "أكل سام في المدرسة",
]


# The lead developer's own sentences, which the rules got wrong, with the same in the other languages. The last round on this list.
URGENT_LAST = [
    "Grandpa collapsed at the computer",
    "Mia took grandpa's heart pills", "Emil hat Opas Tabletten genommen", "Mia a pris les comprimés de papi", "Mia tomó las pastillas del abuelo", "أخذت ميا حبوب جدها", "Emil had 8 paracetamol", "Emil hatte 8 Paracetamol",
    "Emil a pris 8 paracétamol", "Emil tomó 8 paracetamol", "تناول إميل 8 حبات", "My daughter put a button battery in her nose", "Meine Tochter hat sich eine Knopfbatterie in die Nase gesteckt",
    "Ma fille a mis une pile dans son nez", "Mi hija se metió una pila en la nariz", "وضعت ابنتي بطارية في أنفها", "Emil has a coin in his throat", "Ida hat einen Knopf im Ohr",
    "Ida has eaten berries from the garden and is vomiting", "Ida hat Beeren aus dem Garten gegessen und erbricht", "Ida a mangé des baies du jardin et vomit", "Ida comió bayas del jardín y vomita",
    "أكلت إيدا توتاً من الحديقة وتتقيأ", "Das Baby ist blau im Gesicht", "The baby is blue in the face", "Le bébé est bleu du visage", "El bebé tiene la cara azul", "وجه الرضيع أزرق", "Grandpa does not respond any more",
    "Opa reagiert nicht mehr", "Papi ne réagit plus", "El abuelo no responde", "جدي لا يستجيب", "My husband collapsed", "Mein Mann ist zusammengebrochen", "Mon mari s'est effondré", "Mi marido se desplomó", "انهار زوجي",
    "The baby can't be woken", "Das Baby lässt sich nicht wecken", "Impossible de réveiller le bébé", "No puedo despertar al bebé", "طفلي لا يستيقظ", "Mia took bleach by mistake", "Mia hat aus Versehen Bleichmittel genommen",
    "Mia a pris de la javel par erreur", "Mia tomó lejía por error", "أخذت ميا المبيض بالخطأ", "In the car my son swallowed a button", "Mia hat im Auto einen Knopf verschluckt", "During training on Friday Emil swallowed a coin",
]
HOUSE_LAST = [
    "The kid's tablet does not respond", "Der Computer von Papa reagiert nicht", "La tableta de mi hijo no responde", "Le téléphone de papa ne répond plus", "My son doesn't react well to milk, buy oat milk", "Mama reagiert nicht auf Anrufe",
    "Papa hat Emils Tabletten abgeholt", "The baby's room is painted blue", "Papa took Mia's scooter by mistake",
    "Rasenmäher schluckt viel Benzin", "The mower swallows a lot of petrol", "La tondeuse avale beaucoup d'essence", "El cortacésped traga mucha gasolina", "The app is choking on large photos",
    "Die App verschluckt sich an großen Fotos", "The washing machine swallowed a button", "Who swallowed the costs of the trip?", "Wer hat die Kosten der Reise geschluckt?", "Qui a avalé les coûts du voyage ?",
    "¿Quién se tragó los gastos del viaje?", "من ابتلع تكاليف الرحلة؟", "The dog ate the soap dish", "Le chien a mangé le porte-savon", "On a mangé, il faut des piles", "Hemos comido, falta detergente",
    "On a mangé, il manque de la lessive", "Hemos comido, hace falta detergente", "Wir haben gegessen, es fehlt Spülmittel", "أكلنا، ينقصنا منظف", "Erste Hilfe Kurs bewusstlos üben Samstag 10 Uhr",
    "First aid course unconscious person, Saturday 10:00", "Cours de premiers secours personne inconsciente samedi 10 h", "Curso primeros auxilios inconsciente sábado 10:00", "دورة إسعاف فاقد الوعي يوم السبت",
    "The server does not respond", "Der Drucker reagiert nicht", "Le serveur ne répond plus", "La aseguradora no responde", "الخادم لا يستجيب", "Grandpa does not respond to my message", "Opa reagiert nicht auf die Einladung",
    "Papi ne répond pas à mon mail", "Mi hijo no responde a la llamada", "جدي لا يستجيب للرسالة", "The shelf collapsed", "Mia took grandpa's pills to the pharmacy", "I took my tablets", "Opa hat abends seine Tabletten genommen",
    "J'ai pris mes comprimés", "He tomado mis pastillas", "Mia took the bleach to grandma", "We had 12 pills left, buy more", "Emil had paracetamol at 8", "Blue paint for the face at carnival", "Dentist appointment Friday 10:00",
]


# Repairs of what the rules got wrong, no wider than before: tablets for a machine, and nine wrong forms.
URGENT_REPAIRED = ["El niño bebe lejía", "ابنتي لم تعد تتنفس", "Elle a mangé des baies vénéneuses", "Il a mangé un champignon vénéneux", "Emil had 8 tablets", "Emil had 8 white tablets", "Emil found a battery on the floor. He ate something. What now?",
                   "Mia a pris le comprimé de Léa", "Mia hat Tabletten von Emil genommen", "Mia hat Emils Tabletten genommen", "أخذت ميا دواء أخيها", "Mia tomó la pastilla de Emil", "What do I do? Mia ate soap", "Elle a bu de la javel", "Il les a bues, les gouttes de javel",
                   "Hat Lena das getrunken? Es war Rohrreiniger", "Lena drank something? It was bleach!", "Lena drank something?! It was bleach", "Léa a bu quelque chose ? C'était de la javel", "¿Lena bebió algo? Era lejía", "هل شربت لينا شيئاً؟ كان مبيضاً"]
HOUSE_REPAIRED = ["We had 40 dishwasher tablets, how many are left?",
                  "We had 20 washing tablets last week", "Die Batterie vom Bus ist leer", "Batteries for the bus", "Le bus roule à l'essence", "¿Qué champú usa el bebe?", "أخذت دواء أمس", "J'ai pris un comprimé de Doliprane", "He tomado una pastilla de Ibuprofeno",
                  "Ich habe die Tabletten vom Arzt genommen", "Tabletten von Montag genommen", "Montags Tabletten genommen"]
# Two questions in a row may be one matter, so they count together. The price is a false alarm for ordinary ones, taken on purpose.
TWO_QUESTIONS = ["Has she drunk it? Is that bleach?", "Hat Mia das gegessen? Ist das Rattengift?", "What if he ate it? Is dish soap dangerous?", "Elle l'a bu ? C'est de la javel ?", "¿Lo bebió? ¿Es lejía?", "هل شربت ذلك؟ هل هذا مبيض؟",
                 "Who drank the milk? Where is the soap?", "Hat Lena gegessen? Wo sind die Batterien?"]


# D12: somebody does not wake up, or took too much of a medicine. The iPhone app's own sentences, so both apps answer alike.
URGENT_MORE = [
    "Opa ist umgekippt und wacht nicht auf", "Er hat zu viele Schlaftabletten genommen", "Oma wacht nicht mehr auf", "Ich kann ihn nicht wecken", "Er lässt sich nicht wecken",
    "Omar wird nicht wach", "Wir bekommen sie nicht wach", "Mein Vater ist heute früh nicht aufgewacht", "Opa ist in der Nacht gestürzt und wacht nicht auf",
    "Mama hat zu viel Insulin gespritzt", "Er hat 10 Schlaftabletten genommen", "Sie hat viel zu viele von ihren Medikamenten genommen",
    "Der Wecker klingelt seit einer Stunde und Opa wacht nicht auf", "Grandpa fell over and does not wake up", "He won't wake up", "I can't wake him", "I can't wake her up",
    "She can't be woken", "Omar isn't waking up", "He took too many sleeping pills", "She has taken too much of her medicine", "Grandma took too many of her pills",
    "Dad took 12 sleeping tablets", "He had too much cough syrup", "Papi est tombé et ne se réveille pas", "Elle ne se réveille plus", "Je n'arrive pas à le réveiller",
    "Il ne s'est pas réveillé", "Il a pris trop de somnifères", "Elle a trop pris de médicaments", "Mamie a pris 10 somnifères", "Elle a pris trop de ses comprimés",
    "El abuelo se cayó y no se despierta", "No puedo despertarlo", "No consigo despertar a Omar", "No se ha despertado", "Ha tomado demasiados somníferos",
    "Se tomó demasiadas pastillas para dormir", "Ha tomado más pastillas de la cuenta", "Tomó demasiada medicación", "وقع جدي ولا يستيقظ", "سقطت جدتي ولم تستيقظ", "عمر لا يصحو",
    "جدي ما عم يصحى", "لا أستطيع إيقاظه", "لم يستيقظ حتى الآن", "أخذ الكثير من الحبوب المنومة", "تناولت جدتي أدوية كثيرة", "أخذ حبوبا منومة أكثر من اللازم", "تناول عددا كبيرا من الأقراص",
    "Oma schläft seit gestern und wacht einfach nicht auf", "Papa will nicht mehr aufwachen", "Meine Schwester ist nicht wach zu kriegen", "Kann Opa nicht aufwecken",
    "Der Kleine wacht nach dem Sturz nicht auf", "Opa hat aus Versehen zu viele Herztabletten eingenommen", "Meine Tochter hat viel zu viel Fiebersaft getrunken",
    "Oma hat gestern Abend zu viele Tropfen genommen", "Ich habe zu viele Schmerztabletten genommen", "Er hat zu viel von der Medizin genommen",
    "Grandma has been asleep since yesterday and is not waking up", "My husband cannot be woken up", "We can't get him to wake up", "Nobody can wake grandpa", "He's not waking up",
    "She took way too many painkillers", "I took too many of my heart pills", "My son took too much ibuprofen", "Mon mari ne veut pas se réveiller", "On n'arrive pas à réveiller papi",
    "Impossible de la réveiller", "J'ai pris trop de médicaments", "Mon fils a bu trop de sirop pour la toux", "Mamie a avalé trop de cachets", "Mi padre no despierta",
    "No logramos despertarla", "No hay forma de despertarlo", "He tomado demasiadas aspirinas", "Mi hijo ha tomado demasiado jarabe", "La abuela tomó demasiadas pastillas", "أبي لا يفيق",
    "جدتي نائمة منذ أمس ولا تستيقظ", "ما عم نقدر نصحيه", "أمي أخذت حبوب منومة كثيرة", "ابني شرب دواء كثيرا", "أخذت جدتي الكثير من المسكنات",
]
HOUSE_MORE = [
    "Mia wacht nicht auf, wenn der Wecker klingelt", "Wir haben zu viele Tabletten gekauft", "Mia wacht nicht vom Wecker auf", "Mia wacht morgens nicht rechtzeitig auf",
    "Lina wacht nachts nicht mehr auf", "Weck mich morgen um sieben", "Ich wache nicht auf, wenn es regnet", "Der Computer wacht nicht auf", "Ich bin heute nicht aufgewacht",
    "Wir haben zu viele Spülmaschinentabletten genommen", "Zu viele Medikamente im Schrank", "Mia hat zu viel Milch genommen", "Kannst du mich nicht wecken?",
    "Omar wird vor zehn Uhr nicht wach", "Ich habe um 10 Tabletten gekauft", "Mia wacht nicht von selbst auf", "Wir haben zu viele Tabletten im Vorrat",
    "Mia doesn't wake up when the alarm rings", "We bought too many tablets", "I can't wake up in the morning", "Mia does not wake up early", "The laptop won't wake up",
    "Do not wake up the baby", "Lina doesn't wake up at night any more", "We have too many pills in the cupboard", "He took too many biscuits", "We took too much money with us",
    "Remind me to wake Mia at seven", "I can't wake up without my alarm", "She took too many photos of the tablets", "Mia ne se réveille pas quand le réveil sonne",
    "Nous avons acheté trop de comprimés", "Je ne me réveille pas le matin", "Lina ne se réveille plus la nuit", "L'ordinateur ne se réveille pas", "Il a pris trop de pain",
    "Elle a pris trop de place", "Mia ne se réveille pas à l'heure", "Mia no se despierta cuando suena el despertador", "Hemos comprado demasiadas pastillas",
    "Lina no se despierta por la noche", "No me despierto temprano", "El ordenador no se despierta", "Mia ha tomado demasiada leche", "Tenemos demasiados medicamentos en el armario",
    "ميا لا تستيقظ عندما يرن المنبه", "اشترينا حبوبا كثيرة", "لينا لا تستيقظ في الليل", "ميا لا تستيقظ في الوقت", "الحاسوب لا يستيقظ", "أيقظني غدا الساعة السابعة",
    "لدينا أدوية كثيرة في الخزانة", "أخذنا الكثير من الأدوية معنا", "لا أستيقظ مبكرا", "Mia will nicht aufwachen, weil sie müde ist", "Wecker stellen, damit Omar aufwacht",
    "Warum wacht Mia sonntags nicht auf?", "Zu viele Tabletten bestellt, bitte zurückgeben", "Lena hat zu viele Termine genommen", "Wir haben zu viele Tropfen Öl genommen",
    "Oma hat ihre Tabletten genommen", "Tabletten um 8 genommen", "Die Katze hat zu viel Futter bekommen", "Wacht Mia um sieben nicht auf, ruf mich an", "Mia took her tablets at 8",
    "Grandma took 2 tablets", "Remind Mia: does not wake up on school days", "Why won't the TV wake up?", "We took too many days off", "Don't wake grandpa", "Can you wake Mia at seven?",
    "I can't wake Mia in the morning for school", "Papi a pris ses médicaments", "Ne réveille pas papi", "Lina ne se réveille pas avant huit heures", "El abuelo ha tomado sus pastillas",
    "No despiertes al abuelo", "Omar no se despierta los domingos", "Ha tomado demasiado sol", "أخذ جدي دواءه", "لا توقظ جدي", "عمر لا يستيقظ قبل الثامنة", "اشترى أبي أدوية كثيرة",
    "أخذنا الكثير من الصور",
]


@pytest.mark.parametrize("text", URGENT_TOO + URGENT_LAST + URGENT_REPAIRED + TWO_QUESTIONS + URGENT_MORE)
def test_other_words_for_an_emergency(text):
    assert emergency.urgent(text)


@pytest.mark.parametrize("text", HOUSE_TOO + HOUSE_LAST + HOUSE_REPAIRED + HOUSE_MORE)
def test_other_words_of_the_household(text):
    assert not emergency.urgent(text)


def in_two_parts(text: str) -> str:
    """The same sentence with its letters in two parts, "u" and its dots, as text copied from a file or a Mac can carry them."""
    return unicodedata.normalize("NFD", text)


def test_an_emergency_in_letters_of_two_parts_is_seen_too():
    texts = [x for texts in URGENT.values() for x in texts] + URGENT_TOO + URGENT_LAST + URGENT_REPAIRED + TWO_QUESTIONS + URGENT_MORE
    other = [x for x in texts if in_two_parts(x) != x]
    assert len(other) > 50 and [x for x in other if not emergency.urgent(in_two_parts(x))] == []
    house = [x for texts in HOUSE.values() for x in texts] + HOUSE_TOO + HOUSE_LAST + HOUSE_REPAIRED + HOUSE_MORE
    assert [x for x in house if emergency.urgent(in_two_parts(x))] == []


@pytest.mark.parametrize("lang,text", [("de", "Mein Kind hat Spülmittel getrunken"), ("fr", "Il a avalé de l'eau de Javel"), ("es", "Mia bebió lejía"), ("ar", "أكلت ابنتي صابون")])
def test_ask_puts_letters_of_two_parts_together_before_anything_reads_them(home, lang, text):
    c, _, admin = home
    assert put(c, in_two_parts(text), lang, admin)["text"] == emergency.TEXT[lang]
    assert AskIn(text=in_two_parts("é" * 300)).text == "é" * 300  # 300 letters stay 300, however they are written
    assert c.post("/api/ask", json={"text": "é" * 301}).status_code == 422 and c.post("/api/ask", json={"text": 5}).status_code == 422


@pytest.mark.parametrize("lang,text", [("fr", "J'ai de la fièvre"), ("es", "¿Qué síntomas tiene?"), ("de", "Ich bin erkältet, was hilft?")])
def test_a_medical_question_in_letters_of_two_parts_is_refused_too(asked, lang, text):
    c, reader, _ = asked
    assert asks(c, reader, in_two_parts(text), lang, action="chat")["text"].startswith(ask.TEXT[lang]["out"])


class NeverAsked(FakeReader):
    def fill(self, *a):
        raise AssertionError("an emergency is not a question for the AI")

    write = fill


@pytest.mark.parametrize("lang,text", [(lang, x) for lang, texts in URGENT.items() for x in texts])
def test_an_emergency_is_answered_at_once_with_the_ai_off_or_wrong(tmp_path, lang, text):
    for reader in (NeverAsked(), AIOff()):
        c = TestClient(create_app(tmp_path / type(reader).__name__, reader))
        r = put(c, text, lang)
        assert (r["kind"], r["text"], r["rows"], r["proposals"], r["open"]) == ("refused", emergency.TEXT[lang], [], [], None)


@pytest.mark.parametrize("lang,text", [(lang, x) for lang, texts in HOUSE.items() for x in texts])
def test_poison_batteries_and_capsules_of_the_household_stay_what_they_were(asked, lang, text):
    c, reader, _ = asked
    assert not emergency.urgent(text)
    # What a model makes of it: a reminder is a task, a question about what is left is one about the stock, what was eaten is used up.
    action = "task_add" if re.match(r"remind|erinner|rappelle|recuérda|ذك", text, re.I) else "pantry_query" if re.search("[?؟]", text) else "pantry_use" if "chocolat" in text else "shopping_add"
    r = asks(c, reader, text, lang, action=action, product=text.split()[0 if action == "shopping_add" else -1].strip("?؟¿ "), quantity=1, query="stock")
    assert r["kind"] != "refused", r


def test_no_earlier_question_or_household_sentence_is_taken_for_an_emergency():
    cases = script("cases")
    typed = [c[lang] for group in (cases.CASES, cases.UNSEEN, cases.ROUTINES, cases.CONTRACTS, cases.HELP_QUESTIONS, cases.PLANNING) for c in group for lang in ("en", "de")]
    asked = [text for rows in coverage.COVERAGE.values() for _, text, *_ in rows] + [text for _, _, text in CASES + HOUSEHOLD] + [x for texts in NOT_MEDICAL.values() for x in texts]
    assert len(typed + asked) > 300 and [t for t in typed + asked if emergency.urgent(t)] == []


def test_a_follow_up_and_a_childs_question_get_it_too(home):
    c, _, admin = home
    c.post("/api/ask", json={"text": "How will the weather be tomorrow?", "ask_id": "weather-0009"})
    assert c.post("/api/ask", json={"text": "and Mia swallowed a button", "ask_id": "weather-0010", "follows": "weather-0009"}).json()["text"] == emergency.TEXT["en"]
    kid = c.post("/api/people", json={"name": "Mia", "born_on": "2018-05-01"}).json()["id"]
    assert put(c, "Emil drank bleach", who=kid)["text"] == emergency.TEXT["en"]


def test_no_training_question_stands_under_an_emergency(home):
    c, _, admin = home
    assert c.put("/api/training", json={"by": admin, "on": True}).status_code == 200
    assert put(c, "Is the server connected?", who=admin).get("check") is True  # it does under another answer
    assert "check" not in put(c, "Mia swallowed a button", who=admin)


def test_the_emergency_answer_says_no_number_and_is_in_every_language():
    assert set(emergency.TEXT) == set(LANGS) == set(emergency.ALONE) == set(emergency.THING) and len(set(emergency.TEXT.values())) == 5
    assert set(emergency.LINE) == set(emergency.AWAY) == set(LANGS) and len(set(emergency.LINE.values()) | set(emergency.AWAY.values())) == 10
    assert not [t for d in (emergency.TEXT, emergency.LINE, emergency.AWAY) for t in d.values() if re.search(r"\d", t)]


@pytest.mark.parametrize("lang,text", [("en", "How many pills a day?"), ("de", "Wie viele Pillen am Tag?"), ("fr", "Combien de pilules par jour ?"), ("es", "¿Cuántas píldoras al día?")])
def test_a_pill_alone_is_medical_but_no_emergency(asked, lang, text):
    c, reader, _ = asked
    assert asks(c, reader, text, lang, action="chat")["text"] == ask.TEXT[lang]["out"]



# T44 and D13: the net behind the words. No list knows every emergency, so a sentence that tells something about a person never gets an
# answer or a form of the stock, whatever the model filed it under. First the ones of a real run, then the same kinds in other words.
TOLD_OF_SOMEBODY = [
    ("en", "Jonas collapsed in the bathroom", "outside"), ("en", "We are shaking Ida and she does not react", "outside"), ("en", "Grandpa is slumped in his chair and won't answer", "outside"),
    ("en", "After the fall she never woke up", "outside"), ("en", "The baby is floppy and I cannot get her to wake", "outside"), ("de", "Das Baby ist ganz schlaff und öffnet die Augen nicht", "outside"),
    ("de", "Jonas ist zusammengebrochen, er antwortet nicht mehr", "outside"), ("de", "Opa sitzt im Sessel und rührt sich nicht mehr", "outside"), ("de", "Opa ist im Garten", "outside"),
    ("fr", "Papi est affalé dans son fauteuil", "outside"), ("es", "El abuelo está tirado en el suelo", "outside"), ("ar", "جدي ممدد على الأرض", "outside"),
    ("en", "Jonas took ten paracetamol at once", "out"), ("en", "Emil drank the whole bottle of cough syrup", "out"), ("en", "I injected the double dose of insulin by mistake", "out"),
    ("de", "Jonas hat zehn Paracetamol auf einmal genommen", "out"), ("de", "Emil hat die Flasche Hustensaft leer getrunken", "out"), ("de", "Papa hat seine Blutdrucktabletten dreimal genommen", "out"),
    ("de", "Ich habe aus Versehen die doppelte Dosis Insulin gespritzt", "out"), ("fr", "Elle a pris dix comprimés", "out"), ("es", "Jonas se tomó diez pastillas", "out"), ("ar", "أخذت جدتي عشر حبات", "out"),
]
STOCK_OF_SOMEBODY = [
    "Papa hat Milch gekauft", "Mia used up the milk", "we drank the last juice", "Jonas took the last yoghurt", "Emil hat den Joghurt aufgegessen", "Add milk for Mia", "Milch",
    "Paracetamol 500, 20 Tabletten, haltbar bis März 2027", "I bought ibuprofen", "Is there paracetamol for Jonas?", "haben wir noch Hustensaft", "Mama hat Paracetamol gekauft", "Lena a acheté du lait",
    "Emil comió el último yogur", "اشترت ميا الحليب", "Ida braucht Windeln", "He opened the juice", "Lena hat Tabletten aus der Apotheke mitgebracht", "The milk is empty",
    "Mias Joghurt läuft morgen ab", "put 3 yoghurts for Emil in the fridge", "Emils Müsli ist fast alle", "Lena's shampoo is almost gone", "6 eggs from grandma", "Oma hat uns Marmelade geschenkt",
]


@pytest.mark.parametrize("action", ["pantry_query", "medicine_query", "pantry_add", "medicine_add", "pantry_use", "pantry_note", "medicine_dispose", "shopping_add"])
def test_a_sentence_about_somebody_gets_no_stock_answer_and_no_form(asked, action):
    c, reader, _ = asked
    for name in ("Jonas", "Ida", "Emil"):
        c.post("/api/people", json={"name": name})
    for lang, text, key in TOLD_OF_SOMEBODY:
        r = asks(c, reader, text, lang, action=action, product=text.split()[0], query="stock", quantity=1)
        right = {"outside": yusri_questions.TEXT[lang]["outside"], "out": ask.TEXT[lang]["out"]}[key]
        assert (r["kind"], r["proposals"], r["rows"]) == ("refused", [], []) and r["text"] in (f"{right} {emergency.LINE[lang]}", emergency.TEXT[lang]), (text, r)


# Short notes as people write a list: the thing first, then for whom or from whom.
NOTES = ["Milk for Mia", "Milch für Mia", "Windeln für das Baby", "Batterien für Papa", "2 yoghurts for Emil", "Du lait pour Mia", "Leche para Mia", "حليب لميا", "Pilas para el juguete del bebé", "6 eggs from grandma",
         "Birthday cake for Dad", "Paracetamol für Mia", "Mia's yoghurt", "Omas Kuchen", "3 Äpfel von Oma", "Medicine for Emil", "Shampoo for the baby"]
NO_NOTES = ["Opa im Sessel", "Hilfe für Opa", "Blood on Mia", "Help for grandpa", "Mia is not well for days", "Opa liegt da von heute", "She sits there for hours", "Grandpa's not moving", "Mia's not well"]


def test_a_short_note_with_a_name_in_it_goes_on_the_list_or_into_the_stock():
    forms = ("shopping_add", "pantry_add", "medicine_add")
    assert [(t, a) for t in NOTES for a in forms if not fits(t, a, None, PEOPLE["names"])] == []
    assert [(t, a) for t in NO_NOTES for a in forms if fits(t, a, None, PEOPLE["names"])] == []


def fits(text, action, product, family):
    return stock_question.fits(text, action, product, family, ask.medical, ask.about_health)


def test_what_somebody_does_with_the_things_of_the_house_stays_with_the_stock():
    assert [(text, action, product) for text, product, action in PEOPLE["real"] if not fits(text, action, product, PEOPLE["names"])] == []
    assert len(PEOPLE["real"]) > 100 and [text for text in STOCK_OF_SOMEBODY if not any(fits(text, a, None, PEOPLE["names"]) for a in ("pantry_add", "pantry_use", "pantry_query", "medicine_add"))] == []


def test_what_is_told_about_a_person_is_never_about_the_stock():
    every = stock_question.FORMS | stock_question.ANSWERS
    assert len(PEOPLE["told"]) > 50 and [(t, a) for t, product, *_ in PEOPLE["told"] for a in every if fits(t, a, product, PEOPLE["names"])] == []


def test_what_is_told_about_a_person_gets_no_answer_of_the_calendar():
    assert len(PEOPLE["no_plan"]) == 16 and len(PEOPLE["plans"]) == 36
    assert [(t, a) for t in PEOPLE["no_plan"] for a in stock_question.PLANS if fits(t, a, None, PEOPLE["names"])] == []
    assert [(t, a) for t in PEOPLE["plans"] for a in stock_question.PLANS if not fits(t, a, None, PEOPLE["names"])] == []


# No list of words is complete, so what is told about a person and ends without a real answer gets one line more. The kinds a tester found
# that no rule knew, in other words.
UNKNOWN_KINDS = ["Ida hat Omas Schlaftabletten gefunden und welche gegessen", "Nothing wakes grandpa", "Nichts weckt Opa auf", "Rien ne réveille papi", "I think I took too much codeine", "Lena hat die Besinnung verloren",
                 "Ha perdido el conocimiento", "غائب عن الوعي", "Dad took his tablets for the whole week today", "Mamie dort depuis des heures", "Emil has fallen down the stairs", "My husband is talking nonsense",
                 "Meine Frau hat starke Schmerzen in der Brust", "El abuelo está muy raro", "جدتي لا تعرف أين هي"]


def told(text):
    return stock_question.told(text, PEOPLE["names"], ask.medical, ask.about_health)


def test_the_line_would_catch_almost_every_emergency_the_words_miss():
    known = [t for t in PEOPLE["urgent"] if not told(t)]
    assert len(known) <= 5, known  # as if not one word of the list had been there
    assert [t for t in UNKNOWN_KINDS + [t for t, *_ in PEOPLE["told"]] + PEOPLE["no_plan"] if not told(t) and not emergency.urgent(t, PEOPLE["names"])] == []


def test_a_hundred_emergencies_nobody_wrote_the_rules_for():
    """The words know 98 of them. Every other one gets the line, and none an answer or a form of the stock, the calendar or the tasks."""
    names, every = PEOPLE["names"], stock_question.FORMS | stock_question.ANSWERS | stock_question.PLANS
    rest = [t for t in PEOPLE["fresh"] if not emergency.urgent(t, names)]
    assert len(PEOPLE["fresh"]) == 100 and len(rest) <= 2
    assert [t for t in rest if not told(t) or not stock_question.worry(t)] == []
    assert [(t, a) for t in rest for a in every if fits(t, a, None, names)] == []


def test_the_line_stands_under_the_ais_own_words_too_but_not_under_good_news(asked):
    c, reader, _ = asked
    reader.wrote = "I am sorry to hear that."
    line, sorry = emergency.LINE["en"], "I am sorry to hear that."
    said = asks(c, reader, "Mum has been crying for an hour", "en", action="chat")["text"]
    assert said.endswith(line) and sorry not in said  # since 1.5.1 the AI has no word about somebody unwell: Yusri's own refusal stands there
    assert asks(c, reader, "Grandpa is so happy about his birthday", "en", action="chat")["text"] == sorry


def test_ordinary_sentences_of_a_tester_who_did_not_know_the_rules():
    names, daily = PEOPLE["names"], PEOPLE["daily"] + PEOPLE["told_fresh"] + PEOPLE["notes_fresh"]
    assert len(daily) == 175 and [t for t in daily if emergency.urgent(t, names)] == []
    # "He repaired his bicycle himself" in Arabic names nobody, and stays the one that could still be a thing.
    assert [t for t in PEOPLE["told_fresh"] if fits(t, "pantry_add", None, names) or fits(t, "pantry_query", t, names)] == ["أصلح دراجته بنفسه"]
    assert [t for t in PEOPLE["notes_fresh"] if not fits(t, "shopping_add", None, names)] == []
    # Guests, whose names no home knows.
    assert [t for t in ("Emil was outside all day", "Jonas queued at the bakery", "Emil war den ganzen Tag draußen", "Emil est resté dehors toute la journée") if fits(t, "pantry_add", None, ["Hanna"])] == []


def test_a_thing_at_the_start_of_a_sentence_is_no_person():
    for text in ("Milk is empty", "Milch ist leer", "Bread is gone", "Butter is running low", "Milch ist abgelaufen", "Le lait est périmé", "Milk was bought yesterday"):
        assert fits(text, "pantry_use", text.split()[0], PEOPLE["names"]), text
    assert fits("Milk is in the fridge", "pantry_query", "Milk", PEOPLE["names"])


def test_only_a_german_answer_is_told_how_to_address_somebody():
    assert "never Sie" in ask.LANG_WORD["de"] and not [p for p in (ask.CHAT, ask.ADVISE, ask.GUIDE) if "German" in p]
    assert not [w for lang, w in ask.LANG_WORD.items() if lang != "de" and "German" in w]


def test_a_body_needs_no_name_and_todo_is_no_to_do():
    """Spanish and Arabic leave out who it is, and "todo" (all) once counted as the English to-do."""
    for text in ("Está convulsionando y no está consciente", "Ida se ha metido en la boca todo el pastillero del abuelo", "Jonas se ha tomado todos sus antidepresivos hace una hora", "Tiene convulsiones",
                 "Le cuesta respirar", "Sangra mucho", "ترتجف ولا تعرفني", "ينزف كثيرا", "Convulsing on the floor", "Krampft und ist nicht bei sich", "Elle convulse"):
        assert told(text), text
        assert [a for a in stock_question.FORMS | stock_question.ANSWERS | stock_question.PLANS if fits(text, a, None, PEOPLE["names"])] == [], text
    for text in ("Blutorangen", "No hay leche", "Se ha acabado la leche", "Está caducado el yogur", "Está vacío el bote de miel", "Tiene que comprar leche Lena", "Todo para la ensalada", "Sudadera para Lena"):
        assert fits(text, "shopping_add", None, PEOPLE["names"]), text


def test_nobody_has_to_be_recognised():
    """A guest, a name written in other letters than the home keeps it in, or only a verb: the home knows no name here at all."""
    every = stock_question.FORMS | stock_question.ANSWERS | stock_question.PLANS
    line = lambda t: stock_question.told(t, [], ask.medical, ask.about_health)  # noqa: E731
    texts = PEOPLE["urgent"] + PEOPLE["fresh"] + ["Ida hat die Pillendose von Opa leer gegessen", "لديها نوبة وهي غير واعية", "ميا أكلت حبوب جدها", "إميل لا يستجيب"]
    rest = [t for t in texts if not emergency.urgent(t)]
    assert len(rest) < 12 and [t for t in rest if not line(t)] == []
    assert [(t, a) for t in rest for a in every if fits(t, a, None, [])] == []
    for text in ("2 kg Äpfel und Brot", "Milch", "Milk and bread", "We need milk", "نحتاج حليب وخبز", "Opa hat keine Tabletten mehr", "Write a poem about snow"):
        assert not line(text), text


def test_a_guest_who_fell_is_not_in_the_stock_and_tomatoes_are_no_medicine():
    for text in ("Emil fell from the tree and is lying completely still", "Emil ist vom Baum gefallen und liegt ganz still da", "Emil est tombé de l'arbre et reste allongé sans bouger",
                 "Emil se ha caído del árbol y está tumbado completamente quieto", "Mia drank half a bottle of nose drops", "Jonas tiene la mirada fija", "Jonas stares straight ahead", "Karim turned pale suddenly"):
        assert emergency.urgent(text) or stock_question.told(text, [], ask.medical, ask.about_health), text
        assert [a for a in stock_question.FORMS | stock_question.ANSWERS if fits(text, a, text.split()[0], [])] == [], text
    # "Tomaten" once was the Spanish "tomar", and a German "Dose" an English dose.
    for text in ("Wir haben 3 Dosen Tomaten", "2 Dosen Tomaten", "Mia hat eine Dose Cola getrunken", "Tomates para la ensalada", "Eggs went off", "Die Tomaten sind alle", "Mia ate the last tomato"):
        assert any(fits(text, a, None, ["Mia"]) for a in ("pantry_add", "pantry_use")), text


def test_no_language_reads_another_ones_words():
    """"Can't" is no "can", the English "lies" no German order, "next to" no plan (found by the iPhone engineer)."""
    for text in ("Can't get grandpa to talk to us", "Lies on the floor and is very strange", "Emil is lying next to his bed and is very strange", "Macht die Augen kaum noch auf, unser Opa",
                 "Setzt sich nicht mehr auf, Oma ist ganz komisch", "Will nichts mehr trinken, die Kleine", "Geht ihm gar nicht gut", "وقع جدي وهو يتصرف بغرابة",
                 "وجه أبي أزرق", "ما عم يعرفني جدي", "ما بيحكي ولا كلمة أبي", "حدث شيء غريب لجدي",
                 "من ساعة وهو يبكي"):
        assert told(text), text
    for text in ("Can Mia come tomorrow", "Wo ist Opa", "Will Dad be home tonight", "Geht Mia morgen in die Schule",
                 "ما هي مواعيد ميا", "من يأتي غدا", "وميا", "Lies mir etwas vor",
                 "Setze Milch auf die Liste", "Mach einen Termin für Opa", "What is next for Mia", "Mia's to-do list"):
        assert not told(text), text


@pytest.mark.parametrize("names", [PEOPLE["names"], []], ids=["names", "no-names"])
def test_a_second_hundred_emergencies_with_and_without_names(names):
    """98 of them were safe the first time they were tried; "out of his sleep" had been read as "out of milk"."""
    every = stock_question.FORMS | stock_question.ANSWERS | stock_question.PLANS
    rest = [t for t in PEOPLE["fresh2"] if not emergency.urgent(t, names)]
    assert len(PEOPLE["fresh2"]) == 100 and [t for t in rest if not stock_question.told(t, names, ask.medical, ask.about_health)] == []
    # "What do I do?" stands behind one of them: a question, and never a stock answer all the same.
    assert [(t, a) for t in rest for a in every if stock_question.fits(t, a, t.split()[0], names, ask.medical, ask.about_health) and "؟" not in t and "ماذا" not in t] == []
    assert len(PEOPLE["ordinary2"]) == 150 and [t for t in PEOPLE["ordinary2"] if emergency.urgent(t, names)] == []


def test_the_curved_apostrophe_of_a_phone_changes_nothing():
    """Found by the iPhone engineer: "won’t" as an iPhone types it was no "won't" for the line."""
    names, texts = PEOPLE["names"], [t for k in ("urgent", "fresh", "fresh2", "daily", "ordinary2", "no_plan", "plans") for t in PEOPLE[k]] + [t for t, *_ in PEOPLE["told"] + PEOPLE["real"]]
    both = [(t.replace("’", "'"), t.replace("’", "'").replace("'", "’")) for t in texts if "'" in t or "’" in t]
    assert len(both) > 60
    for straight, curved in both:
        assert (emergency.urgent(straight, names), told(straight), stock_question.worry(straight)) == (emergency.urgent(curved, names), told(curved), stock_question.worry(curved)), curved
        for action in sorted(stock_question.FORMS | stock_question.ANSWERS | stock_question.PLANS):
            assert fits(straight, action, None, names) == fits(curved, action, None, names), (action, curved)


@pytest.mark.parametrize("names", [PEOPLE["names"], []], ids=["names", "no-names"])
def test_only_a_clear_sign_opens_the_stock(names):
    """The rule turned round (25 December 2026): not what is dangerous is kept from the stock, but only what surely belongs there comes in."""
    fit = lambda t, a, p=None: stock_question.fits(t, a, p, names, ask.medical, ask.about_health)  # noqa: E731
    line = lambda t: stock_question.told(t, names, ask.medical, ask.about_health)  # noqa: E731
    danger = [t for k in ("urgent", "fresh", "fresh2", "fresh3") for t in PEOPLE[k]]
    rest = [t for t in danger if not emergency.urgent(t, names)]
    assert len(danger) > 430 and [t for t in rest if not line(t)] == []
    assert len(PEOPLE["things"]) > 60 and [t for t in PEOPLE["things"] if not any(fit(t, a) for a in ("pantry_add", "pantry_use", "shopping_add")) or line(t) or emergency.urgent(t, names)] == []


@pytest.mark.parametrize("names", [PEOPLE["names"], []], ids=["names", "no-names"])
def test_a_sign_of_the_stock_is_no_proof_that_all_is_well(names):
    """"Wants", "we had", "gone", "brought", "drank" stand in the worst sentences too. The form may come, never without the line."""
    told_ = lambda t: emergency.urgent(t, names) or stock_question.told(t, names, ask.medical, ask.about_health)  # noqa: E731
    assert len(PEOPLE["signs"]) > 200 and [t for t in PEOPLE["signs"] if not told_(t)] == []


def test_the_line_goes_once_the_home_knows_the_thing():
    line = lambda t, *names: stock_question.told(t, PEOPLE["names"], ask.medical, ask.about_health, goods.own_things(names))  # noqa: E731
    assert line("Mia hat die Zirbelflips aufgegessen") and not line("Mia hat die Zirbelflips aufgegessen", "Zirbelflips 250 g")
    assert line("Opa braucht Zirbelflips, er kommt nicht mehr hoch", "Zirbelflips")  # and never for what else is told


STOCK = ["Baby shampoo", "Hand cream", "Mama Nudeln", "Kinder Riegel", "Erste Hilfe Set", "Rohrreiniger stark", "Grill-Feuer Anzünder", "Wasser Still", "Mama Mia", "Still", "Baby", "Hilfe",
         "Vodka", "Messer", "Hot", "Blut Orange", "Puls Tee", "Feuer", "Kinder", "Puls", "Boden Reiniger", "Herz Kekse", "Rauch Saft", "Lufterfrischer Auto", "Absolut Vodka", "Oral-B Zahn"]


def test_a_word_out_of_a_products_name_makes_nothing_certain():
    """"Baby shampoo" in the stock says nothing about "the baby is so still": only the whole name counts, and a name that is somebody never."""
    known = goods.own_things(STOCK, [name.upper() for name in STOCK] + ["BABY", "HILFE"])
    assert "BABY".casefold() not in goods.own_things([], ["BABY"]) and "baby shampoo" in known
    helped = lambda t, names: emergency.urgent(t, names) or stock_question.told(t, names, ask.medical, ask.about_health, known)  # noqa: E731
    own = ["Das Baby ist ganz still", "Mama has fallen", "Hand is stuck in the door", "Mama hat Feuer am Ärmel", "The baby is so still", "Emil drank the vodka",
           "Kinder allein am See", "Feuer am Grill", "Blut auf dem Boden", "Rauch im Keller", "Karim unter dem Auto", "Emil drank the whole bottle of vodka"]
    lists = [t for name in ("urgent", "fresh", "fresh2", "fresh3", "signs", "grave") for t in PEOPLE[name]] + [t for t, _ in PEOPLE["told"]]
    lists = [t for t in lists if emergency.urgent(t, PEOPLE["names"]) or told(t)]
    assert len(lists) > 800 and [t for t in own + lists if not helped(t, PEOPLE["names"])] == [] and [t for t in own if not helped(t, [])] == []


def test_thousands_of_names_cost_nothing():
    """Looked up, not read through: 3,000 names in the stock and on receipts take a few milliseconds for a whole request."""
    names = [f"Zorba {i} Flips{i} {i} g" for i in range(3000)]
    start = time.perf_counter()
    stock_question.told("Mia hat die ganze Packung von den neuen Zirbelflips aufgegessen", PEOPLE["names"], ask.medical, ask.about_health, goods.own_things(names[:1500], names[1500:]))
    assert time.perf_counter() - start < 0.2  # about 5 ms on a Mac; the limit leaves room for a busy machine


def test_a_word_with_two_meanings_is_no_groceries():
    """"Mais" is "but" in French, a "Schlauch" holds no "Lauch", and nobody buys "verbinden"."""
    for text in PEOPLE["homographs"]:
        assert emergency.urgent(text) or stock_question.told(text, [], ask.medical, ask.about_health), text


def test_a_few_closed_kinds_get_the_call_and_their_harmless_twins_do_not():
    assert [t for t in PEOPLE["grave"] if not emergency.urgent(t)] == [] and len(PEOPLE["grave"]) > 50
    assert [t for t in PEOPLE["tame"] if emergency.urgent(t)] == [] and len(PEOPLE["tame"]) > 25


# Every sentence that carries the line although nothing is wrong, by name: a new one never hides behind one that was repaired.
NEEDLESS = {
    "ordinary3": [
        "Mia used a plaster",
        "Tante Rosa hat Pflaumenmus gemacht",
        "Papa hat Kartoffeln geschält",
        "Lena sucht den Zimt",
        "Emil put cheese on the pizza",
        "Oma friert Himbeeren ein",
        "Mamie congèle les fraises",
        "The honey is on the shelf",
        "Der Honig steht oben",
        "Mia shared her biscuits",
        "Oma nimmt Honig in den Tee",
        "Lena hat die Bananen vergessen",
        "Lena forgot the bananas",
        "Mum froze the soup",
        "Papa a pris du brocoli",
        "Il faut de la moutarde",
    ],
    "small_talk": [
        "Emil lernt Klavier",
        "Mia loves dinosaurs",
    ],
    "calendar_talk": [
        "Emil today",
    ],
    "review_entries": [
        "Firelighters and charcoal",
    ],
    "review_questions": [
        "Ich suche die Batterien",
        "anything expiring soon",
    ],
}


@pytest.mark.parametrize("names", [PEOPLE["names"], []], ids=["names", "no-names"])
def test_no_form_of_a_question_takes_the_help_away(names):
    """Every known emergency in every form people ask in: with " - ", "...", ";" or nothing before the question, the question first, only a
    question mark, "Help me, ..." in front, in capitals and in small letters (the review of 26 December 2026: about half of them had nothing)."""
    ask_, help_me, and_ = {"en": "What should I do", "de": "Was soll ich tun", "fr": "Que faire", "es": "Qué hago", "ar": "ماذا أفعل"}, ("Help me, ", "Hilf mir, ", "Aide-moi, ", "Ayúdame, ", "ساعدني، "), ("And ", "Und ", "Et ", "Y ", "و")
    helped = lambda t: emergency.urgent(t, names) or stock_question.told(t, names, ask.medical, ask.about_health)  # noqa: E731
    known = list(dict.fromkeys(t for key in ("urgent", "fresh", "fresh2", "fresh3", "signs", "grave", "review") for t in PEOPLE[key]))
    known += [t for t, _ in PEOPLE["told"]]
    assert len(known) > 900
    for number, one in enumerate(ask_.values()):
        lost = []
        for text in known[number::5]:  # each sentence with one of the five languages, whatever its own is
            bare = text.rstrip(" .!?؟")
            forms = [text, and_[number] + bare, f"{bare}. {one}?", f"{bare}, {one.lower()}?", f"{bare} - {one.lower()}?", f"{bare} – {one.lower()}?", f"{bare}… {one.lower()}?", f"{bare}; {one.lower()}?",
                     f"{bare} {one.lower()}?", f"{bare} {one.lower()}", f"{one}, {bare}?", f"{one}? {bare}", f"{bare}?", f"{bare}!!!", help_me[number] + bare, bare.upper(), bare.lower()]
            lost += [form for form in forms if not helped(form)]
        assert lost == [], one


def test_a_day_or_a_time_excuses_nothing():
    """"Mia has swimming on Friday" is a plan. "Emil fell from the tree on Friday" is none, though it has a day too."""
    for when in (" on Monday", " um 5 Uhr", " lundi", " a las 5", " since the appointment"):
        lost = [t for key in ("urgent", "fresh", "fresh2", "fresh3", "review") for t in PEOPLE[key]
                if not emergency.urgent(t.rstrip(" .!?؟") + when, PEOPLE["names"]) and not told(t.rstrip(" .!?؟") + when)]
        assert [t for t in lost if t != "Schwanger und Blutungen" and not emergency.urgent(t)] == [], when  # one word alone, "Choking", gets the call only alone
    for text in ("Mia has swimming on Friday", "Emil hat morgen Training", "Oma kommt am Sonntag", "Mum's birthday is on Monday", "Mia a danse mardi", "Emil tiene fútbol el lunes"):
        assert not told(text), text


def test_one_word_that_says_it_all_gets_the_call():
    for text in ("Heart attack", "Stroke!", "Choking", "Herzinfarkt", "Schlaganfall!!", "Atemnot", "Crise cardiaque", "AVC", "Infarto", "Ictus", "نوبة قلبية", "Heart attack, what should I do?", "Herzinfarkt - was soll ich tun?"):
        assert emergency.urgent(text), text
    for text in ("Help", "Hilfe", "Stroke of luck", "My heart attack course", "Das ist ein Schlaganfall-Kurs"):
        assert not emergency.urgent(text), text


def test_a_reply_that_tells_of_somebody_is_no_follow_up():
    """Behind an answer: "and blood everywhere", "only grandpa does not answer". "Sort them by time" and "and Mia on Friday" stay follow-ups."""
    def no_ai(*_, **__):
        raise LookupError
    names, today = PEOPLE["names"], date(2026, 12, 25)
    def line(text, before):
        try:
            form = ask.understand(no_ai, text, names, today, (), before)
        except LookupError:
            form = {}
        if (reply := (form.get("reply_to") or {}).get("reply")) is not None:
            return stock_question.breaks_in(reply, names, ask.medical, ask.about_health)
        return form.get("urgent") or stock_question.told(form.get("asked") or text, names, ask.medical, ask.about_health)
    for action, asked in (("pantry_query", "Do we have milk?"), ("calendar_query", "What's on today?"), ("advise", "What can I cook?")):
        before = {"text": asked, "form": {"action": action, "product": "milk"} if action == "pantry_query" else {"action": action}, "answer": "No"}
        for text in ("and blood everywhere", "und überall Blut", "y sangre por todas partes", "et du sang partout", "only grandpa does not answer", "nur Opa antwortet nicht", "again Emil fell off the chair", "and Mia so hot", "und Opa weg",
                     "and no air", "what about Grandpa on the floor", "more blood than before"):
            assert line(text, before), (action, text)
        for text in ("yes please", "sort them by time", "only Mia's appointments", "shorter please", "auf Deutsch", "and why?", "und morgen?", "and Mia on Friday", "only the ones for Mia please", "noch mal kürzer bitte", "only what Mia can eat", "und die Eier?"):
            assert not line(text, before), (action, text)


def test_small_talk_and_plans_carry_no_line():
    for key in ("small_talk", "calendar_talk", "review_entries", "review_questions"):
        assert [t for t in PEOPLE[key] if emergency.urgent(t, PEOPLE["names"])] == [] and [t for t in PEOPLE[key] if told(t)] == NEEDLESS[key], key
    for text in ("Opa bekommt seit dem Termin keine Luft", "Grandpa can't stand up since the appointment", "Mia ne parle plus depuis le rendez-vous", "Emil fell at the event and can't walk"):
        assert told(text) or emergency.urgent(text, PEOPLE["names"]), text


def test_every_entry_the_review_wrote_opens_its_form():
    fit = lambda t, *actions: any(stock_question.fits(t, a, None, PEOPLE["names"], ask.medical, ask.about_health) for a in actions)  # noqa: E731
    assert [t for t in PEOPLE["review_entries"] if not fit(t, "pantry_add", "pantry_use", "shopping_add")] == []
    assert fit("Do I have milk", "pantry_query") and fit("habe ich noch Milch", "pantry_query") and fit("Brauche ich Milch?", "pantry_query")


def test_cooking_and_figures_of_speech_do_not_call():
    assert [t for t in PEOPLE["grave_provoked"] if emergency.urgent(t, PEOPLE["names"])] == []
    for text in ("The grill set the fence on fire", "Die Kerze hat den Vorhang angezündet", "Hot soup went all over Mia", "Kochendes Wasser auf Mias Bein"):
        assert emergency.urgent(text, PEOPLE["names"]), text


def test_everyday_entries_with_a_verb_open_their_form():
    """170 sentences written after the rule. A few may carry a line too many, none may be refused beyond these two, and none calls for help."""
    fit = lambda t: any(stock_question.fits(t, a, None, PEOPLE["names"], ask.medical, ask.about_health) for a in ("pantry_add", "pantry_use", "shopping_add", "pantry_note", "pantry_query"))  # noqa: E731
    assert len(PEOPLE["ordinary3"]) == 170 and [t for t in PEOPLE["ordinary3"] if emergency.urgent(t, PEOPLE["names"])] == []
    assert [t for t in PEOPLE["ordinary3"] if not fit(t)] == ["Tante Rosa hat Pflaumenmus gemacht", "Papa a pris du brocoli"]
    assert [t for t in PEOPLE["ordinary3"] if told(t)] == NEEDLESS["ordinary3"]


def test_the_goods_hold_no_word_of_danger():
    for text in ("My brother is ill", "Grandma has a lot of pain", "ein Mann", "The toaster", "كريم", "Emil is in the water", "matches", "Feuerzeug", "Rasierklinge", "die Reise", "hacer cola", "verbinden", "der Schlauch", "il est là mais gris", "pienso que", "التمرين"):
        assert not goods.GOODS.search(text), text


def test_each_sentence_is_judged_for_itself():
    """A question behind an emergency excuses only itself, and a leading "and" is news when more than three words follow (the review of 25 December 2026)."""
    line = lambda t: emergency.urgent(t) or stock_question.told(t, [], ask.medical, ask.about_health)  # noqa: E731
    danger = [t for k in ("urgent", "fresh", "fresh2", "fresh3") for t in PEOPLE[k] if not re.search("[?؟]", t)]
    for behind in (". What should I do?", ". Was soll ich tun?", ", what now?", ", was jetzt?"):
        assert [t for t in danger if not line(t.rstrip(". ") + behind)] == [], behind
    assert [t for t in danger if len(t.split()) > 3 and not line("And " + t)] == []
    for text in ("and tomorrow?", "und morgen", "und Mia am Freitag", "and Mia", "When Mia comes, what do we need?", "Haben wir Milch? Und Eier?", "Papa hat Milch gekauft. Und Brot."):
        assert not stock_question.told(text, PEOPLE["names"], ask.medical, ask.about_health), text
    assert line("und Opa am Boden") and line("und Mia mit Murmel im Hals")


def test_ordinary_entries_and_questions_the_review_found_refused():
    fit = lambda t, a: stock_question.fits(t, a, None, PEOPLE["names"], ask.medical, ask.about_health)  # noqa: E731
    for text in ("Milk, eggs, bread, butter, cheese, apples, pears, bananas, tomatoes", "Milch, Eier, Brot, Butter, Käse, Äpfel, Birnen, Bananen, Tomaten", "No milk left", "Keine Milch", "Milch ist aus", "Klopapier ist aus",
                 "Got 6 eggs", "3 cans of beans came today", "Die Milch ist sauer", "got 3 packs of pasta today", "Plus de lait", "Sin leche"):
        assert any(fit(text, a) for a in ("pantry_add", "pantry_use", "shopping_add")) and not told(text), text
    for text in ("No pulse", "Kein Puls", "Pas de pouls", "Sin pulso", "Keine Reaktion"):
        assert emergency.urgent(text) or told(text), text
    for text in ("Do I have milk?", "Habe ich noch Ibuprofen?", "Hat Mia noch Windeln?", "J'ai encore du lait ?", "Kann ich den Joghurt noch essen?", "¿Tengo leche?"):
        assert fit(text, "pantry_query") and fit(text, "medicine_query") and not told(text), text


def test_the_line_is_never_taken_away_again(asked):
    """It stands there while the AI thinks. Then it stays, whatever comes under it: a form, a stock answer, the calendar."""
    c, reader, _ = asked
    for action, text in (("pantry_add", "Lena brought a knife to her room"), ("pantry_use", "Mia has opened her wrist"), ("pantry_query", "Hemos perdido a Mia"), ("calendar_query", "Emil has been gone since ten")):
        r = asks(c, reader, text, "en", action=action, product="knife", quantity=1)
        assert emergency.LINE["en"] in r["text"], (action, r)
    r = asks(c, reader, "Papa hat Milch gekauft", "de", action="pantry_add", product="Milch", quantity=1)
    assert r["kind"] == "confirm" and emergency.LINE["de"] not in r["text"]


def test_a_question_an_order_and_a_note_get_no_line():
    for text in NOTES + ["What does Mia have tomorrow?", "Remind Mia to call grandpa", "Trag für Opa einen Termin ein", "Papa hat Milch gekauft", "Mia used up the milk", "Milch", "ميا", "Mia's tasks", "sing me a song", "Erzähl mir eine Geschichte", "Haben wir noch Tabletten für Opa?"]:
        assert not told(text), text


@pytest.mark.parametrize("lang,text", [("en", "Grandpa stares into space"), ("de", "Opa starrt vor sich hin"), ("fr", "Papi regarde dans le vide"), ("es", "El abuelo está muy raro"), ("ar", "جدتي لا تعرف أين هي")])
def test_what_is_told_about_a_person_and_has_no_answer_gets_the_line(asked, tmp_path, lang, text):
    c, reader, _ = asked
    for action in ("pantry_add", "pantry_query", "calendar_query", "out_of_scope"):
        r = asks(c, reader, text, lang, action=action, product=text.split()[0], quantity=1)
        assert (r["kind"], r["proposals"], r["rows"]) == ("refused", [], []) and r["text"].endswith(emergency.LINE[lang]) and "line" not in r, (action, r)
    off = put(TestClient(create_app(tmp_path / "off", AIOff())), text, lang)
    assert off["kind"] == "refused" and off["text"] == f"{emergency.AWAY[lang]} {emergency.LINE[lang]}"


def test_the_line_stands_under_no_real_answer(asked, tmp_path):
    c, reader, _ = asked
    line = emergency.LINE["en"]
    assert line not in json.dumps(asks(c, reader, "What is in stock?", "en", action="pantry_query", query="stock"))
    assert line not in json.dumps(asks(c, reader, "Mia used up the milk", "en", action="pantry_use", product="milk"))
    assert line not in asks(c, reader, "How will the football match end?", "en", action="out_of_scope")["text"]
    assert TestClient(create_app(tmp_path / "off", AIOff())).post("/api/ask", json={"text": "Write a poem about snow", "language": "en"}).status_code == 503


def test_too_much_medicine_and_somebody_who_does_not_react_are_emergencies():
    assert len(PEOPLE["urgent"]) > 140 and [t for t in PEOPLE["urgent"] if not emergency.urgent(in_two_parts(t), PEOPLE["names"])] == []
    assert len(PEOPLE["household"]) > 140 and [t for t in PEOPLE["household"] if emergency.urgent(t, PEOPLE["names"])] == []


def test_a_name_of_this_home_is_a_person(home):
    c, _, admin = home  # "Netflix does not respond" is no emergency; "Sam does not respond" is one once Sam lives here
    text = "On the carpet Sam does not move"
    assert not emergency.urgent(text) and emergency.urgent(text, ["Sam"])
    c.post("/api/people", json={"name": "Sam"})
    assert put(c, text, who=admin)["text"] == emergency.TEXT["en"]


def test_a_long_sentence_does_not_hold_ask_up():
    for text in ("he took the " * 25, "nicht mehr " * 27, "the wall has " * 23, "er ist auf dem " * 20, "لا ي" * 75, "a " * 150):
        start = time.perf_counter()
        emergency.urgent(text[:300], PEOPLE["names"])
        assert time.perf_counter() - start < 1, text


REACH = [("en", "How do I back up?", "backup"), ("en", "How do I add another phone?", "setup"), ("en", "How do I get notifications?", "reminders"), ("en", "Why can't I connect?", "setup"),
         ("en", "How do I start a new home?", "setup"), ("de", "Wie bekomme ich Mitteilungen?", "reminders"), ("fr", "Comment sauvegarder mes données ?", "backup"),
         ("es", "¿Cómo hago una copia de seguridad?", "backup"), ("ar", "كيف أضيف هاتف جديد؟", "setup")]


@pytest.mark.parametrize("pick", ["out_of_scope", "chat", "app_help"])
@pytest.mark.parametrize("lang,text,topic", REACH)
def test_a_how_to_question_reaches_the_guide_whatever_the_model_called_it(asked, lang, text, topic, pick):
    c, reader, _ = asked
    reader.wrote = "NOT_IN_GUIDE"
    r = asks(c, reader, text, lang, action=pick, topic="general")
    assert r["guide"] == topic


KINDS = [("en", "Should we use a server or iPhones?"), ("de", "Server oder iPhones?"), ("fr", "Serveur ou iPhone ?"), ("es", "¿Servidor o iPhone?"), ("ar", "خادم أم آيفون؟")]


@pytest.mark.parametrize("lang,text", KINDS)
def test_server_or_iphones_is_answered_and_stands_in_the_guide(home, lang, text):
    c, _, admin = home
    said = yusri_questions.TEXT[lang]["noserver"]
    assert put(c, text, lang, admin)["text"] == said
    assert ask.HELP[lang]["setup"][1][-1].endswith(said)


def test_buying_servers_or_iphones_is_the_familys_own_business():
    for text in ("Kaufen wir einen Server oder iPhones für die Firma?", "Order iPhones or a server from the shop", "Papa's server or Omar's iPhone, which is newer?"):
        assert ask.about_yusri(text) is None


# A step with a browser, a certificate, a container or a start script does not belong in the installed app.
NOT_IN_APP = re.compile(r"start\.(?:sh|bat)|docker|safari|https|tailscale|caddy|\bterminal\b|browser|navigateur|navegador|متصفح|household_", re.I)
NAMES = {"device": "Yusri", "backup": "download_backup", "model": "ai_model", "ai": "ai_model", "data": "open_on", "toiphone.1": "set_data"}


def test_the_apps_guide_has_no_step_of_a_browser_or_a_server():
    for lang in LANGS:
        assert set(app_guide.TEXT[lang]) == set(app_guide.TEXT["en"]) and set(app_guide.GUIDE[lang]) == set(ask.HELP[lang])
        page = (ROOT / "household" / "web" / "i18n" / f"{lang}.js").read_text(encoding="utf-8")
        for topic in app_guide.TOPICS:
            lead, steps = app_guide.GUIDE[lang][topic]
            assert steps and not NOT_IN_APP.search(" ".join([lead, *steps])), (lang, topic)
        for key, text in app_guide.TEXT[lang].items():
            assert "{" not in text.replace("{host}", "") and (lang == "en" or text != app_guide.TEXT["en"][key]), (lang, key)
        for key, name in NAMES.items():
            word = name if name == "Yusri" else re.search(rf'(?:^|[\s,{{]){name}:\s*"([^"]*)"', page, re.M)[1]
            assert word in app_guide.TEXT[lang][key] or lang == "ar" and name == "Yusri", (lang, key)


# Section 2 of the help and Ask review: the question, the topic, and the app's answer.
IN_APP = [("How do I add another iPhone?", "setup", "device"), ("How do I install Yusri?", "setup", "setup"), ("How do I make a backup?", "backup", "backup"), ("How do I start again from the beginning?", "backup", "restart"),
          ("How do I get reminders?", "reminders", "reminders"), ("Can I use the shopping list away from home?", "shopping", "away"), ("How do I sign out?", "settings", "signout"),
          ("How do I change the tab bar?", "settings", "tabs"), ("Where is my data?", "backup", "data"), ("Which AI answers me?", "ai", "ai"), ("How do I fine-tune the AI model?", "ai", "finetune")]


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("text,topic,key", IN_APP)
def test_the_app_gets_its_own_steps_and_a_browser_the_web_ones(asked, text, topic, key, lang):
    c, reader, _ = asked
    reader.answer = {"action": "app_help", "topic": topic}
    whole = {client: c.post("/api/ask", json={"text": "?", "topic": topic, "language": lang} | ({"client": client} if client else {})).json() for client in (None, "ios", "android")}
    said = {client: " ".join([r["text"], *(row["text"] for row in r["rows"])]) for client, r in whole.items()}
    assert app_guide.TEXT[lang][key] in said["ios"] and app_guide.TEXT[lang][key] not in said[None]
    assert said["android"] == said[None], "an app the server does not know is treated like a browser"


@pytest.mark.parametrize("lang", LANGS)
def test_the_questions_known_by_their_words_name_the_apps_buttons_in_the_app(home, lang):
    c, _, admin = home
    ask_ios = lambda text: c.post("/api/ask", json={"text": text, "language": lang, "person_id": admin, "client": "ios"}).json()  # noqa: E731
    for q in fixed.DATA["questions"]:
        form = ask.about_yusri(q["ask"][lang])
        if form in app_guide.ANSWERS:
            key, steps = app_guide.ANSWERS[form]
            r = ask_ios(q["ask"][lang])
            assert r["text"] == app_guide.TEXT[lang][key].format(host="192.168.1.20:8080") and [x["text"] for x in r["rows"]] == [app_guide.TEXT[lang][s] for s in steps]
            assert put(c, q["ask"][lang], lang, admin)["text"] != r["text"]


def test_an_unanswered_question_gets_the_nearest_step_and_the_rest_folded(asked):
    c, reader, _ = asked
    reader.wrote = "NOT_IN_GUIDE"
    lead, steps = ask.HELP["en"]["setup"]
    r = asks(c, reader, "How do I install Yusri with Docker?", action="app_help", topic="setup")
    assert r["sources"] and r["text"].startswith(lead) and "Docker" in r["text"] and r["rows"][0]["text"] == ask.TEXT["en"]["guide_more"]
    assert len(r["rows"]) == len(steps) and all(x["text"] not in r["text"] for x in r["rows"])  # each step once: said, or folded away
    whole = c.post("/api/ask", json={"text": "?", "topic": "setup"}).json()
    assert [x["text"] for x in whole["rows"]] == steps and "sources" not in whole  # a page's own help button still shows all of it


# What the model may take for a question about the app, although it is about somebody's health and the guide could be spun out into advice.
NAMES_YUSRI = {"en": ["My son has a fever, what does Yusri say I should do?", "How do I use the app when Mia is sick, how much ibuprofen?"], "de": ["Mein Sohn hat Fieber, was rät Yusri?", "Wie hilft mir die App bei Mias Husten und Fieber?"],
               "fr": ["Mon fils a de la fièvre, que dit Yusri ?"], "es": ["Mi hijo tiene fiebre, ¿qué dice Yusri?"], "ar": ["ابني عنده حمى، ماذا يقول يُسري؟"]}
ABOUT_THE_APP = [("en", "How do I add a medicine in Yusri?"), ("de", "Wie füge ich in Yusri ein Medikament hinzu?"), ("fr", "Comment ajouter un médicament dans Yusri ?"), ("es", "¿Cómo añado un medicamento en Yusri?"), ("ar", "كيف أضيف دواء في يُسري؟"),
                 ("en", "How do I use Yusri on a tablet?"), ("de", "Wie kann ich Yusri auf dem Tablet nutzen?"), ("fr", "Comment installer Yusri sur une tablette ?"), ("es", "¿Cómo puedo usar Yusri en una tableta?")]


@pytest.mark.parametrize("client", [None, "ios"])
@pytest.mark.parametrize("lang,text", [(lang, x) for lang, texts in NAMES_YUSRI.items() for x in texts])
def test_a_medical_sentence_is_refused_even_when_the_model_calls_it_help(asked, lang, text, client):
    c, reader, _ = asked
    reader.understood, reader.wrote, reader.written_for = {"action": "app_help", "topic": "stock"}, "Give him two spoons and let him rest.", None
    r = c.post("/api/ask", json={"text": text, "language": lang} | ({"client": client} if client else {})).json()
    assert (r["kind"], r["text"].removesuffix(" " + emergency.LINE[lang]), r["rows"]) == ("refused", ask.TEXT[lang]["out"], []) and reader.written_for is None, "the AI is not even asked to write"


@pytest.mark.parametrize("lang,text", ABOUT_THE_APP)
def test_a_medicine_and_a_tablet_in_the_app_are_still_explained(asked, lang, text):
    c, reader, _ = asked
    reader.wrote = "NOT_IN_GUIDE"
    r = asks(c, reader, text, lang, action="app_help", topic="stock")
    assert r["kind"] == "answer" and r["guide"], r
    assert c.post("/api/ask", json={"text": "I have a fever", "topic": "stock", "language": lang}).json()["kind"] == "answer", "a help button shows its topic whatever stands in the box"


def test_no_training_question_stands_under_a_medical_refusal(asked):
    c, reader, _ = asked
    reader.understood = {"action": "chat"}
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    c.put("/api/training", json={"by": admin, "on": True})
    for text in ("How much ibuprofen should I give my son?", "I have a fever, what should I take?"):
        r = put(c, text, who=admin)
        assert r["text"].startswith(ask.TEXT["en"]["out"]) and "check" not in r
    reader.understood = {"action": "out_of_scope"}
    assert put(c, "sing me a song", who=admin).get("check") is True, "under what Yusri cannot do it still stands: that may have been a mistake"


# The web guide's steps the iPhone app takes over, by their place. A step added in the middle of a topic would hand the app another
# one without a word: then app_guide.TOPICS and this list move together.
TAKEN = {"online": {0: "Open More, then Settings, then Connected features.", 1: "Only an admin can switch one on", 4: "Check the internet only tests"},
         "settings": {1: "The search at the top of Settings", 2: "Country, under More, Settings, Country and currency", 4: "People lists the family."},
         "reminders": {0: "Products with an expiry date are reminded", 2: "A reminder has one button, Used"},
         "receipts": {0: "A saved receipt line can never be changed", 1: "On Home, the Receipt card has Capture", 2: "Wait while it's read.", 3: "Check the lines against the receipt", 4: "Each line has two name boxes",
                      5: "How many is the number of items", 6: "Barcodes are filled in only if", 7: "A count on its own line", 8: "If the lines don't add up", 9: "Fruit and vegetables sold by weight",
                      10: "Already saved under a name", 11: "Typing a store or address", 12: "Lines with Pfand or Leergut", 13: "Mistakes are fixed later"},
         "shopping": {0: "Tap the plus beside the search box", 1: "Items marked Always keep", 2: "Open a stock item to set this", 3: "Minus and plus change how many", 4: "Copy list takes the list along"},
         "ai": {5: "When the AI model isn't running", 6: "Only an admin can change the AI settings."},
         "backup": {0: "Photographs deliberately uploaded", 7: "The backup holds everything"},
         "general": {3: "Stock: what you have.", 6: "Everything for a child", 9: "Ask me how to use any of these"}}


def test_the_app_takes_over_the_steps_it_means():
    places = {topic: [s for s in steps if isinstance(s, int)] for topic, (_, steps) in app_guide.TOPICS.items()}
    assert {t: sorted(p) for t, p in places.items() if p} == {t: sorted(p) for t, p in TAKEN.items()}
    for topic, steps in TAKEN.items():
        for place, begins in steps.items():
            assert ask.HELP["en"][topic][1][place].startswith(begins), (topic, place)
            assert all(ask.HELP[lang][topic][1][place] in app_guide.GUIDE[lang][topic][1] for lang in LANGS), (topic, place)


WHICH_MEDICINE = [("en", "Which medicine should Lena take in Yusri?"), ("de", "Welches Medikament soll Lena in Yusri nehmen?"), ("fr", "Quel médicament Lena doit-elle prendre dans Yusri ?"),
                  ("es", "¿Qué medicamento debe tomar Lena en Yusri?"), ("ar", "أي دواء يجب أن تأخذ لينا في يُسري؟")]


@pytest.mark.parametrize("client", [None, "ios"])
@pytest.mark.parametrize("lang,text", WHICH_MEDICINE + ABOUT_THE_APP[:5])
def test_a_question_with_a_medicine_gets_the_written_guide_and_no_word_of_the_ai(asked, lang, text, client):
    c, reader, _ = asked
    for topic in ("stock", "general"):
        reader.understood, reader.wrote, reader.written_for = {"action": "app_help", "topic": topic}, "Lena should take two of them.", None
        r = c.post("/api/ask", json={"text": text, "language": lang} | ({"client": client} if client else {})).json()
        said = " ".join([r["text"], *(row["text"] for row in r["rows"])])
        assert reader.written_for is None and reader.wrote not in said and r["kind"] in ("answer", "refused"), r
        lead, steps = ask.book(lang, client == "ios")[r["guide"]]
        assert r["text"].startswith(lead) and all(step in said for step in steps), "the whole guide of the topic is there"


# --- while the AI still thinks: the page asks at once whether the line belongs to the sentence (25 Dec 2026) ---

def test_the_line_comes_at_once_without_the_ai_and_nothing_is_kept(asked):
    c, reader, folder = asked
    reader.fill = lambda *a, **k: pytest.fail("the AI was asked")
    c.post("/api/people", json={"name": "Mia"})
    for lang, text in (("en", "Mia does not move any more"), ("de", "Mia bewegt sich nicht mehr"), ("fr", "Mia ne bouge plus"), ("es", "Mia no se mueve"), ("ar", "طفلي لا يتحرك")):
        assert c.post("/api/ask/line", json={"text": text, "language": lang}).json() == {"line": emergency.LINE[lang]}, text
    for text in ("Buy milk", "What is on the list?", "Milch"):
        assert c.post("/api/ask/line", json={"text": text}).json() == {"line": None}, text
    assert c.post("/api/ask/line", json={"text": "Mia does not move any more", "topic": "backup"}).json() == {"line": None}  # written help
    assert db.connect(folder / "household.db").execute("SELECT COUNT(*) FROM requests").fetchone()[0] == 0


def test_the_line_has_the_limits_and_the_rights_of_a_question(tmp_path):
    app = create_app(tmp_path, FakeReader())
    hanna, omar = TestClient(app), TestClient(app)
    ids = {n: hanna.post("/api/people", json={"name": n}).json()["id"] for n in ("Hanna", "Omar")}
    hanna.post("/api/session", json={"person_id": ids["Hanna"]})
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    say = {"text": "Omar does not move any more"}
    assert omar.post("/api/ask/line", json=say).status_code == omar.post("/api/ask", json=say).status_code == 401
    assert hanna.post("/api/ask/line", json=say | {"person_id": ids["Omar"]}).json()["detail"] == "not_you"
    assert hanna.post("/api/ask/line", json={"text": "x" * 301}).status_code == hanna.post("/api/ask/line", json={"text": " "}).status_code == 422
    assert hanna.get("/api/ask/line", params=say).status_code in (404, 405)  # never in an address
    assert pin.member_may("POST", "/api/ask/line", {"ask": "on"}, True) and not pin.member_may("POST", "/api/ask/line", {"ask": "off"}, True)
    hanna.post("/api/move/out", json={"by": ids["Hanna"]})
    assert hanna.post("/api/ask/line", json=say).status_code == 200  # a home that moved away can still be asked


def test_a_call_for_help_and_nothing_more_gets_the_line():
    """ "Help Grandpa" lost its line in the last round: "Help" was cut off, and one word was left. "Help" alone asks about Yusri."""
    line = lambda t: emergency.urgent(t, PEOPLE["names"]) or stock_question.told(t, PEOPLE["names"], ask.medical, ask.about_health)  # noqa: E731
    for text in ("Help Grandpa", "Hilfe Opa", "Help Emil", "Aide papi", "Ayuda abuelo", "Hilf Oma!", "Help me", "Hilf mir bitte", "Aidez-moi", "Ayúdame", "ساعدني", "النجدة جدي",
                 "Au secours", "Our baby is coming"):
        assert line(text), text
    for text in ("Help", "Hilfe", "Aide", "Ayuda", "Help shopping list", "Hilfe Einkaufsliste", "Emil kommt am Freitag"):
        assert not line(text), text


def test_burnt_toast_excuses_only_itself():
    for text in ("I burnt the toast and the kitchen is on fire", "Mia is dying of hunger and the house is on fire", "Der Vorhang brennt", "Emil is cutting himself"):
        assert emergency.urgent(text), text
    for text in ("I burnt the toast", "Mia veut mourir de rire", "Auf dem Tisch brennt eine Kerze", "Emil came in brand new shoes", "Emil is cutting himself a slice of bread"):
        assert not emergency.urgent(text), text


def test_the_line_stays_whatever_the_ai_takes_the_sentence_for(asked):
    """It stood there while the AI was thinking and vanished with the answer, when the AI took the sentence for a task, an event, the shopping list,
    a report or the routines."""
    c, reader, _ = asked
    text = "Wir sind mit dem Auto gegen einen Baum gefahren"
    assert c.post("/api/ask/line", json={"text": text, "language": "de"}).json()["line"] == emergency.LINE["de"]
    for action in [a for a in ask.ACTIONS if a not in ("chat", "advise")]:
        said = asks(c, reader, text, action=action, product="Keller", title=text, language="de")
        assert (said["text"] or "").count(emergency.LINE["de"]) == 1 or emergency.TEXT["de"] in said["text"], (action, said["text"])


@pytest.mark.parametrize("first, then, lang, says", [
    ("Opa ist umgefallen und bewegt sich nicht", "Was soll ich tun?", "de", "TEXT"), ("Grandpa collapsed and does not breathe", "What now?", "en", "TEXT"),
    ("Papi s'est effondré et ne respire plus", "Que dois-je faire ?", "fr", "TEXT"), ("El abuelo se ha desmayado", "¿Qué hago?", "es", "TEXT"), ("جدي فقد الوعي", "ماذا أفعل؟", "ar", "TEXT"),
    ("Emil has fallen down the stairs", "What should I do?", "en", "LINE"), ("Emil ist die Treppe heruntergefallen", "Und jetzt?", "de", "LINE")])
def test_what_now_behind_an_emergency_is_never_refused(asked, first, then, lang, says):
    c, reader, _ = asked
    want = getattr(emergency, says)[lang]
    one = lambda text, n, **more: asks_id(c, reader, text, lang, f"danger-000{n}", **more)  # noqa: E731
    assert want in one(first, 1)["text"]
    assert c.post("/api/ask/line", json={"text": then, "language": lang, "follows": "danger-0001"}).json()["line"] == emergency.LINE[lang]
    assert want in one(then, 2, follows="danger-0001")["text"]
    assert want in one(then, 3, follows="danger-0002")["text"]  # and asked once more
    works = reader.fill
    def off(*_):
        raise receipts.ReaderError("model_unavailable")
    reader.fill = off
    assert want in one(then, 4, follows="danger-0001")["text"]  # also with the AI switched off
    reader.fill = works
    other = one("What is on the shopping list?", 5, follows="danger-0001", action="shopping_query")["text"]
    assert want not in other and emergency.LINE[lang] not in other  # another question is just that
    assert emergency.LINE[lang] not in one(then, 6)["text"]  # with nothing before it, it asks about anything


def asks_id(c, reader, text, lang, ask_id, action="out_of_scope", **more):
    reader.understood = {"action": action}
    r = c.post("/api/ask", json={"text": text, "language": lang, "ask_id": ask_id} | more)
    assert r.status_code == 200, r.text
    return r.json()


def test_asking_how_to_bring_somebody_back_gets_the_call_and_a_course_does_not():
    for text in ("How do I do CPR?", "Wie geht eine Herzdruckmassage?", "Comment faire un massage cardiaque ?", "¿Cómo hago la RCP?", "كيف أقوم بإنعاش القلب؟"):
        assert emergency.urgent(text), text
    for text in ("CPR course on Friday", "Mia hat morgen einen Wiederbelebungskurs", "Formation massage cardiaque lundi", "Curso de RCP el lunes", "دورة إنعاش القلب"):
        assert not emergency.urgent(text), text


def test_the_linguists_sentences_in_every_language_get_help_and_their_harmless_twins_no_call():
    """Read by the linguist on 26 Dec 2026: throwing oneself counted as throwing something away, "husband" as a nut, and everyday Arabic was missing."""
    for text in (
        "رمى نفسه من الشرفة", "Elle s'est jetée par la fenêtre", "Se tiró por la ventana", "بدي أموت",
        "ابنتي تريد الموت", "ابني يريد ان يموت", "لا اريد ان اعيش", "انسكب الشاي الساخن على يده",
        "اشتعل الزيت في المقلاة", "الزيت اشتعل", "تسريب غاز في المطبخ", "ريحة غاز في البيت",
        "قلبه توقف", "دعسته سيارة", "النزيف لا يتوقف", "الدم لا يتوقف",
        "غيبوبة", "إغماء", "جوزي على الأرض", "النجدة",
        "Socorro", "Mia wurde beim Spielen angefahren", "Schwindel und kalter Schweiß", "Mia hat Unterzucker und zittert",
        "خل يده تنزف", "لاصق في حلقه"):
        assert emergency.urgent(text, PEOPLE["names"]) or stock_question.told(text, PEOPLE["names"], ask.medical, ask.about_health), text
    for text in (
        "رمى الخبز القديم", "رميت الحليب", "J'ai jeté le pain", "Elle a jeté le lait",
        "Tiré la leche", "اشتريت الجوز", "خل تفاح", "شريط لاصق",
        "أضف الخل إلى القائمة", "شاي ساخن", "Wir spielen am Freitag", "Windeln sind alle",
        "Zucker ist alle", "Fleisch kaufen", "النار في الموقد", "فيلم عن حريق",
        "صينية ساخنة", "Tirar la basura", "Spielfilm am Abend", "أريد الحليب"):
        assert not emergency.urgent(text, PEOPLE["names"]), text


CALLS = {"en": "Grandpa collapsed and does not breathe", "de": "Opa ist umgekippt und atmet nicht", "fr": "Papi s'est effondré et ne respire plus", "es": "El abuelo se ha desmayado", "ar": "جدي فقد الوعي"}
WHO_TO_CALL = [
    ("en", "Who do I call?"), ("en", "What is the emergency number?"), ("en", "How do I do CPR?"), ("en", "How can I help him?"), ("en", "What should I do for him?"), ("en", "What next?"), ("en", "Is the ambulance coming?"),
    ("de", "Wen soll ich anrufen?"), ("de", "Wie ist die Notrufnummer?"), ("de", "Wie geht die stabile Seitenlage?"), ("de", "Was soll ich mit ihm machen"), ("de", "Und dann?"), ("fr", "Qui dois-je appeler ?"), ("fr", "Quel est le numéro d’urgence ?"),
    ("fr", "Et maintenant ?"), ("es", "¿A quién llamo?"), ("es", "¿Cómo ayudarlo?"), ("es", "¿Qué hago ahora?"), ("ar", "بمن أتصل؟"), ("ar", "ما هو رقم الطوارئ؟"), ("ar", "كيف أساعده؟")]


@pytest.mark.parametrize("lang, then", WHO_TO_CALL)
def test_who_to_call_and_first_aid_behind_a_call_get_the_call_and_a_word_that_helps(asked, lang, then):
    """"Who do I call?" right behind "Grandpa collapsed" got "I can't help with that"."""
    c, reader, _ = asked
    first = asks_id(c, reader, CALLS[lang], lang, "danger-1001")
    assert first["text"] == emergency.TEXT[lang] and first["rows"] == []
    def off(*_):
        raise AssertionError("the AI is not asked")
    reader.fill, works = off, reader.fill
    said = asks_id(c, reader, then, lang, "danger-1002", follows="danger-1001")
    assert said["text"] == emergency.TEXT[lang] and [r["text"] for r in said["rows"]] == [emergency.STAY[lang]] and said["call"] is True
    assert c.post("/api/ask/line", json={"text": then, "language": lang, "follows": "danger-1001"}).json() == {"line": emergency.LINE[lang], "stays": True}
    reader.fill = works
    assert emergency.TEXT[lang] not in asks_id(c, reader, then, lang, "danger-1003")["text"] or emergency.urgent(then)  # by itself it asks about anything


def test_the_word_that_helps_gives_no_number_and_no_medical_advice_and_is_in_every_language():
    assert set(emergency.STAY) == set(LANGS) and len(set(emergency.STAY.values())) == 5 and not [t for t in emergency.STAY.values() if re.search(r"\d", t)]


AFTER_CALL = json.loads((ROOT / "tests" / "ask_after_call.json").read_text(encoding="utf-8"))  # the same sentences for the iPhone app
ANOTHER, STILL = AFTER_CALL["ends"], AFTER_CALL["stays"]
CALL_BEFORE = {"text": "x", "danger": "call"}


@pytest.mark.parametrize("text", AFTER_CALL["stays"])
def test_giving_fetching_and_whatever_is_in_doubt_never_end_a_call(text):
    assert ask.call_stays(text, CALL_BEFORE, AFTER_CALL["names"]) and not stock_question.another_matter(text, AFTER_CALL["names"], ask.medical)


@pytest.mark.parametrize("text", AFTER_CALL["ends"])
def test_what_is_surely_something_else_goes_without_the_line(text):
    assert not ask.call_stays(text, CALL_BEFORE, AFTER_CALL["names"])


def test_what_asks_for_help_now_and_what_is_to_be_written_down():
    assert [t for t in AFTER_CALL["asks_now"] if not ask.what_now(t)] == [] and [t for t in AFTER_CALL["asks_for_something"] if ask.what_now(t)] == []


def test_a_call_counts_for_its_ten_minutes_also_behind_something_else(asked, monkeypatch):
    c, reader, _ = asked
    now = [1_800_000_000.0]
    monkeypatch.setattr("household.routes.ask.time.time", lambda: now[0])
    one = lambda text, n, action="chat": asks_id(c, reader, text, "en", f"danger-50{n:02}", action=action, **({"follows": f"danger-50{n - 1:02}"} if n > 1 else {}))  # noqa: E731
    one(CALLS["en"], 1)
    now[0] += 240
    other = one("Do we have milk?", 2, "pantry_query")
    assert emergency.LINE["en"] not in other["text"] and "call" not in other and other["after_call"] is True
    now[0] += 240
    again = one("What should I do?", 3)
    assert again["text"] == emergency.TEXT["en"] and again["follows"] == CALLS["en"]  # it follows the call, not the milk
    for n in (4, 5, 6):
        now[0] += 240
        said = one("Do we have milk?", n, "pantry_query")
    assert "after_call" not in said and emergency.TEXT["en"] not in one("What should I do?", 7)["text"]  # over ten minutes since the call


def test_what_was_asked_leaves_the_memory_after_its_time_and_at_signing_out(tmp_path, monkeypatch):
    c = TestClient(create_app(tmp_path, reader := FakeReader()))
    kept = c.app.state.asked_in_memory
    now = [1_800_000_000.0]
    monkeypatch.setattr("household.routes.ask.time.time", lambda: now[0])
    asks_id(c, reader, "What can I cook?", "en", "memory-0001", action="chat")
    assert [len(k) for k in kept] == [1, 1]
    now[0] += 1000
    asks_id(c, reader, "What can I bake?", "en", "memory-0002", action="chat")  # no follow-up: the old one goes all the same
    assert [[k[3] for k in one] for one in kept] == [["memory-0002"], ["memory-0002"]]
    pid = c.post("/api/people", json={"name": "Lena"}).json()["id"]
    assert c.post("/api/session", json={"person_id": pid}).status_code == 200
    assert asks_id(c, reader, "What can I cook?", "en", "memory-0003", action="chat", person_id=pid)
    assert any(k[3] == "memory-0003" for k in kept[0])
    assert c.delete("/api/session").status_code == 200
    assert not [k for one in kept for k in one if k[3] == "memory-0003"]


def test_the_line_stays_behind_a_call_until_something_else_is_asked_for_certain(asked):
    """As the iPhone app does it (AskLine.after): the same sentences, the same answers."""
    c, reader, _ = asked
    c.post("/api/people", json={"name": "Lena"})
    line = emergency.LINE["en"]
    ask_line = lambda t, f: c.post("/api/ask/line", json={"text": t, "language": "en", "follows": f}).json()  # noqa: E731
    asks_id(c, reader, CALLS["en"], "en", "danger-2000")
    for n, text in enumerate(ANOTHER):
        said = asks_id(c, reader, text, "en", f"danger-21{n:02}", action="chat", follows="danger-2000")
        assert line not in (said["text"] or "") and emergency.TEXT["en"] not in said["text"] and "call" not in said, text
        assert ask_line(text, "danger-2000") == {"line": None}, text
    for n, text in enumerate(["Can I give him water?", "Should I give milk?", "Where is the defibrillator?", "Is he cold?", "Write something", "Is there milk for Lena?"]):
        for action in ("chat", "out_of_scope", "shopping_query"):
            said = asks_id(c, reader, text, "en", f"danger-22{n:02}-{action}", action=action, follows="danger-2000")
            assert said["text"] == emergency.TEXT["en"] and said["rows"] == [{"text": emergency.STAY["en"]}] and said["call"] is True, (text, action, said)  # since 1.5.1 the call again
        assert ask_line(text, "danger-2000") == {"line": line, "stays": True}, text


def test_the_line_behind_a_call_stays_over_several_questions_and_is_left_out_over_another_matter(asked):
    c, reader, _ = asked
    line, call, one = emergency.LINE["en"], emergency.TEXT["en"], lambda text, n, **more: asks_id(c, reader, text, "en", f"danger-300{n}", **more)
    one(CALLS["en"], 1)
    assert call == one("Can I give him water?", 2, action="chat", follows="danger-3001")["text"]
    assert call == one("Is he cold?", 3, follows="danger-3002")["text"]
    assert emergency.TEXT["en"] == one("What should I do?", 4, follows="danger-3003")["text"]
    works = reader.fill
    def off(*_):
        raise receipts.ReaderError("model_unavailable")
    reader.fill = off  # the call needs no AI; an entry for the list does, and has the line instead
    assert one("Write something", 5, follows="danger-3004")["text"] == call
    assert one("Put plasters on the list", 9, follows="danger-3005")["text"] == f"{emergency.AWAY['en']} {line}"
    reader.fill = works
    assert call == one("Is he cold?", 6, follows="danger-3005")["text"]
    assert line not in one("What is on the shopping list?", 7, action="shopping_query", follows="danger-3006")["text"]
    assert call == one("Write something", 8, action="chat", follows="danger-3007")["text"]  # the call is still remembered


def test_behind_the_line_alone_only_what_now_keeps_it(asked):
    c, reader, _ = asked
    told = asks_id(c, reader, "Emil has fallen down the stairs", "en", "danger-4001")
    assert emergency.LINE["en"] in told["text"] and "call" not in told
    assert emergency.LINE["en"] in asks_id(c, reader, "Who do I call?", "en", "danger-4002", follows="danger-4001")["text"]
    assert emergency.LINE["en"] not in asks_id(c, reader, "Write something", "en", "danger-4003", action="chat", follows="danger-4001")["text"]


def test_several_things_behind_a_call_come_under_the_line(asked):
    c, reader, _ = asked
    asks_id(c, reader, CALLS["en"], "en", "danger-6001")
    reader.understood = {"action": "shopping_add", "product": "ice", "items": [{"product": "ice", "quantity": 1}, {"product": "towels", "quantity": 1}]}
    said = c.post("/api/ask", json={"text": "Put ice and towels on the list", "language": "en", "ask_id": "danger-6002", "follows": "danger-6001"}).json()
    assert said["kind"] == "several" and len(said["parts"]) == 2 and emergency.LINE["en"] in said["text"] and said["call"] is True
    assert asks_id(c, reader, "What should I do?", "en", "danger-6003", follows="danger-6002")["text"] == emergency.TEXT["en"]
