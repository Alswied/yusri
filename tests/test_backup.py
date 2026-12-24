# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for backup, split from the old test_app.py (R3)."""
from shared import *  # noqa: F403

import os

from household import moving, storage


def test_export_and_backup(client):
    c, folder = client
    confirm(c, scan(c))
    rows = list(csv.DictReader(io.StringIO(c.get("/api/export/purchases.csv").text)))
    assert rows[0]["product"] == "BIO VOLLM 1,5%" and rows[0]["price"] == "1.29" and rows[0]["store"] == "REWE"
    assert c.get("/api/backup").status_code == 200  # the day's automatic backup, made by the first request
    name = c.post("/api/backup").json()["name"]
    assert (folder / "backups" / name).exists()
    saved = c.get("/api/backup")
    restored = folder / "restored.db"
    restored.write_bytes(saved.content)
    assert db.connect(restored).execute("SELECT COUNT(*) FROM purchases").fetchone()[0] == 2


def test_rotation_never_removes_before_migration_files(client):
    c, folder = client
    (folder / "backups").mkdir(exist_ok=True)
    (folder / "backups" / "before-migration-v1-to-v2-20200101-000000.db").write_bytes(b"x")
    for _ in range(backups.KEEP_BACKUPS + 3):
        c.post("/api/backup")
    assert len(list((folder / "backups").glob("household-*.db"))) == backups.KEEP_BACKUPS
    assert (folder / "backups" / "before-migration-v1-to-v2-20200101-000000.db").exists()
    assert c.get("/api/backup/info").json()["before_migration"] == 1


def test_a_second_backup_folder(client, tmp_path):
    c, folder = client
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    member = c.post("/api/people", json={"name": "Sara"}).json()["id"]
    usb = tmp_path / "usb"
    assert c.put("/api/backup/copy-folder", json={"by": member, "folder": str(tmp_path)}).status_code == 403
    assert c.put("/api/backup/copy-folder", json={"by": admin, "folder": str(usb)}).json()["detail"] == "folder_missing"
    assert c.put("/api/backup/copy-folder", json={"by": admin, "folder": "usb"}).json()["detail"] == "folder_not_absolute"
    usb.mkdir()
    assert c.put("/api/backup/copy-folder", json={"by": admin, "folder": str(usb)}).json()["copy_folder"] == str(usb)
    name = c.post("/api/backup").json()["name"]
    assert (usb / name).read_bytes() == (folder / "backups" / name).read_bytes()
    info = c.get("/api/backup/info").json()
    assert info["copy"]["name"] == name and info["copy"]["error"] is None
    usb.rename(tmp_path / "unplugged")  # the drive is gone: the backup itself still works, the page says why the copy didn't
    name = c.post("/api/backup").json()["name"]
    assert (folder / "backups" / name).exists() and not usb.exists()
    info = c.get("/api/backup/info").json()
    assert info["copy"] == {**info["copy"], "name": name, "error": "folder_missing"}
    assert c.put("/api/backup/copy-folder", json={"by": admin, "folder": ""}).json()["copy_folder"] is None
    assert c.get("/api/backup/info").json()["copy"] is None


def test_a_whole_backup_works_on_a_new_computer(client, tmp_path):
    c, folder = client
    filled_routines(c)
    c.post("/api/backup", json={})
    copy = sorted((folder / "backups").glob("household-*.db"))[-1]  # the one just made, not the day's automatic one
    target = tmp_path / "new"
    target.mkdir()
    (target / "household.db").write_bytes(copy.read_bytes())
    assert [r["name"] for r in TestClient(create_app(target, FakeReader())).get("/api/routines").json()] == ["Stretching"]


