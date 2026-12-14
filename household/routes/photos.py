# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Private photo library and idle slideshow; no static media or AI processing."""
from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from .. import db, photos, pin
from ..schemas import AlbumIn, PhotoOrderIn, PhotoSelectionIn


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db

    def guard(admin=True):
        me = pin.signed_in.get()
        if not me:
            raise HTTPException(401, "who_needed")
        if me["child"] or (admin and me["role"] != "admin"):
            raise HTTPException(403, "admin_only")

    def checked(c, ids):
        if len(set(ids)) != len(ids) or any(not c.execute("SELECT 1 FROM photos WHERE id=?", (i,)).fetchone() for i in ids):
            raise HTTPException(409, "photo_changed")

    @router.get("/api/photos")
    def get_photos(c: Db):
        """Admin-only photo metadata, albums, storage usage and limits."""
        guard()
        return photos.library(c)

    @router.post("/api/photos")
    async def upload_photo(c: Db, file: UploadFile):
        """Upload one photograph, normalize it without metadata, and deduplicate it atomically."""
        guard()
        try:
            raw = await file.read(photos.MAX_UPLOAD + 1)
        finally:
            await file.close()
        item = await run_in_threadpool(photos.prepare, raw, file.filename or "photo")
        with db.tx(c):
            old = c.execute("SELECT id FROM photos WHERE digest=?", (item["digest"],)).fetchone()
            if old:
                return {"id": old["id"], "duplicate": True}
            count, used = c.execute("SELECT count(*),COALESCE(sum(length(image)+length(thumbnail)),0) FROM photos").fetchone()
            if count >= photos.MAX_PHOTOS or used + len(item["image"]) + len(item["thumbnail"]) > photos.MAX_STORED:
                raise HTTPException(413, "photo_limit")
            position = c.execute("SELECT COALESCE(max(position),0)+1 FROM photos").fetchone()[0]
            row = c.execute("INSERT INTO photos(name,digest,image,thumbnail,width,height,position,created_at) VALUES (:name,:digest,:image,:thumbnail,:width,:height,:position,:created_at)", item | {"position": position, "created_at": db.now()})
            return {"id": row.lastrowid, "duplicate": False}

    @router.get("/api/photos/slideshow")
    def slideshow(c: Db):
        """Featured photos in manual order, available only to signed-in adults."""
        guard(False)
        data = photos.library(c)
        return {"photos": [{"id": r["id"], "albums": r["albums"]} for r in data["photos"] if r["featured"]]}

    @router.put("/api/photos/selection")
    def update_selection(body: PhotoSelectionIn, c: Db):
        """Feature selected photos or add/remove them from an album in one transaction."""
        guard()
        with db.tx(c):
            checked(c, body.ids)
            if body.album_id is not None and not c.execute("SELECT 1 FROM photo_albums WHERE id=?", (body.album_id,)).fetchone():
                raise HTTPException(409, "photo_changed")
            for pid in body.ids:
                if body.featured is not None:
                    c.execute("UPDATE photos SET featured=? WHERE id=?", (body.featured, pid))
                if body.album_id is not None:
                    if body.remove_album:
                        c.execute("DELETE FROM photo_album_items WHERE photo_id=? AND album_id=?", (pid, body.album_id))
                    else:
                        c.execute("INSERT OR IGNORE INTO photo_album_items (photo_id, album_id) VALUES (?, ?)",
                                  (pid, body.album_id))
        return {"ok": True}

    @router.delete("/api/photos/selection")
    def delete_selection(body: PhotoOrderIn, c: Db):
        """Delete selected photographs and their album memberships atomically."""
        guard()
        with db.tx(c):
            checked(c, body.ids)
            c.executemany("DELETE FROM photos WHERE id=?", [(i,) for i in body.ids])
        return {"ok": True}

    @router.put("/api/photos/order")
    def reorder(body: PhotoOrderIn, c: Db):
        """Reorder photos within their existing slots, preserving omitted photos and concurrent additions."""
        guard()
        with db.tx(c):
            checked(c, body.ids)
            slots = sorted(c.execute("SELECT position FROM photos WHERE id=?", (i,)).fetchone()[0] for i in body.ids)
            c.executemany("UPDATE photos SET position=? WHERE id=?", list(zip(slots, body.ids)))
        return {"ok": True}

    @router.get("/api/photos/{pid}/image")
    def media(pid: int, c: Db, thumbnail: bool = False):
        """Protected JPEG bytes, never cached by the browser or service worker."""
        guard(False)
        row = c.execute("SELECT thumbnail FROM photos WHERE id=?" if thumbnail else "SELECT image FROM photos WHERE id=?", (pid,)).fetchone()
        if not row:
            raise HTTPException(404, "not_found")
        return Response(bytes(row[0]), media_type="image/jpeg", headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})

    @router.post("/api/photo-albums")
    def add_album(body: AlbumIn, c: Db):
        """Create a photo album without moving or duplicating image bytes."""
        guard()
        name = body.name.strip()
        if not name:
            raise HTTPException(422, "photo_album_name")
        with db.tx(c):
            if c.execute("SELECT count(*) FROM photo_albums").fetchone()[0] >= 100:
                raise HTTPException(413, "photo_limit")
            row = c.execute("INSERT INTO photo_albums(name) VALUES (?)", (name,))
        return {"id": row.lastrowid}

    @router.put("/api/photo-albums/{aid}")
    def rename_album(aid: int, body: AlbumIn, c: Db):
        """Rename an album without changing its photos."""
        guard()
        if not body.name.strip():
            raise HTTPException(422, "photo_album_name")
        with db.tx(c):
            if not c.execute("UPDATE photo_albums SET name=? WHERE id=?", (body.name.strip(), aid)).rowcount:
                raise HTTPException(404, "not_found")
        return {"ok": True}

    @router.delete("/api/photo-albums/{aid}")
    def delete_album(aid: int, c: Db):
        """Delete an album while keeping its photographs in the library."""
        guard()
        with db.tx(c):
            if not c.execute("DELETE FROM photo_albums WHERE id=?", (aid,)).rowcount:
                raise HTTPException(404, "not_found")
        return {"ok": True}

    app.include_router(router)
