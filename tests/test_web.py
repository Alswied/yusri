# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for the page (app.js, style.css), split from the old test_app.py (R3)."""
from shared import *  # noqa: F403


def test_the_sign_in_page_is_plain_in_both_languages():
    js = page_js()
    english, german = text_tables(js)
    shown = re.search(r'const LOGIN_ERRORS = \[([^\]]*)\]', js)[1]
    keys = ["err_" + k for k in re.findall(r'"(\w+)"', shown)] + ["err_other", "login_hello", "login_foot", "login_first", "login_first_hint",
                                                                 "login_offline", "login_offline_hint", "try_again", "about_who"]
    assert {"err_empty_name", "err_person_taken", "err_network"} <= set(keys)
    for strings in (english, german):
        for key in keys:
            text = re.search(rf'\b{key}:"([^"]*)"', strings)
            assert text, key
            assert not re.search(r"\b(error|fehler|409|422|http|server|exception|null|undefined|localStorage)\b", text[1], re.I), (key, text[1])
    assert "Product" not in re.search(r'err_person_taken:"([^"]*)"', english)[1]  # it used to say "Another product already has this name"


def test_every_card_on_the_sign_in_page_has_the_same_width():
    """On a wide screen or an iPhone turned sideways the sign-in cards are 480 px; one left out stretched to the page width."""
    web = pathlib.Path(server.__file__).parent / "web"
    js, css = page_js(), (web / "style.css").read_text()
    sign_in = re.search(r"^async function choosePerson\(\) \{.*?^\}$", js, re.M | re.S)[0]
    cards = set(re.findall(r'class: "card[^"]*\b(login-[a-z]+)', sign_in)) | set(re.findall(r'countryCard\("(login-[a-z]+)"', sign_in))
    offline = re.search(r"^function cantReach\(.*?^\}$", js, re.M | re.S)[0]
    cards |= set(re.findall(r'class: "card[^"]*\b(login-[a-z]+)', offline))
    assert {"login-card", "login-add", "login-currency", "login-offline"} <= cards
    wide = re.search(r"@media \(min-width:700px\) \{ \.login-band[^\n]*", css)[0]
    narrow = re.search(r"([^{}]*)\{ max-width:480px; margin-inline-start:auto; margin-inline-end:auto; \}", wide)[1]
    assert cards == {c.strip().lstrip(".") for c in narrow.split(",")}, (cards, narrow)


def test_the_sign_in_page_remembers_and_can_switch():
    """Staying signed in, switching and the server being off, as the page's code does them."""
    js = page_js()
    pick = re.search(r"^async function pick\(p\) \{.*?^\}$", js, re.M | re.S)[0]
    assert 'post("/api/session", { person_id: p.id, endpoint: (await pushHere())?.endpoint })' in pick and "askPersonPin(p)" in pick  # signs this device in, with the PIN if any (P1)
    assert 'store.set("person", String(p.id))' in pick and "setLang(p.language)" in pick  # remembered on this phone, in their language
    start = re.search(r"^async function boot\(\) \{.*?^\}$", js, re.M | re.S)[0]
    assert 'store.get("person")' in start and '"/api/session"' in start and "else choosePerson()" in start  # a saved person opens Home, an unknown one the list
    assert "cantReach(e, boot)" in start  # Yusri off or out of Wi-Fi: a plain message with Try again, not an empty page
    sign_in = re.search(r"^async function choosePerson\(\) \{.*?^\}$", js, re.M | re.S)[0]
    assert sign_in.startswith('async function choosePerson() {\n  page("who");') and "cantReach(e, choosePerson)" in sign_in
    assert 'person && el("button", { class: "link", onclick: () => go("scan") }, icon("back")' in sign_in  # switching can be cancelled
    assert 'el("button", { class: "secondary wide", onclick: signOut }, icon("lock"), t("sign_out"))' in js  # sign out on this phone (P1)
    assert '$("who").onclick = () => choosePerson();' in js
    assert 'person && el("button", { class: "primary wide", "data-leaves": "page", onclick: () => { finish(true); askHelp(' in js  # no Ask Yusri before signing in
    assert "logo()" in sign_in and 'typeof familyTone === "function" ? familyTone(p.id) : personColour(p)' in sign_in  # logo and each person's selected board colour
    web = pathlib.Path(server.__file__).parent / "web"
    assert '<link rel="icon" href="icon.svg"' in (web / "index.html").read_text() and (web / "icon.svg").read_text().startswith("<svg")


