# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""M-2: how often does name-only matching suggest the wrong thing, and how often does it stay quiet?

`household/similar.py` suggests saved products that look like a name somebody typed. Two numbers matter: how often
it suggests something that is not the same product (a false match), and how often it says nothing at all when it
should (abstention).

The labels here are not anybody's judgement. The market dataset holds real product names, each with its own
barcode, and a barcode is the product: two different barcodes are two different products, so a suggestion across
two barcodes is wrong by definition. That gives tens of thousands of honest negative pairs without inventing one.

What this CANNOT measure, and the run says so rather than leaving it to be assumed: the dataset holds no product
written two different ways - every one of its barcodes appears under exactly one name, measured on 9 December 2026 -
so there is no real "same product, two spellings" pair to check a correct match against. Only the wrong-match half
is real here. Run it against a COPY of a database, never the family's own.
"""
import argparse
import pathlib
import random
import sqlite3
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from household import similar  # noqa: E402


def shelf(conn, size: int, seed: int) -> list[dict]:
    """A pretend family's saved products: real names, each a different real product."""
    rows = conn.execute(
        "SELECT barcode, name, brand, category FROM market_products "
        "WHERE name IS NOT NULL AND length(name) > 3 ORDER BY barcode"
    ).fetchall()
    random.Random(seed).shuffle(rows)
    return [dict(r) for r in rows[:size]]


def ask(saved: list[dict], name: str) -> list[dict]:
    """similar() reads from a database; this gives it the same thing in memory, with no spelling list to consult."""
    wanted = similar.plain(name or "")
    if len(wanted) < 3:
        return []
    if any((name or "").strip().casefold() == row["name"].casefold() for row in saved):
        return []                                    # named exactly: that is the match, not a suggestion
    found = [(similar.closeness(wanted, similar.plain(row["name"])), row) for row in saved]
    found = [(s, r) for s, r in found if s]
    found.sort(key=lambda x: (-x[0], x[1]["name"].casefold()))
    return [r for _, r in found[:3]]


def run(db: pathlib.Path, shelf_size: int, asked: int, seed: int) -> dict:
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    saved = shelf(conn, shelf_size, seed)
    mine = {r["barcode"] for r in saved}
    pool = conn.execute(
        "SELECT barcode, name, brand, category FROM market_products "
        "WHERE name IS NOT NULL AND length(name) > 3 ORDER BY barcode"
    ).fetchall()
    conn.close()
    rnd = random.Random(seed + 1)
    others = [dict(r) for r in pool if r["barcode"] not in mine]
    rnd.shuffle(others)
    queries = others[:asked]

    started = time.monotonic()
    quiet = wrong = unrelated = 0
    examples = []
    for q in queries:
        hits = ask(saved, q["name"])
        if not hits:
            quiet += 1
            continue
        wrong += 1                                   # a different barcode: a different product
        top = hits[0]
        if (top["brand"] or "") != (q["brand"] or "") and (top["category"] or "") != (q["category"] or ""):
            unrelated += 1                           # and not even the same brand or aisle
            if len(examples) < 8:
                examples.append((q["name"], top["name"]))
    return {"shelf": len(saved), "asked": len(queries), "quiet": quiet, "wrong": wrong,
            "plainly_wrong": unrelated, "seconds": round(time.monotonic() - started, 1), "examples": examples}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("db", type=pathlib.Path, help="a COPY of a database holding market_products")
    p.add_argument("--shelf", type=int, default=56, help="how many products the pretend family has saved")
    p.add_argument("--asked", type=int, default=2000, help="how many real names to type at it")
    p.add_argument("--seed", type=int, default=11)
    a = p.parse_args()
    r = run(a.db, a.shelf, a.asked, a.seed)
    print(f"a family with {r['shelf']} saved products, asked about {r['asked']} other real products")
    print(f"  said nothing          {r['quiet']:6}  {100 * r['quiet'] / r['asked']:5.1f}%   (right: none of them is saved)")
    print(f"  suggested something   {r['wrong']:6}  {100 * r['wrong'] / r['asked']:5.1f}%   every one is a different barcode, so wrong")
    print(f"  ... and plainly wrong {r['plainly_wrong']:6}  {100 * r['plainly_wrong'] / r['asked']:5.1f}%   different brand AND different aisle")
    print(f"  took {r['seconds']}s")
    for typed, got in r["examples"]:
        print(f"      typed {typed!r} -> suggested {got!r}")
