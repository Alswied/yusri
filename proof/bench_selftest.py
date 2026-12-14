# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Measures the AI model page's own self-test (AI3) with the real model, on the made-up receipts only.

    .venv/bin/python proof/bench_selftest.py LABEL [--ollama URL] [--model NAME]

It runs exactly what the page runs (`household.selftest.run`): the five made-up receipts from `household/synth.py`
read with the app's reading steps, scored as lines right, totals right and seconds per receipt. No real receipt and
no family data is touched, so the result may be recorded in the proof test as it stands.

The result goes to proof/results/selftest-LABEL.json beside the machine it ran on. `selftest.VERSION` is stored with
it: a later model is only compared with results of the same version.
"""

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from machine import Watch, describe, label  # noqa: E402

from household import models, receipts, selftest  # noqa: E402

OUT = pathlib.Path(__file__).parent / "results"


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("label")
    args.add_argument("--ollama", default=receipts.OLLAMA)
    args.add_argument("--model", default=receipts.MODEL)
    a = args.parse_args()
    machine = describe(a.ollama)
    print("machine:", label(machine))
    print(f"model {a.model}, test version {selftest.VERSION}, seeds {list(selftest.SEEDS)}")
    reader = receipts.Reader(a.ollama, a.model)
    reader.timeout = models.step_timeout(machine)  # 10 minutes on a computer with no graphics chip, as the app allows
    print(f"up to {reader.timeout} s a step, as on this machine")
    with Watch() as memory:
        result = selftest.run(reader, lambda done: print(f"  read {done} of {len(selftest.SEEDS)}", flush=True))
    print(json.dumps(result, indent=1))
    if result.get("lines"):
        print(f"lines right {result['lines_right']}/{result['lines']}, totals right {result.get('totals_right')}/"
              f"{result['receipts']}, median {result.get('seconds')}s per receipt")
    print(f"least memory free {memory.lowest_gb} GB")
    OUT.mkdir(exist_ok=True)
    (OUT / f"selftest-{a.label}.json").write_text(json.dumps(
        {"machine": machine, "model": a.model, "version": selftest.VERSION, "seeds": list(selftest.SEEDS),
         "lowest_free_gb": memory.lowest_gb, "result": result}, indent=1, default=str))


if __name__ == "__main__":
    main()
