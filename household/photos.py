# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Deliberately uploaded photographs, separate from ephemeral scans and AI training."""
import hashlib
import io
import re
import warnings

from fastapi import HTTPException
from PIL import Image, ImageOps
from pi_heif import register_heif_opener

register_heif_opener()

MAX_UPLOAD = 25 * 1024 * 1024
MAX_PIXELS = 60_000_000
MAX_PHOTOS = 1000
MAX_STORED = 512 * 1024 * 1024


def prepare(raw: bytes, filename: str) -> dict:
    """Decode, orient and re-encode without EXIF/GPS; neither raw uploads nor filenames become paths."""
    if len(raw) > MAX_UPLOAD:
        raise HTTPException(413, "photo_too_large")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as source:
                if source.format not in {"JPEG", "PNG", "WEBP", "HEIF"} or source.width * source.height > MAX_PIXELS:
                    raise ValueError
                image = ImageOps.exif_transpose(source).convert("RGB")
                image.thumbnail((2560, 2560))
                # A fresh image discards all source metadata, including ICC/XMP.
                clean = Image.new("RGB", image.size)
                clean.paste(image)
                full = io.BytesIO()
                clean.save(full, "JPEG", quality=85)
                clean.thumbnail((320, 320))
                thumb = io.BytesIO()
                clean.save(thumb, "JPEG", quality=75)
                name = re.sub(r"[\x00-\x1f\x7f]", "", filename.replace("\\", "/").split("/")[-1])[:120] or "photo"
                return dict(name=name, image=full.getvalue(), thumbnail=thumb.getvalue(), width=image.width,
                            height=image.height, digest=hashlib.sha256(full.getvalue()).hexdigest())
    except (OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(422, "photo_invalid") from None


def library(c) -> dict:
    """Metadata only; protected media endpoints deliver the bytes."""
    photos = [dict(r) for r in c.execute("SELECT id,name,width,height,featured,position,created_at,length(image)+length(thumbnail) AS bytes FROM photos ORDER BY position,id")]
    memberships = {}
    for item in c.execute("SELECT photo_id,album_id FROM photo_album_items ORDER BY photo_id,album_id"):
        memberships.setdefault(item["photo_id"], []).append(item["album_id"])
    for row in photos:
        row["albums"] = memberships.get(row["id"], [])
    return {"photos": photos, "albums": [dict(r) for r in c.execute("SELECT * FROM photo_albums ORDER BY name,id")],
            "bytes": sum(r["bytes"] for r in photos), "max_photos": MAX_PHOTOS, "max_bytes": MAX_STORED}
