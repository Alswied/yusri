# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Training data, collected during normal use for a family that wants to fine-tune its own model by hand later
(docs/FINE_TUNING.md, ML8). Off by default: only an admin switches it on, under More → Settings → Data and backup → Training data,
and a family that never does sees no change at all. Yusri itself never trains a model and never uploads anything.

- **Checked questions.** When on, Ask shows ✓ / ✗ under each answer. ✓ marks the question and the action that answered
  it as right; ✗ saves what the person meant instead (one of `CHOICES`). Kept on the person's own `requests` rows
  (`checked`, `meant`). A child's questions are never collected.
- **Receipt photos**, a separate admin choice. A scanned photo waits in memory only (`Held`, a few at most) until the
  receipt is confirmed; then it is written to `data/training/receipts/<receipt id>.<ext>` beside `<receipt id>.json`,
  the answer built from what the person saved (store, date, total, items with name and price), in the format
  `scripts/export_training.py receipts` reads. A discarded scan is never written. The folder is outside the database,
  so backups, the move-out file and CSV exports never hold a photo.
"""

import json
import logging
import pathlib
import re
import threading

KEY = "training"
WORTH = {"ask": 200, "receipts": 100, "receipts_most": 200}  # roughly what's worth training on (docs/FINE_TUNING.md)
# What a person may say they meant after ✗: the actions the AI picks from (ask.CHOOSE), in plain words on the page.
CHOICES = ["pantry_add", "pantry_use", "pantry_note", "pantry_query", "medicine_add", "medicine_dispose", "medicine_query",
           "shopping_add", "shopping_query", "task_add", "task_query", "event_add", "calendar_query", "report",
           "routine_query", "waste_query", "kids_query", "app_help", "advise", "chat"]
KINDS = {b"\xff\xd8\xff": ".jpg", b"\x89PNG": ".png"}  # read from the photo itself, never from its name
FILE = re.compile(r"\d+\.(jpg|png|webp|heic|json)")  # what this module writes: delete-all removes only these
HOLD_COUNT, HOLD_BYTES = 10, 100 * 1024 * 1024  # photos waiting for a confirm, at most, in memory


def state(conn) -> dict:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (KEY,)).fetchone()
    saved = json.loads(row["value"]) if row else {}
    return {"on": bool(saved.get("on")), "photos": bool(saved.get("on") and saved.get("photos")),
            "by": saved.get("by"), "at": saved.get("at")}


def is_on(conn) -> bool:
    return state(conn)["on"]


def keeps_photos(conn) -> bool:
    return state(conn)["photos"]


def switch(conn, on: bool, photos: bool, by: int, at: str) -> None:
    """Switching collecting off also stops keeping photos; what was collected stays until someone deletes it."""
    value = {"on": on, "photos": bool(on and photos), "by": by, "at": at}
    conn.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
                 "ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at", (KEY, json.dumps(value), at))


def is_child(conn, person_id: int | None) -> bool:
    """A child as pin.who counts one: a birth date and not an admin. Nobody chosen counts as a child too: unknown."""
    if person_id is None:
        return True
    row = conn.execute("SELECT born_on, role FROM people WHERE id = ?", (person_id,)).fetchone()
    return not row or (bool(row["born_on"]) and row["role"] != "admin")


def may_check(conn, person_id: int | None) -> bool:
    """Whether Ask shows ✓ / ✗ to this person: collecting is on and they are a grown-up."""
    return is_on(conn) and not is_child(conn, person_id)


def folder(data_dir: pathlib.Path) -> pathlib.Path:
    return data_dir / "training" / "receipts"


def kind(data: bytes) -> str | None:
    """A photo's file ending from its first bytes. PDFs and anything unknown are not kept: the trainer needs images."""
    for magic, suffix in KINDS.items():
        if data.startswith(magic):
            return suffix
    if data[4:8] == b"ftyp" and data[8:12] in (b"heic", b"heix", b"mif1", b"msf1"):
        return ".heic"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


class Held:
    """Scanned photos waiting for their receipt to be confirmed, in memory only, by draft id. A restart forgets them,
    and so does a discarded draft. The oldest goes when more than HOLD_COUNT or HOLD_BYTES wait."""

    def __init__(self):
        self.photos: dict[int, tuple[bytes, str]] = {}
        self.lock = threading.Lock()

    def hold(self, draft_id: int, data: bytes) -> None:
        suffix = kind(data)
        if not suffix or len(data) > HOLD_BYTES:
            return
        with self.lock:
            self.photos[draft_id] = (data, suffix)
            while len(self.photos) > HOLD_COUNT or sum(len(d) for d, _ in self.photos.values()) > HOLD_BYTES:
                self.photos.pop(next(iter(self.photos)))

    def take(self, draft_id: int) -> tuple[bytes, str] | None:
        with self.lock:
            return self.photos.pop(draft_id, None)

    def drop(self, draft_id: int) -> None:
        self.take(draft_id)

    def clear(self) -> None:
        with self.lock:
            self.photos.clear()


