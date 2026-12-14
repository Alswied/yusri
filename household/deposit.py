# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bottle deposit: what's paid for a bottle and what comes back for returning it. Neither is a product.

A receipt line whose text holds one of the family's deposit words goes in the category "deposit". Such a line is
never stocked, never suggested as a saved product and never put on the shopping list. Whether deposits and
refunds count as spending is the family's choice, and both are treated alike, so one never counts without the other.

The words are in Settings. A small misreading still matches: "EINWEGPFPAND" holds "pfand" with one letter more.
"""

import json
import re
from difflib import SequenceMatcher

from . import db

CATEGORY = "deposit"
WORDS = ["Pfand", "Leergut", "Deposit"]
CLOSE = 0.85  # how near a misread word must be. "Pfund" is not "Pfand".


def settings(conn) -> dict:
    row = conn.execute("SELECT value FROM settings WHERE key = 'deposit'").fetchone()
    return {"words": WORDS, "count": False} | (json.loads(row["value"]) if row else {})


def save_settings(conn, words: list[str], count: bool) -> dict:
    kept = list(dict.fromkeys(w.strip() for w in words if w.strip()))
    conn.execute("INSERT INTO settings (key, value, updated_at) VALUES ('deposit', ?, ?) ON CONFLICT (key) DO UPDATE "
                 "SET value = excluded.value, updated_at = excluded.updated_at",
                 (json.dumps({"words": kept, "count": count}, ensure_ascii=False), db.now()))
    return settings(conn)


def holds(text: str, word: str) -> bool:
    """The word is in the text, or a part of the text is the word with one letter changed or one letter more.
    A letter missing isn't enough: "Pfan" would then find "Pfannkuchen"."""
    word = word.casefold()
    for token in re.findall(r"\w+", (text or "").casefold()):
        if word in token:
            return True
        if len(word) < 5:
            continue  # short words only match exactly, so "bon" doesn't find "Bonbon" misread
        for size in (len(word), len(word) + 1):
            for start in range(max(len(token) - size + 1, 0)):
                if SequenceMatcher(None, token[start:start + size], word).ratio() >= CLOSE:
                    return True
    return False


def is_deposit(text: str | None, words: list[str]) -> bool:
    return any(holds(text or "", w) for w in words)
