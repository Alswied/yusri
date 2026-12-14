# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Rights that change while a job is only half done (T-1).

Reading a receipt is not one request. The photo is read, a draft waits to be looked over, and only confirming turns
it into purchases and stock. A parent can take a child's scanning away between those two steps. What is already
half done must not go through on a right that no longer exists.
"""
import pytest
from shared import *  # noqa: F403


@pytest.fixture
def home(tmp_path, ollama):
    """Hanna (admin) and Selim (a child), with scanning switched on for Selim."""
    app = create_app(tmp_path, FakeReader())
    hanna, selim = TestClient(app), TestClient(app)
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "de"}).json()["id"] for n in ("Hanna", "Selim")}
    hanna.post("/api/kids", json={"person_id": ids["Selim"], "born_on": "2015-04-15", "language": "de"})
    hanna.put(f"/api/people/{ids['Selim']}/may", json={"by": ids["Hanna"], "may": {"scan": "on"}})
    selim.post("/api/session", json={"person_id": ids["Selim"]})
    return hanna, selim, ids


def a_photo(client):
    return client.post("/api/scan", files={"file": ("receipt.jpg", b"a-photo", "image/jpeg")})


def switch_scanning_off(hanna, ids):
    return hanna.put(f"/api/people/{ids['Selim']}/may", json={"by": ids["Hanna"], "may": {"scan": "off"}})


def test_a_child_may_scan_and_confirm_while_the_right_stands(home):
    """The ordinary way round, so the test below is about the right and not about a broken scan."""
    _, selim, _ = home
    read = a_photo(selim)
    assert read.status_code == 200, read.text
    draft = read.json()
    done = selim.post(f"/api/drafts/{draft['id']}/confirm",
                    json={"store": draft["store"], "date": draft["date"], "total_cents": draft["total_cents"],
                          "lines": draft["lines"], "person_id": None})
    assert done.status_code == 201, done.text


def test_taking_scanning_away_stops_a_receipt_already_read(home):
    """Selim reads a receipt, then a parent switches scanning off. The half-done receipt must not become purchases."""
    hanna, selim, ids = home
    draft = a_photo(selim).json()
    assert switch_scanning_off(hanna, ids).status_code == 200
    done = selim.post(f"/api/drafts/{draft['id']}/confirm",
                    json={"store": draft["store"], "date": draft["date"], "total_cents": draft["total_cents"],
                          "lines": draft["lines"], "person_id": None})
    assert done.status_code == 403, f"a right taken away was still honoured: {done.status_code} {done.text}"


def test_taking_scanning_away_also_hides_and_protects_the_waiting_draft(home):
    """It must not be readable or throwable-away either: the lines hold prices."""
    hanna, selim, ids = home
    draft = a_photo(selim).json()
    switch_scanning_off(hanna, ids)
    assert selim.get("/api/drafts").json() == [], "the waiting receipt is still being shown"
    # Measured on 9 December 2026: taking the DELETE out of the scan right does not change this answer, because a
    # route no rule names is shut for a child anyway (T-1, first round). Both doors are locked, so this line proves
    # the child is refused, not which lock did it. The list above is held by its own check and that one is proved.
    assert selim.delete(f"/api/drafts/{draft['id']}").status_code == 403, "it can still be thrown away"


def test_the_parent_can_still_finish_what_the_child_started(home):
    """Taking the right away must not strand the receipt: a grown-up still confirms it."""
    hanna, selim, ids = home
    draft = a_photo(selim).json()
    switch_scanning_off(hanna, ids)
    done = hanna.post(f"/api/drafts/{draft['id']}/confirm",
                     json={"store": draft["store"], "date": draft["date"], "total_cents": draft["total_cents"],
                           "lines": draft["lines"], "person_id": None})
    assert done.status_code == 201, done.text