def test_every_file_button_is_a_real_input_the_finger_taps(client):
    """Script clicks and labels each failed on a phone browser: this once left the camera shut in Chrome."""
    c, _ = client
    page, code, css = c.get("/").text, "\n".join(c.get("/" + name).text for name in page_scripts()), c.get("/style.css").text
    assert 'type="file"' not in page
    assert ".click()" not in re.sub(r"\]\.click\(\)", "", code)
    assert 'type: "file", accept, capture' in code and "for:" not in code.split("function fileButton")[1].split("}")[0]
    assert ".filebtn-wrap input[type=file] { position:absolute; inset:0;" in css


def test_barcodes_have_a_gallery_button_with_no_forced_camera(client):
    c, _ = client
    code = "\n".join(c.get("/" + name).text for name in page_scripts())
    assert 'barcodeButton("secondary", t("quick_photo"), startAdd, false)' in code
    assert 'capture: camera ? "environment" : null' in code


def test_both_languages_have_the_same_words():
    code = page_js()
    table = code[code.index("const TEXT = {"):code.index("const CATEGORIES")] if "const CATEGORIES" in code else code
    english, german = re.split(r"^(?:\s*de: |TEXT\.de = )\{", table, maxsplit=1, flags=re.M)
    keys = lambda block: set(re.findall(r"(?:^|[\s,{])([a-z_0-9]+):\"", block))
    german = re.split(r"^TEXT\.(?!de)\w\w = \{", german, maxsplit=1, flags=re.M)[0]  # Arabic has word forms of its own (test_languages.py)
    assert keys(english) == keys(german) and len(keys(english)) > 200
    assert {k for k in ask.TEXT["en"]} == {k for k in ask.TEXT["de"]}


def test_every_page_under_more_has_a_way_back():
    """The top bar shows a page's back link as its arrow, so a page under More without one leaves no way back."""
    js = page_js()
    more = re.search(r"\(\{ stock: \(\) => go\(\"stock\"\), shop: \(\) => go\(\"shop\"\), calendar: \(\) => go\(\"calendar\"\), ([^}]*)\}\)\[k\]", js)[1]
    pages = set(re.findall(r"\b(view\w+)\b", more)) | set(re.findall(r'settingRow\("\w+", "\w+", (?:"\w+"|null), (?:\(\) => )?(view\w+)', js))
    assert len(pages) >= 15
    for name in pages:
        body = re.search(rf"^(?:async )?function {name}\(.*?^}}$", js, re.M | re.S)[0]
        assert 'icon("back")' in body or "backToMore(" in body or "subPage(" in body or "backLink(" in body, name


def test_every_area_has_a_colour_in_light_and_dark():
    """Each page's area must have a colour, and each colour a dark version, or a page would fall back silently."""
    web = pathlib.Path(server.__file__).parent / "web"
    js, css = page_js(), (web / "style.css").read_text()
    areas = set(re.findall(r':\s*"(\w+)"', re.search(r"const PAGE_AREAS = \{([^}]*)\}", js)[1]))
    areas |= set(re.findall(r':\s*"(\w+)"', re.search(r"const TAB_AREAS = \{([^}]*)\}", js)[1]))
    areas |= set(re.findall(r'(?:areaChip|cardTitle|todayCard)\("\w+", "(\w+)"', js))
    assert {"home", "shop", "kids", "bins", "routines"} <= areas
    for area in areas:
        assert f"[data-area={area}] {{ --area:var(--c-{area}); }}" in css, area
        if area != "home":  # Home follows the colour chosen under Look
            assert css.count(f"--c-{area}:#") == 3, area  # light, dark by the phone, dark by choice


def test_a_slow_page_cant_draw_over_the_next_one():
    """Tapping Stock while Home still loads used to show Home late, or Stock without its i. The page counts guard it."""
    js = page_js()
    assert 'const page = (key, which = "") => { nextPage = key; nextWhich = `${key}:${which}`; setNavSeq(navSeq + 1); };' in js
    assert 'if (reads && asked !== navSeq) throw new Error("stale");' in js and 'if (e.message === "stale") return;' in js
    assert "if (document.hidden || !person || nextPage) return;" in js


def test_more_keeps_its_place_and_the_shopping_page_explains_itself():
    js = page_js()
    assert "onclick: () => { moreY = window.scrollY; open(); }" in js and "window.scrollTo(0, moreY);" in js and 'if (name === "more") setMoreY(0);' in js
    page = re.search(r"^async function viewShoppingSettings\(\) \{.*?^\}$", js, re.M | re.S)[0]
    assert 'new Date(v.next_trip + "T12:00:00").getDay() + 6) % 7' in js  # the Shop page names the day of the next trip, not the first setting
    assert "shop.days.length === 1" in page and '"shop_example"' in page and "body: JSON.stringify({ days: shop.days" in page