def test_about_says_the_version_and_how_much_room_each_part_takes(client):
    c, folder = client
    c.post("/api/people", json={"name": "Hanna"})
    confirm(c, scan(c))
    market_in(c, f"code,product_name,market,price\n{MILK},Milk,Aldi,0.99\n")
    c.post("/api/backup", json={})
    (folder / "import").mkdir(exist_ok=True)
    (folder / "import" / "list.csv").write_bytes(b"x" * 5000)
    a = c.get("/api/about").json()
    parts = {p["key"]: p["bytes"] for p in a["storage"]}
    assert set(parts) == {"database", "market", "backups", "before_update", "import", "exports", "other", "app"} and a["total"] == sum(parts.values())
    assert parts["database"] > 0 and parts["backups"] > 0 and parts["import"] == 5000 and parts["app"] > 100_000 and a["free"] > 0
    assert a["counts"] == {"receipts": 1, "products": 2, "people": 1, "market_products": 1, "market_prices": 1}
    assert re.fullmatch(r"\d+\.\d+\.\d+.*|\?", a["version"]) and a["data_dir"] == str(folder)


def test_a_second_copy_folder_is_all_or_nothing(client, tmp_path):
    c, folder = client
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    usb = tmp_path / "usb"
    usb.mkdir()
    conn = db.connect(folder / "household.db")
    conn.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, '{}', 'x')", (backups.COPY_STATUS,))
    conn.close()
    all_or_nothing(folder, "DELETE ON settings", "1", lambda: c.put("/api/backup/copy-folder", json={"by": admin, "folder": str(usb)}))


def test_storage_shows_each_part_where_it_is_and_agrees_with_about(client):
    """#8: Data and backup's Storage and About read one source: every part with its size, the paths from the running
    app (never hardcoded), and the disk's free space."""
    c, folder = client
    c.post("/api/people", json={"name": "Hanna"})
    c.post("/api/backup")
    (folder / "backups" / "before-migration-v1-to-v2-20200101-000000.db").write_bytes(b"x" * 3000)
    (folder / "caddy").mkdir()
    (folder / "caddy" / "root.crt").write_bytes(b"x" * 700)
    u = c.get("/api/storage").json()
    part = {p["key"]: p for p in u["parts"]}
    assert u["folder"] == str(folder) and part["database"]["path"] == str(folder / "household.db")
    assert part["backups"]["path"] == str(folder / "backups") and part["backups"]["count"] >= 1
    assert part["before_update"] == {"key": "before_update", "bytes": 3000, "count": 1, "path": str(folder / "backups")}
    assert part["other"]["bytes"] == 700 and {"name": "caddy", "bytes": 700} in u["others"]
    assert u["keep"] == 10 and u["keep_choices"] == [3, 5, 10, 20, 30] and u["disk"]["free"] > 0 and u["inside"] is None
    a = c.get("/api/about").json()
    assert a["total"] == u["total"] and {p["key"]: p["bytes"] for p in a["storage"]} == {p["key"]: p["bytes"] for p in u["parts"]}


def test_an_admin_chooses_how_many_backups_are_kept(client):
    """#8: 10 until an admin chooses 3, 5, 20 or 30. Fewer removes the oldest at once; before-update copies stay."""
    c, folder = client
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    member = c.post("/api/people", json={"name": "Lena"}).json()["id"]
    conn = db.connect(folder / "household.db")
    conn.execute("UPDATE people SET role = 'member' WHERE id = ?", (member,))
    conn.close()
    (folder / "backups").mkdir(exist_ok=True)
    (folder / "backups" / "before-migration-v1-to-v2-20200101-000000.db").write_bytes(b"x")
    for _ in range(6):
        c.post("/api/backup")
    assert c.put("/api/settings/backup-keep", json={"by": member, "keep": 3}).status_code == 403
    assert c.put("/api/settings/backup-keep", json={"by": admin, "keep": 7}).status_code == 422
    had = len(list((folder / "backups").glob("household-*.db")))
    r = c.put("/api/settings/backup-keep", json={"by": admin, "keep": 3}).json()
    assert r == {"keep": 3, "removed": had - 3} and len(list((folder / "backups").glob("household-*.db"))) == 3
    c.post("/api/backup")
    assert len(list((folder / "backups").glob("household-*.db"))) == 3 and backups.keep(folder) == 3
    assert (folder / "backups" / "before-migration-v1-to-v2-20200101-000000.db").exists()
    assert c.get("/api/storage").json()["keep"] == 3


