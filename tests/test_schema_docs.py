# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""docs/dev/SCHEMA.md is written from the database by scripts/schema_docs.py. This fails when the page is behind the
schema, so a new table or column can't land undocumented: run
    .venv/bin/python scripts/schema_docs.py
and commit the page."""
import importlib.util
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("schema_docs", ROOT / "scripts" / "schema_docs.py")
schema_docs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(schema_docs)


@pytest.fixture(scope="module")
def schema():
    folder, conn = schema_docs.fresh()
    yield conn
    conn.close()
    folder.cleanup()


def test_the_schema_page_is_up_to_date(schema):
    assert schema_docs.PAGE.read_text() == schema_docs.page_with(schema_docs.generated(schema)), \
        "docs/dev/SCHEMA.md is behind the schema: run .venv/bin/python scripts/schema_docs.py"


def test_every_table_is_on_the_page_and_in_an_area(schema):
    page = schema_docs.PAGE.read_text()
    every = schema_docs.tables(schema)
    assert len(every) > 40, every
    for table in every:
        assert f"### `{table}`" in page, table
    homeless = [t for t in every if schema_docs.area_of(t) == "The rest"]
    assert not homeless, f"give these tables an area in scripts/schema_docs.py AREAS: {homeless}"


def test_the_areas_name_no_table_that_is_gone(schema):
    every = set(schema_docs.tables(schema))
    named = [t for _, members in schema_docs.AREAS for t in members]
    assert sorted(named) == sorted(set(named)), "a table is listed in two areas"
    assert [t for t in named if t not in every] == []


def test_the_keys_and_checks_are_read_from_the_database_not_typed_by_hand(schema):
    cols = {c["name"]: c for c in schema_docs.columns(schema, "purchases")}
    assert "primary key" in cols["id"]["marks"]
    assert "→ products.id" in cols["product_id"]["marks"]
    assert "required" in cols["category"]["marks"]
    source = {c["name"]: c for c in schema_docs.columns(schema, "categories")}["source"]
    assert source["marks"] == ["only model, person"]


def test_the_page_shows_the_triggers_that_keep_a_receipt_line_as_it_was(schema):
    page = schema_docs.PAGE.read_text()
    for trigger in ("purchases_keep_u", "purchases_keep_d"):
        assert re.search(rf"\| `{trigger}` \| `purchases` \| aborts the change \(`append_only`\) \|", page), trigger


def test_every_diagram_is_one_github_draws(schema):
    """Mermaid needs the kind first, every attribute block closed and no stray quote. The per-line bracket check in
    test_docs.py cannot read an erDiagram, whose relationships hold a brace of their own, so it is counted here."""
    blocks = re.findall(r"```mermaid\n(.*?)```", schema_docs.PAGE.read_text(), re.S)
    assert len(blocks) == len([a for a, m in schema_docs.AREAS if m])
    for block in blocks:
        lines = [x for x in block.splitlines() if x.strip()]
        assert lines[0].strip() == "erDiagram", lines[0]
        assert block.count('"') % 2 == 0
        opens = sum(1 for x in lines if re.fullmatch(r"\s*\w+ \{", x))
        closes = sum(1 for x in lines if x.strip() == "}")
        assert opens == closes > 0, (opens, closes)
        for line in lines[1:]:
            assert re.fullmatch(r"\s*(\w+ \{|\}|\w+ \w+( PK| FK)?|\w+ \|\|--o\{ \w+ : \"\w+\")", line), line