def test_tapping_the_open_tab_keeps_its_page():
    """The bar's tabs go through tapTab: the tab already open on its own start page only scrolls to the top, so a
    question being typed or Yusri's answer on Home stays. From an inner page (back arrow shown) or a receipt being
    checked it opens the tab's start as before, and any other tab opens normally."""
    js = page_js()
    bar = re.search(r"function drawChrome\(\) \{.*?^\}$", js, re.M | re.S)[0]
    assert "onclick: () => tapTab(k)" in bar and "go(k)" not in bar
    body = re.search(r"^function tapTab\(name\) \{.*?^\}$", js, re.M | re.S)[0]
    assert 'if (name !== barMark || name !== tab || !$("back").hidden || review) return go(name);' in body
    assert "window.scrollTo(" in body and "go(" not in body.split("return go(name);")[1]


def test_every_reason_a_row_is_left_out_has_an_explanation():
    """The import page lists why rows were skipped; each reason has an i that explains it, in both languages."""
    js = page_js()
    code = (pathlib.Path(server.__file__).parent / "market.py").read_text()
    # Reasons named where a row is skipped, and the ones a price can't be used for (skipped, or kept without a price).
    price_why = re.search(r'why = \((.*?)\n\s+if why', code, re.S)[1]
    reasons = set(re.findall(r'skipped\["(\w+)"\]', code)) | set(re.findall(r'"(\w+)"', price_why))
    assert reasons >= {"in_store", "bad_barcode", "no_key", "incomplete", "duplicate", "bad_price", "no_price", "no_market", "expired", "unusual"}
    english, german = text_tables(js)
    for why in reasons:
        for strings in (english, german):
            assert f"mk_s_{why}:" in strings and f"mk_x_{why}:" in strings, why
    assert "onclick: () => skipInfo(why, n)" in js


def test_compare_a_purchase_keeps_its_search_and_place_on_going_back():
    """Price check: back from a product returns to the list with its search, filter and place."""
    js = page_js()
    assert 'onclick: () => viewMarketPick(true) }, icon("back"), t("pc_title"))' in js  # back from a product
    pick = re.search(r"^async function viewMarketPick\(back = false\) \{.*?^\}$", js, re.M | re.S)[0]
    assert pick.index("marketPickAt.y = window.scrollY;") < pick.index("viewMarketCompare({id:r.product_id,name:r.name});")
    assert "window.scrollTo(0, marketPickAt.y);" in pick
    assert "value: marketPickAt.q" in pick and "setQuietShow(back === true);" in pick


def test_a_price_check_row_is_never_cut():
    """Hadi, 23 Dec 2026: on a phone the row ended in "..." and could hide the price, in Arabic always. It wraps, and an amount keeps its currency."""
    css = (WEB / "style.css").read_text(encoding="utf-8")
    rule = re.search(r"\.pc-product-row \.pc-row-text \{([^}]*)\}", css)[1]
    assert "nowrap" not in rule and "ellipsis" not in rule and "nowrap" not in re.search(r"\.pc-open \{([^}]*)\}", css)[1]
    pick = page_js()
    assert "text.replaceAll(` ${home.symbol}`, `\\u00a0${home.symbol}`).replaceAll(\"/\", \"/\\u2060\")" in pick and "whole(sub)" in pick and "whole(note)" in pick


def test_every_button_in_an_info_panel_has_a_name_in_both_languages():
    """The i panel shows each button's name on its own line above what it does, so every entry needs a name."""
    js = page_js()
    legends = re.search(r"const LEGENDS = \{(.*?)\n\};", js, re.S)[1]
    rows = re.findall(r'\[(?:"\w+"|\{ \w+: "\w+" \}), "(leg_\w+)"(?:, "(\w+)")?\]', legends)
    assert len(rows) >= 19
    english, german = text_tables(js)
    for text, name in rows:
        assert name, text  # a row without a name would sit out of line
        for strings in (english, german):
            assert f"{name}:" in strings and f"{text}:" in strings, (name, text)