def test_in_docker_the_folder_on_the_computer_is_named():
    """#8: the app sees /data, the family needs the folder on the server: HOUSEHOLD_DATA_HOST, else the mount table."""
    line = "1234 1200 8:1 /home/hanna/yusri-fresh/data /data rw,relatime - ext4 /dev/sda1 rw"
    assert storage.host_folder(pathlib.Path("/data"), line) == "/home/hanna/yusri-fresh/data"
    assert storage.host_folder(pathlib.Path("/data"), "1 2 0:1 / /data rw - overlay overlay rw") is None


def test_clean_up_keeps_the_newest_backup_and_copy_and_nothing_else_is_touched(client, tmp_path):
    """#9: Clean up keeps the newest backup and the newest copy before an update, deletes the older ones, and says so
    first (Storage's "clean"). The live database and the second copy folder stay; only an admin may."""
    c, folder = client
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    member = c.post("/api/people", json={"name": "Lena"}).json()["id"]
    conn = db.connect(folder / "household.db")
    conn.execute("UPDATE people SET role = 'member' WHERE id = ?", (member,))
    conn.close()
    usb = tmp_path / "usb"
    usb.mkdir()
    c.put("/api/backup/copy-folder", json={"by": admin, "folder": str(usb)})
    for _ in range(4):
        c.post("/api/backup")
    bk = folder / "backups"
    for n, stamp in enumerate(("20250101-000000", "20250601-000000", "20251101-000000")):
        f = bk / f"before-migration-v{n}-to-v{n + 1}-{stamp}.db"
        f.write_bytes(b"x" * 1000)
        os.utime(f, (1_700_000_000 + n, 1_700_000_000 + n))
    newest = sorted(bk.glob("household-*.db"), key=lambda f: f.stat().st_mtime)[-1]
    had, on_usb = len(list(bk.glob("household-*.db"))), len(list(usb.glob("household-*.db")))
    plan = c.get("/api/storage").json()["clean"]
    assert plan["count"] == had - 1 + 2
    assert c.post("/api/backup/clean", json={"by": member}).status_code == 403
    r = c.post("/api/backup/clean", json={"by": admin}).json()
    assert r == {"removed": plan["count"], "freed": plan["bytes"]}
    assert list(bk.glob("household-*.db")) == [newest]
    assert [f.name for f in bk.glob("before-migration-*.db")] == ["before-migration-v2-to-v3-20251101-000000.db"]
    assert (folder / "household.db").exists() and len(list(usb.glob("household-*.db"))) == on_usb >= 4
    assert c.get("/api/storage").json()["clean"] == {"count": 0, "bytes": 0}


def test_a_backup_named_by_hand_never_stops_yusri_and_is_never_taken_for_the_newest(client):
    """On the Mac a copy named household-before-photo-steps-off-….db made every request fail: the daily backup read
    its name as a date. Now only the names Yusri gives count; the hand-named copy is kept as it is."""
    c, folder = client
    bk = folder / "backups"
    bk.mkdir(exist_ok=True)
    by_hand = bk / "household-before-photo-steps-off-20261118-012102.db"
    by_hand.write_bytes(b"kept by hand")
    assert c.get("/api/status").status_code == 200  # the day's backup is made, nothing fails
    assert backups.last_auto(folder) is not None and c.get("/api/backup").content != b"kept by hand"
    for _ in range(backups.KEEP_BACKUPS + 2):
        c.post("/api/backup")
    c.post("/api/backup/clean", json={"by": 0})
    backups.clean(folder)
    assert by_hand.exists() and by_hand.read_bytes() == b"kept by hand"
    assert len(backups.dated(bk)) == 1


# A full disk (24 Dec 2026), made up: SQLite's own limit on how many pages a file may have gives its real "disk is full" in the middle
# of the copy, and the plain file copy is told ENOSPC. The computer's disk is never filled.
@pytest.fixture
def full_disk(monkeypatch):
    real, tiny = db.sqlite3.connect, []

    def connect(target, *a, **k):
        conn = real(target, *a, **k)
        if str(target).endswith(".part"):
            tiny.append(str(target))
            return Tiny(conn)
        return conn

    class Tiny:
        """A copy that gets no further than 20 pages."""
        def __init__(self, conn):
            self.conn = conn

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def close(self):
            self.conn.close()

    class Source(db.sqlite3.Connection):
        def backup(self, target, **k):
            if not isinstance(target, Tiny):
                return super().backup(target, **k)
            target.conn.execute("PRAGMA max_page_count = 20")
            target.conn.execute("CREATE TABLE half (x)")
            target.conn.commit()  # something is on the disk already when it runs out
            target.conn.execute("INSERT INTO half VALUES (zeroblob(1000000))")  # SQLITE_FULL, from SQLite itself

    def opened(target, *a, **k):
        if not str(target).endswith(".part"):
            k.setdefault("factory", Source)
        return connect(target, *a, **k)

    monkeypatch.setattr(db.sqlite3, "connect", opened)
    return tiny