def answer(body, exponent: int = 2) -> dict:
    """The answer file, from what the person saved after correcting: the receipt as printed, in whole currency units."""
    euros = lambda cents: None if cents is None else round(cents / 10 ** exponent, exponent)  # noqa: E731
    return {"store": body.store, "branch": body.branch, "date": body.date, "total": euros(body.total_cents),
            "items": [{"name": x.raw_name or x.name, "price": euros(x.price_cents), "quantity": x.quantity,
                       "barcode": x.barcode} for x in body.lines]}


def keep(data_dir: pathlib.Path, receipt_id: int, photo: tuple[bytes, str], body, exponent: int = 2) -> None:
    """Writes the photo and its answer file. Only ever called on confirm. The receipt is saved by then, so a photo that finds no
    room is left out, both files of it, and never makes the page say that nothing was saved."""
    where = folder(data_dir)
    data, suffix = photo
    try:
        where.mkdir(parents=True, exist_ok=True)
        (where / f"{int(receipt_id)}{suffix}").write_bytes(data)
        (where / f"{int(receipt_id)}.json").write_text(json.dumps(answer(body, exponent), ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as exc:
        logging.getLogger("yusri").error("the photo of receipt %s was not kept for training: %s", int(receipt_id), exc)
        forget(data_dir, receipt_id)


def _files(data_dir: pathlib.Path, receipt_id: int) -> list[pathlib.Path]:
    where = folder(data_dir)
    return [where / f"{int(receipt_id)}{s}" for s in (".jpg", ".png", ".webp", ".heic", ".json")]


def moved(data_dir: pathlib.Path, old: int, new: int, body) -> None:
    """A corrected receipt gets a new id: its kept photo follows, with the corrected answer."""
    for f in _files(data_dir, old):
        if f.exists() and f.suffix != ".json":
            keep(data_dir, new, (f.read_bytes(), f.suffix), body)
            forget(data_dir, old)
            return


def forget(data_dir: pathlib.Path, receipt_id: int) -> None:
    """A deleted receipt's photo and answer go too."""
    for f in _files(data_dir, receipt_id):
        f.unlink(missing_ok=True)


def photos(data_dir: pathlib.Path) -> list[pathlib.Path]:
    where = folder(data_dir)
    return sorted(f for f in where.iterdir() if FILE.fullmatch(f.name) and f.suffix != ".json" and not f.is_symlink()) if where.is_dir() else []


def room(data_dir: pathlib.Path) -> int:
    where = folder(data_dir)
    return sum(f.stat().st_size for f in where.iterdir() if FILE.fullmatch(f.name) and f.is_file() and not f.is_symlink()) if where.is_dir() else 0


def counts(conn, data_dir: pathlib.Path) -> dict:
    """What has been collected so far, against what's worth training on."""
    row = conn.execute("SELECT COUNT(*) FILTER (WHERE checked = 'right') AS right, "
                       "COUNT(*) FILTER (WHERE checked = 'wrong' AND meant IS NOT NULL) AS corrected, "
                       "COUNT(*) FILTER (WHERE checked = 'wrong' AND meant IS NULL) AS unsure FROM requests").fetchone()
    return {"right": row["right"], "corrected": row["corrected"], "unsure": row["unsure"],
            "questions": row["right"] + row["corrected"], "receipts": len(photos(data_dir)),
            "bytes": room(data_dir), "worth": WORTH}


def delete_all(conn, data_dir: pathlib.Path, held: Held) -> dict:
    """Every ✓ / ✗ and every kept photo with its answer file. The questions themselves stay, as before."""
    marks = conn.execute("UPDATE requests SET checked = NULL, meant = NULL, checked_at = NULL WHERE checked IS NOT NULL").rowcount
    files = 0
    where = folder(data_dir)
    if where.is_dir():
        for f in where.iterdir():
            if FILE.fullmatch(f.name) and (f.is_file() or f.is_symlink()):
                f.unlink()
                files += 1
    held.clear()
    return {"marks": marks, "files": files}
