# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Moving Yusri to another computer (I3): what a home holds, in counts that can be compared, and whether a file is a
Yusri backup that can start a new home. The old computer is marked when its moving backup is made, so on its next start
it says the family moved, and there are never two live copies by mistake."""

import pathlib
import re
import sqlite3

from . import db

# What a move must carry over, by name and table. Every row counts, so two copies of the same home match exactly.
COUNTS = [("people", "people"), ("products", "products"), ("receipts", "receipts"), ("tasks", "tasks"),
          ("routine_ticks", "routine_ticks"), ("children_lines", "child_checks"), ("bin_dates", "waste_pickups")]


# A home that moved away is read only (FN-12, Hadi's plan, decision 4): what is changed here would never reach the
# new computer, and two homes drifting apart is worse than a refusal. Every change is refused with `moved_away`,
# except these: signing in and out, here and from afar, a PIN, forgetting a trusted device and stopping reminders (this
# computer still shows everything to a phone that was lost), the view choices that follow a person on this device, Ask (it answers; saving
# what it offers is a separate route, refused like the rest), another backup, and undoing the move, which an admin
# alone may do (`pin.ADMIN`). A restore keeps its own refusal. /api/sync answers, and refuses each change it is sent (household/routes/sync.py).
WHILE_MOVED = [(methods, re.compile(path)) for methods, path in (
    ({"POST", "DELETE"}, r"/api/session"),
    ({"POST"}, r"/api/session/elsewhere|/api/people/\d+/sign-out|/api/push/unsubscribe"),
    ({"PUT"}, r"/api/people/\d+/pin"),
    ({"DELETE"}, r"/api/device/trust"),
    ({"PUT"}, r"/api/people/\d+/(look|prefs)"),
    ({"POST"}, r"/api/ask(/line)?"),
    ({"POST"}, r"/api/backup"),
    ({"POST"}, r"/api/move/(out|stay)"),
    ({"POST"}, r"/api/sync"),
    ({"POST"}, r"/api/restore"),  # refused anyway while the home has data (home_not_empty): that reason is the clearer one
)]


def refused_after_move(method: str, path: str) -> bool:
    """Whether a request changes something a moved home must keep as it is."""
    if method in ("GET", "HEAD", "OPTIONS") or not path.startswith("/api/"):
        return False
    return not any(method in methods and pattern.fullmatch(path) for methods, pattern in WHILE_MOVED)


def moved_out(conn) -> bool:
    return conn.execute("SELECT 1 FROM settings WHERE key = 'moved_out_at'").fetchone() is not None


class NotABackup(ValueError):
    """The reason, as the page shows it: not_a_backup, backup_newer or home_not_empty, and for a backup locked with a
    password (backup_box) backup_locked or backup_password."""


def counts(conn) -> dict:
    out = {}
    for name, table in COUNTS:
        try:
            out[name] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        except sqlite3.Error:
            out[name] = None
    return out


def counts_of(path: pathlib.Path) -> dict:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return counts(conn)
    finally:
        conn.close()


SQLITE_HEADER = b"SQLite format 3\x00"  # every SQLite file starts with this, so a wrong file is known at once


def check_backup(path: pathlib.Path) -> int:
    """The backup's version, or NotABackup. Only a whole, readable Yusri database from this version or an older one."""
    with path.open("rb") as start:
        # Sixteen bytes, not the whole file. read_bytes() here pulled the entire backup into memory first: measured
        # on 9 December 2026, a 300 MB file grew the process by 300 MB, and a backup may be 4 GB, which neither the
        # 8 GB server nor a 16 GB laptop with Yusri already running can spare.
        if start.read(len(SQLITE_HEADER)) != SQLITE_HEADER:
            raise NotABackup("not_a_backup")
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        healthy = conn.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    except sqlite3.Error as exc:
        raise NotABackup("not_a_backup") from exc
    finally:
        conn.close()
    if not healthy or version < 1 or not {"people", "settings", "receipts"} <= tables:
        raise NotABackup("not_a_backup")
    if version > len(db.MIGRATIONS):
        raise NotABackup("backup_newer")  # made by a newer Yusri: update this one first
    return version


def is_empty(conn) -> bool:
    """A new home: nobody added yet. Only then may a backup replace it, so nothing the family typed is lost."""
    return conn.execute("SELECT COUNT(*) FROM people").fetchone()[0] == 0