def left_behind(folder):
    return sorted(p.name for p in (folder / "backups").glob("*")) if (folder / "backups").exists() else []


def test_a_full_disk_is_said_and_leaves_no_half_backup(client, full_disk, caplog):
    c, folder = client
    before = left_behind(folder)
    r = c.post("/api/backup")
    assert (r.status_code, r.json()) == (507, {"detail": "disk_full"}) and full_disk
    assert left_behind(folder) == before and "the disk is full" in caplog.text
    if not before:
        assert c.get("/api/backup").status_code == 404  # nothing half-written is handed out


def test_the_last_whole_backup_stays_the_one_to_download(tmp_path, request):
    c = TestClient(create_app(tmp_path, FakeReader()))
    good = c.post("/api/backup").json()["name"]
    saved = c.get("/api/backup").content
    request.getfixturevalue("full_disk")
    assert c.post("/api/backup").status_code == 507
    r = c.get("/api/backup")
    assert good in r.headers["content-disposition"] and r.content == saved
    assert c.get("/api/backup/info").json()["count"] == len([n for n in left_behind(tmp_path) if n.startswith("household-")])


def test_the_daily_backup_logs_a_full_disk_and_nobody_waits_for_it(tmp_path, full_disk, caplog):
    c = TestClient(create_app(tmp_path, FakeReader()))
    for _ in range(3):
        assert c.get("/api/status").status_code == 200  # the home works on
    assert caplog.text.count("daily backup not made: the disk is full") == 1  # one try, not one with every tap
    assert left_behind(tmp_path) == []


def test_no_copy_before_an_update_means_no_update(tmp_path, monkeypatch, full_disk):
    path = tmp_path / "household.db"
    whole = db.MIGRATIONS
    monkeypatch.setattr(db, "MIGRATIONS", whole[:-1])
    db.create(path)
    monkeypatch.setattr(db, "MIGRATIONS", whole)
    with pytest.raises(db.DiskFull):
        db.create(path)
    assert db.connect(path).execute("PRAGMA user_version").fetchone()[0] == len(whole) - 1 and left_behind(tmp_path) == []


def test_a_home_is_not_marked_as_moved_without_its_backup(client, full_disk):
    c, folder = client
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    r = c.post("/api/move/out", json={"by": admin})
    assert (r.status_code, r.json()["detail"]) == (507, "disk_full")
    assert c.get("/api/status").json()["moved_out_at"] is None
    assert c.post("/api/people", json={"name": "Sara"}).status_code == 201  # still a home one can write in


def test_an_old_backup_that_finds_no_room_leaves_the_new_home_alone(tmp_path, monkeypatch, request):
    whole = db.MIGRATIONS
    monkeypatch.setattr(db, "MIGRATIONS", whole[:-1])
    db.create(tmp_path / "old.db")
    monkeypatch.setattr(db, "MIGRATIONS", whole)
    old = (tmp_path / "old.db").read_bytes()
    (tmp_path / "new").mkdir()
    c = TestClient(create_app(tmp_path / "new", FakeReader()))
    request.getfixturevalue("full_disk")
    r = c.post("/api/restore", files={"file": ("household.db", old)})
    assert (r.status_code, r.json()["detail"]) == (507, "disk_full")
    assert not (tmp_path / "new" / ".restore.db").exists() and c.post("/api/people", json={"name": "Hanna"}).status_code == 201


