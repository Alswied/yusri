# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A full disk is said plainly at every save (507 `disk_full`), and nothing is half-written. SQLite's own limit on the number of
pages stands in for the disk: at the limit it answers with the same "database or disk is full" as on a disk with no room."""
import errno
import sqlite3

import pytest
from fastapi.testclient import TestClient

from household import db, training
from household.receipts import ReaderError
from household.server import create_app


class Reader:
    model = "fake"

    def health(self):
        return {"ok": True}


@pytest.fixture
def home(tmp_path):
    return TestClient(create_app(tmp_path, Reader()), base_url="http://localhost", raise_server_exceptions=False), tmp_path


def full(monkeypatch):
    connect = db.connect

    def limited(path):
        conn = connect(path)
        conn.execute("PRAGMA max_page_count = 1")  # SQLite takes the size it has now: no page more
        return conn
    monkeypatch.setattr(db, "connect", limited)


def test_every_save_says_that_the_disk_is_full_and_leaves_nothing_half_written(home, monkeypatch):
    c, _folder = home
    who = c.post("/api/people", json={"name": "Lena"}).json()["id"]
    full(monkeypatch)
    text = "x" * 190
    saves = {
        "/api/shopping": lambda n: {"name": f"{n} {text}", "quantity": 1},
        "/api/events": lambda n: {"title": f"{n} {text}", "starts_on": "2026-12-28", "person_id": who},
        "/api/tasks": lambda n: {"title": f"{n} {text}", "due_on": "2026-12-28", "person_id": who},
    }
    for path, body in saves.items():
        answers = []
        while not answers or answers[-1].status_code == 201:  # what still fits into the file's own free room is saved
            answers.append(c.post(path, json=body(len(answers))))
            assert len(answers) < 3000
        assert (answers[-1].status_code, answers[-1].json()) == (507, {"detail": "disk_full"}), path
    saved = sum(1 for i in c.get("/api/shopping").json()["items"] if text in i["name"])
    assert saved == len({i["name"] for i in c.get("/api/shopping").json()["items"]})
    monkeypatch.undo()
    assert c.post("/api/shopping", json={"name": "Brot", "quantity": 1}).status_code == 201  # room again: it works at once


def test_another_database_error_is_no_full_disk(home, monkeypatch):
    c, _folder = home

    def broken(*_a, **_k):
        raise sqlite3.OperationalError("no such table: nowhere")
    monkeypatch.setattr("household.routes.settings.warning_days", broken)
    assert c.get("/api/settings/warning-days").status_code == 500


def test_a_photo_that_finds_no_room_never_unsaves_the_receipt(tmp_path, monkeypatch):
    class Body:
        store, branch, date, total_cents, lines = "Markt", None, "2026-12-01", 100, []

    def no_room(self, *_a, **_k):
        self.touch()  # half of it is there already
        raise OSError(errno.ENOSPC, "No space left on device")
    monkeypatch.setattr("pathlib.Path.write_bytes", no_room)
    training.keep(tmp_path, 7, (b"photo", ".jpg"), Body())
    assert training.photos(tmp_path) == [] and not [f for f in training.folder(tmp_path).iterdir()]


class Away(Reader):
    """An AI that is there but gives nothing usable, so what is answered comes from code."""
    def fill(self, schema, _system, text):
        if "shopping list" not in text:
            raise ReaderError("no_answer")
        return {"action": "shopping_query"}

    write = fill


def test_an_answer_never_fails_because_its_log_line_finds_no_room(tmp_path, monkeypatch):
    c = TestClient(create_app(tmp_path, Away()), base_url="http://localhost", raise_server_exceptions=False)
    c.post("/api/people", json={"name": "Lena"})
    ask = lambda text, **more: c.post("/api/ask", json={"text": text, "language": "en"} | more)  # noqa: E731
    urgent, ordinary = "Grandma does not wake up", "What is on the shopping list?"
    line = c.post("/api/ask/line", json={"text": "Emil has something stuck in his throat", "language": "en"}).json()["line"]
    before = {text: ask(text).json() for text in (urgent, ordinary, "Emil has something stuck in his throat")}
    helped = ask("stock", topic="stock").json()
    assert all(a["request_id"] for a in (*before.values(), helped)) and line and before[ordinary]["kind"] == "answer"
    full(monkeypatch)
    for text in (*before, "stock"):
        for _ in range(60):  # until the room left in the file is used up
            r = ask(text, **({"topic": "stock"} if text == "stock" else {}))
            assert r.status_code == 200, (text, r.text)
            assert {k: v for k, v in r.json().items() if k in ("kind", "text", "rows")} == {k: v for k, v in before.get(text, helped).items() if k in ("kind", "text", "rows")}
            if r.json()["request_id"] is None:
                break
        assert r.json()["request_id"] is None and not r.json().get("check"), text
    assert line in before["Emil has something stuck in his throat"]["text"]
    monkeypatch.undo()
    assert ask(urgent).json()["request_id"]  # room again: kept as before
    assert c.post("/api/ask/confirm", json={"request_id": None, "action": "add_shopping", "data": {"name": "Brot", "quantity": 1}}).status_code == 201


def test_a_log_line_that_fails_for_another_reason_is_still_an_error(tmp_path, monkeypatch):
    c = TestClient(create_app(tmp_path, Away()), base_url="http://localhost", raise_server_exceptions=False)
    monkeypatch.setattr("household.routes.ask.ask.PROMPT_VERSION", object())  # SQLite cannot keep it: a fault in the code, not a full disk
    assert c.post("/api/ask", json={"text": "What is on the shopping list?", "language": "en"}).status_code == 500
