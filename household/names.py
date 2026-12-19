# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every product name in English and German, so each person sees their own language.

A row maps one name to both languages. It only changes how a name is shown and found: stored names, receipts and
statistics stay as they are. The name as typed or printed is kept word for word, and the AI fills in the other
language. A person can correct any row, and that correction is never overwritten.
"""

import difflib
import re

from . import db
from .details import slot

LANGUAGES = ("en", "de")


class NameTaken(Exception):
    """Another product already has this name."""


def rows_for(conn, name: str | None) -> list:
    if not name:
        return []
    return conn.execute("SELECT * FROM names WHERE en = ? OR de = ? ORDER BY source = 'person' DESC, id", (name, name)).fetchall()


def shown(conn, name: str | None, lang: str) -> str | None:
    """The name in this person's language. A name already in that language stays as it is, and one with no
    translation yet shows as stored."""
    return in_slot(conn, name, slot(lang, conn))  # a language code reads the slot that holds it in this home


def in_slot(conn, name: str | None, lang: str) -> str | None:
    """The same, for a stored slot (`en` or `de`) instead of a language."""
    rows = rows_for(conn, name)
    if not rows:
        return name
    return next((r[lang] for r in rows if r[lang].casefold() == name.casefold()), rows[0][lang])  # the row's spelling: "Brot", not "brot"


def spellings(conn, name: str | None) -> list[str]:
    """Every way this name is written, itself first, so "milk" finds "Milch"."""
    if not name:
        return []
    return list(dict.fromkeys([name, *(n for r in rows_for(conn, name) for n in (r["en"], r["de"]))]))


def in_use(conn, row) -> bool:
    """A product, an open list item, or a receipt line printed this way (Hadi, 10 Dec 2026): a translation made from a
    receipt's own text, such as SULANINEN for Sultaninen, is used even though no product is stored under it."""
    return bool(conn.execute("SELECT EXISTS (SELECT 1 FROM products WHERE name IN (?, ?)) OR EXISTS (SELECT 1 FROM shopping_items "
                             "WHERE status IN ('open', 'ticked') AND name COLLATE NOCASE IN (?, ?)) "
                             "OR EXISTS (SELECT 1 FROM aliases WHERE raw_name IN (?, ?)) "
                             "OR EXISTS (SELECT 1 FROM purchases WHERE raw_name COLLATE NOCASE IN (?, ?))", (row["en"], row["de"]) * 4).fetchone()[0])


def links(conn, row) -> dict:
    """What a name reaches, for the Stock translation page: the products it names, directly or as a receipt's text, and
    every way those products were printed on receipts. Shown as stored, so a misreading can be seen and corrected."""
    two = (row["en"], row["de"])
    found = conn.execute("SELECT id, name FROM products WHERE name IN (?, ?) "
                         "UNION SELECT p.id, p.name FROM aliases a JOIN products p ON p.id = a.product_id WHERE a.raw_name IN (?, ?) "
                         "UNION SELECT p.id, p.name FROM purchases u JOIN products p ON p.id = u.product_id WHERE u.raw_name COLLATE NOCASE IN (?, ?) "
                         "ORDER BY 2 COLLATE NOCASE", two * 3).fetchall()
    ids = [r["id"] for r in found]
    marks = ",".join("?" * len(ids))
    # A replaced receipt's lines are history, not how the product is printed; a corrected text shows as corrected.
    printed = [r[0] for r in conn.execute(
        f"SELECT coalesce(f.fixed, t.raw_name) FROM (SELECT raw_name FROM aliases WHERE product_id IN ({marks}) "
        f"UNION SELECT raw_name FROM purchases WHERE product_id IN ({marks}) AND raw_name IS NOT NULL AND trim(raw_name) <> '' "
        f"AND (receipt_id IS NULL OR receipt_id IN (SELECT id FROM receipts WHERE voided_at IS NULL))) t "
        f"LEFT JOIN text_fixes f ON f.raw_name = t.raw_name ORDER BY 1 COLLATE NOCASE", ids * 2)] if ids else []
    seen, unique = set(), []
    for p in printed:
        if p.casefold() not in seen:
            seen.add(p.casefold()); unique.append(p)
    return {"products": [r["name"] for r in found], "printed": unique}


