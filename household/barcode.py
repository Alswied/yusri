# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reads a product barcode from a photo, on this computer. Phones only allow a live camera on HTTPS
sites, and this app runs on plain HTTP at home, so a photo works on every phone. The photo stays in memory.
"""

import io

import zxingcpp
from PIL import Image, ImageFilter, ImageOps

from .receipts import ReaderError, prepare

LARGEST = 3200  # gallery photos are big and barcodes small: shrinking too far loses the bars
FORMATS = [zxingcpp.BarcodeFormat.EAN13, zxingcpp.BarcodeFormat.EAN8, zxingcpp.BarcodeFormat.UPCA, zxingcpp.BarcodeFormat.UPCE]


def valid(code: str) -> bool:
    """Check digit of EAN-8, UPC-A, EAN-13 or a 14-digit code."""
    if not code.isdigit() or len(code) not in (8, 12, 13, 14):
        return False
    digits = [int(c) for c in reversed(code[:-1])]
    return (10 - (sum(digits[0::2]) * 3 + sum(digits[1::2])) % 10) % 10 == int(code[-1])


def _attempts(image: Image.Image):
    """Full size first. Then a sharpened copy, then the middle enlarged, for a barcode small in a large photo."""
    yield image
    yield ImageOps.autocontrast(image.filter(ImageFilter.SHARPEN))
    w, h = image.size
    yield image.crop((w // 6, h // 6, w * 5 // 6, h * 5 // 6)).resize((w * 3 // 2, h * 3 // 2))


def read_barcode(data: bytes, filename: str = "") -> str | None:
    image = Image.open(io.BytesIO(prepare(data, filename, LARGEST))).convert("L")
    for attempt in _attempts(image):
        for result in zxingcpp.read_barcodes(attempt, formats=FORMATS):
            if result.valid and valid(result.text):
                return result.text
    return None


__all__ = ["read_barcode", "valid", "ReaderError"]
