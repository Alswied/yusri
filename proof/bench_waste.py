# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Measures reading a waste collection calendar: code on the PDF, and the real model on each month as a picture.

    .venv/bin/python proof/bench_waste.py LABEL [--pdf proof/waste/alba-2026.pdf] [--ollama URL] [--model NAME]

The calendar and its answers live in proof/waste/, which is never committed: it shows the family's address.
answers.json holds every bin and day, read by a person. Code is scored on the whole PDF; the model on each month
picture, as the AI check and a one-month photo see it. Results go to proof/results/waste-LABEL.private.json.
"""

import argparse
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from household import waste  # noqa: E402
from household.receipts import MODEL, OLLAMA, Reader  # noqa: E402
from machine import Watch, describe, label  # noqa: E402

FOLDER = pathlib.Path(__file__).parent / "waste"
OUT = pathlib.Path(__file__).parent / "results"


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("label")
    args.add_argument("--pdf", default=str(FOLDER / "alba-2026.pdf"))
    args.add_argument("--ollama", default=OLLAMA, help="where Ollama runs, for a model on another computer")
    args.add_argument("--model", default=MODEL)
    a = args.parse_args()
    machine = describe(a.ollama)
    print("machine:", label(machine))
    want = {tuple(x) for x in json.loads((FOLDER / "answers.json").read_text())["rows"]}
    data = pathlib.Path(a.pdf).read_bytes()
    bins = waste.defaults()["bins"]
    started = time.monotonic()
    code = {(r["day"], r["bin"]) for r in waste.read_pdf(data, bins)["rows"]}
    print(f"code: {len(code & want)} of {len(want)} right, {len(code - want)} wrong, {time.monotonic() - started:.2f}s")
    reader, seen, seconds = Reader(url=a.ollama, model=a.model), set(), []
    with Watch() as memory:
        for year, month, picture in waste.month_pictures(data, 2000):
            started = time.monotonic()
            raw = reader.read_waste(picture, "month.png")
            seconds.append(time.monotonic() - started)
            seen |= {(r["day"], r["bin"]) for r in waste.parse_reading(raw, bins, year, month) if r["bin"]}
    print(f"model, a month at a time: {len(seen & want)} of {len(want)} right, {len(seen - want)} wrong, {sum(seconds):.0f}s in all, "
          f"least memory free {memory.lowest_gb} GB")
    OUT.mkdir(exist_ok=True)
    (OUT / f"waste-{a.label}.private.json").write_text(json.dumps(
        {"machine": machine, "model": a.model, "lowest_free_gb": memory.lowest_gb, "code_missed": sorted(want - code), "code_wrong": sorted(code - want), "model_missed": sorted(want - seen),
         "model_wrong": sorted(seen - want), "seconds": seconds}, indent=1))


if __name__ == "__main__":
    main()
