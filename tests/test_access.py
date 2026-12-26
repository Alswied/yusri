# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""V3: every icon-only button has a name for screen readers, text keeps 4.5:1 contrast in every colour and mode,
Reduce Motion stops the page's movement, and keyboard focus shows."""
import re
import sys

from shared import *  # noqa: F403

sys.path.insert(0, str(WEB.parent.parent / "proof"))
import contrast  # noqa: E402

from household.routes import pin as pin_routes  # noqa: E402


def calls(src: str, start: str):
    """Each `el("button", ...)` call's arguments, with brackets and strings balanced."""
    for m in re.finditer(start, src):
        i, depth, j, quote = m.end(), 1, m.end(), None
        while j < len(src) and depth:
            ch = src[j]
            if quote:
                if ch == "\\":
                    j += 1
                elif ch == quote:
                    quote = None
            elif ch in "\"'`":
                quote = ch
            elif ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
            j += 1
        yield m.start(), src[i:j - 1]


def top_level(body: str) -> list[str]:
    out, depth, cur, quote, k = [], 0, "", None, 0
    while k < len(body):
        ch = body[k]
        cur += ch
        if quote:
            if ch == "\\":
                cur += body[k + 1]
                k += 1
            elif ch == quote:
                quote = None
        elif ch in "\"'`":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            out.append(cur[:-1].strip())
            cur = ""
        k += 1
    return out + ([cur.strip()] if cur.strip() else [])


def spoken(label: str, src: str) -> bool:
    """Is this aria-label said in the family's own language? It has to reach `t(...)`, straight or through a helper
    written in the same file, because only a word in the tables exists in English and German alike."""
    if "t(" in label:
        return True
    name = re.fullmatch(r"(\w+)(?:\(\))?", label.strip())      # a helper such as fullLabel()
    if not name:
        return False
    made = re.search(rf"(?:const|let|var|function)\s+{name[1]}\s*=?[^\n]*", src)
    return bool(made) and "t(" in made[0]


def test_every_icon_only_button_has_a_name_in_both_languages():
    """A button that is only an icon says nothing on its own, so it carries a name. The name has to come from the
    word tables: a label typed straight into the code reads out in English to a German family, and nothing caught it
    (measured 9 December 2026: a hardcoded "Add a child" passed the earlier check)."""
    unnamed, untranslated, checked = [], [], 0
    for path in sorted(WEB.rglob("*.js")):
        if "i18n" in path.parts:
            continue
        src = path.read_text()
        for at, body in calls(src, r'el\("button",\s*'):
            args = top_level(body)
            kids = [a for a in args[1:] if a not in ("null", "false", '""')]
            # icon(...) with nested brackets counts too, or a button written icon(pick(x)) would excuse itself
            if not kids or not all(re.fullmatch(r"icon\([^()]*(?:\([^()]*\)[^()]*)*\)", k) for k in kids):
                continue
            checked += 1
            where = f"{path.name}:{src[:at].count(chr(10)) + 1}"
            label = re.search(r'"aria-label":\s*([^,}]+(?:\([^()]*\))?)', args[0])
            if not label:
                unnamed.append(where)
            elif not spoken(label[1], src):
                untranslated.append(f"{where} -> {label[1].strip()}")
    assert checked >= 50, f"only {checked} icon-only buttons found: the search stopped matching them"
    assert unnamed == [], f"icon-only buttons with no name: {unnamed}"
    assert untranslated == [], f"names typed into the code instead of the word tables: {untranslated}"


def test_text_keeps_its_contrast_in_every_colour_and_mode():
    """Every look the page offers, by its own two tables: a palette or theme added there and not checked fails here."""
    rows, schemes, themes = contrast.check(), contrast.names("UI_COLOR_SCHEMES"), contrast.names("UI_THEMES")
    assert "burgundy" in schemes and "snow" in themes and len(schemes) >= 7 and len(themes) >= 7
    asked = {(mode, name) for mode in ("light", "dark", "white") for name in schemes} | {(mode, name) for mode in ("theme", "theme-dark") for name in themes}
    assert set(contrast.palettes()) == asked
    for look in asked:  # and in each look every pair; a theme's page is a picture, so only what stands on its cards
        pairs = {(r[2], r[3]) for r in rows if (r[0], r[1]) == look}
        assert pairs == {p for p in contrast.PAIRS if look[0] != "theme" or p[1] != "bg"}, look
    assert [r for r in rows if r[4] < contrast.LEAST] == []


