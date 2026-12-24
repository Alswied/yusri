# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""FN-10: a new home starts from a backup the iPhone app locked with a password. Made-up homes only."""
import hashlib
import io
import pathlib
import re
import sqlite3
import unicodedata

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from shared import *  # noqa: F403

from household import backup_box, moving, server
from household.details import LANGS
from test_restore import a_backup, peak_mb

# Written by the iPhone app's own BackupBox.swift (compiled on a Mac, 23 Dec 2026) from a made-up text, with a fixed
# salt and nonce and 1,000 rounds: proof that both sides mean the same format, umlauts and Arabic included.
FROM_THE_IPHONE = bytes.fromhex("5955535249424f580101000003e8000102030405060708090a0b0c0d0e0f6465666768696a6b6c6d6e6f6f324c669db8c68a8915ba38917bd9327"
                                "1efdd58810d3d1b76f6a99b133928048f7b22450d99e92a3449226ec9ef")
ITS_PASSWORD, ITS_TEXT = "Straße 7 يُسري", b"SQLite format 3\0a made-up home"


def lock(plain, password, rounds=1000, version=1, kdf=1):
    head = b"YUSRIBOX" + bytes([version, kdf]) + rounds.to_bytes(4, "big") + bytes(range(16)) + bytes(range(100, 112))
    return head + AESGCM(hashlib.pbkdf2_hmac("sha256", password.encode(), head[14:30], rounds, 32)).encrypt(head[30:42], plain, head)


def opened(box, password, folder):
    out = folder / "out.db"
    backup_box.open_box(io.BytesIO(box), len(box), out, password)
    return out.read_bytes()


def refusal(box, password, folder):
    with pytest.raises(moving.NotABackup) as said:
        opened(box, password, folder)
    assert not (folder / "out.db").exists(), "a file that did not open must leave nothing behind"
    return str(said.value)


def restore(c, box, **form):
    return c.post("/api/restore", files={"file": ("yusri-2026-12-23.yusribox", box, "application/octet-stream")}, data=form)


def test_a_box_the_iphones_own_code_wrote_opens(tmp_path):
    assert opened(FROM_THE_IPHONE, ITS_PASSWORD, tmp_path) == ITS_TEXT
    assert lock(ITS_TEXT, ITS_PASSWORD) == FROM_THE_IPHONE  # so the boxes these tests make are the iPhone's too


def test_a_password_opens_however_its_accents_were_stored(tmp_path):
    for form in ("NFC", "NFD"):
        box = lock(b"x" * 50, unicodedata.normalize(form, "Müller"))
        for typed in ("NFC", "NFD"):
            assert opened(box, unicodedata.normalize(typed, "Müller"), tmp_path) == b"x" * 50


@pytest.mark.parametrize("password", ["straße 7 يُسري", "Straße 7 يُسري ", "x", "x" * 5000])
def test_a_wrong_password_opens_nothing(tmp_path, password):
    assert refusal(FROM_THE_IPHONE, password, tmp_path) == "backup_password"


def test_no_password_asks_for_one(tmp_path):
    assert refusal(FROM_THE_IPHONE, "", tmp_path) == "backup_locked"


def test_any_changed_byte_is_refused(tmp_path):
    for at in [*range(len(backup_box.MAGIC), backup_box.HEADER), backup_box.HEADER, len(FROM_THE_IPHONE) - 1]:
        box = bytearray(FROM_THE_IPHONE)
        box[at] ^= 1
        want = {8: "backup_newer", 9: "backup_newer", 10: "not_a_backup"}.get(at, "backup_password")
        assert refusal(bytes(box), ITS_PASSWORD, tmp_path) == want, at
    assert refusal(FROM_THE_IPHONE[:-5], ITS_PASSWORD, tmp_path) == "backup_password"
    for cut in (4, 8, 41, 42, 58):
        assert refusal(FROM_THE_IPHONE[:cut], ITS_PASSWORD, tmp_path) == "not_a_backup"


