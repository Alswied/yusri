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
    assert checked >= 60, f"only {checked} icon-only buttons found: the search stopped matching them"
    assert unnamed == [], f"icon-only buttons with no name: {unnamed}"
    assert untranslated == [], f"names typed into the code instead of the word tables: {untranslated}"


def test_text_keeps_its_contrast_in_every_colour_and_mode():
    rows = contrast.check()
    assert len(contrast.THEMES) == 17 and len({(r[0], r[1]) for r in rows}) == 34  # light and dark, every colour on the page
    assert set(contrast.THEMES) == set(pin_routes.THEMES)  # the page offers what the server accepts
    assert [r for r in rows if r[4] < contrast.LEAST] == []


def still_and_moving(css: str) -> tuple[dict, set, set]:
    """Every rule that moves, and every selector the Reduce Motion blocks stop or hide. Comments are taken out first:
    left in, a sentence before a rule is read as part of its selector."""
    css = re.sub(r"/\*.*?\*/", " ", css, flags=re.S)

    def whole(src, i):                                              # the media query's own braces, nested ones included
        depth = 0
        for j in range(i, len(src)):
            depth += (src[j] == "{") - (src[j] == "}")
            if not depth:
                return src[i + 1:j], j
        return "", len(src)

    blocks, rest = [], css
    for m in re.finditer(r"@media \(prefers-reduced-motion: reduce\)\s*", css):
        i = css.index("{", m.end() - 1)
        body, end = whole(css, i)
        blocks.append(body)
        rest = rest.replace(css[m.start():end + 1], "")

    parts = lambda sel: {p.strip() for p in sel.replace("\n", " ").split(",") if p.strip()}
    moves = lambda decl: (re.search(r"^\s*(transition|animation)\s*:", decl, re.M)
                          and not re.search(r"(transition|animation)\s*:\s*none", decl))
    moving = {p: m[2].strip() for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", rest) if moves(m[2])
              for p in parts(m[1].split("}")[-1])}
    stilled, hidden = set(), set()
    for b in blocks:
        for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", b):
            (hidden if "display:none" in m[2].replace(" ", "") else stilled).update(parts(m[1]))
    return moving, stilled, hidden


def test_reduce_motion_stops_everything_that_moves():
    """Reduce Motion is a health setting, so the page may not name a few animations and forget the rest. This reads
    every moving rule out of the stylesheet, so a new animation fails here until it is stopped too."""
    moving, stilled, hidden = still_and_moving((WEB / "style.css").read_text())
    assert len(moving) >= 10, f"only {len(moving)} moving rules found: the stylesheet is no longer being read"
    assert stilled, "no Reduce Motion block was found at all"
    left = {s: d for s, d in moving.items() if s not in stilled and not any(s.startswith(h) for h in hidden)}
    assert left == {}, f"these move and Reduce Motion does not stop them: {sorted(left)}"


def test_no_focus_ring_anywhere():
    """Hadi, 10 Dec 2026: the keyboard focus ring showed on titles, tabs and buttons nobody had pressed whenever a page
    or a full-screen card opened, on the phone too. It is gone everywhere; a text box still shows where you type."""
    css = (WEB / "appearance.css").read_text()
    tail = css[css.rindex("No focus ring anywhere"):]
    assert "html *:focus, html *:focus-visible, html *:focus-within { outline:none !important; }" in tail
    assert "input:focus, select:focus, textarea:focus { outline:0; border-color:var(--brand);" in (WEB / "style.css").read_text()
    assert 'prefers-reduced-motion: reduce)").matches ? "auto" : "smooth"' in (WEB / "chrome.js").read_text()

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
