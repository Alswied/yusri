# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""How well Price check finds the list entry a receipt line means, before (equal names only) and now (P2).

    .venv/bin/python proof/bench_pricecheck.py [products.csv or .csv.xz]

First the made-up list in tests/pricecheck_names.json, how many wanted entries are found, and how many names that must
get nothing get something. Then, with a public product list, real names: every product there has its own barcode, so
a suggestion for a product that is not on the list is wrong by definition (as in bench_similar.py), and a name cut
the way tills cut it must still find its own entry. Never run it on the family's data."""

import csv
import io
import json
import lzma
import pathlib
import random
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from household import same_name, similar  # noqa: E402

MADE_UP = json.loads((pathlib.Path(__file__).resolve().parent.parent / "tests" / "pricecheck_names.json").read_text(encoding="utf-8"))


def before(ours: list[str], entries: list[dict]) -> list[dict]:
    plains = {similar.plain(n) for n in ours} - {""}
    return [e for e in entries if e["plain"] in plains][:5]


def now(ours: list[str], entries: list[dict], known: frozenset) -> list[dict]:
    names = [same_name.Name(n) for n in ours]
    found = []
    for e in entries:
        if any(n.starts & e["taken"].starts for n in names) and (score := max(same_name.closeness(n, e["taken"], e["brandwords"], known) for n in names)):
            found.append((score, e))
    return [e for _, e in sorted(found, key=lambda x: (-x[0], x[1]["name"]))][:same_name.MOST]


def prepare(rows: list[dict]) -> tuple[list[dict], frozenset]:
    out = [r | {"plain": similar.plain(r["name"]), "taken": same_name.Name(r["name"]), "brandwords": frozenset(same_name.letters(r.get("brand") or "").split())} for r in rows]
    return out, frozenset(w for e in out for w in e["taken"].words)


def cut_like_a_till(name: str, rnd: random.Random) -> str:
    """Capitals, no umlauts, and one long word cut with a dot, as tills with narrow paper print it."""
    text = name.upper()
    for a, b in (("Ä", "AE"), ("Ö", "OE"), ("Ü", "UE"), ("ß", "SS")):
        text = text.replace(a, b)
    words = text.split()
    long = [i for i, w in enumerate(words) if len(w) >= 9 and w.isalpha()]
    if long:
        i = rnd.choice(long)
        words[i] = words[i][:max(6, round(len(words[i]) * 0.7))] + "."
    return " ".join(words)


def share(n: int, of: int) -> str:
    return f"{n} of {of} ({100 * n / of:.1f}%)" if of else "none"


def made_up(show: bool) -> None:
    entries, known = prepare(MADE_UP["list"])
    ways = {"before": lambda p: before([p["name"], p["printed"]], entries), "now": lambda p: now([p["name"], p["printed"]], entries, known)}
    print(f"Made-up list of {len(entries)} entries")
    for group in ("seen", "held_back"):
        some = [p for p in MADE_UP["products"] if p["set"] == group]
        wanted, nothing = [p for p in some if p["wanted"]], [p for p in some if not p["wanted"]]
        for name, find in ways.items():
            hits = sum(any(e["id"] in p["wanted"] for e in find(p)) for p in wanted)
            extra = sum(any(e["id"] not in p["wanted"] for e in find(p)) for p in wanted)
            wrong = sum(bool(find(p)) for p in nothing)
            print(f"  {group:9} {name:6} found {share(hits, len(wanted)):18} suggested where nothing fits {share(wrong, len(nothing)):16} a wrong one beside {share(extra, len(wanted))}")
        if show:
            for p in some:
                got = [e["id"] for e in ways["now"](p)]
                if bool(got) != bool(p["wanted"]) or p["wanted"] and not set(got) & set(p["wanted"]) or set(got) - set(p["wanted"]):
                    print("      ", p["printed"], "->", got, "wanted", p["wanted"])


def public(path: pathlib.Path) -> None:
    data = path.read_bytes()
    rows = [r for r in csv.DictReader(io.StringIO((lzma.decompress(data) if path.suffix == ".xz" else data).decode("utf-8"))) if len(r["name"] or "") > 3]
    print(f"Public list: {len(rows)} products with a name")
    for size in (56, 400, 5000):
        rnd = random.Random(11)
        rnd.shuffle(rows)
        entries, known = prepare(rows[:size])
        others = rows[size:size + (2000 if size < 5000 else 500)]
        own = rnd.sample(entries, min(500, size))
        for name, find in (("before", lambda n: before([n], entries)), ("now", lambda n: now([n], entries, known))):
            start = time.time()
            wrong = [(r["name"], got[0]["name"]) for r in others if (got := find(r["name"]))]
            took = (time.time() - start) / len(others)
            again = random.Random(5)
            back = sum(any(g["barcode"] == e["barcode"] for g in find(cut_like_a_till(e["name"], again))) for e in own)
            print(f"  list of {size:5} {name:6} wrong {share(len(wrong), len(others)):20} own entry found from a till's spelling {share(back, len(own)):20} {1000 * took:.1f} ms a name")
            if name == "now":
                for typed, got in wrong[:8]:
                    print(f"        {typed!r} -> {got!r}")


if __name__ == "__main__":
    made_up("-v" in sys.argv)
    for arg in [a for a in sys.argv[1:] if a != "-v"]:
        public(pathlib.Path(arg))