def test_the_page_knows_every_saved_colour_the_server_accepts():
    """A person's own colour, for their circle and the app's icon. One the page does not know falls back to its usual one."""
    core = (WEB / "core.js").read_text()
    table = re.search(r"^const THEMES = \{([^}]*)\}", core, re.M)[1]
    assert re.findall(r"(\w+): \"#[0-9a-f]{6}\"", table) == list(pin_routes.THEMES)
    assert 'const lookTheme = () => (THEMES[store.get("theme")] ? store.get("theme") : DEFAULT_THEME);' in core
    assert "personColour = (p) => THEMES[p.theme] || colour(p.id);" in core


def bare(css: str) -> str:
    return re.sub(r"/\*.*?\*/", " ", css, flags=re.S)


def sheets() -> dict:
    """The page's style sheets, by its own list, so one added later is read too."""
    return {name: bare((WEB / name).read_text()) for name in re.findall(r'<link rel="stylesheet" href="([^"]+)"', (WEB / "index.html").read_text())}


def test_reduce_motion_stops_everything_that_moves():
    """Reduce Motion is a health setting, so the page may not name a few animations and forget the rest. One rule for the device's
    setting and one for Yusri's own stop every element with both its drawn parts, and nothing may outrank them."""
    css = sheets()
    assert set(css) == {"style.css", "appearance.css"}
    look = css["appearance.css"]
    media = re.findall(r"@media \(prefers-reduced-motion:\s*reduce\)\s*\{\s*([^{}]+)\{([^{}]*)\}", look)
    own = [(s, d) for s, d in re.findall(r"([^{};]+)\{([^{}]*)\}", look) if s.strip().startswith("html[data-ui-motion=reduced] *")]
    for rules, root in ((media, "html[data-ui-style]"), (own, "html[data-ui-motion=reduced]")):
        whole = [d for s, d in rules if {x.strip() for x in s.split(",")} == {f"{root} *", f"{root} *::before", f"{root} *::after"}]
        assert len(whole) == 1, f"{root}: the rule that stops everything is gone or narrower"
        for stop in ("animation:none !important", "transition:none !important", "scroll-behavior:auto !important"):
            assert stop in whole[0], f"{root}: {stop}"
    assert "root.dataset.uiStyle = preference.style;" in (WEB / "appearance.js").read_text(), "the device's rule needs data-ui-style on the page"

    moving = {}
    for name, sheet in css.items():
        for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", sheet):
            for prop, value in re.findall(r"(?:^|[;\s])((?:animation|transition)(?:-[a-z]+)?)\s*:([^;]*)", m[2]):
                if value.strip().split()[0] != "none":
                    moving[(name, " ".join(m[1].split()))] = value
                    assert "!important" not in value, f"{name}: {m[1].strip()} {prop} would move on under Reduce Motion"
    # appearance.css had 8 until 26 Dec 2026: `.snowfront i` with its own `snow-front` animation went, the snow in front now falls by the rule of
    # the snow behind (`.snowfall i`).
    assert len({k for k in moving if k[0] == "style.css"}) >= 7 and len({k for k in moving if k[0] == "appearance.css"}) >= 7, "the sheets are no longer being read"
    # `*` reaches every element with ::before and ::after, not other drawn parts such as ::backdrop or ::view-transition-old. None moves today.
    beyond = [k for k in moving if set(re.findall(r"::[\w-]+", k[1])) - {"::before", "::after"}]
    assert beyond == [], f"out of reach of the rule that stops everything: {beyond}"


def test_reduce_motion_stops_what_a_script_moves():
    """No style sheet stops what a script moves. Each such place is named here with what stops it."""
    scripts = {str(p.relative_to(WEB)): p.read_text() for p in WEB.rglob("*.js") if "i18n" not in p.parts}
    for word in (r"\.animate\(", r"startViewTransition", r"new Animation\(", r"new KeyframeEffect\("):
        assert [f for f, js in scripts.items() if re.search(word, js)] == [], word
    glides = re.findall(r"behavior:\s*([^,}]+)", "\n".join(scripts.values()))
    assert len(glides) >= 3 and {g.strip() for g in glides} == {"glide()"}, glides
    core = scripts["core.js"]
    assert 'dataset.uiMotion === "reduced" || matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth"' in core
    assert '"smooth"' not in "".join(js for f, js in scripts.items() if f != "core.js")
    count = core[core.index("function countUp("):core.index("function countUp(") + 400]
    assert 'matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;' in count
    celebration = scripts["celebration.js"]
    assert 'uiMotionQuery.matches ||\n      document.documentElement.dataset.uiMotion === "reduced") return;' in celebration


