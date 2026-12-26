# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contrast of the page's text colours, from household/web/appearance.js, which sets them (V3).

    .venv/bin/python proof/contrast.py

Checks, for every palette in light, dark and on white, and for every theme, the pairs people read: text and soft text on
cards and the page, button text on its colour, the colour as link text, warnings, and each area's colour as a title. WCAG
asks 4.5:1 for normal text. Until 25 December 2026 this read the first look's colours in style.css, which the page no
longer showed. By day a theme's page is a picture, so only its cards are checked here. By night (VD-04) the page is the
theme's own colour, or for Snow its picture under a veil of that colour: there the lightest spot a picture can have,
pure white under the veil, is the page that is checked. Exits 1 if a pair falls short.
"""

import pathlib
import re
import sys

WEB = pathlib.Path(__file__).parent.parent / "household" / "web"
PAGE = (WEB / "appearance.js").read_text()
STYLE = (WEB / "appearance.css").read_text()
LEAST = 4.5


def colours(block: str) -> dict:
    found = dict(re.findall(r'(\w+):"(#[0-9a-fA-F]{6})"', block))
    return found | {"brand-ink": found["foreground"]}


def mixed(colour: str, share: float, base: tuple) -> str:
    """The page's own sum (`mixed` in appearance.js)."""
    return "#" + "".join(f"{int(int(colour[1 + 2 * i:3 + 2 * i], 16) * share + part * 2.55 * (1 - share) + .5):02x}" for i, part in enumerate(base))


def shared(dark: bool) -> dict:
    """What every look has in common: warnings and the areas' colours, one value for the day and one for the night."""
    return {name: (night if dark else day) for name, night, day in re.findall(r'"--([\w-]+)":dark \? "(#[0-9A-F]{6})" : "(#[0-9A-F]{6})"', PAGE)}


def whole(tokens: dict) -> dict:
    """The calendar has the look's own colour (`--c-calendar` in applyAppearance)."""
    assert '"--c-calendar":palette.brand' in PAGE
    return tokens | {"c-calendar": tokens["brand"]}


def names(table: str) -> list[str]:
    """Every look the page offers in `UI_COLOR_SCHEMES` or `UI_THEMES`, read apart from the colours, so one that cannot be read is missed by nobody."""
    block = PAGE[PAGE.index(f"const {table} = {{"):]
    return re.findall(r"^  (\w+):", block[:block.index("\n};")], re.M)


def palettes() -> dict:
    """{(mode, name): tokens}, as applyAppearance() puts them on the page."""
    out = {}
    schemes = PAGE[PAGE.index("const UI_COLOR_SCHEMES"):PAGE.index("const UI_PALETTE_NAMES")]
    for name, day, night in re.findall(r"(\w+):\{\s*light:\{([^}]*)\},\s*dark:\{([^}]*)\}\}", schemes):
        light, dark = colours(day), colours(night)
        out[("light", name)] = shared(False) | whole(light) | {"bg": mixed(light["brand"], .045, (95.7, 95.3, 95.7)), "card": "#FFFFFF"}
        out[("white", name)] = shared(False) | whole(light) | {"bg": "#FFFFFF", "card": mixed(light["brand"], .03, (96.5, 96.1, 96.5))}
        out[("dark", name)] = shared(True) | whole(dark) | {"bg": mixed(dark["brand"], .05, (0, 0, 0)), "card": mixed(dark["brand"], .07, (11, 11, 11.8))}
    themes = PAGE[PAGE.index("const UI_THEMES = {"):PAGE.index("export const uiTheme")]
    for name, block in re.findall(r"(\w+):\{ folder:[^\n]*\n\s*colors:\{([^}]*)\}", themes):
        out[("theme", name)] = {k: v for k, v in (shared(False) | whole(colours(block))).items() if k != "bg"}
        night = re.search(rf"^  {name}:\{{.*?\n    dark:\{{([^}}]*)\}}", themes, re.M | re.S)
        out[("theme-dark", name)] = shared(True) | whole(colours(night[1])) | veiled(name, colours(night[1])["bg"])
    return out


def veiled(name: str, page: str) -> dict:
    """The page of a dark theme whose picture fills it: white under its veil. Lanterns' picture is dark by itself."""
    found = re.search(rf"\[data-ui-theme={name}\] \{{ --th-tile:url[^;]*; --th-veil:(\d+)%", STYLE)
    return {"bg": mixed(page, int(found[1]) / 100, (100, 100, 100)) if found else page}


def luminance(hex_: str) -> float:
    def channel(v: int) -> float:
        c = v / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def ratio(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def action(name: str, dark: bool, tokens: dict, theme: bool = False) -> dict:
    """The one face of every highlighted button (`--family-action`, from light to dark where it runs) and its words, as appearance.css sets them."""
    def pair(block: str) -> tuple[list, str]:
        face, words = re.findall(r"--family-action:([^;]+);", block), re.findall(r"--family-contrast:([^;]+);", block)
        return re.findall(r"#[0-9a-fA-F]{6}", face[-1]), words[-1] if words else ""
    if theme and dark:
        ends, words = [tokens["brand"]], tokens["brand-ink"]
    elif theme and name == "lanterns":
        gold = STYLE[STYLE.index("--gd-ink:#2D2419"):]
        ends, words = re.findall(r"#[0-9a-fA-F]{6}", re.search(r"--gd-capture:linear-gradient\(([^;]+)\);", gold)[1]), re.search(r"--gd-cream:(#\w{6})", gold)[1]
    elif theme:
        ends, words = pair(re.search(rf"\[data-mode\]\[data-ui-theme={name}\] \{{.*?\n\}}", STYLE, re.S)[0])
    elif name == "burgundy":
        ends, words = pair(re.search(r"\nhtml\[data-ui-style\]\[data-mode=dark\] \{\n.*?\n\}" if dark else r"\nhtml\[data-ui-style\] \{\n  --hairline.*?\n\}", STYLE, re.S)[0])
        words = words or "#fff8f1"
    else:
        other = mixed(tokens["brand"], .86, tuple(int(tokens["ink"][i:i + 2], 16) / 2.55 for i in (1, 3, 5)))
        ends, words = [tokens["brand"], other], tokens["brand-ink"]
    return {"action-from": ends[0], "action-to": ends[-1], "action-ink": words}


PAIRS = [("action-ink", "action-from"), ("action-ink", "action-to"), ("ink", "card"), ("ink", "bg"), ("soft", "card"), ("soft", "bg"), ("brand-ink", "brand"), ("brand", "card"),
         ("warn", "warn-bg"), ("bad", "bad-bg"), ("bad", "card"), ("ok", "card")] + [
    (f"c-{a}", "card") for a in ("stock", "shop", "calendar", "routines", "kids", "bins", "stats", "receipts", "contracts", "prices")]


def check() -> list[tuple]:
    found = []
    for (mode, theme), t in palettes().items():
        t = t | action(theme, "dark" in mode, t, "theme" in mode)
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
