# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The family's own categories in English and German, so each person reads their own language.

The six built-in categories (food, drinks, household, medicine, hygiene, other) are keys, not words: the page looks
each one up in its own texts, so they have always read correctly in both languages. A word a receipt brings in that is
none of them is kept as it was typed and becomes a category of the family's own.

That typed word stays the key: products and receipt lines point at it, and a receipt line can never be changed
(`purchases` is append-only). So nothing here renames anything. Only the two sides a person reads are stored, the same
way `names.py` does it for product names: the word itself is kept word for word on its own side, the AI fills in the
other, and a person can correct either. A correction is never overwritten.
"""

from . import db, names

LANGUAGES = names.LANGUAGES
LIMIT = 40  # a category is at most this long (schemas.Item)


def rows(conn) -> list:
    """Every family-made category, the ones still untranslated first, so they are easy to find."""
    return conn.execute("SELECT name, en, de, source FROM categories "
                        "ORDER BY source IS NOT NULL, name COLLATE NOCASE").fetchall()


def row_for(conn, name: str | None):
    if not name:
        return None
    return conn.execute("SELECT name, en, de, source FROM categories WHERE name = ?", (name,)).fetchone()


def shown(conn, name: str | None, lang: str) -> str | None:
    """The category in this person's language. One with no translation yet reads as it was typed."""
    row = row_for(conn, name)
    return (row[lang] or row["name"]) if row else name


def same(row) -> bool:
    return (row["en"] or "").strip().casefold() == (row["de"] or "").strip().casefold()


def in_use(conn, row) -> bool:
    return bool(conn.execute("SELECT EXISTS (SELECT 1 FROM products WHERE category = ?)", (row["name"],)).fetchone()[0])


def change(conn, row, en: str, de: str, at: str) -> None:
    """A person's correction. The stored word is left alone, so nothing that points at it moves."""
    conn.execute("UPDATE categories SET en = ?, de = ?, source = 'person', model = NULL, updated_at = ? "
                 "WHERE name = ?", (en, de, at, row["name"]))


def remember(conn, name: str, found: dict, model: str | None) -> bool:
    """Stores one translation. Code decides which side the typed word belongs on, and keeps it word for word."""
    row = row_for(conn, name)
    if not row or row["source"]:  # already answered for, by the AI or by a person
        return False
    pair = names.sides(name, found, LIMIT)
    if not pair:
        return False
    en, de = pair
    conn.execute("UPDATE categories SET en = ?, de = ?, source = 'model', model = ?, updated_at = ? WHERE name = ?",
                 (en, de, model, db.now(), name))
    return True


def missing(conn) -> list[str]:
    """Categories nothing has translated yet. A word that really is the same in both languages, such as Party, is
    asked about once and then left alone, because the answer is stored with source 'model'."""
    return [r["name"] for r in rows(conn) if not r["source"]]
