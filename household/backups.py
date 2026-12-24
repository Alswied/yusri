# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Backups: made by a tap, once a day on their own, and before every migration (see db.create). Each one can also be
copied to a second folder the family chose, such as a USB drive or a folder another computer syncs."""

import json
import logging
import pathlib
import re
import shutil
import sqlite3
import time
from datetime import date, datetime

from . import db

KEEP_BACKUPS = 10  # manual and daily backups together, unless an admin chose another number; before-migration-* files are never rotated
KEEP_CHOICES = (3, 5, 10, 20, 30)
KEEP_KEY = "backup_keep"
COPY_FOLDER = "backup_copy_folder"
COPY_STATUS = "backup_copy_status"


def today() -> date:
    return date.today()  # one place, so tests can move the clock


def folder(data_dir: pathlib.Path) -> pathlib.Path:
    return data_dir / "backups"


DATED = re.compile(r"household-\d{8}-\d{6}(-\d+)?(-auto)?\.db")  # the names make() gives, oldest first when sorted


def dated(where: pathlib.Path) -> list[pathlib.Path]:
    """The backups Yusri made itself, oldest first. A copy someone named by hand (household-before-….db) is never
    counted, rotated or cleaned up, and never taken for the newest backup."""
    return sorted(f for f in where.glob("household-*.db") if DATED.fullmatch(f.name)) if where.exists() else []


def keep(data_dir: pathlib.Path) -> int:
    """How many backups are kept: the admin's choice under Data and backup (#8), 10 until then."""
    try:
        with sqlite3.connect(f"file:{data_dir / 'household.db'}?mode=ro", uri=True) as c:
            row = c.execute("SELECT value FROM settings WHERE key = ?", (KEEP_KEY,)).fetchone()
    except sqlite3.Error:
        return KEEP_BACKUPS
    return int(row[0]) if row and str(row[0]).isdigit() and int(row[0]) in KEEP_CHOICES else KEEP_BACKUPS


def set_keep(conn: sqlite3.Connection, data_dir: pathlib.Path, count: int) -> int:
    """Saves the number and removes the oldest backups beyond it at once. Returns how many were removed."""
    if count not in KEEP_CHOICES:
        raise ValueError("keep_choice")
    _save(conn, KEEP_KEY, str(count))
    return rotate(folder(data_dir), count)


def rotate(where: pathlib.Path, most: int = KEEP_BACKUPS) -> int:
    gone = dated(where)[:-most]
    for old in gone:
        old.unlink()
    return len(gone)


OLD_PART = 3600  # seconds without a change: nobody is writing it any more


def sweep(where: pathlib.Path) -> None:
    """Half-written backups a power cut left behind (db.save_copy, copy): as big as the database, and shown nowhere. One that
    still grows belongs to a backup being made, so only an old one goes."""
    for part in where.glob("*.db.part*") if where.is_dir() else ():
        try:
            if re.match(r"(?:household|before)-", part.name) and time.time() - part.stat().st_mtime > OLD_PART:
                part.unlink()
        except OSError:  # gone already, or a drive that can only be read
            continue


def make(data_dir: pathlib.Path, auto: bool = False) -> pathlib.Path:
    """One backup in data/backups, rotated, and copied to the second folder if one is set."""
    where = folder(data_dir)
    sweep(where)
    target = where / f"household-{datetime.now():%Y%m%d-%H%M%S}{'-auto' if auto else ''}.db"
    if target.exists():  # two in the same second
        target = target.with_name(f"{target.stem}-{datetime.now():%f}.db")
    db.backup(data_dir / "household.db", target)
    rotate(where, keep(data_dir))
    copy(data_dir, target)
    return target


def clean(data_dir: pathlib.Path) -> dict:
    """Clean up (#9): keep the newest backup and the newest copy made before an update, delete every older one.
    The live database and the second copy folder (a USB drive) are never touched. Returns how many went and the bytes freed."""
    where, removed, freed = folder(data_dir), 0, 0
    for files in (dated(where), sorted(where.glob("before-migration-*.db")) if where.exists() else []):
        files = sorted(files, key=lambda f: f.stat().st_mtime)
        for old in files[:-1]:
            freed += old.stat().st_size
            old.unlink()
            removed += 1
    return {"removed": removed, "freed": freed}


