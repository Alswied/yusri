# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Family board colours, shared across devices and distinct from appearance themes."""

import json

from . import db

PALETTE = (
    "rose", "sage", "apricot", "honey", "cranberry", "plum", "pearl", "bronze", "moss", "coral", "pink", "sand",
    "mint", "teal", "sky", "denim", "lavender",
)
KEY = "family_board_colors"


def assignments(conn):
    """Allocate distinct defaults around saved choices for active profiles."""
    row = conn.execute("SELECT value FROM settings WHERE key=?", (KEY,)).fetchone()
    saved = json.loads(row["value"]) if row else {}
    ids = [row["id"] for row in conn.execute("SELECT id FROM people WHERE removed_at IS NULL ORDER BY id")]
    result = {}
    reserved = set()
    everyone = saved.get("everyone")
    if everyone not in PALETTE:
        everyone = None
    for pid in ids:
        color = saved.get(str(pid))
        if color in PALETTE and color not in reserved:
            result[pid] = color
            reserved.add(color)
    # Explicit profile choices stay unchanged; the shared color yields to those in legacy data.
    if everyone in reserved:
        everyone = None
    if not everyone:
        # Keep the existing default order for ordinary profiles; reserve a tail color for shared entries.
        everyone = next((color for color in reversed(PALETTE) if color not in reserved), None)
    if everyone:
        reserved.add(everyone)
    available = iter(color for color in PALETTE if color not in reserved)
    return {pid: result[pid] if pid in result else next(available, None) for pid in ids}


def everyone_color(conn):
    """The shared entries' saved color, or a distinct stable fallback."""
    row = conn.execute("SELECT value FROM settings WHERE key=?", (KEY,)).fetchone()
    saved = json.loads(row["value"]) if row else {}
    color = saved.get("everyone")
    assigned = set(assignments(conn).values())
    return color if color in PALETTE and color not in assigned else next((c for c in reversed(PALETTE) if c not in assigned), PALETTE[3])


def choose(conn, pid, color):
    """Call inside the person's look transaction, which serializes concurrent choices."""
    assigned = assignments(conn)
    saved_row = conn.execute("SELECT value FROM settings WHERE key=?", (KEY,)).fetchone()
    saved = json.loads(saved_row["value"]) if saved_row else {}
    if color == everyone_color(conn) or any(other != pid and current == color for other, current in assigned.items()):
        return False
    assigned[pid] = color
    conn.execute(
        "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT (key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
        (KEY, json.dumps({**({"everyone": saved["everyone"]} if saved.get("everyone") in PALETTE else {}),
                          **{str(member): current for member, current in assigned.items() if current}}), db.now()),
    )
    return True


def choose_everyone(conn, color):
    """Save the shared-entry color without changing any profile's color."""
    assigned = assignments(conn)
    if color not in PALETTE or color in assigned.values():
        return False
    row = conn.execute("SELECT value FROM settings WHERE key=?", (KEY,)).fetchone()
    saved = json.loads(row["value"]) if row else {}
    saved["everyone"] = color
    conn.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
                  "ON CONFLICT (key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                  (KEY, json.dumps(saved), db.now()))
    return True