def test_the_last_answer_stays_on_home_until_cleared_or_replaced():
    """Asked and off to another page: Home shows Yusri still thinking, then the answer, which stays to follow a guide
    elsewhere. The arrow folds it, the x clears it, a new question replaces it, and an answer to an older question is
    dropped. A form already saved or cancelled stays so, so nothing is saved twice. No toast."""
    js = page_js()
    assert "let asked = null;" in js and "answerWaiting" not in js and "ask_ready" not in js
    show = js[js.index("async function askAndShow("):js.index("function paintAsk(")]
    assert "asked = mine;" in show and "if (asked === mine) Object.assign(mine, { waiting: false, r });" in show
    paint = js[js.index("function paintAsk("):js.index("function drawAnswer(")]
    assert 't("ask_wait")' in paint and 'icon(asked.open ? "fold" : "unfold")' in paint and "asked = null;" in paint and 'icon("x")' in paint
    assert "p.saved = true; paintAsk();" in js and "p.cancelled = true; paintAsk();" in js
    assert "await askAndShow(question, topic);" in js  # the help sheet's question works the same way
    english, german = text_tables(js)
    for key in ("ask_fold", "ask_unfold", "ask_clear", "ask_answer"):
        assert f"{key}:" in english and f"{key}:" in german, key


def test_numbers_with_decimals_read_as_each_language_writes_them():
    """#4: German pages showed 1.5 and 10.4 GB. A decimal in any text, and the AI model page's sizes, follow the language."""
    js = page_js()
    assert "n.toLocaleString(localeTag(), { maximumFractionDigits: 2 })" in js and "dec(vars[k])" in js
    assert 'de: "de-DE"' in js and 'fr: "fr-FR"' in js and 'COMMA_LANGS = ["de", "fr", "es"]' in js  # one table, every language
    models = (pathlib.Path(server.__file__).parent / "web" / "pages" / "models.js").read_text()
    assert not re.search(r"\$\{(?:hw|v)\.\w+_gb\} GB", models), "a size in GB shown without dec()"


def test_statistics_sections_and_filter_share_one_row():
    """#3: the section chips ran off a 375 px screen. Now a section menu sits beside Filter in one row, and the Filter
    sheet offers only what changes the open section."""
    css = (pathlib.Path(server.__file__).parent / "web" / "style.css").read_text()
    stats = _page("stats.js")
    assert ".filter-top > .stat-section" in css and "stat-tabs" not in stats
    assert "filterBar({ search: section" in stats and 'prices: ["store", "category"]' in stats
    english, german = text_tables(page_js())
    assert 's_use:"Verbrauch & Abfall"' in german and 's_people_tasks:"Routinen & Aufgaben"' in german


def _page(name):
    return (pathlib.Path(server.__file__).parent / "web" / "pages" / name).read_text()


def test_every_list_filters_the_same_way():
    """#1: Stock, Shop, Calendar, Purchases, Statistics and Stock translation each use filterBar: search and one Filter
    button whose sheet holds every choice (no loose filter chips on the page), with Reset and Done. A choice away from
    the start shows as a chip with x. A tap beside the sheet closes it."""
    js = page_js()
    bar = js[js.index("function filterBar("):js.index("// A small ⓘ beside a heading")]
    assert 't("filter_reset")' in bar and 't("filter_done")' in bar and "apply(picks)" in bar and 'icon("x")' in bar
    assert "chips" not in bar.split("{", 1)[1].split("}", 1)[0]  # no loose chips any more
    assert "modal((finish)" in bar
    for name in ("stock.js", "shop.js", "calendar.js", "purchases.js", "stats.js", "names.js"):
        page = _page(name)
        assert "filterBar({" in page and "chips:" not in page, name
    assert "market-chips" not in _page("shop.js") and "name-filters" not in _page("names.js")
    assert 't("filter_by")' not in _page("stock.js") and "buy-filters" not in _page("purchases.js") and "stat_filters" not in _page("stats.js")
    english, german = text_tables(js)
    for key in ("filter", "filter_reset", "filter_done", "filter_show"):
        assert f" {key}:" in english and f" {key}:" in german, key


def test_sheets_close_on_a_tap_beside_them():
    """Every dialog, including forms and confirmations, closes as Cancel on an outside tap or Escape."""
    js = page_js()
    modal = js[js.index("function modal("):js.index("// One filter bar for every list")]
    assert "getBoundingClientRect" in modal and "finish(null)" in modal
    assert "startedOutside" in modal and 'addEventListener("cancel"' in modal
    assert "outside: true" not in js and "outside: false" not in js