def fix_text(conn, old: str, new: str, at: str) -> int:
    """A receipt text corrected by a person (Hadi, 11 Dec 2026). The receipt lines keep what was read; the corrected
    text becomes a receipt text of the same product, so the next receipt matches either spelling, and the page shows
    the correction. Returns the product, or raises LookupError when the text is no product's, ValueError when the new
    text already belongs to another product."""
    old, new = old.strip(), new.strip()
    shown = conn.execute("SELECT product_id FROM text_fixes WHERE fixed = ? COLLATE NOCASE", (old,)).fetchone()
    row = shown or conn.execute("SELECT product_id FROM aliases WHERE raw_name = ?", (old,)).fetchone() or conn.execute(
        "SELECT product_id FROM purchases WHERE raw_name = ? COLLATE NOCASE AND product_id IS NOT NULL ORDER BY id DESC LIMIT 1", (old,)).fetchone()
    if not row:
        raise LookupError(old)
    pid = row["product_id"]
    other = conn.execute("SELECT product_id FROM aliases WHERE raw_name = ?", (new,)).fetchone()
    if other and other["product_id"] != pid:
        raise ValueError(new)
    with db.tx(conn):
        conn.execute("INSERT INTO aliases (raw_name, product_id) VALUES (?, ?) ON CONFLICT(raw_name) DO NOTHING", (new, pid))
        # Every text that showed as the old one now shows as the new one; the corrected text itself needs no fix.
        reads = [r[0] for r in conn.execute("SELECT raw_name FROM text_fixes WHERE fixed = ? COLLATE NOCASE", (old,))] or [old]
        # A text that exists only because of an earlier correction goes when that correction is corrected again: no
        # receipt line was read that way, so it is not one of the product's receipt texts.
        if shown and old.casefold() != new.casefold() and not conn.execute(
                "SELECT 1 FROM purchases WHERE raw_name = ? COLLATE NOCASE", (old,)).fetchone():
            conn.execute("DELETE FROM aliases WHERE raw_name = ? AND product_id = ?", (old, pid))
        for raw in reads:
            if raw.casefold() == new.casefold():
                conn.execute("DELETE FROM text_fixes WHERE raw_name = ?", (raw,))
            else:
                conn.execute("INSERT INTO text_fixes (raw_name, fixed, product_id, fixed_at) VALUES (?, ?, ?, ?) "
                             "ON CONFLICT(raw_name) DO UPDATE SET fixed = excluded.fixed, fixed_at = excluded.fixed_at", (raw, new, pid, at))
    return pid


def change(conn, row, en: str, de: str, at: str) -> None:
    """A person's correction. If a corrected spelling is the name a product or list item is stored under, that changes
    too, so the row and what it names can't drift apart. An identical row left over from an earlier edit is dropped."""
    with db.tx(conn):
        new = {"en": en, "de": de}
        moved = {row[side]: new[side] for side in LANGUAGES if row[side] != new[side]}
        for old, name in moved.items():
            product = conn.execute("SELECT id FROM products WHERE name = ?", (old,)).fetchone()
            if product and conn.execute("SELECT 1 FROM products WHERE name = ? AND id <> ?", (name, product["id"])).fetchone():
                raise NameTaken
        conn.execute("DELETE FROM names WHERE en = ? AND de = ? AND id <> ?", (en, de, row["id"]))
        conn.execute("UPDATE names SET en = ?, de = ?, source = 'person', model = NULL, updated_at = ? WHERE id = ?", (en, de, at, row["id"]))
        for old, name in moved.items():
            conn.execute("UPDATE products SET name = ? WHERE name = ?", (name, old))
            conn.execute("UPDATE shopping_items SET name = ? WHERE name = ? COLLATE NOCASE AND status IN ('open', 'ticked')", (name, old))