def test_a_second_copy_that_breaks_off_leaves_no_half_file(client, tmp_path, monkeypatch):
    c, folder = client
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    usb = tmp_path / "usb"
    usb.mkdir()
    c.put("/api/backup/copy-folder", json={"by": admin, "folder": str(usb)})

    def breaks_off(source, target):
        pathlib.Path(target).write_bytes(b"half")
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(backups.shutil, "copy2", breaks_off)
    assert c.post("/api/backup").status_code == 200  # the backup itself is made
    assert list(usb.iterdir()) == [] and c.get("/api/backup/info").json()["copy"]["error"] == "copy_failed"


def test_another_fault_is_not_called_a_full_disk(tmp_path):
    assert not db.is_disk_full(PermissionError(13, "no"), tmp_path) and db.is_disk_full(OSError(28, "full"), tmp_path)
    assert not db.is_disk_full(db.sqlite3.OperationalError("database is locked"), tmp_path)


def test_the_page_says_a_full_disk_in_every_language():
    for lang in ("en", "de", "fr", "es", "ar"):
        assert "err_disk_full:" in (WEB / "i18n" / f"{lang}.js").read_text(encoding="utf-8"), lang


def test_a_home_that_moved_earlier_stays_moved_when_another_try_fails(client, request):
    c, folder = client
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    assert c.post("/api/move/out", json={"by": admin}).status_code == 200
    moved = c.get("/api/status").json()["moved_out_at"]
    conn = db.connect(folder / "household.db")  # some time ago, so a new mark would differ
    with db.tx(conn):
        conn.execute("UPDATE settings SET value = '2026-12-01T10:00:00+00:00' WHERE key = 'moved_out_at'")
    conn.close()
    request.getfixturevalue("full_disk")
    r = c.post("/api/move/out", json={"by": admin})
    assert moved and r.status_code in (507, 409)
    assert c.get("/api/status").json()["moved_out_at"] == "2026-12-01T10:00:00+00:00"
    assert c.post("/api/people", json={"name": "Sara"}).status_code == 409  # still only to be read: two homes never live


def test_a_restored_older_backup_is_whole_when_it_takes_the_homes_place(tmp_path, monkeypatch):
    whole = db.MIGRATIONS
    monkeypatch.setattr(db, "MIGRATIONS", whole[:-3])
    db.create(tmp_path / "old.db")
    conn = db.connect(tmp_path / "old.db")
    with db.tx(conn):
        conn.executemany("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, '')", [(f"made_up_{n}", "x" * 500) for n in range(400)])
    conn.close()
    monkeypatch.setattr(db, "MIGRATIONS", whole)
    (tmp_path / "new").mkdir()
    c = TestClient(create_app(tmp_path / "new", FakeReader()))
    real, seen = os.replace, {}

    def look(source, target):
        source = pathlib.Path(source)
        if source.name == ".restore.db":
            wal = pathlib.Path(f"{source}-wal")
            seen["log"] = wal.stat().st_size if wal.exists() else 0
            (tmp_path / "alone.db").write_bytes(source.read_bytes())  # the one file, without anything beside it
        return real(source, target)

    monkeypatch.setattr(os, "replace", look)
    assert c.post("/api/restore", files={"file": ("household.db", (tmp_path / "old.db").read_bytes())}).status_code == 200
    alone = db.sqlite3.connect(tmp_path / "alone.db")
    rows = "SELECT COUNT(*) FROM settings WHERE key LIKE 'made_up_%'"
    assert seen["log"] == 0 and alone.execute("PRAGMA user_version").fetchone()[0] == len(whole) and alone.execute(rows).fetchone()[0] == 400
    assert alone.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    live = db.connect(tmp_path / "new" / "household.db")
    assert live.execute(rows).fetchone()[0] == 400 and live.execute("PRAGMA user_version").fetchone()[0] == len(whole)
    assert not list((tmp_path / "new").glob(".restore.db*"))