def test_one_value_settings_save_by_themselves():
    """#2: no Save button for a single setting; it saves on change and says Saved."""
    kids, settings, data = _page("kids.js"), _page("settings.js"), _page("data.js")
    assert "onchange: saveLead" in kids and "onclick: saveLead" not in kids
    assert "onchange: saveDeposit }" in settings and "onclick: saveDeposit" not in settings
    assert 'el("button", { class: "primary" }, t("save"))' not in data and "setFolder(folder.value.trim())" in data
    english, german = text_tables(page_js())
    assert "saved_auto:" in english and "saved_auto:" in german


def test_a_computer_gets_a_side_menu_and_home_uses_the_family_board():
    """#5: from 1000 px the bottom bar is a side menu, phones keep it at the bottom. Home's old two columns are gone:
    every account gets the family board grid (Hadi, 4 Dec 2026)."""
    css = (pathlib.Path(server.__file__).parent / "web" / "style.css").read_text()
    wide = css[css.index("/* Wide screens (#5)"):]
    assert "nav { inset-block:0; inset-inline:0 auto; width:212px; flex-direction:column;" in wide
    assert "body:not(.no-menu) { --content-side-offset:212px; padding-inline-start:var(--content-side-offset); }" in wide
    home = _page("home.js")
    assert "function homeColumns(" not in home and "scheduleHome(cards, start" in home
    assert "ui-family-board-grid" in (pathlib.Path(server.__file__).parent / "web" / "schedule-ui.js").read_text()


def test_the_side_menu_shows_as_many_pages_as_fit():
    """#7: on a computer the side menu fills with the next pages in the Menu bar order, as many as fit the window's
    height, and is drawn again when the window changes. The numbers match the side menu's CSS; phones keep MOST_TABS."""
    chrome = (pathlib.Path(server.__file__).parent / "web" / "chrome.js").read_text()
    css = (pathlib.Path(server.__file__).parent / "web" / "style.css").read_text()
    wide = css[css.index("/* Wide screens (#5)"):]
    assert 'const SIDE_MENU = "(min-width: 1000px)";' in chrome and "@media (min-width: 1000px)" in wide
    assert "const reserved = 159, row = 53;" in chrome
    assert "Math.floor((window.innerHeight - reserved) / row) - 2" in chrome  # leave room for fixed Home and More
    assert "gap:4px; padding:72px 12px 16px;" in wide and "min-height:48px;" in wide
    assert '.slice(0, MOST_TABS)' in chrome and 'window.addEventListener("resize"' in chrome and "viewMore()" in chrome


def test_the_shop_has_a_warm_colour_of_its_own():
    """The Shop's green sat beside Home's teal. It's raspberry now, in light and dark, unlike every other area."""
    css = (pathlib.Path(server.__file__).parent / "web" / "style.css").read_text()
    assert "--c-shop:#b03a6f;" in css and css.count("--c-shop:#ef8fb8;") == 2 and "#2a7f4f" not in css


def test_the_calendar_keeps_its_place_after_a_tick():
    """The agenda is filled before the page is shown. Filled after, the page was short when show() put the scroll back,
    so ticking a task far down jumped to the top."""
    js = (pathlib.Path(server.__file__).parent / "web" / "pages" / "calendar.js").read_text()
    body = js[js.index("async function viewCalendar()"):js.index("function eventForm(")]
    assert body.index("agendaBox.append(") < body.index("    show(\n")


def test_the_stock_info_gives_naming_tips_in_both_languages():
    """Stock's i panel lists short good-practice tips for naming products, drawn under the buttons."""
    js = page_js()
    tips = re.search(r'tips: \[([^\]]*)\]', js)[1]
    keys = re.findall(r'"(\w+)"', tips)
    assert keys == ["tip_stock_name", "tip_stock_one", "tip_stock_split", "tip_stock_link"]
    english, german = text_tables(js)
    for key in [*keys, "tips_title"]:
        assert f"{key}:" in english and f"{key}:" in german, key
    assert 'legend?.tips && el("div", { class: "info-tips" }' in js


def test_only_home_and_more_slide_in_and_never_on_a_redraw():
    """The arrival motion hides content until it runs, so it is kept to opening More. Home shows at once too. The same page drawn
    again after a change (a setting on AI model, a tick, + or -) keeps its place instead of jumping to the top."""
    js = page_js()
    assert 'const ARRIVING = ["more"];' in js
    assert "const again = key != null && key === shownKey, arrives = !quietShow && ARRIVING.includes(key) && !again, y = window.scrollY;" in js
    assert '$("view").replaceChildren(...shown); window.scrollTo(0, again ? y : 0);' in js
    assert '$("view").classList.toggle("enter", arrives);' in js and "if (arrives) countUp(" in js


