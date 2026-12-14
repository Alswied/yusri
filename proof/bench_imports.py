# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Measures reading plans for Import a plan (F3): code alone, and the real model page by page, on the family's files.

    .venv/bin/python proof/bench_imports.py LABEL [--ollama URL] [--model NAME] [--only tuned|held]

The files live in proof/imports/, which is never committed: a KITA year, a school holiday list, a club plan, a letter.
Beside each file, `<file>.answers.json` holds what a person read from the paper:

    {"part": "tuned", "today": "2026-11-15", "rows": [{"title": "Elternabend", "starts_on": "2026-12-14",
     "ends_on": null, "kind": "appointment"}, ...]}

`part` is "tuned" for files the prompt was shaped on and "held" for files kept back to check it. A row counts as found
when a read row has the same start and end; its kind and title are then compared. Results go to
proof/results/imports-LABEL.private.json, and the summary is printed for the proof test.
"""

import argparse
import json
import pathlib
import sys
import time
from datetime import date

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from household import plans  # noqa: E402
from household.receipts import MODEL, OLLAMA, Reader, ReaderError  # noqa: E402
from machine import Watch, describe, label  # noqa: E402

FOLDER = pathlib.Path(__file__).parent / "imports"
OUT = pathlib.Path(__file__).parent / "results"


def read_file(data: bytes, name: str, today: date, reader: Reader | None) -> tuple[list[dict], list[float]]:
    """Rows of one file as the app reads them, and the seconds each page took."""
    rows, seconds = [], []
    if plans.is_pdf(data, name):
        texts = plans.page_texts(data)
        years = plans.Years("\n".join(texts), today)
        for number, text in enumerate(texts):
            started = time.monotonic()
            if len(text.strip()) >= 20:
                found = plans.found_on_page(text, years)
                if reader and found:
                    rows += plans.checked(reader.read_plan(plans.page_prompt(text, found)), found)
                else:
                    rows += plans.code_rows(found)
            elif reader:
                rows += plans.checked(reader.read_plan_photo(plans.page_picture(data, number), "page.png"), [], photo=True, years=years)
            seconds.append(time.monotonic() - started)
    elif reader:
        started = time.monotonic()
        rows += plans.checked(reader.read_plan_photo(data, name), [], photo=True, years=plans.Years("", today))
        seconds.append(time.monotonic() - started)
    return rows, seconds


def score(rows: list[dict], want: list[dict]) -> dict:
    """Found, exact dates, kinds and flagged rows against what a person read."""
    key = lambda r: (r["starts_on"], r.get("ends_on") or None)  # noqa: E731
    kept = [r for r in rows if not ({"not_in_file", "only_code"} & set(r["flags"]))]
    have = {key(r): r for r in kept}
    found = [w for w in want if key(w) in have]
    return {"want": len(want), "found": len(found), "extra": len([r for r in kept if key(r) not in {key(w) for w in want}]),
            "kind_right": sum(have[key(w)]["kind"] == w.get("kind") for w in found),
            "flagged": len(rows) - len(kept),
            "missed": [w for w in want if key(w) not in have]}


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("label")
    args.add_argument("--ollama", default=OLLAMA, help="where Ollama runs, for a model on another computer")
    args.add_argument("--model", default=MODEL)
    args.add_argument("--only", choices=("tuned", "held"))
    args.add_argument("--folder", default=str(FOLDER), help="where the plans are; proof/imports-synth holds the made-up ones")
    a = args.parse_args()
    folder = pathlib.Path(a.folder)
    files = sorted(p for p in folder.glob("*") if p.is_file() and not p.name.endswith(".json"))
    if not files:
        sys.exit(f"No files in {folder}: put the family's plans there, each with <file>.answers.json")
    made_up = any(json.loads(q.read_text()).get("made_up") for q in folder.glob("*.answers.json"))
    if made_up:
        print("MADE-UP PLANS: this scores the reader against our own writing, not against what a school prints.")
    machine = describe(a.ollama)
    print("machine:", label(machine))
    reader, results = Reader(url=a.ollama, model=a.model), []
    with Watch() as memory:
        for path in files:
            answers = path.with_name(path.name + ".answers.json")
            if not answers.exists():
                print(f"skipped {path.name}: no {answers.name}")
                continue
            truth = json.loads(answers.read_text())
            if a.only and truth.get("part", "tuned") != a.only:
                continue
            today = date.fromisoformat(truth.get("today") or date.today().isoformat())
            data = path.read_bytes()
            code_rows, _ = read_file(data, path.name, today, None)
            try:
                model_rows, seconds = read_file(data, path.name, today, reader)
            except ReaderError as exc:
                model_rows, seconds = [], [float("nan")]
                print(f"{path.name}: the model failed ({exc})")
            result = {"file": path.name, "part": truth.get("part", "tuned"), "code": score(code_rows, truth["rows"]),
                      "model": score(model_rows, truth["rows"]), "seconds_per_page": seconds}
            results.append(result)
            c, m = result["code"], result["model"]
            print(f"{path.name} [{result['part']}]: code {c['found']}/{c['want']} dates (+{c['extra']} extra); "
                  f"model {m['found']}/{m['want']} dates, kinds {m['kind_right']}/{m['found']}, {m['extra']} extra, {m['flagged']} flagged; "
                  f"{sum(seconds) / max(len(seconds), 1):.0f}s per page")
    for part in ("tuned", "held"):
        mine = [r for r in results if r["part"] == part]
        if mine:
            want = sum(r["model"]["want"] for r in mine)
            print(f"{part}: model {sum(r['model']['found'] for r in mine)}/{want}, code {sum(r['code']['found'] for r in mine)}/{want}, "
                  f"kinds {sum(r['model']['kind_right'] for r in mine)}/{sum(r['model']['found'] for r in mine)}")
    print(f"least memory free {memory.lowest_gb} GB")
    OUT.mkdir(exist_ok=True)
    (OUT / f"imports-{a.label}.private.json").write_text(json.dumps(
        {"machine": machine, "model": a.model, "prompt_version": plans.PROMPT_VERSION, "made_up": made_up,
         "lowest_free_gb": memory.lowest_gb, "files": results},
        indent=1, default=str))


if __name__ == "__main__":
    main()
