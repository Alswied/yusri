# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Training files for fine-tuning the family's own model by hand (docs/FINE_TUNING.md). Yusri never trains a model
itself; this only writes files, on this computer, for a person to check and then train with.

Two kinds, each in the chat format most trainers read (one {"messages": [...]} per line), split into train.jsonl and
valid.jsonl, the newest fifth held back for checking:

  ask       Typed questions from a copy of Yusri's database (the requests table) and the action that answered them.
            With --checked: only the questions a person marked under Ask while an admin had Training data on
            (More → Settings → Data and backup → Training data): ✓ keeps the action that answered, ✗ the action they chose.
            No CSV to edit. Without it, the first run writes ask_review.csv of every question: correct the action
            column where it is wrong (or delete the row), then run again with --ask-csv to build the files. Only what
            a person checked is worth training on. A child's questions are never exported.
  receipts  Receipt photos with an answer file beside each one (IMG_1.jpeg and IMG_1.json: store, date, total,
            items with name and price), as in proof/receipts. With Keep receipt photos for training on, Yusri writes
            that folder itself, data/training/receipts, on each confirm; otherwise the family keeps one. Photos
            without an answer file are named and skipped.

Run from the repo root, on a copy, never on the real database:

    T=$(mktemp -d) && sqlite3 data/household.db ".backup $T/household.db"
    .venv/bin/python scripts/export_training.py ask --db $T/household.db --checked --out data/training/export/ask
    .venv/bin/python scripts/export_training.py ask --db $T/household.db --out data/training/export/ask
    .venv/bin/python scripts/export_training.py ask --ask-csv data/training/export/ask/ask_review.csv --out data/training/export/ask
    .venv/bin/python scripts/export_training.py receipts --photos data/training/receipts --out data/training/export/receipts

data/ is git-ignored: the files hold the family's own words and receipts and never go into git or any upload.
"""

import argparse
import csv
import json
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from household.ask import ACTIONS, CHOOSE  # noqa: E402
from household.receipts import PROMPT  # noqa: E402

PHOTOS = {".jpg", ".jpeg", ".png", ".heic", ".webp"}
KEPT = ("answered", "proposed", "confirmed", "changed", "refused")  # not "failed": the model never answered


def split(rows: list) -> tuple[list, list]:
    """Oldest four fifths to learn from, newest fifth to check on (at least one row each when there are two)."""
    if len(rows) < 2:
        return rows, []
    cut = min(len(rows) - 1, max(1, round(len(rows) * 0.8)))
    return rows[:cut], rows[cut:]


def write(out: pathlib.Path, rows: list[dict]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    train, valid = split(rows)
    for name, part in (("train", train), ("valid", valid)):
        with (out / f"{name}.jsonl").open("w", encoding="utf-8") as f:
            for row in part:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"{len(train)} to learn from, {len(valid)} to check on, in {out}")


# Never a child's question (a birth date and not an admin, as household/pin.py counts one).
NOT_CHILD = "(person_id IS NULL OR person_id NOT IN (SELECT id FROM people WHERE born_on IS NOT NULL AND role != 'admin'))"


def chat(text: str, action: str) -> dict:
    return {"messages": [{"role": "system", "content": CHOOSE}, {"role": "user", "content": text},
                         {"role": "assistant", "content": json.dumps({"action": action})}]}


def ask_review(db: pathlib.Path, out: pathlib.Path) -> None:
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = conn.execute(f"SELECT at, text, action FROM requests WHERE action IS NOT NULL AND outcome IN ({','.join('?' * len(KEPT))}) "
                        f"AND {NOT_CHILD} ORDER BY at", KEPT).fetchall()
    out.mkdir(parents=True, exist_ok=True)
    with (out / "ask_review.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["at", "text", "action"])
        w.writerows(rows)
    print(f"{len(rows)} questions in {out / 'ask_review.csv'}: correct the action column, delete what you don't want, then run "
          f"again with --ask-csv. Actions: {', '.join(ACTIONS)}")


def ask_files(reviewed: pathlib.Path, out: pathlib.Path) -> None:
    rows, wrong = [], []
    with reviewed.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["action"] not in ACTIONS:
                wrong.append(r["action"])
                continue
            rows.append(chat(r["text"], r["action"]))
    if wrong:
        print(f"skipped {len(wrong)} rows with an unknown action: {sorted(set(wrong))}")
    write(out, rows)


def ask_checked(db: pathlib.Path, out: pathlib.Path) -> None:
    """The questions marked ✓ (the action that answered) or ✗ with what the person meant, straight from the copy."""
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    if "checked" not in {r[1] for r in conn.execute("PRAGMA table_info(requests)")}:
        sys.exit("this copy is from a Yusri before Training data (0.1.47): update Yusri, or use the CSV way")
    found = conn.execute(f"SELECT text, CASE checked WHEN 'right' THEN action ELSE meant END FROM requests "
                         f"WHERE (checked = 'right' OR (checked = 'wrong' AND meant IS NOT NULL)) AND {NOT_CHILD} ORDER BY at").fetchall()
    rows = [chat(text, action) for text, action in found if action in ACTIONS]
    skipped = len(found) - len(rows)
    if skipped:
        print(f"skipped {skipped} checked questions answered by code only (contracts, storage, devices): the model never picks those")
    if not rows:
        print("no checked questions yet: switch on More → Settings → Data and backup → Training data and mark answers with ✓ or ✗")
    write(out, rows)


def receipt_files(photos: pathlib.Path, out: pathlib.Path) -> None:
    rows, missing = [], []
    for photo in sorted(p for p in photos.iterdir() if p.suffix.lower() in PHOTOS):
        answer = photo.with_suffix(".json")
        if not answer.exists():
            missing.append(photo.name)
            continue
        a = json.loads(answer.read_text())
        target = {"store": a.get("store"), "branch": a.get("branch"), "date": a.get("date"), "total": a.get("total"),
                  "items": [{"quantity": i.get("quantity"), "barcode": i.get("barcode"), "name": i["name"], "price": i["price"]} for i in a["items"]]}
        rows.append({"messages": [
            {"role": "user", "content": [{"type": "image", "image": str(photo.resolve())}, {"type": "text", "text": PROMPT}]},
            {"role": "assistant", "content": [{"type": "text", "text": json.dumps(target, ensure_ascii=False)}]}]})
    if missing:
        print(f"skipped {len(missing)} photos with no answer file: {', '.join(missing)}")
    write(out, rows)


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("kind", choices=["ask", "receipts"])
    p.add_argument("--db", type=pathlib.Path, help="a copy of household.db (ask)")
    p.add_argument("--ask-csv", type=pathlib.Path, help="the checked ask_review.csv (ask)")
    p.add_argument("--checked", action="store_true", help="only the questions marked ✓ or ✗ under Ask (ask, with --db)")
    p.add_argument("--photos", type=pathlib.Path, help="receipt photos with answer files beside them (receipts)")
    p.add_argument("--out", type=pathlib.Path, required=True)
    a = p.parse_args(argv)
    if a.kind == "receipts":
        if not a.photos:
            p.error("receipts needs --photos")
        receipt_files(a.photos, a.out)
    elif a.ask_csv:
        ask_files(a.ask_csv, a.out)
    elif a.db:
        if a.db.resolve() == (ROOT / "data" / "household.db").resolve():
            p.error("use a copy of the database, never the real one (see the example at the top of this file)")
        (ask_checked if a.checked else ask_review)(a.db, a.out)
    else:
        p.error("ask needs --db (first) or --ask-csv (after checking)")


if __name__ == "__main__":
    main()
