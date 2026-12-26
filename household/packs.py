# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What one pack of a product holds, and the choice "Sold as: single pieces" (D14).

An empty pack size on a product means "nobody said", and then the newest receipt line or addition answers. A person who
chooses single pieces also leaves it empty, so that choice is kept apart: the product's number stands in the setting
`single_pieces`. It is a setting and no new column on purpose: a column is a new database version, and an iPhone app
that does not know it yet refuses the backup a family takes along from this server.
"""
import json

from . import db

SINGLE = "single_pieces"


def singles(conn) -> set[int]:
    """The products a person said are sold as single pieces."""
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (SINGLE,)).fetchone()
    try:
        return {int(x) for x in json.loads(row["value"])} if row else set()
    except (ValueError, TypeError):
        return set()  # unreadable: as if nobody had chosen


def say_single(conn, pid: int, single: bool) -> None:
    """Keep or forget the choice for one product."""
    now = singles(conn)
    if (pid in now) == single:
        return
    ids = sorted(now | {pid} if single else now - {pid})
    conn.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) ON CONFLICT (key) DO UPDATE SET "
                 "value = excluded.value, updated_at = excluded.updated_at", (SINGLE, json.dumps(ids), db.now()))


def last_pack(conn, product, chosen: set[int] | None = None) -> dict:
    """What's in one pack: what a person set on the product comes first, then the newest receipt line or addition.
    `chosen` is `singles()`, handed in by whoever asks for a whole list."""
    if product["pack_amount"] or product["id"] in (singles(conn) if chosen is None else chosen):
        return {}
    pack = conn.execute("SELECT pack_amount, pack_unit FROM (SELECT id, product_id, pack_amount, pack_unit, 0 AS o FROM "
                        "purchases UNION ALL SELECT id, product_id, pack_amount, pack_unit, 1 FROM additions) "
                        "WHERE product_id = ? AND pack_amount IS NOT NULL ORDER BY o DESC, id DESC LIMIT 1", (product["id"],)).fetchone()
    return dict(pack) if pack else {}


def shown(conn, product) -> dict:
    """The pack size a person sees for this product, or nothing."""
    if product["pack_amount"]:
        return {"pack_amount": product["pack_amount"], "pack_unit": product["pack_unit"]}
    return last_pack(conn, product)


def typed(conn, rid: int, lines: list, was: list) -> None:
    """A pack size a person typed while checking or correcting a receipt is a newer choice than "single pieces" (D14).
    `was` is each line's size before the person touched it, None for a line they added themselves. A size that was only
    read from the paper and left as it was says nothing about how the product is sold."""
    ids = [r["product_id"] for r in conn.execute("SELECT product_id FROM purchases WHERE receipt_id = ? ORDER BY id", (rid,))]
    for pid, line, before in zip(ids, lines, was, strict=True):
        if line.pack_amount and (line.pack_amount, line.pack_unit) != before:
            say_single(conn, pid, False)