@pytest.mark.parametrize("rounds", [0, backup_box.MOST_ROUNDS + 1, 2 ** 32 - 1])
def test_a_file_cannot_ask_for_endless_work(tmp_path, monkeypatch, rounds):
    box = FROM_THE_IPHONE[:10] + rounds.to_bytes(4, "big") + FROM_THE_IPHONE[14:]
    monkeypatch.setattr(hashlib, "pbkdf2_hmac", lambda *a: pytest.fail("the key was worked out before the rounds were checked"))
    assert refusal(box, ITS_PASSWORD, tmp_path) == "not_a_backup"


def test_a_big_box_is_opened_piece_by_piece(tmp_path):
    path = tmp_path / "big.yusribox"
    path.write_bytes(lock(bytes(150 * 1024 * 1024), "geheim"))
    before = peak_mb()
    with open(path, "rb") as f:
        backup_box.open_box(f, path.stat().st_size, tmp_path / "out.db", "geheim")
    assert (tmp_path / "out.db").stat().st_size == 150 * 1024 * 1024
    assert peak_mb() - before < 30


def test_an_empty_home_starts_from_a_locked_backup(tmp_path):
    box = lock(a_backup(tmp_path / "old", people=("Hanna", "Selim")), "die Familie zieht um", rounds=310_000)
    new = TestClient(create_app(tmp_path / "new", FakeReader()))
    for form, why in (({}, "backup_locked"), ({"password": ""}, "backup_locked"), ({"password": "falsch"}, "backup_password")):
        r = restore(new, box, **form)
        assert (r.status_code, r.json()["detail"]) == (422, why)
        assert new.get("/api/people").json() == [] and not (tmp_path / "new" / ".restore.db").exists()
    r = restore(new, box, password="die Familie zieht um")
    assert r.status_code == 200 and r.json()["counts"]["people"] == 2
    assert [p["name"] for p in new.get("/api/people").json()] == ["Hanna", "Selim"]
    assert not (tmp_path / "new" / ".restore.db").exists()
    kept = b"".join(p.read_bytes() for p in (tmp_path / "new").rglob("*") if p.is_file())
    assert b"die Familie zieht um" not in kept  # the password is used once and kept nowhere


def test_what_is_in_the_box_is_checked_like_any_backup(tmp_path):
    c = TestClient(create_app(tmp_path / "new", FakeReader()))
    assert restore(c, lock(b"a holiday photo" * 100, "x"), password="x").json()["detail"] == "not_a_backup"
    newer = tmp_path / "newer.db"
    newer.write_bytes(a_backup(tmp_path / "old"))
    with sqlite3.connect(newer) as conn:
        conn.execute("PRAGMA user_version = 9999")
    conn.close()
    assert restore(c, lock(newer.read_bytes(), "x"), password="x").json()["detail"] == "backup_newer"
    assert not (tmp_path / "new" / ".restore.db").exists()


def test_a_home_with_people_refuses_a_locked_backup_too(tmp_path):
    c = TestClient(create_app(tmp_path / "new", FakeReader()))
    c.post("/api/people", json={"name": "Yara"})
    assert restore(c, FROM_THE_IPHONE, password=ITS_PASSWORD).status_code == 409


def test_a_box_over_the_size_limit_is_refused_before_it_is_opened(tmp_path, monkeypatch):
    from household.routes import backup
    monkeypatch.setattr(backup, "MAX_BACKUP", 50)
    monkeypatch.setattr(backup_box, "open_box", lambda *a: pytest.fail("opened"))
    assert restore(TestClient(create_app(tmp_path, FakeReader())), FROM_THE_IPHONE, password="x").status_code == 413


def test_the_iphone_app_can_see_that_this_server_opens_them():
    assert "restore.locked" in server.what_home()["features"]


def test_every_language_has_the_words():
    for lang in LANGS:
        page = (pathlib.Path(server.__file__).parent / "web" / "i18n" / f"{lang}.js").read_text(encoding="utf-8")
        for key in ("lock_title", "lock_text", "lock_password", "lock_show", "lock_open", "err_backup_locked", "err_backup_password"):
            assert len(re.findall(rf"\b{key}:\s*\"[^\"]+\"", page)) == 1, (lang, key)
