# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sync with the server as the only truth (MS1), for the phones.

The rule, in one sentence: **the server decides — a change a phone sends is taken only when nobody else
changed that row first, and otherwise it is refused and the server's own version goes back to the phone.**

Nothing else is weighed: not which clock is later, not which device is bigger. A phone says what it last saw
of a row (`base`, the row's `changed_at` as the phone had it). If the server's row still says that, the phone's
change is the next one and is taken. If it says anything else, somebody else got there first and the phone's
change is refused with a reason it can show the person. Rows that only ever add (stock events, ticks done)
never collide: a new row has nothing to disagree with, and changing or deleting one is refused by the
database's own append-only guard.

`changed_at` is always the server's own stamp (`db.now()`), never a phone's, so a phone with a wrong clock
cannot make its change look newer. `changed_by` is the device that sent it.

What a phone receives is `db.may_see`'s answer and nothing wider: the whole family's shared rows, its own
person's, the rows naming them, and the people an admin let that account see. Money never reaches a child.
"""

import sqlite3

from . import db, pin
from .details import exponent_of, home_currency

# The one sentence the phones are proved against. If this changes, every phone's behaviour changes with it.
RULE = ("The server decides: a change a phone sends is taken only when nobody else changed that row first, and "
        "otherwise it is refused and the server's own version goes back to the phone.")

# The tables sync carries, and the tables it must never carry, with the reason. Every table in the database is
# in one list or the other (tests/test_sync.py fails on a new table in neither), so a table added later cannot
# quietly start or stop syncing. Only these twelve carry migration 66's three columns (Hadi, 11 December 2026):
# the rest would hold columns no code reads, and `market_products` alone would add 30 MB to the file and to
# every backup. A table added here later needs those columns, which is a new migration — the normal way.
SYNC_TABLES = ("child_checks", "events", "products", "receipts", "reward_redemptions", "rewards",
               "routine_ticks", "routines", "shopping_items", "stock_events", "task_completions", "tasks")

NEVER_SYNC = {
    "sessions": "sign-in tokens", "trusted_devices": "sign-in tokens", "calendar_feeds": "a feed's secret address",
    "push_subscriptions": "a browser's own push address", "push_sent": "what was already rung on this computer",
    "settings": "this computer's own settings, the AI model among them", "drafts": "waiting for a person here",
    "extractions": "what the model read, kept for measuring", "requests": "the AI log",
    "model_tests": "a model's score on this computer", "done_ops": "work this computer has finished",
    "imported_rows": "an import's own bookkeeping", "import_sources": "an import's own bookkeeping",
    "market_imports": "market files the family brings to this computer", "market_matches": "market bookkeeping",
    "market_prices": "market data, brought as files", "market_products": "market data, brought as files",
    "market_undo": "undo for a market import", "photos": "pictures, too big for a sync batch",
    "photo_albums": "pictures, too big for a sync batch", "photo_album_items": "pictures, too big for a sync batch",
    "routine_custom_icons": "pictures, too big for a sync batch", "insights_dismissed": "noticed on this computer",
    "waste_icon_occurrences": "a read calendar's own bookkeeping",
    # Not yet carried: each needs its own owner rule, and a wrong one would widen who sees what. MS2's work.
    "purchases": "a receipt's lines — with receipts, in a later group", "additions": "stock added by hand, later",
    "additions_voided": "with additions, later", "contracts": "money and papers, later",
    "contract_prices": "with contracts, later", "reminder_actions": "later", "lot_dates": "later",
    "task_undos": "with task completions, later", "waste_pickups": "later", "family_routines": "later",
    "child_check_log": "with child checks, later", "categories": "later", "names": "later",
    "aliases": "later", "text_fixes": "later", "people": "an account itself is an admin's to make, never a sync's",
    "sync_ops": "the log itself", "sync_devices": "the log itself",
}

# A row that only ever adds: changing or deleting one is refused here as well as by the database's own guard,
# so a phone is told why instead of meeting a bare database error.
APPEND_ONLY = ("stock_events", "task_completions")

# A table belongs to a page, and a page has levels a parent set (pin.LEVELS): (page, to receive, to write).
# Sync must not be a way round them — otherwise a child whose parent set the shopping list to "see" could add to
# it from a phone, and sync would have widened what the app allows. The same levels hold for a grown-up who is
# not an admin, exactly as pin.member_may applies them to the routes.
PAGE_OF = {
    "shopping_items": ("shopping", "see", "add"),
    "tasks": ("calendar", "see", "add"),
    "task_completions": ("calendar", "see", "tick"),
    "events": ("calendar", "see", "add"),
    "routines": ("routines", "see", "all"),
    "routine_ticks": ("routines", "see", "tick"),
    "rewards": ("routines", "see", "all"),
    "reward_redemptions": ("routines", "see", "all"),
    "products": ("products", "see", "change"),
    "stock_events": ("stock", "see", "change"),
}

# Money and the Children pages: a child never reaches them through a route (pin.CHILD_NEVER), and never through
# sync either.
NEVER_FOR_A_CHILD = ("receipts", "child_checks")

# The server never takes these from a phone: the local key stays the server's, and the stamp is the server's own.
NEVER_FROM_PHONE = ("id", "changed_at")


def _columns(conn, table: str) -> set[str]:
    return {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}


def visible(conn, table: str, me: dict | None) -> tuple[str, tuple]:
    """The SQL that keeps a phone to the rows its signed-in person may see. Built from `db.may_see`, the one
    place that decides it, so an admin changing the access card changes what the next sync carries. Shared rows
    (nobody named) belong to the whole home and always travel; a table that can name several people
    (`for_ids`) is matched there too, exactly as `db.for_person` does for the pages.

    An admin is never limited (Hadi, 10 Dec 2026, the same rule `pin.viewing` keeps): with no list stored an
    admin would otherwise be held to a grown-up's starting rule, their own and the children's, and another
    grown-up's plans would never reach the admin's phone."""
    if not me or me["role"] == "admin":  # a home with no PINs, or an admin: nobody to hold back
        return "", ()
    allowed = sorted(db.may_see(conn, me["id"]))
    cols = _columns(conn, table)
    if "person_id" not in cols:
        return "", ()  # shared by nature: it belongs to the whole home
    marks = ", ".join("?" for _ in allowed)
    clause = ["person_id IS NULL", f"person_id IN ({marks})"]
    args: list = list(allowed)
    if "for_ids" in cols:
        clause[0] = "(person_id IS NULL AND for_ids IS NULL)"
        for one in allowed:
            clause.append("instr(COALESCE(for_ids, ''), ',' || ? || ',') > 0")
            args.append(one)
    return " AND (" + " OR ".join(clause) + ")", tuple(args)


def tables_for(me: dict | None) -> tuple[str, ...]:
    """Which tables this phone's person syncs at all: a child never gets money or the Children pages, and
    nobody but an admin gets a page their own account may not see. An admin is never limited."""
    if not me or me["role"] == "admin":
        return SYNC_TABLES
    out = []
    for table in SYNC_TABLES:
        if me["child"] and table in NEVER_FOR_A_CHILD:
            continue
        page = PAGE_OF.get(table)
        if page and not pin.reaches(me["may"], page[0], page[1]):
            continue
        out.append(table)
    return tuple(out)


def may_write(me: dict | None, table: str) -> bool:
    """Whether this account may change this table at all, by the level its own page carries."""
    if not me or me["role"] == "admin":
        return True
    page = PAGE_OF.get(table)
    return not page or pin.reaches(me["may"], page[0], page[2])


def erased(conn, row_uuid: str) -> bool:
    """Whether this row was deleted here. The log is append-only, so a delete's line stays for good and a
    device that was away cannot offer its old copy back: an erased child stays erased."""
    return conn.execute("SELECT 1 FROM sync_ops WHERE row_uuid = ? AND kind = 'delete' LIMIT 1",
                        (row_uuid,)).fetchone() is not None


def name_new_rows(conn, device: str = "server") -> int:
    """Give every row written here without a name one, and write its line in the log, so a task made on the web
    reaches the phones. Runs inside the caller's transaction at the start of a sync.

    The two append-only tables cannot be updated while their guard stands, so it is lifted and put back from its
    own SQL — the same move `erase.py` makes, and the only other place that makes it. Only the three sync columns
    are written; every other column is untouched, which is what the guard is there to protect.

    The log line says `insert`, because this is the row's first appearance to a phone, which is why the update
    triggers ask that the row already had a name (migration 67)."""
    stamp, named = db.now(), 0
    guards = {r["name"]: r["sql"] for r in conn.execute(
        "SELECT name, sql FROM sqlite_master WHERE type = 'trigger' AND name IN ('events_keep_u', 'completions_keep_u')")}
    for name in guards:
        conn.execute(f"DROP TRIGGER {name}")
    try:
        for table in SYNC_TABLES:
            for row in conn.execute(f"SELECT rowid AS rid FROM {table} WHERE uuid IS NULL").fetchall():
                row_uuid = db.new_uuid()
                conn.execute(f"UPDATE {table} SET uuid = ?, changed_at = COALESCE(changed_at, ?), "
                             f"changed_by = COALESCE(changed_by, ?) WHERE rowid = ?", (row_uuid, stamp, device, row["rid"]))
                conn.execute("INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at) "
                             "VALUES (?, ?, 'insert', ?, ?, ?)", (table, row_uuid, stamp, device, stamp))
                named += 1
    finally:
        for sql in guards.values():
            conn.execute(sql)
    return named


def changes_for(conn, me: dict | None, since: int, limit: int = 2000) -> dict:
    """What this phone has not seen: the newest line per row after `since`, with the row as it stands now. A
    device back after a month asks from the watermark it has, not from a date, and is sent each row once rather
    than every change it missed.

    A row this account may not see is left out altogether — not reported as gone, which would tell the phone a
    row exists and name it. The cost is written down: when an admin narrows what an account reaches, the rows
    that fall out stay on that phone until it syncs from 0 again."""
    allowed = tables_for(me)
    if not allowed:
        return {"changes": [], "seen_op": since, "more": False}
    marks = ", ".join("?" for _ in allowed)
    lines = conn.execute(
        f"SELECT MAX(id) AS id, table_name, row_uuid FROM sync_ops WHERE id > ? AND table_name IN ({marks}) "
        f"GROUP BY table_name, row_uuid ORDER BY id LIMIT ?", (since, *allowed, limit)).fetchall()
    out, watermark = [], since
    for line in lines:
        watermark = max(watermark, line["id"])
        table = line["table_name"]
        where, args = visible(conn, table, me)
        row = conn.execute(f"SELECT * FROM {table} WHERE uuid = ?{where}", (line["row_uuid"], *args)).fetchone()
        if row is not None:
            fields = {k: row[k] for k in row.keys() if k != "id"}
            out.append({"table": table, "uuid": line["row_uuid"], "kind": "row",
                        "changed_at": row["changed_at"], "row": fields})
        elif conn.execute(f"SELECT 1 FROM {table} WHERE uuid = ?", (line["row_uuid"],)).fetchone() is None:
            out.append({"table": table, "uuid": line["row_uuid"], "kind": "delete"})
    more = conn.execute(f"SELECT COUNT(*) FROM (SELECT 1 FROM sync_ops WHERE id > ? AND table_name IN ({marks}) "
                        f"GROUP BY table_name, row_uuid)", (watermark, *allowed)).fetchone()[0]
    return {"changes": out, "seen_op": watermark, "more": bool(more)}


def _refuse(op, why: str) -> dict:
    return {"uuid": op.get("uuid"), "table": op.get("table"), "status": "refused", "why": why}


def apply_ops(conn, ops: list[dict], device: str, me: dict | None) -> list[dict]:
    """Take each operation or refuse it, in the order the phone sent them. Called inside one `db.tx`; each
    operation also gets a savepoint of its own, so a row the database itself will not have (a column it needs
    left out, a link to something gone) is refused with a reason rather than bringing the batch down. A refusal
    is this sync's answer, and the phone shows it to the person — it is never swallowed."""
    allowed = set(tables_for(me))
    stamp = db.now()
    results = []
    for op in ops:
        table, row_uuid, kind = op.get("table"), op.get("uuid"), op.get("kind")
        if table not in allowed:
            results.append(_refuse(op, "not_synced" if table not in SYNC_TABLES else "not_for_you"))
            continue
        if kind not in ("insert", "update", "delete") or not row_uuid:
            results.append(_refuse(op, "unreadable"))
            continue
        if not may_write(me, table):
            results.append(_refuse(op, "not_allowed"))
            continue
        if kind != "insert" and table in APPEND_ONLY:
            results.append(_refuse(op, "append_only"))
            continue
        if erased(conn, row_uuid):
            results.append(_refuse(op, "erased"))
            continue
        try:
            with db.tx(conn):
                results.append(_one(conn, table, row_uuid, kind, op, device, stamp, me))
        except sqlite3.IntegrityError:
            results.append(_refuse(op, "refused_by_the_database"))
    return results


def _one(conn, table, row_uuid, kind, op, device, stamp, me) -> dict:
    where, args = visible(conn, table, me)
    here = conn.execute(f"SELECT * FROM {table} WHERE uuid = ?", (row_uuid,)).fetchone()
    if here is not None and conn.execute(f"SELECT 1 FROM {table} WHERE uuid = ?{where}", (row_uuid, *args)).fetchone() is None:
        return _refuse(op, "not_yours")
    if kind == "insert":
        if here is not None:
            return _refuse(op, "already_here")
        return _write(conn, table, row_uuid, op, device, stamp, me, insert=True)
    if here is None:
        return _refuse(op, "gone")
    if (op.get("base") or None) != (here["changed_at"] or None):
        return _refuse(op, "changed_here")
    if kind == "delete":
        conn.execute(f"DELETE FROM {table} WHERE uuid = ?", (row_uuid,))
        return {"uuid": row_uuid, "table": table, "status": "taken", "kind": "delete"}
    return _write(conn, table, row_uuid, op, device, stamp, me, insert=False)


def _fields(conn, table: str, op: dict) -> tuple[dict, str | None]:
    """The columns of a phone's row the server will write: the table's real columns, never the local key and
    never the stamp. An unknown name is refused rather than ignored, so a phone is never told its change was
    taken when part of it was dropped."""
    wanted = op.get("row")
    if not isinstance(wanted, dict):
        return {}, "unreadable"
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    for key in wanted:
        if key in NEVER_FROM_PHONE or key not in cols:
            return {}, "unknown_field"
    return {k: v for k, v in wanted.items() if k not in ("uuid", "changed_by")}, None


def _may_own(conn, fields: dict, me: dict | None) -> bool:
    """A phone may only write a row it would be allowed to read back: it cannot park a row on somebody it may
    not see, and a child cannot write one for anybody but itself."""
    if not me or me["role"] == "admin":
        return True
    person = fields.get("person_id")
    allowed = db.may_see(conn, me["id"])
    if me["child"] and person is not None and int(person) != me["id"]:
        return False
    if person is not None and int(person) not in allowed:
        return False
    named = {int(p) for p in str(fields.get("for_ids") or "").strip(",").split(",") if p.strip().isdigit()}
    return not (named - allowed)


def _write(conn, table, row_uuid, op, device, stamp, me, insert: bool) -> dict:
    fields, bad = _fields(conn, table, op)
    if bad:
        return _refuse(op, bad)
    if not _may_own(conn, fields, me):
        return _refuse(op, "not_yours")
    fields |= {"changed_at": stamp, "changed_by": device}
    if insert:
        fields |= {"uuid": row_uuid}
        names, marks = ", ".join(fields), ", ".join("?" for _ in fields)
        conn.execute(f"INSERT INTO {table} ({names}) VALUES ({marks})", tuple(fields.values()))
    else:
        sets = ", ".join(f"{k} = ?" for k in fields)
        conn.execute(f"UPDATE {table} SET {sets} WHERE uuid = ?", (*fields.values(), row_uuid))
    return {"uuid": row_uuid, "table": table, "status": "taken",
            "kind": "insert" if insert else "update", "changed_at": stamp}


def remember(conn, device: str, person_id: int | None, seen_op: int) -> None:
    """What this phone has seen, for the record. The watermark a phone sends is still the one that counts: a
    phone that lost its own copy says so by asking from 0, and gets everything again."""
    conn.execute("INSERT INTO sync_devices (device, person_id, seen_op, last_sync) VALUES (?, ?, ?, ?) "
                 "ON CONFLICT(device) DO UPDATE SET person_id = excluded.person_id, "
                 "seen_op = MAX(seen_op, excluded.seen_op), last_sync = excluded.last_sync",
                 (device, person_id, seen_op, db.now()))


def run(conn, device: str, since: int, ops: list[dict], me: dict | None) -> dict:
    """One sync: name what the web wrote, take or refuse each operation, then answer with what this phone has
    not seen. All of it inside one transaction (`db.tx`), so a sync that fails halfway leaves nothing."""
    with db.tx(conn):
        name_new_rows(conn, "server")
        results = apply_ops(conn, ops, device, me)
        answer = changes_for(conn, me, since)
        remember(conn, device, me["id"] if me else None, answer["seen_op"])
    code = home_currency(conn)
    return {"device": device, "results": results, **answer, "currency": code, "exponent": exponent_of(code),
            "taken": sum(r["status"] == "taken" for r in results),
            "refused": sum(r["status"] == "refused" for r in results)}