def test_a_restore_that_breaks_off_leaves_none_of_its_files(tmp_path, monkeypatch):
    db.create(tmp_path / "old.db")
    (tmp_path / "new").mkdir()
    c = TestClient(create_app(tmp_path / "new", FakeReader()), raise_server_exceptions=False)
    real = db.create

    def breaks(path):
        if path.name != ".restore.db":
            return real(path)
        for left in ("-wal", "-shm", "-journal"):
            pathlib.Path(f"{path}{left}").write_bytes(b"left")
        raise db.sqlite3.OperationalError("broke off")

    monkeypatch.setattr(db, "create", breaks)
    assert c.post("/api/restore", files={"file": ("household.db", (tmp_path / "old.db").read_bytes())}).status_code == 500
    assert not list((tmp_path / "new").glob(".restore.db*")) and c.post("/api/people", json={"name": "Hanna"}).status_code == 201


# A migration that finds the disk full, from SQLite itself: the file may grow no further.
NO_ROOM = "PRAGMA max_page_count = 1; CREATE TABLE half (x); INSERT INTO half VALUES (zeroblob(5000000))"


def older_backup(tmp_path, monkeypatch, *newer):
    """A backup from before these migrations, and an empty home that already has them to do."""
    whole = db.MIGRATIONS
    db.create(tmp_path / "old.db")
    c = TestClient(create_app(tmp_path / "new", FakeReader()))
    monkeypatch.setattr(db, "MIGRATIONS", [*whole, *newer])
    return c, {"file": ("household.db", (tmp_path / "old.db").read_bytes())}


def test_a_disk_that_fills_up_while_a_restored_backup_is_brought_up_to_date_is_said(tmp_path, monkeypatch):
    """It was a bare error 500, and the copy from before the migration stayed on the full disk."""
    c, file = older_backup(tmp_path, monkeypatch, NO_ROOM)
    r = c.post("/api/restore", files=file)
    assert (r.status_code, r.json()["detail"]) == (507, "disk_full")
    assert not [n for n in left_behind(tmp_path / "new") if n.startswith("before")] and not list((tmp_path / "new").glob(".restore*"))
    assert c.post("/api/people", json={"name": "Hanna"}).status_code == 201


def test_a_restore_that_gives_way_leaves_no_copy_behind(tmp_path, monkeypatch):
    c, file = older_backup(tmp_path, monkeypatch, "CREATE TABLE extra (x)")
    (tmp_path / "new" / "backups").mkdir(exist_ok=True)
    mine = tmp_path / "new" / "backups" / "before-migration-v1-to-v2-20200101-000000.db"
    mine.write_bytes(b"an earlier one")
    real = moving.check_backup

    def someone_arrives(path):
        c.post("/api/people", json={"name": "Lena"})
        return real(path)

    monkeypatch.setattr(moving, "check_backup", someone_arrives)
    assert c.post("/api/restore", files=file).status_code == 409
    assert [n for n in left_behind(tmp_path / "new") if n.startswith("before")] == [mine.name], "only what this try made goes"


def test_a_migration_that_breaks_off_closes_the_database(tmp_path, monkeypatch):
    path, opened = tmp_path / "household.db", []
    db.create(path)
    monkeypatch.setattr(db, "MIGRATIONS", [*db.MIGRATIONS, NO_ROOM])
    connect = db.connect
    monkeypatch.setattr(db, "connect", lambda p: opened.append(connect(p)) or opened[-1])
    with pytest.raises(db.sqlite3.OperationalError):
        db.create(path)
    with pytest.raises(db.sqlite3.ProgrammingError):
        opened[0].execute("SELECT 1")


def test_half_backups_from_a_power_cut_go_with_the_next_backup(client, tmp_path):
    c, folder = client
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    usb = tmp_path / "usb"
    usb.mkdir()
    c.put("/api/backup/copy-folder", json={"by": admin, "folder": str(usb)})
    bk = folder / "backups"
    bk.mkdir(exist_ok=True)
    old = [bk / "household-20200101-000000.db.part", bk / "household-20200101-000000.db.part-journal", bk / "before-migration-v1-to-v2-20200101-000000.db.part", usb / "household-20200101-000000.db.part"]
    stays = [bk / "household-20200102-000000.db.part", usb / "film.db.part", usb / "notes.txt"]  # one still being written, and the family's own files
    for f in old + stays:
        f.write_bytes(b"half")
    for f in [*old, usb / "film.db.part"]:
        os.utime(f, (1, 1))
    assert c.post("/api/backup").status_code == 200
    assert not [f for f in old if f.exists()] and all(f.exists() for f in stays)
