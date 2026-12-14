# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where Yusri keeps the family's data and how much room it takes (#8): the data folder, the database, the backups, the
copies made before updates, everything else in the folder, and the free space on that disk. Nothing is hardcoded:
the paths come from the running app, so they are right on any computer. In Docker the app only sees /data, so the
folder on the computer is read from HOUSEHOLD_DATA_HOST, or else from the container's own mount table."""

import os
import pathlib
import shutil
import sqlite3

from . import backups, secure

DB_FILES = ("household.db", "household.db-wal", "household.db-shm")


def size(p: pathlib.Path) -> int:
    """A file's size, or everything in a folder, without following links out of it."""
    try:
        if p.is_symlink():
            return 0
        if p.is_file():
            return p.stat().st_size
        return sum(f.stat().st_size for f in p.rglob("*") if f.is_file() and not f.is_symlink())
    except OSError:
        return 0


def host_folder(data_dir: pathlib.Path, mountinfo: str | None = None) -> str | None:
    """The data folder as the computer itself names it, when Yusri runs in Docker. None when unknown or not needed."""
    given = os.environ.get("HOUSEHOLD_DATA_HOST", "")
    if given.startswith("/") or (len(given) > 2 and given[1] == ":"):
        return given
    if mountinfo is None:
        if not secure.in_docker():
            return None
        try:
            mountinfo = pathlib.Path("/proc/self/mountinfo").read_text()
        except OSError:
            return None
    for line in mountinfo.splitlines():
        f = line.split()
        if len(f) > 4 and f[4] == str(data_dir) and f[3] not in ("/", ""):
            return f[3].replace("\\040", " ")  # a bind mount: the folder it comes from on the computer
    return None


def market_bytes(conn: sqlite3.Connection) -> int:
    """How much of the database is market data; 0 when this SQLite build can't say."""
    try:
        return conn.execute("SELECT COALESCE(SUM(pgsize), 0) FROM dbstat WHERE name LIKE 'market%' OR name LIKE 'sqlite_autoindex_market%'").fetchone()[0]
    except sqlite3.Error:
        return 0


def usage(conn: sqlite3.Connection, data_dir: pathlib.Path, app_dir: pathlib.Path | None = None) -> dict:
    """Sizes in bytes and paths, part by part: one source for About, Data and backup and Ask, so they always agree."""
    shown = host_folder(data_dir)
    base = pathlib.PurePosixPath(shown) if shown and shown.startswith("/") else pathlib.PureWindowsPath(shown) if shown else data_dir
    where = lambda *parts: str(base.joinpath(*parts))  # noqa: E731  a path as the computer names it
    bk = backups.folder(data_dir)
    kept = backups.dated(bk)
    before = sorted(bk.glob("before-migration-*.db")) if bk.exists() else []
    database, market = sum(size(data_dir / n) for n in DB_FILES), market_bytes(conn)
    known = {*(data_dir / n for n in DB_FILES), bk, data_dir / "import", data_dir / "exports", data_dir / "training"}
    others = sorted(({"name": p.name, "bytes": size(p)} for p in data_dir.iterdir() if p not in known and p.name != ".DS_Store"),
                    key=lambda o: -o["bytes"]) if data_dir.exists() else []
    loose = size(bk) - sum(size(f) for f in kept + before) if bk.exists() else 0  # a file someone put in the backups folder
    parts = [
        {"key": "database", "bytes": max(database - market, 0), "path": where("household.db")},
        {"key": "market", "bytes": market, "path": where("household.db")},
        {"key": "backups", "bytes": sum(size(f) for f in kept), "count": len(kept), "path": where("backups")},
        {"key": "before_update", "bytes": sum(size(f) for f in before), "count": len(before), "path": where("backups")},
        {"key": "import", "bytes": size(data_dir / "import"), "path": where("import")},
        {"key": "exports", "bytes": size(data_dir / "exports"), "path": where("exports")},
        {"key": "other", "bytes": sum(o["bytes"] for o in others) + loose, "path": where()},
    ]
    if (data_dir / "training").is_dir():  # training data (ML8): shown only once something was kept
        parts.append({"key": "training", "bytes": size(data_dir / "training"), "path": where("training")})
    if app_dir:
        parts.append({"key": "app", "bytes": size(app_dir), "path": None if secure.in_docker() else str(app_dir)})
    try:
        disk = shutil.disk_usage(data_dir)
        room = {"total": disk.total, "free": disk.free}
    except OSError:
        room = None
    spare = [f for group in (kept, before) for f in sorted(group, key=lambda f: f.stat().st_mtime)[:-1]]  # what Clean up deletes
    copy = conn.execute("SELECT value FROM settings WHERE key = ?", (backups.COPY_FOLDER,)).fetchone()
    return {"folder": where(), "in_docker": secure.in_docker(), "inside": str(data_dir) if shown else None,
            "parts": parts, "others": others[:8], "total": sum(p["bytes"] for p in parts), "disk": room,
            "keep": backups.keep(data_dir), "keep_choices": list(backups.KEEP_CHOICES),
            "clean": {"count": len(spare), "bytes": sum(size(f) for f in spare)},
            "copy_folder": copy["value"] if copy else None}
