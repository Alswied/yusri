# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contrast of the page's text colours, from household/web/style.css itself (V3).

    .venv/bin/python proof/contrast.py

Checks, in light and dark and for every colour a person can pick, the pairs people read: text and soft text on cards and the
background, button text on its colour, the colour as link text, warnings, and each area's colour as a title. WCAG asks
4.5:1 for normal text. Glass cards are partly see-through over the background; they're checked as their solid colour
and over the background, whichever is worse. Exits 1 if a pair falls short.
"""

import pathlib
import re
import sys

CSS = pathlib.Path(__file__).parent.parent / "household" / "web" / "style.css"
# Every colour a person can pick, read from the page itself, so a new one is checked without touching this file.
THEMES = tuple(re.findall(r"(\w+): \"#", re.search(r"const THEMES = \{([^}]*)\}", (CSS.parent / "core.js").read_text())[1]))
LEAST = 4.5


def tokens(block: str) -> dict:
    return dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", block))


def palettes(css: str) -> dict:
    """{(mode, theme): tokens} from the light root, the dark override and each theme's brand colour."""
    light = tokens(re.search(r":root \{(.*?)\}", css, re.S)[1])
    dark = light | tokens(re.search(r":root\[data-mode=dark\] \{(.*?)\}", css, re.S)[1])
    areas_light = tokens(re.search(r"(--c-stock:#[0-9a-f]{6}.*?)\}", css, re.S)[1])
    dark_areas = re.findall(r"(--c-stock:#[0-9a-f]{6}.*?)\}", css, re.S)
    areas_dark = tokens(dark_areas[-1]) if len(dark_areas) > 1 else areas_light
    out = {}
    for theme in THEMES:
        lt = re.search(rf":root\[data-theme={theme}\] \{{ --brand:(#[0-9a-f]{{6}}); \}}", css)
        dk = re.search(rf":root\[data-theme={theme}\]\[data-mode=dark\] \{{ --brand:(#[0-9a-f]{{6}}); \}}", css)
        out[("light", theme)] = light | areas_light | ({"brand": lt[1]} if lt else {})
        out[("dark", theme)] = dark | areas_dark | ({"brand": dk[1]} if dk else {})
    return out


def luminance(hex_: str) -> float:
    def channel(v: int) -> float:
        c = v / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def ratio(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


PAIRS = [("ink", "card"), ("ink", "bg"), ("soft", "card"), ("soft", "bg"), ("brand-ink", "brand"), ("brand", "card"),
         ("warn", "warn-bg"), ("bad", "bad-bg"), ("bad", "card"), ("ok", "card")] + [
    (f"c-{a}", "bg") for a in ("stock", "shop", "calendar", "routines", "kids", "bins", "stats", "receipts")]


def check() -> list[tuple]:
    found = []
    for (mode, theme), t in palettes(CSS.read_text()).items():
        for fg, bg in PAIRS:
            if fg in t and bg in t:
                found.append((mode, theme, fg, bg, round(ratio(t[fg], t[bg]), 2)))
    return found


def main() -> None:
    rows = check()
    low = [r for r in rows if r[4] < LEAST]
    for mode, theme, fg, bg, r in sorted(set(rows), key=lambda x: x[4])[:12]:
        print(f"{r:5.2f}  {mode:5} {theme:6} {fg} on {bg}")
    print(f"{len(low)} of {len(rows)} pairs under {LEAST}:1")
    sys.exit(1 if low else 0)


if __name__ == "__main__":
    main()
