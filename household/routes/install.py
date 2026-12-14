# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The installable app (P3): the home-screen icons, drawn here so no picture is kept in the repository, and the share
target's answer when no service worker caught it. Registered by create_app in household/server.py; see
household/routes/__init__.py. The manifest and the service worker are household/web/manifest.webmanifest and sw.js."""

import io
import json
import pathlib
from functools import lru_cache

from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse, Response
from PIL import Image, ImageDraw

SIZES = (180, 192, 512)
# The colours a person can pick (household/web/core.js THEMES; a test checks they match). Burgundy is the default.
THEMES = {"green": "#1f6f5c", "blue": "#1d5fa8", "purple": "#6b3fa0", "rose": "#a8325a", "orange": "#a84f12", "burgundy": "#7b1e3a",
          "slate": "#475569", "teal": "#0e6b78", "navy": "#1e3a8a", "indigo": "#4a3fc4", "magenta": "#962a88", "red": "#b42318",
          "brown": "#7a4a24", "olive": "#55661a", "gold": "#805a00", "forest": "#2b6a2f", "graphite": "#2e3238"}
DEFAULT_THEME = "burgundy"
MANIFEST = pathlib.Path(__file__).parent.parent / "web" / "manifest.webmanifest"


@lru_cache(maxsize=len(SIZES) * len(THEMES))
def icon_png(size: int, theme: str = DEFAULT_THEME) -> bytes:
    """Yusri's logo (household/web/icon.svg) as a PNG: a rounded square in the chosen colour, a white roof and an
    orange dot."""
    big = size * 4  # drawn large, then shrunk, for smooth edges
    k = big / 96
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, big - 1, big - 1), radius=round(26 * k), fill=THEMES.get(theme, THEMES[DEFAULT_THEME]))
    width = round(7 * k)
    for line in (((20, 46), (48, 22), (76, 46)), ((34, 44), (48, 60), (62, 44)), ((48, 60), (48, 76))):
        points = [(x * k, y * k) for x, y in line]
        d.line(points, fill="white", width=width, joint="curve")
        for x, y in points:  # round ends
            d.ellipse((x - width / 2, y - width / 2, x + width / 2, y + width / 2), fill="white")
    d.ellipse((63 * k, 63 * k, 77 * k, 77 * k), fill="#f2a33a")
    out = io.BytesIO()
    img.resize((size, size), Image.LANCZOS).save(out, "PNG", optimize=True)
    return out.getvalue()


def register(app, ctx):
    router = APIRouter()

    @router.get("/icons/{size}.png")
    def icon(size: int):
        """The app icon in one size, in the default colour, for the home screen."""
        return themed_icon(DEFAULT_THEME, size)

    @router.get("/icons/{theme}/{size}.png")
    def themed_icon(theme: str, size: int):
        """The app icon in one size and colour: a phone adding Yusri to its home screen takes the colour picked on it."""
        if size not in SIZES or theme not in THEMES:
            raise HTTPException(404, "not_found")
        return Response(icon_png(size, theme), media_type="image/png", headers={"cache-control": "max-age=86400"})

    @router.get("/manifest/{theme}.webmanifest")
    def themed_manifest(theme: str):
        """The install file (household/web/manifest.webmanifest) with the icons and bar in one colour."""
        if theme not in THEMES:
            raise HTTPException(404, "not_found")
        m = json.loads(MANIFEST.read_text())
        m["theme_color"] = THEMES[theme]
        m["icons"] = [{"src": f"/icons/{theme}/{s}.png", "sizes": f"{s}x{s}", "type": "image/png"} for s in (192, 512)]
        return Response(json.dumps(m), media_type="application/manifest+json", headers={"cache-control": "max-age=3600"})

    @router.post("/share")
    def shared():
        """Share → Yusri lands here only when the service worker didn't take it (plain HTTP, or not installed): the
        file is never read or kept, and the page says sharing needs the installed app."""
        return RedirectResponse("/?shared=no", status_code=303)

    app.include_router(router)
