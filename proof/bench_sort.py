# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Measures the sorting step (receipts.sort_prompt) with the real model, for each receipt language the home's country
can name. Made-up till lines only, so nothing private: German ones from household/synth.py and English ones like a
British or American till prints, each with the category a person would pick.

    .venv/bin/python proof/bench_sort.py [--rounds 3] [--model qwen3.5:4b]
"""

import argparse
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from household import receipts  # noqa: E402

GERMAN = {"BIO VOLLM. 1,5%": "food", "H-MILCH 3,5% 1L": "food", "BUTTER IRISCH 250G": "food", "GOUDA JUNG SCHEIB.": "food",
          "JOGH. NATUR 500G": "food", "EIER FREIL. 10ST": "food", "ROGGENMISCHBROT": "food", "TOASTBR. WEIZEN": "food",
          "BANANEN LOSE": "food", "AEPFEL ROT 1KG": "food", "TOMATEN RISPE": "food", "GURKE STK": "food",
          "KARTOFFELN FK 2KG": "food", "ZWIEBELN 1KG": "food", "SPAGHETTI 500G": "food", "REIS LANGK. 1KG": "food",
          "PASS. TOMATEN": "food", "HAEHN.BRUSTFIL.": "food", "MINERALW. MEDIUM": "drinks", "APFELSCHORLE 1L": "drinks",
          "COLA 1,25L": "drinks", "KAFFEE GEMAHLEN": "drinks", "SPUELMITTEL 450ML": "household", "KUECHENROLLE 4ER": "household",
          "ZAHNCREME 75ML": "hygiene", "DUSCHGEL SENS.": "hygiene", "WINDELN GR.4": "hygiene", "TASCHENTUECHER": "hygiene"}
ENGLISH = {"SEMI SKIMMED MILK 2PT": "food", "SALTED BUTTER 250G": "food", "MATURE CHEDDAR": "food", "GREEK YOGURT 500G": "food",
           "FREE RANGE EGGS X6": "food", "WHOLEMEAL BREAD": "food", "BANANAS LOOSE": "food", "BRAEBURN APPLES": "food",
           "VINE TOMATOES": "food", "CUCUMBER EACH": "food", "BAKING POTATOES": "food", "BROWN ONIONS 1KG": "food",
           "SPAGHETTI 500G": "food", "BASMATI RICE 1KG": "food", "CHOPPED TOMATOES": "food", "CHICKEN BREAST FLLT": "food",
           "STILL WATER 2L": "drinks", "ORANGE JUICE 1L": "drinks", "DIET COKE 1.25L": "drinks", "GROUND COFFEE 227G": "drinks",
           "WASHING UP LIQ": "household", "KITCHEN ROLL 2PK": "household", "BIN BAGS 20PK": "household", "TOOTHPASTE 75ML": "hygiene",
           "SHOWER GEL": "hygiene", "NAPPIES SIZE 4": "hygiene", "TISSUES 3PK": "hygiene", "PARACETAMOL 500MG": "medicine"}
RUNS = [("German lines, German prompt (shipped)", GERMAN, "de"), ("German lines, no language", GERMAN, None),
        ("English lines, German prompt (before)", ENGLISH, "de"), ("English lines, English prompt (new)", ENGLISH, "en"),
        ("English lines, no language", ENGLISH, None)]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--model", default=receipts.MODEL)
    args = parser.parse_args()
    reader = receipts.Reader(model=args.model)
    print(f"model {args.model}, {args.rounds} rounds, temperature 0")
    for label, lines, language in RUNS:
        right, seconds = [], []
        for _ in range(args.rounds):
            draft = {"store": None, "lines": [{"name": n, "category": "other"} for n in lines]}
            reader.receipt_language = language
            started = time.monotonic()
            reader.sort(draft)
            seconds.append(time.monotonic() - started)
            right.append(sum(x["category"] == lines[x["name"]] for x in draft["lines"]))
            wrong = [(x["name"], x["category"]) for x in draft["lines"] if x["category"] != lines[x["name"]]]
        print(f"{label}: {min(right)}–{max(right)} of {len(lines)} right, {sum(seconds) / len(seconds):.1f} s; last round wrong: {wrong}")


if __name__ == "__main__":
    main()
