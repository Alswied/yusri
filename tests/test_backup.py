# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for backup, split from the old test_app.py (R3)."""
from shared import *  # noqa: F403

import os

from household import storage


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