def test_no_focus_ring_anywhere():
    """Hadi, 10 Dec 2026: the keyboard focus ring showed on titles, tabs and buttons nobody had pressed whenever a page
    or a full-screen card opened, on the phone too. It is gone everywhere; a text box still shows where you type."""
    css = (WEB / "appearance.css").read_text()
    tail = css[css.rindex("No focus ring anywhere"):]
    assert "html *:focus, html *:focus-visible, html *:focus-within { outline:none !important; }" in tail
    assert "input:focus, select:focus, textarea:focus { outline:0; border-color:var(--brand);" in (WEB / "style.css").read_text()

def test_every_row_that_can_be_tapped_can_be_pressed_by_keyboard():
    """A plain <div> given role="button" is reached by Tab and shows the focus ring, but the browser does not press
    it: Enter and Space do nothing, unlike a real <button>. Measured in a browser on 9 December 2026 - Products,
    Purchases, a receipt row and a Market entry all showed the ring and stayed shut on Enter, while a mouse opened
    them. core.js presses them all now, so what this guards is that the shared handler is still there and still
    covers both keys, and that a page writing its own is a deliberate choice."""
    core = (WEB / "core.js").read_text()
    handler = re.search(r"document\.addEventListener\(\"keydown\".*?\n\}\);", core, re.S)
    assert handler, "nothing presses a role=button row by keyboard any more"
    body = handler[0]
    for needed in ('"Enter"', '" "', 'role") !== "button"', "hasAttribute?.(\"tabindex\")", "preventDefault", 'dispatchEvent(new MouseEvent("click"'):
        assert needed in body, f"the shared keyboard press no longer has {needed}"
    assert 'if (k === "onkeydown") node.ownKeys = true' in core, "a page's own key handler is no longer told apart"

    dead, unreachable, tappable = [], [], 0
    for path in sorted(WEB.rglob("*.js")):
        if "i18n" in path.parts:
            continue
        src = path.read_text()
        for at, body in calls(src, r'el\("(?:div|span|li|img)",\s*'):
            attrs = top_level(body)[0]
            if "onclick" not in attrs:
                continue
            tappable += 1
            where = f"{path.name}:{src[:at].count(chr(10)) + 1}"
            if "tabindex" not in attrs:
                # The receipt photo on the check screen: a tap makes it bigger while you read the lines. Hanna asked
                # on 9 December 2026 for it to stay out of the Tab order - a focus ring on the photo looked wrong -
                # and nothing is lost, because every line of the receipt is on the same screen as text.
                if where.startswith("scan.js"):
                    continue
                unreachable.append(where)                       # Tab never gets there, so a key can never press it
            elif '"button"' not in attrs and "onkeydown" not in attrs:
                dead.append(where)                              # focusable, shows the ring, and no key does anything
    assert tappable >= 8, f"only {tappable} tappable things found: the search stopped matching them"
    assert unreachable == [], f"these answer a tap but Tab cannot reach them: {unreachable}"
    assert dead == [], f"these take focus but no key presses them: {dead}"


def test_a_page_you_open_hands_the_focus_to_its_title():
    """Measured on a demo at 375px on 10 December 2026, before this was fixed: opening More with the keyboard left
    the focus on <body>, and getting into the page took seven Tab presses back through the tab bar and the top row -
    every single time a page was opened. A screen reader was told nothing at all, because the page is replaced in
    place and no heading ever takes the focus. `show()` now gives the focus to the page's own <h1>, which is what
    announces the page and puts the next Tab inside it. Two things have to stay true, and this reads them out of
    the sources rather than trusting the line is still there: the title can take focus (it is not a control, so it
    needs tabindex="-1"), and the focus only moves when the page really changed - a page drawn again (a tick, a
    filter, a +) keeps the focus where the person left it, which is T-7's keepPlace.
    """
    page = (WEB / "index.html").read_text()
    title = re.search(r"<h1 id=\"title\"[^>]*>", page)
    assert title, "the page has no <h1 id=\"title\">"
    assert "tabindex=\"-1\"" in title[0], f"the title cannot take the focus: {title[0]}"

    core = (WEB / "core.js").read_text()
    show = core[core.index("function show(...nodes)"):]
    show = show[:show.index("\n}\n")]
    moved = [ln.strip() for ln in show.splitlines() if '$("title").focus(' in ln]
    assert len(moved) == 1, f"show() gives the focus to the title {len(moved)} times, expected once"
    assert "!again" in moved[0], (
        "the focus must move only when the page really changed; a page drawn again keeps the place "
        f"someone was in (T-7): {moved[0]}"
    )
    assert "preventScroll" in moved[0], f"taking focus must not jump the page about: {moved[0]}"
