# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Who did it. Every row that records a person records the person who really acted, never an id the caller supplied
for somebody else. `pin.actor` is the one place that decides this: a signed-in caller is always themselves.

Measured on 9 December 2026 against a running copy: signed in as one person, adding a shopping item and a contract
while naming another person recorded the other person. The list then said somebody bought what they never bought.
"""
import re
import sqlite3
from pathlib import Path

import pytest
from shared import *  # noqa: F403

WHO = {"calendar_feeds": "created_by", "contracts": "created_by", "events": "created_by",
       "family_routines": "created_by", "rewards": "created_by", "routines": "created_by",
       "shopping_items": "added_by", "tasks": "created_by", "reward_redemptions": "by_person"}


@pytest.fixture
def home(tmp_path, ollama):
    """Hanna (admin) and Lena (grown-up), with no PINs: signing in is just choosing yourself."""
    app = create_app(tmp_path, FakeReader())
    hanna, lena = TestClient(app), TestClient(app)
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "de"}).json()["id"] for n in ("Hanna", "Lena")}
    lena.post("/api/session", json={"person_id": ids["Lena"]})
    return app, hanna, lena, ids, tmp_path


def rows(folder, sql):
    c = sqlite3.connect(Path(folder) / "household.db")
    c.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in c.execute(sql)]
    finally:
        c.close()


def test_an_item_added_to_the_list_is_the_adders_own(home):
    """Lena adds milk but names Hanna. The list must say Lena, or it says Hanna bought what he never bought."""
    _, _, lena, ids, folder = home
    assert lena.post("/api/shopping", json={"name": "Milch", "quantity": 1, "person_id": ids["Hanna"]}).status_code == 201
    got = rows(folder, "SELECT name, added_by FROM shopping_items WHERE name = 'Milch'")
    assert got and got[0]["added_by"] == ids["Lena"], f"the claim was believed: {got}"


def test_a_contract_is_the_adders_own(home):
    """A contract is money. Whoever entered it must be the one the record names."""
    _, _, lena, ids, folder = home
    body = {"name": "Strom", "kind": "contract", "person_id": ids["Lena"], "created_by": ids["Hanna"],
            "starts_on": "2026-01-01", "price_cents": 500, "every": "month"}
    assert lena.post("/api/contracts", json=body).status_code == 201
    got = rows(folder, "SELECT name, created_by FROM contracts WHERE name = 'Strom'")
    assert got and got[0]["created_by"] == ids["Lena"], f"the claim was believed: {got}"


def test_every_route_that_records_a_person_asks_who_is_signed_in():
    """The next route must not be able to bring this back. A handler that writes who acted goes through pin.actor,
    which answers with the signed-in caller and ignores whatever the body claimed."""
    unguarded = []
    for path in sorted(Path("household/routes").glob("*.py")):
        text = path.read_text()
        cuts = [m.start() for m in re.finditer(r"@router\.", text)] + [len(text)]
        for start, end in zip(cuts, cuts[1:]):
            block = text[start:end]
            for table, column in WHO.items():
                for m in re.finditer(rf"INSERT(?: OR [A-Z]+)? INTO\s+{table}\s*\((.*?)VALUES", block, re.S):
                    if not re.search(rf"\b{column}\b", m.group(1)):
                        continue  # the row leaves it empty on purpose: nobody did it, a schedule did
                    if "pin.actor(" in block or "pin.signed_in" in block:
                        continue
                    line = text[:start + m.start()].count("\n") + 1
                    unguarded.append(f"{path}:{line} writes {table}.{column} without asking who is signed in")
    assert not unguarded, "\n" + "\n".join(unguarded)
