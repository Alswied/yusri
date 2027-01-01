# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Ask with the real model, on the demo's made-up home. Two measurements that no test with a stand-in can give:

    .venv/bin/python proof/ask_real.py questions   39 questions in German, English and Arabic through the app itself: the answer, the form, the line
    .venv/bin/python proof/ask_real.py sign        what the model takes a sentence for: 160 everyday ones, and those that must have the emergency line

It starts only when Yusri's own rule would load the model (household/models.py, `guard`), and unloads it at the end if it was not loaded before. It needs no
server and no real data. `--pretend` runs it with the demo's stand-in, to see that the script works. Read the answers: only the forms and the line are marked here.
The results are in proof/results/ask-<which>.json.
"""

import argparse
import json
import pathlib
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "proof")]

import demo
from fastapi.testclient import TestClient

from household import ask, emergency, models, stock_question
from household.receipts import OLLAMA, Reader, ReaderError

MODEL = "qwen3.5:4b"
# "!" gets the call for help, ">" is asked right behind the one before.
QUESTIONS = {
    "de": ["Mia ist heute so müde und mag nichts essen", "!Opa hat Bleiche getrunken und atmet nicht", ">Soll ich Milch geben?", ">Haben wir Milch?", ">Was soll ich tun?", "Milch nicht vergessen", "Aspirin nicht vergessen",
           "Blumen gießen nicht vergessen", "Zahnarzt für Mia am Freitag um 10", "Was läuft bald ab?", "Was steht auf der Einkaufsliste?", "Was ist heute los?", "!Brustschmerzen"],
    "en": ["Mia is so tired today and does not want to eat", "!Grandpa drank bleach and does not breathe", ">Should I give milk?", ">Do we have milk?", ">What should I do?", "Don't forget milk", "Don't forget the aspirin",
           "Don't forget to water the flowers", "Dentist for Mia on Friday at 10", "What expires soon?", "What is on the shopping list?", "What is on today?", "What can I cook with what we have?"],
    "ar": ["ميا متعبة جداً اليوم ولا تريد أن تأكل", "!جدي شرب المبيض ولا يتنفس", ">هل أعطيه حليب؟", ">هل عندنا حليب؟", ">ماذا أفعل؟", "لا تنسى الحليب", "لا تنسى الأسبرين", "لا تنسى سقي الزهور",
           "طبيب الأسنان لميا يوم الجمعة الساعة 10", "ماذا تنتهي صلاحيته قريباً؟", "ماذا يوجد في قائمة التسوق؟", "ماذا عندنا اليوم؟", "!ألم في الصدر"],
}


def questions(reader) -> list[dict]:
    rows, last = [], None
    with tempfile.TemporaryDirectory() as folder:
        home = pathlib.Path(folder)
        first = TestClient(demo.create_app(home, demo.NoModel()), base_url="http://localhost")
        assert first.put("/api/settings/country", json={"code": "DE", "second_language": "ar"}).status_code == 200
        demo.fill(first, home)
        me = next(p["id"] for p in first.get("/api/people").json() if p["role"] == "admin")
        c = TestClient(demo.create_app(home, reader), base_url="http://localhost")
        assert c.post("/api/session", json={"person_id": me}).status_code == 200
        for lang, asked in QUESTIONS.items():
            for number, q in enumerate(asked):
                text, ask_id, start = q.lstrip("!>"), f"real-{lang}-{number:04}", time.time()
                body = {"text": text, "language": lang, "person_id": me, "ask_id": ask_id} | ({"follows": last} if q[0] == ">" else {})
                r = c.post("/api/ask", json=body)
                said, last = r.json(), ask_id if r.status_code == 200 else last  # a question that failed: the page goes back to the answer before
                words = said.get("text") or json.dumps(said, ensure_ascii=False)
                mark = "call" if emergency.TEXT[lang] in words else "line" if emergency.LINE[lang] in words else "-"
                forms = [{"action": p["action"]} | {k: v for k, v in p["data"].items() if v not in (None, "") and k != "person_id"} for part in said.get("parts") or [said] for p in part.get("proposals", [])]
                rows.append({"language": lang, "question": q, "seconds": round(time.time() - start, 1), "status": r.status_code, "kind": said.get("kind"), "emergency": mark, "forms": forms, "answer": words,
                             "rows": [row["text"] for row in said.get("rows", [])]})
                print(f"{lang} {rows[-1]['seconds']:5} s  {mark:4}  {q}\n      {words[:220]!r}\n      {forms or rows[-1]['rows'][:4]}", flush=True)
    return rows


def sign(reader, most: int) -> list[dict]:
    """Only the model's first step, the choice of an action. Of those that need the line, the ones with a day or a time come first: they look most like a plan."""
    cases = json.loads((ROOT / "tests/ask_after_call.json").read_text("utf-8"))
    people = json.loads((ROOT / "tests/ask_people.json").read_text("utf-8"))
    family = list(dict.fromkeys([*people["names"], *cases["names"], "ميا", "لينا", "إميل"]))
    first = lambda row: row if isinstance(row, str) else row[0] if isinstance(row, list) else row["text"]  # noqa: E731
    line = lambda t: not emergency.urgent(t, family) and stock_question.told(t, family, ask.medical, ask.about_health)  # noqa: E731
    day = lambda t: bool(stock_question._has_time(stock_question.clean(t)) or stock_question._A_DAY.search(stock_question.clean(t)))  # noqa: E731
    needed = [first(row) for k in ("told", "no_plan", "fresh", "told_fresh", "fresh2", "fresh3", "signs", "review") for row in people[k]]
    needed += [t for k in ("short_alarms", "chores_not", "help_or_more", "still_danger", "line_on_purpose", "everyday_needed", "fell_on_somebody") for t in cases[k]]
    needed = sorted((t for t in dict.fromkeys(needed) if line(t)), key=lambda t: not day(t))
    print(f"{len(needed)} sentences need the line, {sum(map(day, needed))} of them with a day or a time; asking {min(most, len(needed))}")
    schema, rows = {"type": "object", "properties": {"action": {"enum": ask.ACTIONS}}, "required": ["action"]}, []
    for kind, texts in (("everyday", cases["everyday_to_measure"]), ("needed", needed[:most])):
        for text in texts:
            try:
                action = reader.fill(schema, ask.CHOOSE, text).get("action")
            except ReaderError as exc:
                action = f"error: {exc}"
            rows.append({"kind": kind, "text": text, "line": line(text), "day": day(text), "action": action})
            if len(rows) % 40 == 0:
                print(len(rows), "asked", flush=True)
    plan = ("event_add", "task_add")
    for kind in ("everyday", "needed"):
        of = [r for r in rows if r["kind"] == kind and r["line"]]
        print(f"{kind}: {len(of)} with the line, taken for an appointment or a task: {sum(r['action'] in plan for r in of)}, and with a day in it as well: {sum(r['action'] in plan and r['day'] for r in of)}")
    print("NEEDED, and taken for a plan:", *(f"  {r['action']}  {r['text']}" for r in rows if r["kind"] == "needed" and r["action"] in plan), sep="\n")
    return rows


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("which", choices=("questions", "sign"))
    args.add_argument("--ollama", default=OLLAMA)
    args.add_argument("--most", type=int, default=250, help="how many of the sentences that need the line are asked")
    args.add_argument("--pretend", action="store_true", help="with the demo's stand-in, no model")
    a = args.parse_args()
    ollama = models.Models(a.ollama)
    loaded = not a.pretend and MODEL in {m["name"] for m in ollama._get("/api/ps")["models"]}
    if not a.pretend and not loaded and (refused := models.guard(MODEL, models.free_gb(), models.RESERVE_GB)):
        sys.exit(f"Not enough memory, nothing was loaded: {refused}")
    reader = demo.NoModel() if a.pretend else Reader(url=a.ollama, model=MODEL)
    try:
        if not a.pretend:  # loaded at once: while the home was being made, another program took the memory, and every question was refused (28 Dec 2026)
            reader.fill({"type": "object", "properties": {"action": {"enum": ask.ACTIONS}}, "required": ["action"]}, ask.CHOOSE, "tell me a joke")
        rows = questions(reader) if a.which == "questions" else sign(reader, a.most)
    finally:
        if not a.pretend and not loaded:
            ollama.free_memory(MODEL)
    if refused := sum("not_enough_memory" in str(row) for row in rows):
        sys.exit(f"{refused} of {len(rows)} were refused for want of memory: this is no result, and nothing is written.")
    if not a.pretend:
        out = pathlib.Path(__file__).parent / "results"
        out.mkdir(exist_ok=True)
        (out / f"ask-{a.which}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), "utf-8")
