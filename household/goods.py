# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The things a home buys (goods.json, the same file as the iPhone app's). It decides one thing only: whether a stock form comes alone, or
with the line for an emergency above it. So a gap costs one line too many, never help. The things this home has or bought before count as
well (`own_things`)."""

import json
import re
from pathlib import Path

LANGUAGES = ("en", "de", "fr", "es", "ar")
LONGEST = 8  # words of a name that somebody types
_AMOUNT = re.compile(r"[\s,]+\d[\d.,x×]*\s*(?:%|\w{1,5})?(?=\s|$).*$")  # "Milch 3,5 % 1 l", "Pampers 4 x 30"
# What a plural or a case adds, by language.
_ENDINGS = {"en": r"(?:e?s|['’]s)?", "de": r"(?:e?[ns]|e)?", "fr": r"(?:e?s|x)?", "es": r"(?:e?s)?", "ar": r"(?:ات|ة|ا|ين|ي)?"}


def _pattern(data: dict) -> str:
    parts = []
    for lang in LANGUAGES:
        any_of = lambda words: "|".join(re.escape(w) for w in sorted(words, key=lambda w: (-len(w), w)))  # noqa: E731
        if within := data[lang].get("within"):
            parts.append(r"\w*(?:" + any_of(within) + ")" + _ENDINGS[lang])  # Hafermilch, not brother or toaster
        first = "[وبل]?(?:ال|لل)?" if lang == "ar" else ""
        parts.append(first + "(?:" + any_of(data[lang]["whole"]) + ")" + _ENDINGS[lang])
        if lang == "en":  # berries, cherries, potatoes
            parts.append("(?:" + any_of(w[:-1] for w in data[lang]["whole"] if w.endswith("y")) + ")ies")
    return r"(?<!\w)(?!(?:" + "|".join(data["not"]) + r")(?!\w))(?:" + "|".join(parts) + r")(?!\w)"


GOODS = re.compile(_pattern(json.loads((Path(__file__).parent / "goods.json").read_text("utf-8"))), re.I)


def knows(said: str) -> bool:
    """Whether a thing in the sentence is one that homes buy."""
    return bool(GOODS.search(said))


def words(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def own_things(products, lines=()) -> frozenset[str]:
    """This home's own names for its things: what is in its stock (`products`) and how its receipts print it (`lines`, only from two words
    on). Only the whole name counts, without the amount behind it: "Baby shampoo" makes no baby known, and "Kinder Riegel" no children."""
    whole = [" ".join(words(_AMOUNT.sub("", name))) for name in products]
    return frozenset(whole + [line for name in lines if " " in (line := " ".join(words(_AMOUNT.sub("", name))))]) - {""}


def own(said: str, known: frozenset[str]):
    """The home's names in a sentence. Its words are looked up, so thousands of names cost nothing."""
    parts = words(said) if known else []
    for start in range(len(parts)):
        for end in range(start + 1, min(start + LONGEST, len(parts)) + 1):
            name = " ".join(parts[start:end])
            yield from (short for more in ("", "s", "n", "e", "es", "en") if name.endswith(more) and (short := name[:len(name) - len(more)]) in known)
