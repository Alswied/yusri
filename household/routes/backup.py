# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Data and backup: the purchases file, backups, the second copy and moving computers. Registered by create_app in household/server.py; see household/routes/__init__.py."""

import csv
import io
import os
import pathlib

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from starlette.concurrency import run_in_threadpool

from .. import backup_box, backups, db, moving, storage
from ..details import minor_sql
from ..schemas import ByIn, CopyFolderIn, KeepIn
from ..server import MAX_BACKUP, WEB


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    apply_place = ctx.apply_place
    changes = ctx.changes
    data_dir = ctx.data_dir
    keep_alive = ctx.keep_alive
    path = ctx.path
    reader = ctx.reader
    save_setting = ctx.save_setting
    setting = ctx.setting
    admin_or_403 = lambda *a, **k: ctx.admin_or_403(*a, **k)  # noqa: E731

    @router.get("/api/export/purchases.csv")
    def export(c: Db):
        """Every purchase as a CSV file."""
        rows = c.execute(
            "SELECT v.purchased_on, v.store, v.branch, v.product, n.en, n.de, v.brand, v.barcode, p.raw_name, v.category, v.quantity, "
            "v.unit, v.pack_amount, v.pack_unit, v.price_cents * 1.0 / " + minor_sql("v.currency") + ", v.currency, v.price_terms, v.produced_on, "
            "v.expires_on, v.note FROM v_purchases v JOIN purchases p ON p.id = v.purchase_id "
            "LEFT JOIN names n ON n.id = (SELECT id FROM names WHERE en = v.product OR de = v.product LIMIT 1) "
            "ORDER BY v.purchased_on, v.purchase_id").fetchall()
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["date", "store", "branch", "product", "name_en", "name_de", "brand", "barcode", "receipt_name", "category", "quantity",
                         "unit", "pack_amount", "pack_unit", "price", "currency", "price_terms", "produced_on",
                         "expires_on", "note"])
        writer.writerows(tuple(r) for r in rows)
        return Response(out.getvalue(), media_type="text/csv",
                        headers={"content-disposition": 'attachment; filename="yusri-purchases.csv"'})

    def backup_now() -> pathlib.Path:
        try:
            return backups.make(data_dir)
        except db.DiskFull as exc:
            raise HTTPException(507, "disk_full") from exc

    @router.post("/api/backup")
    def make_backup():
        """Makes a backup of the whole database now. On a full disk it answers 507 `disk_full` and leaves nothing behind."""
        target = backup_now()
        return {"name": target.name}

    @router.get("/api/backup/info")
    def backup_info(c: Db):
        """When the last backup was made and where copies go."""
        return backups.info(c, data_dir)

    @router.get("/api/storage")
    def storage_usage(c: Db):
        """How much room Yusri takes, part by part, where each part is, and the disk's free space."""
        return storage.usage(c, data_dir, WEB.parent)

    @router.post("/api/backup/clean")
    def clean_backups(body: ByIn, c: Db):
        """Keeps the newest backup and the newest copy before an update, and deletes the older ones."""
        admin_or_403(c, body.by)
        return backups.clean(data_dir)

    @router.put("/api/settings/backup-keep")
    def set_backup_keep(body: KeepIn, c: Db):
        """How many backups to keep. Lowering it removes the oldest beyond it at once."""
        admin_or_403(c, body.by)
        try:
            removed = backups.set_keep(c, data_dir, body.keep)
        except ValueError as e:
            raise HTTPException(422, str(e))
        return {"keep": body.keep, "removed": removed}

    @router.put("/api/backup/copy-folder")
    def set_copy_folder(body: CopyFolderIn, c: Db):
        """Sets a folder, such as a USB stick, that gets a copy of every backup."""
        admin_or_403(c, body.by)  # a path on this computer: not something any tap should change
        try:
            backups.set_folder(c, body.folder)
        except ValueError as e:
            raise HTTPException(422, str(e))
        return backups.info(c, data_dir)

    @router.get("/api/data/counts")
    def data_counts(c: Db):
        """What this home holds, to compare an old and a new computer after a move (proof/compare_db.py)."""
        return moving.counts(c)

    @router.post("/api/move/out")
    def move_out(body: ByIn, c: Db):
        """The backup for moving. This computer is marked as the old one first, so on its next start it says the family
        moved instead of carrying on as a second live copy. The mark is cleared on the new computer when it restores."""
        admin_or_403(c, body.by)
        before = setting("moved_out_at")
        with db.tx(c):
            save_setting(c, "moved_out_at", db.now())
        try:
            target = backup_now()
        except BaseException:  # no backup, so nothing changed: a home still in use stays so, and one that moved earlier stays moved
            with db.tx(c):
                if before is None:
                    c.execute("DELETE FROM settings WHERE key = 'moved_out_at'")
                else:
                    save_setting(c, "moved_out_at", before)
            raise
        return {"name": target.name, "counts": moving.counts(c)}

    @router.post("/api/move/stay")
    def move_stay(body: ByIn, c: Db):
        """An admin chose to keep using this computer after all (FN-12): it becomes a live home again, beside the new
        one, and the page warns first that the two then drift apart."""
        admin_or_403(c, body.by)
        with db.tx(c):
            c.execute("DELETE FROM settings WHERE key = 'moved_out_at'")
        return {"ok": True}

    @router.post("/api/restore")
    async def restore(file: UploadFile = File(...), password: str = Form("")):
        """Start a new home from a backup: only while this home is empty, so nothing the family typed here is lost.
        The file is checked, brought up to this version, and becomes this computer's data. A backup the iPhone locked
        needs its password: `backup_locked` without one, `backup_password` when it doesn't open the file."""
        c = db.connect(path)
        try:
            if not moving.is_empty(c):
                raise HTTPException(409, "home_not_empty")
        finally:
            c.close()
        incoming = data_dir / ".restore.db"

        def drop_incoming():
            for left in ("", "-wal", "-shm", "-journal"):  # SQLite's own files beside it as well
                pathlib.Path(f"{incoming}{left}").unlink(missing_ok=True)

        copies = lambda: set((data_dir / "backups").glob("before-migration-*"))  # noqa: E731
        before = copies()

        def undo():
            """Nothing was restored, so nothing of the try stays: neither the file nor its copy from before the migration."""
            drop_incoming()
            for made in copies() - before:
                made.unlink(missing_ok=True)
        size, checked = 0, False
        locked = backup_box.is_box(await file.read(len(backup_box.MAGIC)))
        await file.seek(0)
        try:
            if locked:  # opened straight from the upload, so the disk holds the backup no more often than a plain one
                if file.size > MAX_BACKUP:
                    raise HTTPException(413, "too_large")
                try:
                    await run_in_threadpool(backup_box.open_box, file.file, file.size, incoming, password)
                except moving.NotABackup as exc:
                    raise HTTPException(422, str(exc)) from exc
            else:
                with open(incoming, "wb") as out:
                    while chunk := await file.read(1024 * 1024):
                        size += len(chunk)
                        if size > MAX_BACKUP:
                            raise HTTPException(413, "too_large")
                        out.write(chunk)
                        # A holiday photo or a film is known from its first bytes. Waiting for the whole upload wrote
                        # gigabytes of it to a disk that may not have gigabytes, and on a home computer that matters.
                        if size >= len(moving.SQLITE_HEADER) and not checked:
                            checked = True
                            out.flush()
                            if open(incoming, "rb").read(len(moving.SQLITE_HEADER)) != moving.SQLITE_HEADER:
                                raise HTTPException(422, "not_a_backup")
        except HTTPException:
            drop_incoming()
            raise
        except OSError as exc:
            drop_incoming()
            if db.is_disk_full(exc, data_dir):
                raise HTTPException(507, "disk_full") from exc
            raise
        try:
            await run_in_threadpool(moving.check_backup, incoming)
        except moving.NotABackup as exc:
            drop_incoming()
            raise HTTPException(422, str(exc)) from exc
        try:
            saved = db.create(incoming)  # an older backup is migrated, with its own before-migration copy, before it takes the home's place
            whole = db.connect(incoming)
            try:
                whole.execute("PRAGMA wal_checkpoint(TRUNCATE)")  # everything in the one file that is moved, nothing in a log beside it
            finally:
                whole.close()
        except BaseException as exc:
            undo()
            if isinstance(exc, db.DiskFull) or db.is_disk_full(exc, data_dir):  # the copy before the migration, or the migration itself
                raise HTTPException(507, "disk_full") from exc
            raise
        # Empty when the upload started is not empty now. A big backup takes a while to arrive, and somebody
        # sitting at the computer can add themselves in that time; before this check their row was quietly
        # overwritten, against this route's own promise. They typed something real and a backup can be restored
        # again, so the restore gives way.
        c = db.connect(path)
        try:
            if not moving.is_empty(c):
                undo()
                raise HTTPException(409, "home_not_empty")
        finally:
            c.close()
        for extra in ("-wal", "-shm"):
            pathlib.Path(f"{path}{extra}").unlink(missing_ok=True)
        os.replace(incoming, path)
        drop_incoming()
        if saved:
            backups.copy(data_dir, saved)
        c = db.connect(path)
        try:
            with db.tx(c):
                c.execute("DELETE FROM settings WHERE key = 'moved_out_at'")  # this is now the live copy
                save_setting(c, "restored_at", db.now())
            found = moving.counts(c)
        finally:
            c.close()
        reader.model = setting("model") or reader.model  # the family's choices come with the backup
        if hasattr(reader, "keep_alive"):
            reader.keep_alive = f"{keep_alive()}m"
        apply_place()
        changes["n"] += 1
        return {"restored": True, "counts": found}

    @router.get("/api/backup")
    def latest_backup():
        """Downloads the latest backup file."""
        files = backups.dated(data_dir / "backups")
        if not files:
            raise HTTPException(404, "no_backup")
        return FileResponse(files[-1], filename=files[-1].name, media_type="application/octet-stream")

    app.include_router(router)
