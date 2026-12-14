# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Delete a child completely: their profile and everything that is theirs alone goes for good. What the child shares
with others stays without them, and household records they touched (receipts, stock, the list) stay without their
name, so stock and spending stay right. Backups made before keep what they hold until they are replaced.

The append-only logs (stock, additions, task ticks, the child's done dates) refuse every change by trigger. Only here,
inside the one transaction, those triggers are dropped and put back exactly as they were (their own SQL), so a failure
leaves the database as it was, triggers included."""

import json

# The logs this needs to change, and the triggers that keep them append-only.
KEEP_TRIGGERS = ("events_keep_u", "events_keep_d", "additions_keep_u", "additions_keep_d",
                 "completions_keep_u", "completions_keep_d", "child_log_keep_u", "child_log_keep_d")

# Household records the child touched: kept, without the child's name.
UNNAME = (("drafts", "person_id"), ("receipts", "person_id"), ("receipts", "voided_by"), ("stock_events", "person_id"),
          ("additions", "person_id"), ("additions_voided", "person_id"), ("reminder_actions", "person_id"),
          ("shopping_items", "added_by"), ("lot_dates", "person_id"), ("market_imports", "person_id"),
          ("market_matches", "person_id"), ("market_products", "fixed_by"), ("task_completions", "person_id"), ("task_undos", "person_id"),
          ("routine_ticks", "person_id"), ("events", "created_by"), ("tasks", "created_by"), ("routines", "created_by"),
          ("calendar_feeds", "created_by"), ("import_sources", "person_id"),
          ("contracts", "person_id"), ("contracts", "created_by"),
          ("rewards", "created_by"), ("reward_redemptions", "by_person"))  # a child's contracts and warranties stay, for the whole family

# A child's papers (ID card, passport) go with the child; erase_child deletes them before unnaming contracts.
PAPERS = "DELETE FROM contracts WHERE kind = 'paper' AND person_id = ?"

# The child's own things: deleted.
OWN = (("requests", "person_id"), ("insights_dismissed", "person_id"), ("push_subscriptions", "person_id"),
       ("sessions", "person_id"), ("trusted_devices", "by_person"), ("calendar_feeds", "person_id"))


def _ids(text: str | None) -> list[int]:
    return [int(x) for x in (text or "").split(",") if x]


def _whose(conn, table: str, pid: int) -> list[int]:
    """Rows only for this child are deleted (their ids returned). Rows for the child and others lose the child: one
    left goes back to person_id, several stay as ",a,b," (as in migration 37)."""
    gone = [r["id"] for r in conn.execute(f"SELECT id FROM {table} WHERE person_id = ? AND for_ids IS NULL", (pid,))]
    for r in conn.execute(f"SELECT id, for_ids FROM {table} WHERE for_ids LIKE ?", (f"%,{pid},%",)).fetchall():
        rest = [i for i in _ids(r["for_ids"]) if i != pid]
        if not rest:
            gone.append(r["id"])
        elif len(rest) == 1:
            conn.execute(f"UPDATE {table} SET person_id = ?, for_ids = NULL WHERE id = ?", (rest[0], r["id"]))
        else:
            conn.execute(f"UPDATE {table} SET for_ids = ? WHERE id = ?", ("," + ",".join(map(str, rest)) + ",", r["id"]))
    return gone


def _many(ids: list[int]) -> str:
    return ",".join("?" * len(ids))


def preview(conn, pid: int) -> dict:
    """What deleting would remove, counted, for the confirm screen."""
    one = lambda sql, *a: conn.execute(sql, a).fetchone()[0]  # noqa: E731
    only = lambda t: one(f"SELECT COUNT(*) FROM {t} WHERE (person_id = ? AND for_ids IS NULL) OR for_ids = ?", pid, f",{pid},")  # noqa: E731
    shared = lambda t: one(f"SELECT COUNT(*) FROM {t} WHERE for_ids LIKE ? AND for_ids <> ?", f"%,{pid},%", f",{pid},")  # noqa: E731
    return {"checks": one("SELECT COUNT(*) FROM child_checks WHERE person_id = ?", pid),
            "done": one("SELECT COUNT(*) FROM child_check_log l JOIN child_checks c ON c.id = l.check_id WHERE c.person_id = ?", pid),
            "tasks": only("tasks"), "events": only("events"), "routines": only("routines"),
            "shared": shared("tasks") + shared("events") + shared("routines"),
            "asked": one("SELECT COUNT(*) FROM requests WHERE person_id = ?", pid),
            "papers": one("SELECT COUNT(*) FROM contracts WHERE kind = 'paper' AND person_id = ? AND removed_at IS NULL", pid),
            "rewards": one("SELECT COUNT(*) FROM rewards WHERE person_id = ?", pid),
            "redemptions": one("SELECT COUNT(*) FROM reward_redemptions WHERE person_id = ?", pid)}


def erase_child(conn, pid: int) -> None:
    """Inside db.tx: all of it or none of it."""
    kept = {r["name"]: r["sql"] for r in conn.execute(
        f"SELECT name, sql FROM sqlite_master WHERE type = 'trigger' AND name IN ({_many(KEEP_TRIGGERS)})", KEEP_TRIGGERS)}
    for name in kept:
        conn.execute(f"DROP TRIGGER {name}")

    # Rewards and snapshotted awards follow the child, including awards on reassigned routines.
    conn.execute("DELETE FROM reward_redemptions WHERE person_id = ? OR reward_id IN (SELECT id FROM rewards WHERE person_id = ?)", (pid, pid))
    conn.execute("DELETE FROM rewards WHERE person_id = ?", (pid,))
    conn.execute("UPDATE routine_ticks SET earned_person_id = NULL, earned_stars = 0, earned_name = NULL WHERE earned_person_id = ?", (pid,))

    # Tasks, events and routines for the child alone, with what hangs on them.
    events = _whose(conn, "events", pid)
    tasks = _whose(conn, "tasks", pid)
    tasks += [r["task_id"] for r in conn.execute("SELECT task_id FROM child_checks WHERE person_id = ? AND task_id IS NOT NULL", (pid,))
              if r["task_id"] not in tasks]
    routines = _whose(conn, "routines", pid)
    if events:
        conn.execute(f"DELETE FROM imported_rows WHERE event_id IN ({_many(events)})", events)
        conn.execute(f"DELETE FROM events WHERE id IN ({_many(events)})", events)
    if tasks:
        conn.execute(f"DELETE FROM imported_rows WHERE task_id IN ({_many(tasks)})", tasks)
        conn.execute(f"UPDATE waste_pickups SET task_id = NULL WHERE task_id IN ({_many(tasks)})", tasks)
        conn.execute(f"UPDATE child_checks SET task_id = NULL WHERE task_id IN ({_many(tasks)})", tasks)
        conn.execute(f"DELETE FROM task_undos WHERE completion_id IN (SELECT id FROM task_completions WHERE task_id IN ({_many(tasks)}))", tasks)
        conn.execute(f"DELETE FROM task_completions WHERE task_id IN ({_many(tasks)})", tasks)
        conn.execute(f"UPDATE events SET task_id = NULL WHERE task_id IN ({_many(tasks)})", tasks)
        conn.execute(f"DELETE FROM tasks WHERE id IN ({_many(tasks)})", tasks)
    if routines:
        conn.execute(f"DELETE FROM imported_rows WHERE routine_id IN ({_many(routines)})", routines)
        conn.execute(f"DELETE FROM routine_ticks WHERE routine_id IN ({_many(routines)})", routines)
        conn.execute(f"DELETE FROM routines WHERE id IN ({_many(routines)})", routines)

    # Imported plans for the child and others lose the child, as entries do.
    for r in conn.execute("SELECT id, for_ids FROM import_sources WHERE for_ids LIKE ?", (f"%,{pid},%",)).fetchall():
        rest = [i for i in _ids(r["for_ids"]) if i != pid]
        conn.execute("UPDATE import_sources SET person_id = ?, for_ids = ? WHERE id = ?",
                     (rest[0] if len(rest) == 1 else None, "," + ",".join(map(str, rest)) + "," if len(rest) > 1 else None, r["id"]))

    # The check-up, dentist and vaccination lines and their done dates.
    conn.execute("DELETE FROM child_check_log WHERE check_id IN (SELECT id FROM child_checks WHERE person_id = ?)", (pid,))
    conn.execute("DELETE FROM child_check_log WHERE person_id = ?", (pid,))
    conn.execute("DELETE FROM child_checks WHERE person_id = ?", (pid,))

    conn.execute(PAPERS, (pid,))
    for table, column in OWN:
        conn.execute(f"DELETE FROM {table} WHERE {column} = ?", (pid,))
    for table, column in UNNAME:
        conn.execute(f"UPDATE {table} SET {column} = NULL WHERE {column} = ?", (pid,))
    _drop_from_settings(conn, pid)
    conn.execute("DELETE FROM people WHERE id = ?", (pid,))

    for sql in kept.values():
        conn.execute(sql)


def erase_line(conn, iid: int) -> None:
    """A removed line of a child's list, for good: the line and its done dates. Its reminder was already closed when
    the line was removed, and stays in the task history. Inside db.tx; the done-date log's triggers come back as they were."""
    names = ("child_log_keep_u", "child_log_keep_d")
    kept = {r["name"]: r["sql"] for r in conn.execute(
        f"SELECT name, sql FROM sqlite_master WHERE type = 'trigger' AND name IN ({_many(names)})", names)}
    for name in kept:
        conn.execute(f"DROP TRIGGER {name}")
    conn.execute("DELETE FROM child_check_log WHERE check_id = ?", (iid,))
    conn.execute("DELETE FROM child_checks WHERE id = ? AND removed_at IS NOT NULL", (iid,))
    for sql in kept.values():
        conn.execute(sql)


def _drop_from_settings(conn, pid: int) -> None:
    """The bin reminders' people, kept in the settings as JSON."""
    row = conn.execute("SELECT value FROM settings WHERE key = 'waste'").fetchone()
    if not row:
        return
    try:
        s = json.loads(row["value"])
    except ValueError:
        return
    if s.get("person_id") == pid or pid in (s.get("person_ids") or []):
        s["person_ids"] = [i for i in s.get("person_ids") or [] if i != pid]
        s["person_id"] = None if s.get("person_id") == pid else s.get("person_id")
        conn.execute("UPDATE settings SET value = ? WHERE key = 'waste'", (json.dumps(s),))
