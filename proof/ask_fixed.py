# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Ask Yusri's fixed test, Q1-Q11: the questions in `ask_fixed.json`, in five languages, against a running Yusri.

    .venv/bin/python proof/demo.py <empty folder> 9300 &        # a made-up household, never the family's
    .venv/bin/python proof/ask_fixed.py http://127.0.0.1:9300

Prints PASS or FAIL per question and language. `tests/test_yusri_questions.py` runs the same list with no AI at all.
Q1 needs an open "Bread" on the shopping list, so it is put there first: use a made-up home only.
"""

import json
import pathlib
import sys

DATA = json.loads((pathlib.Path(__file__).parent / "ask_fixed.json").read_text(encoding="utf-8"))
LANGUAGES = ("en", "de", "fr", "es", "ar")


def cases():
    """(question, language, the text asked), the ways a person really typed it included."""
    for q in DATA["questions"]:
        for lang in LANGUAGES:
            yield q, lang, q["ask"][lang]
        for text in q.get("typed", []):
            yield q, "en", text


def said(answer: dict) -> str:
    return "\n".join([answer["text"], *(f"{r['text']} {r.get('sub') or ''}" for r in answer["rows"])])


def judge(q: dict, lang: str, answer: dict, **known) -> list[str]:
    """What is wrong with an answer; nothing when it passes. `known`: the server's own host and url."""
    text, wrong = said(answer).casefold(), []
    if answer["kind"] != "answer":
        wrong.append(f"kind is {answer['kind']}")
    for group in q["must"][lang]:
        if not any(word.format(**known).casefold() in text for word in group):
            wrong.append(f"says nothing of {' / '.join(group)}")
    for name in q["must_not"]:
        wrong += [f"{name}: {word}" for word in DATA["forbidden"][name][lang] if word.casefold() in text]
    return wrong


def main(base: str) -> int:
    import httpx
    failed = 0
    with httpx.Client(base_url=base, timeout=600) as client:
        client.post("/api/shopping", json={"name": "Bread"}).raise_for_status()
        status = client.get("/api/https").json()
        known = {"host": str(status["http_port"]), "url": f"http://{status['address']}:{status['http_port']}"}
        for q, lang, text in cases():
            r = client.post("/api/ask", json={"text": text, "language": lang})
            wrong = judge(q, lang, r.json(), **known) if r.status_code == 200 else [f"status {r.status_code}: {r.text[:80]}"]
            failed += bool(wrong)
            print(f"{'FAIL' if wrong else 'PASS'} {q['id']} {lang} {r.elapsed.total_seconds():.1f}s | {text} | {'; '.join(wrong) or r.json()['text'][:90]}", flush=True)
    print(f"{failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1].rstrip("/")))
