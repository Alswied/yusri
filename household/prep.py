# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Preparing a receipt photo before the AI reads it (ML5), with Pillow only, in memory.

Each step can be switched on by itself, and only the steps `bench_receipts.py` shows to help stay on (the proof test):

- `crop`: find the bright paper on a darker table and cut away the rest, with a small margin.
- `deskew`: turn the receipt upright, by the angle at which its printed lines are sharpest (a projection profile).
- `contrast`: stretch faded thermal print to full black and white, ignoring the brightest and darkest 1%.
- `strips`: cut a very long receipt into overlapping pieces, so each is read at a size the model sees well.

`doubtful` compares two readings of the same receipt and names the fields that differ, so the review screen marks
only those.
"""

import io
from difflib import SequenceMatcher

from PIL import Image, ImageFilter, ImageOps

STEPS = ("crop", "deskew", "contrast", "strips")
LONG = 2.6  # height over width from which a receipt is cut into strips
OVERLAP = 0.15


def _small(image: Image.Image, side: int = 400) -> Image.Image:
    copy = image.convert("L")
    copy.thumbnail((side, side))
    return copy


def crop(image: Image.Image) -> Image.Image:
    """The bright paper only. If the paper fills the picture already, or nothing stands out, it stays as it is."""
    small = _small(image)
    hist = small.histogram()
    total = sum(hist)
    # Otsu's threshold: the grey level that best splits paper from table
    sum_all = sum(i * h for i, h in enumerate(hist))
    best, threshold, weight, running = 0.0, 128, 0, 0.0
    for level, count in enumerate(hist):
        weight += count
        if not weight or weight == total:
            continue
        running += level * count
        dark_mean, light_mean = running / weight, (sum_all - running) / (total - weight)
        between = weight * (total - weight) * (dark_mean - light_mean) ** 2
        if between > best:
            best, threshold = between, level
    mask = small.point(lambda v: 255 if v > threshold else 0).filter(ImageFilter.MinFilter(3))
    box = mask.getbbox()
    if not box:
        return image
    sx, sy = image.width / small.width, image.height / small.height
    left, top, right, bottom = box[0] * sx, box[1] * sy, box[2] * sx, box[3] * sy
    if (right - left) * (bottom - top) > 0.92 * image.width * image.height:
        return image  # the paper is the picture already
    pad = 0.02 * max(image.size)
    return image.crop((max(0, int(left - pad)), max(0, int(top - pad)), min(image.width, int(right + pad)), min(image.height, int(bottom + pad))))


def skew_angle(image: Image.Image, widest: float = 8, step: float = 0.5) -> float:
    """The angle that makes the rows of print sharpest: dark ink summed per row varies most when lines are level."""
    small = ImageOps.autocontrast(_small(image, 500)).point(lambda v: 255 if v < 128 else 0)
    best, angle = -1.0, 0.0
    a = -widest
    while a <= widest + 1e-9:
        turned = small.rotate(a, resample=Image.Resampling.NEAREST, expand=False, fillcolor=0)
        w, h = turned.size
        data = turned.tobytes()
        rows = [sum(data[r * w:(r + 1) * w]) for r in range(h)]
        mean = sum(rows) / h
        spread = sum((x - mean) ** 2 for x in rows)
        if spread > best:
            best, angle = spread, a
        a += step
    return angle


def deskew(image: Image.Image) -> Image.Image:
    angle = skew_angle(image)
    if abs(angle) < 0.5:
        return image
    return image.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=(255, 255, 255) if image.mode == "RGB" else 255)


def contrast(image: Image.Image) -> Image.Image:
    return ImageOps.autocontrast(image.convert("L"), cutoff=1).convert("RGB")


def strips(image: Image.Image) -> list[Image.Image]:
    """A long receipt as overlapping pieces from top to bottom; a short one stays whole."""
    w, h = image.size
    if h / w < LONG:
        return [image]
    tall = int(w * 1.8)
    step = int(tall * (1 - OVERLAP))
    out, top = [], 0
    while True:
        out.append(image.crop((0, top, w, min(h, top + tall))))
        if top + tall >= h:
            return out
        top += step


def prepare(data: bytes, steps: list[str]) -> list[bytes]:
    """The photo after the chosen steps, as one or more PNG pictures (more only with `strips`)."""
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    if "crop" in steps:
        image = crop(image)
    if "deskew" in steps:
        image = deskew(image)
    if "contrast" in steps:
        image = contrast(image)
    pieces = strips(image) if "strips" in steps else [image]
    out = []
    for piece in pieces:
        buffer = io.BytesIO()
        piece.save(buffer, "PNG")
        out.append(buffer.getvalue())
    return out


def join_strips(readings: list[list[dict]]) -> list[dict]:
    """Lines read from overlapping strips, in order, with a line read twice at a seam kept once."""
    out: list[dict] = []
    for lines in readings:
        skip = 0
        for n in range(min(len(out), len(lines), 6), 0, -1):  # the longest run that ends one strip and starts the next
            if [(x["name"], x["price_cents"]) for x in out[-n:]] == [(x["name"], x["price_cents"]) for x in lines[:n]]:
                skip = n
                break
        out += lines[skip:]
    return out


def doubtful(first: list[dict], second: list[dict]) -> None:
    """Marks on each line of the first reading the fields the second reading saw differently (`doubt`), and what it
    saw. Lines are paired by their names, so one line read only once doesn't shift the rest. A mark a line already has,
    such as "costs the whole total" (receipts.total_lines), stays beside the new ones."""
    names = SequenceMatcher(None, [x["name"].casefold() for x in first], [x["name"].casefold() for x in second], autojunk=False)
    paired = {}
    for a, b, size in names.get_matching_blocks():
        for k in range(size):
            paired[a + k] = b + k
    for tag, a1, a2, b1, b2 in names.get_opcodes():  # names read a little differently at the same place, in order
        if tag == "replace":
            b = b1
            for a in range(a1, a2):
                if b < b2 and SequenceMatcher(None, first[a]["name"].casefold(), second[b]["name"].casefold()).ratio() >= 0.6:
                    paired[a] = b
                    b += 1
    for i, line in enumerate(first):
        other = second[paired[i]] if i in paired else None
        if other is None:
            line["doubt"] = (line.get("doubt") or {}) | {"line": True}
            continue
        doubt = {}
        if other["price_cents"] != line["price_cents"]:
            doubt["price_cents"] = other["price_cents"]
        if other["name"].casefold() != line["name"].casefold():
            doubt["name"] = other["name"]
        if other.get("quantity", 1) != line.get("quantity", 1):
            doubt["quantity"] = other.get("quantity", 1)
        if doubt:
            line["doubt"] = (line.get("doubt") or {}) | doubt