def test_every_dropdown_keeps_room_for_its_arrow():
    """Each dropdown draws its own arrow with room beside it. A rule that pads a <select> again later, or more
    specifically, would put the arrow back on the box's edge, as it was on phones."""
    css = (pathlib.Path(server.__file__).parent / "web" / "style.css").read_text()
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    rules = [(m.start(), m[1].strip(), m[2]) for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css)]
    arrow = [(at, body) for at, sel, body in rules if sel == "select:not([multiple])" and "appearance:none" in body]
    assert len(arrow) == 1, "one rule draws every dropdown's arrow"
    at, body = arrow[0]
    assert "-webkit-appearance:none" in body and "background-image:var(--chev)" in body
    assert css.count("--chev:url(") == 1  # the first moment; then appearance.js draws it in the palette's soft colour (VD-09)
    assert '"--chev":dropArrow(palette.soft)' in (pathlib.Path(server.__file__).parent / "web" / "appearance.js").read_text()

    def room(body):  # the right padding a rule gives, in px, or None if it sets none
        side = re.search(r"padding-inline-end:(\d+)px", body)
        whole = re.search(r"(?<![-\w])padding:([^;}]+)", body)
        if side:
            return int(side[1])
        if whole:
            parts = whole[1].split()
            return int(parts[1 if len(parts) > 1 else 0].rstrip("px") or 0)
        return None

    for start, selector, body in rules:
        for one in selector.split(","):
            one = one.strip()
            if not re.search(r"(^|[\s>+~])select\b", one):
                continue
            pads, paints = room(body), re.search(r"(?<![-\w])background:", body)
            if one.endswith("select:not([multiple])"):
                assert pads is None or pads >= 28, one  # small boxes keep at least 28 px for the arrow
                continue
            if pads is not None and pads < 28 or paints:
                assert start < at, f"{one} comes after the arrow rule and takes its room"
                assert len(re.findall(r"[.#:\[]", one)) <= 1, f"{one} outranks the arrow rule"


def test_home_waits_for_its_data_and_draws_once():
    """Home gathers its answers and draws once. The loading card that used to cover the wait was taken out in
    0.1.168: it announced the wait without shortening it (Hadi, 5 Dec 2026). Since 0.1.169 those answers come in one
    request (/api/home-start), because a phone opens only six connections at a time. Drawing twice is still the thing
    to avoid, so the page the family was on stays until Home is ready."""
    js = page_js()
    body = re.search(r"^async function viewScan\(\) \{.*?^\}$", js, re.M | re.S)[0]
    assert body.index("await api(`/api/home-start") < body.index("draw(todayCards(")
    assert "Promise.all(" not in body  # one request, not fourteen queued behind six connections
    assert body.count("draw(todayCards(") == 1
    assert "homeLoadingCard" not in js
    assert '$("view").replaceChildren(' not in body


def test_the_shop_page_reads_its_list_before_it_draws():
    """Drawn empty first and filled a moment later, the Shop page flickered every time it opened."""
    shop = (WEB / "pages" / "shop.js").read_text()
    body = shop[shop.index("async function viewShop()"):]
    assert body.index("await refresh();") < body.index('show(el("h2", {}, t("shop"))')


def test_hub_pages_forget_where_their_sub_page_came_from():
    """Data and backup → Market data → back left "back to Data and backup" behind, so Data's own back went nowhere."""
    js = page_js()
    data = js[js.index("async function viewData() {"):]
    assert data.index("setBackTo(null);") < data.index("subPage(")  # a hub's own back goes to More
    assert "setTab(name); setReview(null); setBackTo(null);" in js  # changing tab forgets it too
    pin_card = js[js.index("function pinCard() {"):]
    head = pin_card[:2000]
    assert 'toast(t(value === null ? "pin_removed" : "pin_saved"));' in head  # the family is told what happened
    assert "viewProfile();" in head  # saving stays on My profile
    assert "Object.assign(person, { has_pin: !!saved.has_pin });" in head  # and the card is redrawn from the server's answer


def test_ask_cards_spread_their_fields():
    """A name field is a label and its suggestions: unspread inside el(), a card printed [object HTMLLabelElement]."""
    home = (WEB / "pages" / "home.js").read_text()
    assert "...p.fields.map((k) => parts[k]())" in home and " p.fields.map((k) => parts[k]())" not in home.replace("...p.fields", "")


