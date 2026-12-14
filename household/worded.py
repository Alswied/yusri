# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reminders Yusri writes itself, worded for whoever reads them.

A bin reminder ("Put out the organic bin") or a check-up reminder ("Book U9 for Selim") is saved as a task in the
language of whoever's phone made it, so two phones in two languages don't rewrite it in turns. Shown, it is worded
again from what it stands for, in the reader's language: Home, the calendar and search all speak one language.
"""

from datetime import date

from . import kids, waste
from .details import LANGS, slot


def in_language(conn, tasks: list[dict], language: str | None) -> list[dict]:
    """The same task rows, with Yusri's own reminders worded in `language` (en or de). Other tasks are left as typed."""
    if language not in LANGS or not tasks:
        return tasks
    ids = [t["id"] for t in tasks]
    marks = ",".join("?" * len(ids))
    bins: dict[int, tuple[str, list[str]]] = {}
    for r in conn.execute(f"SELECT task_id, day, bin FROM waste_pickups WHERE removed_at IS NULL AND task_id IN ({marks})", ids):
        bins.setdefault(r["task_id"], (r["day"], []))[1].append(r["bin"])
    checks: dict[int, tuple[str, list[dict]]] = {}
    for r in conn.execute(f"SELECT c.task_id, c.kind, c.name_de, c.name_en, p.nickname AS child FROM child_checks c JOIN people p ON p.id = c.person_id "
                          f"WHERE c.removed_at IS NULL AND c.task_id IN ({marks}) ORDER BY c.id", ids):
        checks.setdefault(r["task_id"], (r["child"], []))[1].append(dict(r))
    if bins:
        settings = waste.settings(conn)
        names = {b["key"]: b["name_" + slot(language)] for b in settings["bins"]}
        order = [b["key"] for b in settings["bins"]]
    for t in tasks:
        if t["id"] in bins:
            day, keys = bins[t["id"]]
            keys = sorted(set(keys), key=lambda k: order.index(k) if k in order else 99)
            t["title"] = waste.task_title([names.get(k, k) for k in keys], date.fromisoformat(day), language)
        elif t["id"] in checks:
            child, items = checks[t["id"]]
            t["title"] = kids.task_title(items, child, language)
    return tasks
