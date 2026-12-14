# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Saved products whose name is nearly the same, so "Banan" or "BANANE LOSE" can join "Banane" instead of
becoming a second product. Code only suggests: a person taps a suggestion, or keeps the name as a new product.

Names are compared after dropping case, accents, sizes such as "1kg", and words that say how something is
sold, such as "lose" or "bio". Then two names count as similar if they're the same, nearly the same letters,
or share a word that differs only in its ending ("Tomate" and "Tomaten"), in English or German.
"""

import re
import unicodedata
from difflib import SequenceMatcher

from . import names

# How something is sold, not what it is. Kept short on purpose: every word here is ignored in every name.
SOLD_AS = {"lose", "loose", "bio", "organic", "stk", "stück", "stueck", "st", "pack", "packung", "ca", "je", "per",
           "kg", "g", "l", "ml", "cl", "x"}
SIZE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:kg|g|ml|cl|l|x|st|stk)?\b")
CLOSE = 0.85  # letters in common, as a share of both names
ENDING = 2  # a word may differ by this many letters at its end: Tomate, Tomaten, Bananen
# A shared word has to be this much of the shorter name's letters. Measured on 9 December 2026 against the real
# market dataset: with no such floor, one ordinary word was enough, so a tin of beans was suggested for a bar of
# chocolate on the word White, tapioca syrup for iced tea syrup on Sirup. A family with 400 saved products got a
# wrong suggestion for 49% of the names it was asked about; with this floor, 11.8%. The rule is meant for one name
# being another plus extra words - Vollmilch against Bio-Vollmilch - where the shared word IS the shorter name, so
# a high floor costs nothing there. None of the matches the tests expect goes through this rule at all.
MOSTLY = 0.75


def plain(name: str) -> str:
    text = unicodedata.normalize("NFKD", name.casefold().replace("ß", "ss"))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    words = re.findall(r"[a-z]+", SIZE.sub(" ", text))
    kept = [w for w in words if w not in SOLD_AS]
    return " ".join(kept or words)


def same_word(a: str, b: str) -> bool:
    short, long = sorted((a, b), key=len)
    return len(short) >= 5 and long.startswith(short) and len(long) - len(short) <= ENDING


def shared_word(a: str, b: str) -> str:
    """The longest word two names have in common, an ending aside, or "" if they share none."""
    best = ""
    for x in a.split():
        for y in b.split():
            if same_word(x, y) and len(shorter := min(x, y, key=len)) > len(best):
                best = shorter
    return best


def closeness(a: str, b: str) -> float:
    """1 for the same name, otherwise how close; 0 if not similar at all."""
    if not a or not b:
        return 0
    if a == b:
        return 1
    ratio = SequenceMatcher(None, a, b).ratio()
    if ratio >= CLOSE:
        return ratio
    word = shared_word(a, b)
    if word and len(word) >= MOSTLY * min(len(a.replace(" ", "")), len(b.replace(" ", ""))):
        return max(ratio, CLOSE - 0.01)
    return 0


def similar(conn, name: str | None, limit: int = 3) -> list[dict]:
    """Saved products like this name, closest first. A product named exactly this isn't listed: it's already the match."""
    wanted = plain(name or "")
    if len(wanted) < 3:
        return []
    found = []
    for row in conn.execute("SELECT id, name, category, unit, brand, barcode, pack_amount, pack_unit FROM products WHERE category <> 'deposit'"):
        spellings = names.spellings(conn, row["name"])
        if (name or "").strip().casefold() in (s.casefold() for s in spellings):
            return []
        score = max(closeness(wanted, plain(s)) for s in spellings)
        if score:
            found.append((score, dict(row)))
    found.sort(key=lambda x: (-x[0], x[1]["name"].casefold()))
    return [row for _, row in found[:limit]]
