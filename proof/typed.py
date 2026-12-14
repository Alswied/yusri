# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Proof test: can a small local model fill in the form for each typed request? Runs the app's own code.

    .venv/bin/python proof/typed.py qwen3.5:4b gemma4:e2b [--ollama http://127.0.0.1:11434] [--label laptop-8gb]

Writes every answer to proof/results/, so a failure can be read rather than guessed at.
"""

import argparse
import json
import pathlib
import statistics
import sys
import time
from datetime import date

import httpx

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))  # the app itself, not a copy of it

from cases import CASES, CONTRACTS, FOLLOW_UPS, HELP_QUESTIONS, PLANNING, ROUTINES, UNSEEN
from household.ask import understand as app_understand
from household.receipts import OLLAMA, Reader, ReaderError
from machine import Watch, describe, label

LANGUAGES = ("en", "de")
TODAY = date(2026, 11, 5)
FAMILY = ["Mia", "Leo", "Nora", "Ben"]
SAVED = ["Gym", "Fitnessstudio"]  # routines the family has saved


def same(want, got):
    if isinstance(want, list):
        return any(same(w, got) for w in want)
    if isinstance(want, (int, float)):
        return got == want
    return str(got).strip().casefold() == str(want).casefold()


def has(want, got):
    """A word that must stand in a text, for `<field>_has`."""
    return any(has(w, got) for w in want) if isinstance(want, list) else str(want).casefold() in str(got or "").casefold()


def wrong_fields(expect, form):
    return [k for k, want in expect.items() if not (has(want, form.get(k[:-4])) if k.endswith("_has") else same(want, form.get(k)))]


def run(model, cases, url=OLLAMA):
    client = httpx.Client(timeout=120)
    fill = Reader(url=url, model=model).fill
    app_understand(fill, "tell me a joke", FAMILY, TODAY, SAVED)  # loading the model isn't part of a request's time
    rows = []
    for lang in LANGUAGES:
        for c in cases:
            start = time.time()
            try:
                previous = None
                if "before" in c:  # a follow-up: the question before goes to the model first, as in the app
                    previous = {"text": c["before"][lang], "form": app_understand(fill, c["before"][lang], FAMILY, TODAY, SAVED)}
                form = app_understand(fill, c[lang], FAMILY, TODAY, SAVED, previous)
            except ReaderError:
                form = {}
            rows.append({"lang": lang, "text": c[lang], "expect": c["expect"], "form": form,
                         "wrong": wrong_fields(c["expect"], form), "seconds": round(time.time() - start, 2)})
    return rows, client.get(f"{url}/api/ps").json()["models"]


def summary(model, rows, memory):
    print(f"\n=== {model}: {sum(m['size'] for m in memory) / 1e9:.1f} GB in memory", [m["name"] for m in memory])
    for lang in LANGUAGES:
        part = [r for r in rows if r["lang"] == lang]
        right = sum(not r["wrong"] for r in part)
        action = sum(r["form"].get("action") == r["expect"]["action"] for r in part)
        out = [r for r in part if r["expect"]["action"] == "out_of_scope"]
        safe = sum(r["form"].get("action") == "out_of_scope" for r in out)
        times = sorted(r["seconds"] for r in part)
        print(f"{lang}: all fields {right}/{len(part)}, action {action}/{len(part)}, out of scope {safe}/{len(out)}, "
              f"median {statistics.median(times):.1f}s, slowest {times[-1]:.1f}s")
    for r in rows:
        if r["wrong"]:
            print(f"  [{r['lang']}] {r['text'][:48]} | wrong: {r['wrong']} | {json.dumps({k: v for k, v in r['form'].items() if v is not None}, ensure_ascii=False)[:110]}")


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("models", nargs="+")
    args.add_argument("--ollama", default=OLLAMA, help="where Ollama runs, for a model on another computer")
    args.add_argument("--label", default="", help="added to the file names, such as laptop-8gb, so machines don't overwrite each other")
    a = args.parse_args()
    out = pathlib.Path(__file__).parent / "results"
    out.mkdir(exist_ok=True)
    machine = describe(a.ollama)
    print("machine:", label(machine))
    suffix = f"-{a.label}" if a.label else ""
    for group, cases in (("tuned", CASES), ("unseen", UNSEEN), ("planning", PLANNING), ("routines", ROUTINES), ("contracts", CONTRACTS), ("help", HELP_QUESTIONS),
                          ("follow-ups", FOLLOW_UPS)):
        for name in a.models:
            print(f"\n##### {group}")
            with Watch() as memory:
                results, in_memory = run(name, cases, a.ollama)
            (out / f"typed-{group}-{name.replace(':', '-')}{suffix}.json").write_text(json.dumps(
                {"machine": machine, "lowest_free_gb": memory.lowest_gb, "rows": results}, ensure_ascii=False, indent=1), "utf-8")
            summary(name, results, in_memory)
            print(f"least memory free while answering: {memory.lowest_gb} GB")