def missing(conn) -> list[str]:
    """Names in use that have no row yet: products and what's on the shopping list."""
    found = conn.execute("SELECT name FROM products UNION SELECT name FROM shopping_items WHERE status IN ('open', 'ticked')")
    return [r["name"] for r in found if not rows_for(conn, r["name"])]


def sides(name: str, found: dict, limit: int = 200) -> tuple[str, str] | None:
    """Which side the original belongs on, kept word for word. None when the AI gave nothing usable.
    Shared with categories.py, which keeps its own words the same way."""
    en, de = str(found.get("en") or "").strip(), str(found.get("de") or "").strip()
    if not en or not de or len(en) > limit or len(de) > limit:
        return None
    same_en, same_de = name.casefold() == en.casefold(), name.casefold() == de.casefold()
    if same_de and not same_en or (same_en == same_de and found.get("language") == "de"):
        de = name
    else:
        en = name
    return en, de


def remember(conn, name: str, found: dict, model: str | None) -> bool:
    """Stores one translation. Code decides which side the original belongs on, and it's kept word for word."""
    if rows_for(conn, name):
        return False
    pair = sides(name, found)
    if not pair:
        return False
    en, de = pair
    conn.execute("INSERT OR IGNORE INTO names (en, de, source, model, updated_at) VALUES (?, ?, 'model', ?, ?)", (en, de, model, db.now()))
    return True


def same(row) -> bool:
    return row["en"].strip().casefold() == row["de"].strip().casefold()


def lookalike(rows: list, row) -> dict | None:
    """A name that is the same in both languages and nearly the same as another saved name with a real translation,
    such as "Zwieblen" beside "Zwiebeln | onions", is likely that name misspelled. Its translation is offered."""
    if not same(row):
        return None
    word = row["de"].strip().casefold()
    best, score = None, 0.8
    for other in rows:
        if other["id"] == row["id"] or same(other):
            continue
        for side in ("de", "en"):
            ratio = difflib.SequenceMatcher(None, word, other[side].strip().casefold()).ratio()
            if ratio > score:
                best, score = other, ratio
    return {"en": best["en"], "de": best["de"], "by": "name"} if best else None


def plain(text: str) -> str:
    return "".join(ch for ch in text.casefold() if ch.isalnum())


def printed_code(text: str) -> bool:
    """A receipt's own short form, such as "ISANA NFB PFINGSTR": the model can only guess what it stands for."""
    letters = [ch for ch in text if ch.isalpha()]
    return len(letters) >= 4 and sum(ch.isupper() for ch in letters) / len(letters) > 0.8


def differs(row, found: dict) -> dict | None:
    """What the AI suggests that is worth a look: not a change of spaces, dots or capitals only, and no new guess at a
    receipt's printed short form. Returns the names to offer, or None."""
    out = {}
    for k in LANGUAGES:
        new = (found.get(k) or "").strip()
        keep = not new or plain(new) == plain(row[k]) or printed_code(row[k]) or cut_short(row[k], new) \
            or (not same(row) and difflib.SequenceMatcher(None, plain(row[k]), plain(new)).ratio() < 0.5)
        out[k] = row[k] if keep else new
    return out if any(out[k] != row[k] for k in LANGUAGES) else None


def cut_short(old: str, new: str) -> bool:
    """A suggestion that drops much of the name or a number in it, such as "Basmati Rice" to "Rice" or "Grinding disc
    K400" to "Grinding disc", loses what the product is: the model shortens names when asked only for fixes."""
    numbers = re.findall(r"\d+", old)
    return len(plain(new)) < 0.6 * len(plain(old)) or any(n not in new for n in numbers)
