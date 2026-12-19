# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""T-3: restoring a backup is the last line of defence for a family's data, so it is held to a higher bar.

Two faults were measured on 9 December 2026 and are fixed:
  - checking whether a file was a backup read the whole file into memory to look at its first 16 bytes. A 300 MB
    file grew the process by 300 MB; the limit is 4 GB, which the 8 GB server does not have.
  - a restore is only allowed into an empty home, "so nothing the family typed here is lost", but the home was
    checked before the upload and the database replaced after it. Somebody adding themselves while a big backup
    was still arriving was quietly overwritten.
"""
import resource
import sqlite3

import pytest
from shared import *  # noqa: F403

from household import moving


def a_backup(folder, people=("Hanna",), settings=()):
    """A real backup file, made and downloaded the way a family makes one. Reading household.db straight off the
    disk is not the same thing: the database runs with a write-ahead log, so a setting written moments before is
    still in the side file and would be missing from the copy."""
    app = create_app(folder, FakeReader())
    c = TestClient(app)
    for name in people:
        c.post("/api/people", json={"name": name, "language": "de"})
    if settings:
        with sqlite3.connect(folder / "household.db") as theirs:  # the AI page needs Ollama, so written directly
            theirs.executemany("INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                               [(k, v, "2026-12-09T10:00:00") for k, v in settings])
    assert c.post("/api/backup").status_code == 200
    got = c.get("/api/backup")
    assert got.status_code == 200
    return got.content


def peak_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 / 1024


def test_checking_a_file_does_not_read_all_of_it(tmp_path):
    """Measured before the fix: a 150 MB file grew the process by 150 MB, to look at 16 bytes."""
    big = tmp_path / "not-a-backup.bin"
    with open(big, "wb") as f:
        for _ in range(150):
            f.write(b"\0" * (1024 * 1024))
    before = peak_mb()
    with pytest.raises(moving.NotABackup):
        moving.check_backup(big)
    grew = peak_mb() - before
    assert grew < 30, f"it pulled {grew:.0f} MB into memory to read a header; the limit is a 4 GB file"


def test_a_file_that_is_not_a_backup_is_refused(tmp_path):
    app = create_app(tmp_path, FakeReader())
    c = TestClient(app)
    answer = c.post("/api/restore", files={"file": ("holiday.jpg", b"\xff\xd8\xff" + b"0" * 5000, "image/jpeg")})
    assert answer.status_code == 422 and answer.json()["detail"] == "not_a_backup"
    assert not (tmp_path / ".restore.db").exists(), "the half-written file was left behind"


def test_a_wrong_file_is_turned_away_on_its_first_bytes(tmp_path, monkeypatch):
    """Not merely refused: refused before the rest of it is written to the disk. A holiday film picked by mistake
    could be gigabytes, and the home computer may not have gigabytes to spare. If the early look works, the full
    check at the end is never reached, because there is nothing left to check."""
    app = create_app(tmp_path, FakeReader())

    def must_not_be_reached(path):
        raise AssertionError("the whole file was written before anybody looked at its first bytes")

    monkeypatch.setattr(moving, "check_backup", must_not_be_reached)
    film = b"\x00\x00\x00\x20ftypmp42" + b"x" * (8 * 1024 * 1024)
    answer = TestClient(app).post("/api/restore", files={"file": ("holiday.mp4", film, "video/mp4")})
    assert answer.status_code == 422 and answer.json()["detail"] == "not_a_backup"
    assert not (tmp_path / ".restore.db").exists()


def test_a_backup_restores_into_an_empty_home(tmp_path):
    """The ordinary way round, so the test below is about the race and not about a broken restore."""
    made = a_backup(tmp_path / "other")
    app = create_app(tmp_path, FakeReader())
    c = TestClient(app)
    answer = c.post("/api/restore", files={"file": ("yusri.db", made, "application/octet-stream")})
    assert answer.status_code == 200, answer.text
    assert answer.json()["counts"]["people"] == 1
    assert [r["name"] for r in c.get("/api/people").json()] == ["Hanna"]


def test_somebody_added_while_the_backup_was_arriving_is_not_overwritten(tmp_path, monkeypatch):
    """The home is empty when the upload starts and not empty when it ends. The restore must give way: the person
    sitting at the computer typed something real, and a backup can always be restored again.

    The window is between the first look at the home and the moment the database is replaced - the whole upload,
    which for a backup with market data is minutes. A test client hands the body over in one piece, so the upload
    itself cannot be interrupted here; the person is added while the file is being checked instead, which is inside
    the same window and after the first look.
    """
    made = a_backup(tmp_path / "other")
    app = create_app(tmp_path, FakeReader())
    c = TestClient(app)
    real = moving.check_backup

    def someone_arrives(path):
        TestClient(app).post("/api/people", json={"name": "Lena", "language": "de"})
        return real(path)

    monkeypatch.setattr(moving, "check_backup", someone_arrives)
    answer = c.post("/api/restore", files={"file": ("yusri.db", made, "application/octet-stream")})
    assert answer.status_code == 409, f"Lena was overwritten by the restore: {answer.status_code}"
    assert [r["name"] for r in c.get("/api/people").json()] == ["Lena"], "the person who was typed in is gone"
    assert not (tmp_path / ".restore.db").exists()


def test_the_restored_database_is_the_one_now_in_use(tmp_path):
    """No leftover write-ahead files from the home that was replaced."""
    made = a_backup(tmp_path / "other", people=("Hanna", "Lena"))
    app = create_app(tmp_path, FakeReader())
    c = TestClient(app)
    assert c.post("/api/restore", files={"file": ("yusri.db", made, "application/octet-stream")}).status_code == 200
    live = sqlite3.connect(tmp_path / "household.db")
    try:
        assert live.execute("SELECT COUNT(*) FROM people").fetchone()[0] == 2
    finally:
        live.close()


def test_the_restored_homes_own_choices_are_in_use_at_once(tmp_path):
    """T-3 asked for every runtime setting to be verified after a restore. The ones that can be applied without
    starting Yusri again are the family's AI choices, and they come with the backup rather than waiting for a
    restart. Checked here through the app: the model named in the backup is the one the reader uses afterwards.

    What cannot be applied live is the secure-at-home plan and the firewall note, which are worked out when Yusri
    starts. That is not special to restoring: switching Secure at home on in the app needs a restart in the same
    way, so a restore is no worse than any other change.
    """
    made = a_backup(tmp_path / "other", settings=(("model", "their-own-model"),))

    reader = FakeReader()
    here = TestClient(create_app(tmp_path, reader))
    assert here.post("/api/restore", files={"file": ("yusri.db", made, "application/octet-stream")}).status_code == 200
    assert reader.model == "their-own-model", f"the reader still uses {reader.model!r} from before the restore"


def the_home_made_from(folder, *, country=None, second=None, people=("Hanna",), drop=()):
    """A backup of a home that chose a country and a second language before its first person (as the rework needs),
    or, with `drop`, with those settings taken out again: a home made by Yusri 1.0.8 never had them."""
    app = create_app(folder, FakeReader())
    c = TestClient(app)
    if country:
        assert c.put("/api/settings/country", json={"code": country, "second_language": second}).status_code == 200
    for name in people:
        c.post("/api/people", json={"name": name, "language": "de"})
    with sqlite3.connect(folder / "household.db") as conn:
        for key in drop:
            conn.execute("DELETE FROM settings WHERE key = ?", (key,))
    assert c.post("/api/backup").status_code == 200
    return c.get("/api/backup").content


def test_a_restored_home_keeps_its_country_main_language_second_language_and_money(tmp_path):
    """Hadi, 19 Dec 2026: a family that starts from a backup, or moves from the phone app to the server, must end
    with the same languages and money as the old home, one to one. The settings travel inside the database, so the
    restore must not run a fresh home's own defaults over them."""
    made = the_home_made_from(tmp_path / "other", country="FR", second="es")
    c = TestClient(create_app(tmp_path, FakeReader()))
    assert c.get("/api/settings/currency").json()["main_language"] == "de", "the empty home starts on the default"
    assert c.post("/api/restore", files={"file": ("yusri.db", made, "application/octet-stream")}).status_code == 200
    got = c.get("/api/settings/currency").json()
    assert (got["country"], got["code"], got["main_language"], got["second_language"]) == ("FR", "EUR", "fr", "es")
    assert got["language_fixed"] is True, "a restored home has people: its two languages stay fixed"
    again = c.put("/api/settings/country", json={"code": "FR", "second_language": "de"})
    assert again.status_code == 409, "a restored home must refuse another second language, which would orphan its names"


def test_a_home_from_before_the_rework_restores_as_german_with_english_second(tmp_path):
    """A backup made by Yusri 1.0.8 carries no main or second language. Its names are German with English beside
    them, so that is what it must be after the restore, as the migration test shows for a home opened in place."""
    made = the_home_made_from(tmp_path / "other", people=("Hanna",), drop=("main_language", "second_language", "country"))
    c = TestClient(create_app(tmp_path, FakeReader()))
    assert c.post("/api/restore", files={"file": ("yusri.db", made, "application/octet-stream")}).status_code == 200
    got = c.get("/api/settings/currency").json()
    assert (got["main_language"], got["second_language"], got["code"]) == ("de", "en", "EUR")
