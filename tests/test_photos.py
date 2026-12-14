# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic images only: photo privacy, normalization, atomic edits and backup integrity."""
import io

import pytest
from PIL import Image
from shared import FakeReader, TestClient

from household import db, photos
from household.server import create_app


def picture(color="red", exif=False):
    data = io.BytesIO()
    image = Image.new("RGB", (80, 40), color)
    meta = Image.Exif()
    if exif:
        meta[274] = 6
        meta[270] = "private synthetic metadata"
    image.save(data, "JPEG", exif=meta)
    return data.getvalue()


@pytest.fixture
def library(tmp_path):
    app = create_app(tmp_path, FakeReader())
    admin = TestClient(app)
    ids = [admin.post("/api/people", json={"name": n}).json()["id"] for n in ("Alex", "Robin", "Selim")]
    admin.post("/api/kids", json={"person_id": ids[2], "born_on": "2019-01-01", "language": "en"})
    assert admin.post("/api/session", json={"person_id": ids[0]}).status_code == 200
    return app, admin, ids, tmp_path


def upload(c, color="red", name="photo.jpg", raw=None):
    return c.post("/api/photos", files={"file": (name, raw if raw is not None else picture(color), "image/jpeg")})


def test_normalized_deduplicated_private_image(library):
    _, c, _, folder = library
    raw = picture(exif=True)
    first = upload(c, name="../../private\\holiday.jpg", raw=raw).json()
    assert first["duplicate"] is False
    assert upload(c, raw=raw).json() == {"id": first["id"], "duplicate": True}
    meta = c.get("/api/photos").json()["photos"][0]
    assert meta["name"] == "holiday.jpg"
    assert (meta["width"], meta["height"]) == (40, 80)
    r = c.get(f"/api/photos/{first['id']}/image")
    assert r.headers["cache-control"] == "no-store"
    assert r.headers["content-type"] == "image/jpeg"
    with Image.open(io.BytesIO(r.content)) as im:
        assert not im.getexif()
    assert b"private synthetic metadata" not in r.content
    assert not list(folder.glob("*.jpg"))
    assert c.get(f"/api/photos/{first['id']}/image?thumbnail=true").status_code == 200


@pytest.mark.parametrize("raw", [b"<svg onload='evil()'></svg>", b"not an image", b"\xff\xd8\xff broken"])
def test_invalid_upload_never_creates_rows(library, raw):
    _, c, _, _ = library
    assert upload(c, raw=raw).status_code == 422
    assert c.get("/api/photos").json()["photos"] == []


def test_upload_and_pixel_limits(library, monkeypatch):
    _, c, _, _ = library
    monkeypatch.setattr(photos, "MAX_UPLOAD", 100)
    assert upload(c).status_code == 413
    monkeypatch.setattr(photos, "MAX_UPLOAD", 25 * 1024 * 1024)
    monkeypatch.setattr(photos, "MAX_PIXELS", 100)
    assert upload(c).status_code == 422


def test_quotas_and_duplicate_at_limit(library, monkeypatch):
    _, c, _, _ = library
    monkeypatch.setattr(photos, "MAX_PHOTOS", 1)
    assert upload(c).status_code == 200
    assert upload(c).json()["duplicate"]
    assert upload(c, "blue").status_code == 413
    monkeypatch.setattr(photos, "MAX_PHOTOS", 1000)
    monkeypatch.setattr(photos, "MAX_STORED", 1)
    assert upload(c, "blue").status_code == 413
    assert len(c.get("/api/photos").json()["photos"]) == 1


def test_album_membership_feature_order_and_deletion(library):
    _, c, _, folder = library
    ids = [upload(c, color).json()["id"] for color in ("red", "blue", "green")]
    aid = c.post("/api/photo-albums", json={"name": "Holiday"}).json()["id"]
    assert c.put("/api/photos/selection", json={"ids": ids[:2], "album_id": aid, "featured": False}).status_code == 200
    assert c.get("/api/photos/slideshow").json() == {"photos": [{"id": ids[2], "albums": []}]}
    assert c.put("/api/photos/selection", json={"ids": [ids[0]], "album_id": aid, "remove_album": True}).status_code == 200
    rows = c.get("/api/photos").json()["photos"]
    assert rows[0]["albums"] == [] and rows[1]["albums"] == [aid]
    assert c.put("/api/photos/order", json={"ids": [ids[2], ids[0]]}).status_code == 200
    assert [p["id"] for p in c.get("/api/photos").json()["photos"]] == [ids[2], ids[1], ids[0]]
    assert c.put(f"/api/photo-albums/{aid}", json={"name": "Winter"}).status_code == 200
    assert c.delete(f"/api/photo-albums/{aid}").status_code == 200
    assert len(c.get("/api/photos").json()["photos"]) == 3
    assert c.request("DELETE", "/api/photos/selection", json={"ids": ids[:2]}).status_code == 200
    con = db.connect(folder / "household.db")
    assert con.execute("SELECT count(*) FROM photo_album_items").fetchone()[0] == 0
    assert not con.execute("PRAGMA foreign_key_check").fetchall()
    con.close()
    assert c.get(f"/api/photos/{ids[0]}/image").status_code == 404


