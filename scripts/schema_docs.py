# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Writes docs/dev/SCHEMA.md from the database itself: every table with its columns, types, primary keys, foreign keys,
defaults and checks, the indexes, the views and the triggers, and an entity diagram per area. It builds a fresh
database from household/db.py MIGRATIONS in a temporary folder and reads that, so the page can never drift from the
real schema. tests/test_schema_docs.py fails when the page is behind. Run from the repo root:

    .venv/bin/python scripts/schema_docs.py
"""

import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from household import db  # noqa: E402

PAGE = ROOT / "docs" / "dev" / "SCHEMA.md"
MARK = "<!-- generated: scripts/schema_docs.py writes everything below; don't edit it by hand -->"

# Which area each table belongs to, in the order the page shows them. A table named by no pattern lands in "The rest",
# and the test fails if that group grows past what is listed here, so a new table gets a home on purpose.
AREAS = [
    ("People and sign-in", ["people", "sessions", "trusted_devices", "push_subscriptions", "push_sent", "aliases"]),
    ("Receipts, products and stock", ["receipts", "purchases", "additions", "additions_voided", "products", "categories",
                                      "names", "text_fixes", "stock_events", "lot_dates", "shopping_items", "extractions", "drafts",
                                      "done_ops", "model_tests"]),
    ("Calendar, tasks and routines", ["tasks", "task_completions", "task_undos", "events", "calendar_feeds",
                                      "reminder_actions", "routines", "routine_ticks", "routine_custom_icons",
                                      "family_routines", "rewards", "reward_redemptions"]),
    ("Children, bins and papers", ["child_checks", "child_check_log", "waste_pickups", "waste_icon_occurrences",
                                   "contracts", "contract_prices"]),
    ("Market data and imports", ["market_products", "market_prices", "market_imports", "market_matches", "market_undo",
                                 "import_sources", "imported_rows"]),
    ("Photos", ["photos", "photo_albums", "photo_album_items"]),
    ("Settings, insights and Ask", ["settings", "insights_dismissed", "requests"]),
    ("Sync with the phones", ["sync_ops", "sync_devices"]),
]


def fresh():
    """A database at the newest schema, in a folder thrown away afterwards."""
    folder = tempfile.TemporaryDirectory()
    path = pathlib.Path(folder.name) / "schema.db"
    db.create(path)
    return folder, db.connect(path)


def tables(conn) -> list[str]:
    return [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]


def columns(conn, table: str) -> list[dict]:
    """Every column, with what makes it special: the primary key, what it points at, its default and its check."""
    keys = {r["from"]: f"{r['table']}.{r['to']}" for r in conn.execute(f"PRAGMA foreign_key_list('{table}')")}
    sql = conn.execute("SELECT sql FROM sqlite_master WHERE name = ?", (table,)).fetchone()[0]
    out = []
    for c in conn.execute(f"PRAGMA table_info('{table}')"):
        marks = []
        if c["pk"]:
            marks.append("primary key")
        if c["name"] in keys:
            marks.append(f"→ {keys[c['name']]}")
        if c["notnull"] and not c["pk"]:
            marks.append("required")
        if c["dflt_value"] is not None:
            marks.append(f"default {c['dflt_value']}")
        if check := one_check(sql, c["name"]):
            marks.append(f"only {check}")
        out.append({"name": c["name"], "type": c["type"] or "ANY", "marks": marks})
    return out


def one_check(sql: str, column: str) -> str:
    """The values a CHECK allows for one column, when it lists them plainly ("IN ('a', 'b')")."""
    found = re.search(rf"\b{re.escape(column)}\b[^,]*?CHECK\s*\(\s*{re.escape(column)}\s+IN\s*\(([^)]*)\)", sql, re.I)
    return ", ".join(x.strip().strip("'") for x in found[1].split(",")) if found else ""


def relations(conn) -> list[tuple[str, str, str]]:
    """Every foreign key as (table that points, table pointed at, the column)."""
    out = []
    for table in tables(conn):
        for r in conn.execute(f"PRAGMA foreign_key_list('{table}')"):
            out.append((table, r["table"], r["from"]))
    return sorted(set(out))


def area_of(table: str) -> str:
    return next((name for name, members in AREAS if table in members), "The rest")


def diagram(conn, area: str, members: list[str]) -> list[str]:
    """One entity diagram for an area: its tables with their columns, and the keys between them. Mermaid draws PK and
    FK markers itself, so the picture carries them without a word."""
    here = [t for t in members if t in set(tables(conn))]
    if not here:
        return []
    lines = ["```mermaid", "erDiagram"]
    for table in here:
        lines.append(f"  {table} {{")
        for c in columns(conn, table):
            kind = "PK" if "primary key" in c["marks"] else "FK" if any(m.startswith("→") for m in c["marks"]) else ""
            lines.append(f"    {c['type'].replace(' ', '_') or 'ANY'} {c['name']}{' ' + kind if kind else ''}")
        lines.append("  }")
    for source, target, column in relations(conn):
        if source in here and target in here:
            lines.append(f'  {target} ||--o{{ {source} : "{column}"')
    lines += ["```", ""]
    return lines


def generated(conn) -> str:
    every = tables(conn)
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    views = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'view' ORDER BY name")]
    triggers = [(r[0], r[1]) for r in conn.execute("SELECT name, tbl_name FROM sqlite_master WHERE type = 'trigger' ORDER BY name")]

    out = [f"The database is one SQLite file, `data/household.db`, at **schema version {version}** with "
           f"**{len(every)} tables**. Every change to it is one entry in `MIGRATIONS` in `household/db.py`, which runs "
           "once and in order; nothing else creates or alters a table.", ""]

    out += ["## Contents", ""]
    for area, _ in AREAS + [("The rest", [])]:
        if [t for t in every if area_of(t) == area]:
            out.append(f"- [{area}](#{area.lower().replace(' ', '-').replace(',', '')})")
    out += ["- [Views](#views)", "- [Triggers](#triggers)", ""]

    for area, members in AREAS + [("The rest", sorted(t for t in every if area_of(t) == "The rest"))]:
        here = [t for t in (members if area != "The rest" else members) if t in every]
        if not here:
            continue
        out += [f"## {area}", ""]
        out += diagram(conn, area, here)
        for table in here:
            rows = columns(conn, table)
            out += [f"### `{table}`", "", "| Column | Type | |", "|---|---|---|"]
            for c in rows:
                out.append(f"| `{c['name']}` | {c['type']} | {'; '.join(c['marks'])} |")
            out.append("")
            if names := [r["name"] for r in conn.execute(f"PRAGMA index_list('{table}')") if not r["name"].startswith("sqlite_")]:
                out += ["Indexes: " + ", ".join(f"`{n}`" for n in sorted(names)), ""]

    out += ["## Views", ""]
    for view in views:
        out.append(f"- `{view}`")
    out += ["", "## Triggers", "",
            "A trigger is the database refusing something, whatever code asks. These are what keeps the family's "
            "records honest.", "", "| Trigger | On | What it does |", "|---|---|---|"]
    for name, table in triggers:
        sql = conn.execute("SELECT sql FROM sqlite_master WHERE name = ?", (name,)).fetchone()[0]
        what = "aborts the change" if "RAISE(ABORT" in sql else "keeps another table in step"
        if found := re.search(r"RAISE\(ABORT,\s*'([^']+)'", sql):
            what = f"aborts the change (`{found[1]}`)"
        out.append(f"| `{name}` | `{table}` | {what} |")
    out.append("")
    return "\n".join(out)


def page_with(body: str) -> str:
    head = ["# Database schema", "",
            "> For developers. Every table in the database, with its columns, keys and checks, and an entity diagram "
            "per area. Written from the database itself by `scripts/schema_docs.py`, so it cannot drift from the real "
            "schema. [Back to the developer guide](README.md) · [Architecture](../ARCHITECTURE.md)", "", MARK, ""]
    return "\n".join(head) + body


if __name__ == "__main__":
    folder, conn = fresh()
    try:
        PAGE.write_text(page_with(generated(conn)))
    finally:
        conn.close()
        folder.cleanup()
    print(f"wrote {PAGE.relative_to(ROOT)}")