def test_one_version_number_everywhere():
    """Each update installed at home is a new version (0.1.1, 0.1.2 …): the code, pyproject.toml, About and the newest
    changelog section all say the same, so the family sees which version runs."""
    import tomllib
    from household import __version__
    root = pathlib.Path(__file__).parent.parent
    assert tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"] == __version__
    assert f'const APP_VERSION = "{__version__}";' in (root / "household" / "web" / "core.js").read_text()  # what About shows
    changelog = (root / "CHANGELOG.md").read_text()
    newest = re.search(r"^## \[(\d+\.\d+\.\d+)\]", changelog, re.M)[1]
    assert newest == __version__ and changelog.index("## [Unreleased]") < changelog.index(f"## [{__version__}]")


def test_home_cards_are_chosen_per_profile_and_device():
    """The Home pencil covers the individual cards and leaves Ask available."""
    home = _page("home.js")
    keys = re.findall(r'"(\w+)"', re.search(r"const HOME_SECTIONS = \{(.*?)\};", home, re.S)[1]) + ["receipt", "next_up"]
    assert {"next_up", "agenda", "task_list", "overdue", "wins", "receipt"} <= set(keys)
    assert "ask" not in keys
    assert 'homeHidden:${person.id}' in home and 'store.set(homeCardKey()' in home
    assert "chooseHomeCards(available)" in home
    english, german = text_tables(page_js())
    for key in keys:
        assert f" home_card_{key}:" in english and f" home_card_{key}:" in german, key


def test_products_filter_like_every_list():
    stock = _page("stock.js")
    assert stock.count("filterBar({") == 2 and "productsShow" in stock


def test_statistics_figures_open_what_they_count():
    """#6: Overview's tiles open Purchases per item or per receipt with Statistics' filter, and back returns there."""
    stats, buys = _page("stats.js"), _page("purchases.js")
    assert 'openCounted("receipts")' in stats and 'openCounted("items")' in stats and 'setBackTo({ go: viewStats, label: "statistics" })' in stats
    assert 'buys.view === "receipts"' in buys and "receiptRow" in buys and "show(backTo ? backLink() : placeBack(\"purchases\")" in buys
    english, german = text_tables(page_js())
    for k in ("buy_view", "buy_items", "buy_receipts", "buy_source", "buy_from_receipt", "buy_no_receipt", "n_receipts_other"):
        assert f" {k}:" in english and f" {k}:" in german, k


def test_data_and_backup_shows_storage_and_its_info_shows_where():
    """#8: Storage on Data and backup with how many backups to keep (asking before removing any), and the page's ⓘ
    reads where each part is from the running app."""
    data = _page("data.js")
    chrome = (pathlib.Path(server.__file__).parent / "web" / "chrome.js").read_text()
    assert "storageCard(u)," in data and 'api("/api/storage")' in data and '"/api/settings/backup-keep"' in data
    assert 'sure(counted("keep_q", gone), { yes: t("delete_word"), danger: true })' in data and "e.target.value = u.keep" in data
    assert "const INFO_MORE = { data: () => storagePlaces() };" in chrome and "INFO_MORE[key]().then(" in chrome
    english, german = text_tables(page_js())
    for key in ("storage:", "keep_backups:", "keep_q:", "places_title:", "places_docker_unknown:", "about_p_before_update:", "about_p_other:"):
        assert key in english and key in german, key


def test_my_profile_folds_the_colour_and_icon_choices():
    """#10: the chosen colour and icon show in one row with an arrow; the options open below, icons by group."""
    core = (pathlib.Path(server.__file__).parent / "web" / "core.js").read_text()
    assert core.count("...foldPicker(") == 2 and 'class: "fold-options", hidden: true' in core
    assert '"icon_group_" + group' in core and "done(); draw();" in core
    english, german = text_tables(page_js())
    for group in ("faces", "animals", "birds", "travel", "nature", "food", "fun", "symbols"):
        assert f"icon_group_{group}:" in english and f"icon_group_{group}:" in german


def test_the_sign_in_page_has_no_menu_and_no_gap_for_it():
    """#11: one switch hides the menu and, on a computer, the side menu's room; a resize never brings it back there."""
    chrome = (pathlib.Path(server.__file__).parent / "web" / "chrome.js").read_text()
    css = (pathlib.Path(server.__file__).parent / "web" / "style.css").read_text()
    assert '$("tabs").hidden = ' not in chrome.replace('$("tabs").hidden = !on || !person;', "")  # only showMenu() hides it
    assert chrome.count("showMenu(false);") == 2 and "if (!person || menuOff || now === barShown) return;" in chrome
    assert "menuOff = false;" in chrome[chrome.index("function go(name)"):]
    assert "body:not(.no-menu) { --content-side-offset:212px; padding-inline-start:var(--content-side-offset); }" in css


