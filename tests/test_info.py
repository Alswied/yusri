# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every page's ⓘ stays true to the page (the house rules). A menu page has a button legend; a page with a Filter
says so; and every button a legend names still exists, so a removed or renamed button fails here instead of leaving
the ⓘ describing a page that no longer looks like that (found on 2026-11-25: five pages had fallen behind)."""
import re

from shared import *  # noqa: F403

# The pages whose list has a Filter button (filterBar). A new Filter fails the count below until it is listed here,
# and then until its ⓘ mentions it.
FILTER_PAGES = {"photos", "calendar", "contracts", "purchases", "names", "shop", "stats", "stock", "products", "market", "pricecheck"}
MORE_FILTERS = {}  # Price check, once inside Market data, is its own page now
TAB_PAGE = {"statistics": "stats"}  # a menu tab whose page key differs


def legends(js: str) -> dict[str, str]:
    block = re.search(r"const LEGENDS = \{(.*?)\n\};", js, re.S)[1]
    return dict(re.findall(r"\n  (\w+): (\{ rows: .*?\})(?=,\n  \w+: \{ rows|,?\n?$)", block + "\n", re.S))


def code_only() -> str:
    """The page's code without its text tables and legends: where buttons really are."""
    js = "\n".join((WEB / s).read_text("utf-8") for s in page_scripts() if "i18n" not in s)
    return re.sub(r"const LEGENDS = \{.*?\n\};", "", js, flags=re.S)


def test_every_menu_page_has_a_button_legend():
    js = page_js()
    tabs = re.findall(r'"(\w+)"', re.search(r"const TAB_CHOICES = \[([^\]]*)\]", js)[1])
    have = legends(js)
    for page in ["home", *(TAB_PAGE.get(t, t) for t in tabs)]:
        assert page in have, f"the ⓘ of {page} needs a LEGENDS entry for its buttons"


def test_every_filter_is_explained_in_its_info():
    js = page_js()
    assert len(re.findall(r"(?<!function )\bfilterBar\(\{", js)) == len(FILTER_PAGES) + sum(MORE_FILTERS.values()), "a new Filter: add its page to FILTER_PAGES and explain it"
    english, german = text_tables(js)
    have = legends(js)
    for page in FILTER_PAGES:
        in_legend = '"filter"' in have.get(page, "")
        for strings in (english, german):
            about = re.search(rf'[\s{{,]about_{page}:"((?:[^"\\]|\\.)*)"', strings)
            assert in_legend or (about and "Filter" in about[1]), f"the ⓘ of {page} doesn't mention its Filter"


def test_every_button_a_legend_names_still_exists():
    code, js = code_only(), page_js()
    for page, rows in legends(js).items():
        for name in re.findall(r', "\w+", "(\w+)"\]', rows.split("]]")[0] + "]"):  # the rows, not the tips
            if name.startswith("leg"):
                continue  # a name written only for the legend, such as "Tap a figure"
            built = any(f'"{name[:i + 1]}" +' in code for i in range(len(name)) if name[i] == "_")  # a key built in code, such as "imp_c_" + c
            assert f't("{name}"' in code or f'"{name}"' in code or built, f"the ⓘ of {page} names {name}, which no button uses any more"


def test_purchases_filter_words_never_look_like_the_receipts_view():
    """Total spent opens Purchases per item with only receipt lines: that filter's chip said "Receipts", the same word
    as the per-receipt view, so the page looked wrong (2026-11-25). Every option in the sheet reads differently."""
    english, german = text_tables(page_js())
    for strings in (english, german):
        words = [re.search(rf'[\s{{,]{k}:"([^"]*)"', strings)[1] for k in ("buy_items", "buy_receipts", "buy_from_receipt", "buy_no_receipt")]
        assert len(set(words)) == 4, words
