# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Proof test: names in both languages, and several items in one request. Runs the app's own code.

    .venv/bin/python proof/names.py qwen3.5:4b
"""

import pathlib
import sys
import time
from datetime import date

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))  # the app itself, not a copy of it

from household import ask
from household.receipts import Reader

# name: fair English answers, fair German answers
NAMES = {
    "water": (["water"], ["wasser"]), "Milch": (["milk"], ["milch"]), "bread": (["bread"], ["brot"]), "Eier": (["eggs"], ["eier"]),
    "Kartoffeln": (["potatoes"], ["kartoffeln"]), "toothpaste": (["toothpaste"], ["zahnpasta", "zahncreme"]),
    "Waschmittel": (["laundry detergent", "detergent", "washing powder"], ["waschmittel"]), "onions": (["onions"], ["zwiebeln"]),
    "Toilettenpapier": (["toilet paper"], ["toilettenpapier"]), "olive oil": (["olive oil"], ["olivenöl"]),
    "Hustensaft": (["cough syrup", "cough juice"], ["hustensaft"]), "apple juice": (["apple juice"], ["apfelsaft"]),
    "Haferflocken": (["oats", "oat flakes", "rolled oats", "oatmeal"], ["haferflocken"]), "chicken breast": (["chicken breast"], ["hähnchenbrust", "hühnerbrust"]),
    "Quark": (["quark", "curd cheese"], ["quark"]), "sparkling water": (["sparkling water"], ["sprudelwasser", "mineralwasser mit kohlensäure", "sprudel"]),
    "Müllbeutel": (["garbage bags", "trash bags", "bin bags", "rubbish bags"], ["müllbeutel"]), "dish soap": (["dish soap", "dishwashing liquid"], ["spülmittel"]),
    "Weizenmehl": (["wheat flour"], ["weizenmehl"]), "butter": (["butter"], ["butter"]),
}
# Receipt names: printed words a person may well have to correct, so these are read, not scored.
RECEIPT = ["BIO VOLLM 1,5%", "H-MILCH 3,5% 1L", "GOUDA JUNG SCHEIBE", "KRAEUTERBUTTER 250G", "ROGGENMISCHBROT", "TK-SPINAT", "Spülmaschinentabs", "Schlauch 1/2 Zoll"]
# text: items that must come out, or one item
SEVERAL = {
    "we need butter and cheese": ["butter", "cheese"], "wir brauchen Butter und Käse": ["butter", "käse"],
    "add milk, eggs and bread to the shopping list": ["milk", "eggs", "bread"], "setz Milch, Eier und Brot auf die Einkaufsliste": ["milch", "eier", "brot"],
    "we bought 2 liters of milk and 6 eggs": ["milk", "eggs"], "wir haben 2 Liter Milch und 6 Eier gekauft": ["milch", "eier"],
    "we used the butter and the flour": ["butter", "flour"], "how much rice and pasta do we have?": ["rice", "pasta"],
    "I threw away the cough syrup and the eye drops": ["cough syrup", "eye drops"],
    "add ibuprofen 400, 20 tablets, expires March 2027": ["ibuprofen 400"], "put salt on the list": ["salt"],
    "füge Ibuprofen 400 hinzu, 20 Tabletten, läuft im März 2027 ab": ["ibuprofen 400"], "add 2 liters of milk, best before November 20": ["milk"],
}


def main(model):
    reader = Reader(model=model)
    wanted = list(NAMES)
    start = time.time()
    found = [r for i in range(0, len(wanted), 15) for r in reader.translate(wanted[i:i + 15])]
    print(f"{len(wanted)} names in {time.time() - start:.1f}s")
    right = 0
    for row in found:
        en, de = NAMES[row["name"]]
        ok = row["en"].casefold() in en and row["de"].casefold() in de
        right += ok
        if not ok:
            print(f"  WRONG {row['name']}: {row['en']} / {row['de']}")
    print(f"names right {right}/{len(wanted)}")
    for row in reader.translate(RECEIPT):
        print(f"  {row['name']} -> {row['en']} / {row['de']}")
    right = 0
    family = []
    for text, items in SEVERAL.items():
        start = time.time()
        forms = ask.each_item(reader.fill, ask.understand(reader.fill, text, family, date(2026, 11, 6)), text)
        got = [str(f.get("product")).casefold() for f in forms]
        ok = got == items
        right += ok
        print(f"  {'ok ' if ok else 'BAD'} {time.time() - start:.1f}s {text} -> {[(f.get('product'), f.get('quantity')) for f in forms]}")
    print(f"items right {right}/{len(SEVERAL)}")


if __name__ == "__main__":
    main(sys.argv[1])