def test_a_question_being_typed_survives_home_drawing_itself_again():
    """A long question grows the box with no white scrollbar, and a refresh of Home keeps the words and the cursor."""
    web = __import__("pathlib").Path(__file__).parent.parent / "household" / "web"
    home, chrome, css = ((web / f).read_text() for f in ("pages/home.js", "chrome.js", "style.css"))
    assert "input.scrollHeight + input.offsetHeight - input.clientHeight" in home  # the border counted: no scrollbar on each new line
    assert "askDraft.text = input.value" in home and "input.setSelectionRange(askDraft.at, askDraft.at)" in home
    assert 'querySelector(".ask-form textarea") && askDraft.text.trim()' in chrome  # no refresh while a question is typed
    assert "html { color-scheme:light dark; }" in css and "html[data-mode=dark] { color-scheme:dark; }" in css
    assert ".ask-form textarea { width:100%; resize:none; overflow-y:hidden;" in css


def test_return_on_a_phone_starts_a_new_line_in_ask():
    """A phone's keyboard has no Shift+Enter: Return there makes a new line, and only the Ask button sends."""
    home = (__import__("pathlib").Path(__file__).parent.parent / "household" / "web" / "pages" / "home.js").read_text()
    assert 'const touch = matchMedia("(pointer: coarse)").matches;' in home
    assert '!e.isComposing && !touch) { e.preventDefault(); input.form.requestSubmit(); }' in home
    assert 'enterkeyhint: touch ? "enter" : "send"' in home


def test_no_word_passes_its_own_value_as_c_which_is_the_currency_sign():
    """{c} is always the family's currency sign, so a barcode passed as c showed as "Barcode €"."""
    import re
    web = __import__("pathlib").Path(__file__).parent.parent / "household" / "web"
    code = "\n".join(p.read_text() for p in (web / "pages").glob("*.js")) + (web / "core.js").read_text()
    assert not re.search(r"\bt\(\"[a-z_]+\", \{[^}]*\bc:", code)


def test_the_price_check_has_its_own_row_in_more_for_admins_and_says_one_piece():
    """Price check is a page like the others (a menu-bar choice and the side menu), for admins as Market data is. In
    More it is the second tab of Purchases (Hadi, 11 Dec 2026); back goes to More.
    One piece is "1 pc", not "1 pcs"; a pack price carries its size."""
    js = page_js()
    settings = re.search(r"function settingsGroups\(\) \{(.*?)^\}", js, re.S | re.M)[1]
    assert "pc_title" not in settings and "viewMarketPick" not in settings  # Settings holds settings only
    assert '"pricecheck"' in re.search(r"const TAB_CHOICES = \[([^\]]*)\]", js)[1]  # a page like the others: side menu, menu bar
    assert 'pricecheck: () => { setPcFromMore(true); viewMarketPick(); }' in js and 'paid: ["purchases", "pricecheck"]' in js
    # Price check stays an admin's until an admin opens it for a grown-up under their access rights (Hadi, 4 Dec 2026).
    assert 'if (k === "photos") return isAdmin();' in js
    assert 'const MAY_ADULT_DEFAULT = { pricecheck: "hidden" };' in js
    assert '"kids", "statistics", "purchases", "contracts", "pricecheck"' in js  # never a child's, whatever is set
    assert 'show(place ? placeBack("pricecheck") : marketBack()' in js
    assert 't(m.pack_amount === 1 ? "unit_piece_one" : "unit_piece")' in js and 'unit_piece_one:"pc"' in js
    assert "per?.size ? `${money(v)}/${pcSize(per)}`" in js


def test_every_card_the_page_draws_exists():
    """A page that calls a card, line or row the scripts never define stops with an error (0.1.73: My profile and
    Household, from half a change). Every name like fooCard( must be a function or const somewhere."""
    js = page_js()
    called = set(re.findall(r"(?<![\w.])([a-z]\w*(?:Card|Line|Row))\(", js))
    defined = set(re.findall(r"(?:function\s+|(?:const|let)\s+)([a-z]\w*(?:Card|Line|Row))\b", js))
    assert called and not called - defined, sorted(called - defined)