@pytest.mark.parametrize("path,method,body", [
    ("selection", "PUT", {"featured": False}), ("selection", "DELETE", {}), ("order", "PUT", {})])
def test_invalid_bulk_edit_is_atomic(library, path, method, body):
    _, c, _, _ = library
    pid = upload(c).json()["id"]
    before = c.get("/api/photos").json()
    for ids in ([pid, 999999], [pid, pid]):
        assert c.request(method, f"/api/photos/{path}", json={"ids": ids, **body}).status_code == 409
        assert c.get("/api/photos").json() == before
    assert c.put("/api/photos/selection", json={"ids": [pid], "featured": False, "album_id": 999999}).status_code == 409
    assert c.get("/api/photos").json() == before


def test_photo_permissions_even_without_any_pin(library):
    app, admin, ids, _ = library
    pid = upload(admin).json()["id"]
    for index in (None, 1, 2):
        c = TestClient(app)
        if index is not None:
            assert c.post("/api/session", json={"person_id": ids[index]}).status_code == 200
        for method, url, body in [("GET", "/api/photos", None), ("POST", "/api/photo-albums", {"name": "Private"}),
                                  ("PUT", "/api/photos/order", {"ids": [pid]}),
                                  ("PUT", "/api/photos/selection", {"ids": [pid], "featured": False}),
                                  ("DELETE", "/api/photos/selection", {"ids": [pid]}),
                                  ("PUT", "/api/photo-albums/1", {"name": "Other"}), ("DELETE", "/api/photo-albums/1", None)]:
            assert c.request(method, url, json=body).status_code in (401, 403)
        assert upload(c).status_code in (401, 403)
        expected = 200 if index == 1 else (401 if index is None else 403)
        assert c.get("/api/photos/slideshow").status_code == expected
        assert c.get(f"/api/photos/{pid}/image").status_code == expected
        assert c.get(f"/api/photos/{pid}/image?thumbnail=true").status_code == expected
    assert admin.delete("/api/session").status_code == 200
    assert admin.get(f"/api/photos/{pid}/image").status_code == 401


def test_backup_contains_library_and_album_relationships(library, tmp_path):
    _, c, _, folder = library
    pid = upload(c).json()["id"]
    aid = c.post("/api/photo-albums", json={"name": "Keepsakes"}).json()["id"]
    c.put("/api/photos/selection", json={"ids": [pid], "album_id": aid})
    target = tmp_path / "restored.db"
    db.backup(folder / "household.db", target)
    restored = db.connect(target)
    assert photos.library(restored) == c.get("/api/photos").json()
    assert restored.execute("SELECT image FROM photos WHERE id=?", (pid,)).fetchone()[0] == c.get(f"/api/photos/{pid}/image").content
    assert not restored.execute("PRAGMA foreign_key_check").fetchall()
    restored.close()


def test_whitespace_album_rejected(library):
    _, c, _, _ = library
    assert c.post("/api/photo-albums", json={"name": "   "}).status_code == 422


@pytest.mark.parametrize("format", ["PNG", "WEBP"])
def test_phone_desktop_image_formats_are_reencoded(library, format):
    _, c, _, _ = library
    raw = io.BytesIO()
    Image.new("RGB", (400, 200), "purple").save(raw, format)
    r = upload(c, name="picture." + format.lower(), raw=raw.getvalue())
    assert r.status_code == 200
    media = c.get(f"/api/photos/{r.json()['id']}/image")
    with Image.open(io.BytesIO(media.content)) as image:
        assert image.format == "JPEG" and image.size == (400, 200)
    thumbnail = c.get(f"/api/photos/{r.json()['id']}/image?thumbnail=true")
    with Image.open(io.BytesIO(thumbnail.content)) as image:
        assert image.size == (320, 160)


def test_upgrade_from_pre_photo_database_is_additive_and_backed_up(tmp_path):
    path = tmp_path / "household.db"
    old = db.connect(path)
    for number, migration in enumerate(db.MIGRATIONS[:49], 1):
        old.executescript(f"BEGIN; {migration}; PRAGMA user_version={number}; COMMIT;")
    old.execute("INSERT INTO people(name,language,role,created_at) VALUES ('Alex','en','admin',?)", (db.now(),))
    old.close()
    saved = db.create(path)
    assert saved and saved.is_file()
    before = db.connect(saved)
    assert before.execute("PRAGMA user_version").fetchone()[0] == 49
    assert before.execute("SELECT name FROM people").fetchone()[0] == "Alex"
    before.close()
    current = db.connect(path)
    assert current.execute("PRAGMA user_version").fetchone()[0] == len(db.MIGRATIONS)
    assert current.execute("SELECT name FROM people").fetchone()[0] == "Alex"
    assert photos.library(current)["photos"] == []
    assert not current.execute("PRAGMA foreign_key_check").fetchall()
    current.close()
    assert db.create(path) is None