def last_auto(data_dir: pathlib.Path) -> pathlib.Path | None:
    files = [f for f in dated(folder(data_dir)) if f.name.endswith("-auto.db")]
    return files[-1] if files else None


def made_on(file: pathlib.Path) -> date:
    return datetime.strptime(file.name[len("household-"):][:8], "%Y%m%d").date()


def daily(data_dir: pathlib.Path) -> pathlib.Path | None:
    """The day's automatic backup, if there isn't one yet. Called on every request, so the first one after midnight makes it."""
    last = last_auto(data_dir)
    if last and made_on(last) >= today():
        return None
    made = dated(folder(data_dir))
    if made and made_on(made[-1]) >= today():
        return None  # a backup from today already, such as the one Clean up kept: no second one the same day
    return make(data_dir, auto=True)


def _setting(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def _save(conn: sqlite3.Connection, key: str, value: str | None) -> None:
    if value is None:
        conn.execute("DELETE FROM settings WHERE key = ?", (key,))
    else:
        conn.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
                     "ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at", (key, value, db.now()))


def copy(data_dir: pathlib.Path, file: pathlib.Path) -> dict | None:
    """Copy one backup into the second folder. A missing folder (drive unplugged) is never created: that would fill the
    computer's own disk instead. The result, done or the error, is kept for the Data and backup page."""
    conn = db.connect(data_dir / "household.db")
    try:
        target = _setting(conn, COPY_FOLDER)
        if not target:
            return None
        where = pathlib.Path(target)
        status = {"at": db.now(), "name": file.name, "error": None}
        try:
            if not where.is_dir():
                raise FileNotFoundError(target)
            sweep(where)
            part = where / (file.name + ".part")  # its name only once it is whole, as in db.save_copy
            try:
                shutil.copy2(file, part)
                part.replace(where / file.name)
            finally:
                part.unlink(missing_ok=True)
            rotate(where, keep(data_dir))
        except FileNotFoundError:
            status["error"] = "folder_missing"
        except PermissionError:
            status["error"] = "not_allowed"
        except OSError:
            status["error"] = "copy_failed"  # full, read-only or the drive went away mid-copy
        try:
            _save(conn, COPY_STATUS, json.dumps(status))
        except sqlite3.Error:  # the backup itself is made: a note that can't be kept doesn't undo it
            logging.getLogger("yusri").exception("the result of the second copy was not kept")
        return status
    finally:
        conn.close()


def set_folder(conn: sqlite3.Connection, value: str) -> str | None:
    """Set or clear the second folder. Only an existing folder outside Yusri's own data folder is taken."""
    with db.tx(conn):
        value = value.strip()
        if not value:
            _save(conn, COPY_FOLDER, None)
            _save(conn, COPY_STATUS, None)
            return None
        where = pathlib.Path(value).expanduser()
        if not where.is_absolute():
            raise ValueError("folder_not_absolute")
        if not where.is_dir():
            raise ValueError("folder_missing")
        _save(conn, COPY_FOLDER, str(where))
        _save(conn, COPY_STATUS, None)
        return str(where)


def info(conn: sqlite3.Connection, data_dir: pathlib.Path) -> dict:
    files = sorted(dated(folder(data_dir)), key=lambda f: f.stat().st_mtime)
    auto = last_auto(data_dir)
    status = _setting(conn, COPY_STATUS)
    stamp = lambda f: datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="minutes") if f else None
    return {"last": stamp(files[-1]) if files else None, "last_auto": stamp(auto), "count": len(files),
            "before_migration": len(list(folder(data_dir).glob("before-migration-*.db"))),
            "copy_folder": _setting(conn, COPY_FOLDER), "copy": json.loads(status) if status else None}
