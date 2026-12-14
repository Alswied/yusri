# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Measures reading children's booklet pages with the real model and the app's own cleaning code.

    .venv/bin/python proof/bench_booklets.py LABEL [--photos a.jpg,b.jpg] [--ollama URL] [--model NAME]

The photos and their answers live in proof/booklets/, which is never committed: they show a family's children.
Each page is read as the app reads it (an Impfpass page twice: the whole photo, then its left-hand page), then scored on the child's name, birth date, printed windows, done check-ups and
vaccinations (date and series). Scores and the model's raw text go to proof/results/booklets-LABEL.private.json,
which is never committed either. No image is written anywhere.
"""

import argparse
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from household import kids  # noqa: E402
from household.receipts import MODEL, OLLAMA, Reader  # noqa: E402
from machine import Watch, describe, label  # noqa: E402

FOLDER = pathlib.Path(__file__).parent / "booklets"
OUT = pathlib.Path(__file__).parent / "results"


def fits(found, wanted) -> bool:
    return found in wanted if isinstance(wanted, list) else found == wanted


def score(got: dict, want: dict) -> dict:
    s = {"child": want["child"] is None or not kids.other_child({"child": got["child"]}, {"name": want["child"], "born_on": None}) and bool(got["child"]),
         "born_on": want["born_on"] is None or got["born_on"] == want["born_on"],
         "windows": [sum(tuple(got["windows"].get(c, ())) == tuple(w) for c, w in want["windows"].items()), len(want["windows"])],
         "done": [sum(got["done"].get(c) == d for c, d in want["done"].items()), len(want["done"])],
         "extra_done": len(set(got["done"]) - set(want["done"]))}
    shots, left = 0, list(got["shots"])
    for day, series in want["shots"]:
        hit = next((g for g in left if fits(g["done_on"], day) and g["series"] == sorted(series)), None)
        if hit:
            shots += 1
            left.remove(hit)
    s["shots"] = [shots, len(want["shots"])]
    s["extra_shots"] = len(left)
    s["to_check"] = sum(1 for g in got["shots"] if g.get("check"))  # rows the two Impfpass reads mark for a person to check (#7)
    s["perfect"] = (s["child"] and s["born_on"] and s["windows"][0] == s["windows"][1] and s["done"][0] == s["done"][1]
                    and not s["extra_done"] and shots == len(want["shots"]) and not left)
    return s


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("label")
    args.add_argument("--photos")
    args.add_argument("--largest", type=int, default=None, help="long side the photo is scaled to; the app's own size if left out")
    args.add_argument("--ollama", default=OLLAMA, help="where Ollama runs, for a model on another computer")
    args.add_argument("--model", default=MODEL)
    a = args.parse_args()
    machine = describe(a.ollama)
    print("machine:", label(machine))
    answers = json.loads((FOLDER / "answers.json").read_text())
    names = a.photos.split(",") if a.photos else [k for k in answers if not k.startswith("_")]
    reader, results = Reader(url=a.ollama, model=a.model), {}
    for name in names:
        started = time.monotonic()
        try:
            with Watch() as memory:
                raw = reader.read_booklet((FOLDER / name).read_bytes(), name, **({"largest": a.largest} if a.largest else {}))
            error = None
        except Exception as exc:  # noqa: BLE001  a failed page is scored as nothing read
            raw, error, memory = {}, str(exc), None
        seconds = round(time.monotonic() - started, 1)
        got = kids.parse_page(raw)
        s = score(got, answers[name])
        results[name] = {"seconds": seconds, "lowest_free_gb": memory.lowest_gb if not error else None, "score": s, "got": got, "raw": raw, "error": error}
        print(f"{name:26} {seconds:5}s  {'PERFECT' if s['perfect'] else '       '}  child {s['child']!s:5} born {s['born_on']!s:5} "
              f"windows {s['windows'][0]}/{s['windows'][1]}  done {s['done'][0]}/{s['done'][1]} (+{s['extra_done']})  "
              f"shots {s['shots'][0]}/{s['shots'][1]} (+{s['extra_shots']}, {s['to_check']} to check){'  ' + error if error else ''}", flush=True)
    total = lambda key: [sum(r["score"][key][i] for r in results.values()) for i in (0, 1)]  # noqa: E731
    print(f"\nperfect {sum(r['score']['perfect'] for r in results.values())}/{len(results)}  windows {total('windows')}  done {total('done')}  "
          f"shots {total('shots')}  extra shots {sum(r['score']['extra_shots'] for r in results.values())}  "
          f"to check {sum(r['score']['to_check'] for r in results.values())}  median {sorted(r['seconds'] for r in results.values())[len(results) // 2]}s  "
          f"least memory free {min((r['lowest_free_gb'] for r in results.values() if r['lowest_free_gb'] is not None), default=None)} GB")
    OUT.mkdir(exist_ok=True)
    (OUT / f"booklets-{a.label}.private.json").write_text(json.dumps({"machine": machine, "model": a.model, "pages": results}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
