# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""M-2: a shared word has to be most of the shorter name before two names count as alike.

Measured first, on 9 December 2026, against the real market dataset on a copy of the database. The labels are
nobody's judgement: each of its 238,700 products carries its own barcode, and a barcode is the product, so a
suggestion across two barcodes is wrong by definition.

Before: any word of five letters or more that started another word made two names alike, so one ordinary shared
word was enough. A tin of beans was suggested for a bar of chocolate on the word White, tapioca syrup for iced tea
syrup on Sirup, a hazelnut sweet for a feta spread on Creme. A family with 56 saved products got a wrong
suggestion for 9.6% of the names it was asked about, 150 products for 30.2%, and 400 products for 48.1% - nearly
half.

After `similar.MOSTLY`: 3.0% at 56 saved products, 5.0% at 150, 12.0% at 400. Not one of the matches the tests
expect went through that rule, so nothing correct was traded away for it - `tests/test_receipts.py` has the nine
expected pairs and every one of them is close enough by letters alone.

The names below are made up, so no licensed market data is copied into this repository; they trigger the rule the
same way the real ones did. `proof/bench_similar.py` reproduces the figures.
"""
from shared import *  # noqa: F403

from household import similar


def test_two_long_names_sharing_one_everyday_word_are_not_alike():
    """This is what was wrong: Sirup is only a third of either name, so it says nothing about them."""
    assert similar.closeness(similar.plain("Tapioka Sirup"), similar.plain("Lemon Ice Tea Sirup")) == 0
    assert similar.closeness(similar.plain("Giant White Beans"), similar.plain("Chunks White Chocolate")) == 0


def test_a_name_that_is_another_plus_extra_words_is_still_alike():
    """What the rule is for, and the reason the floor can be as high as it is: the shared word IS the shorter name."""
    assert similar.closeness(similar.plain("Vollmilch 1L"), similar.plain("Bio-Vollmilch")) > 0
    assert similar.closeness(similar.plain("Haferflocken"), similar.plain("Haferflocken zart Bio")) > 0


def test_a_word_shorter_than_five_letters_is_not_enough():
    """The older guard, still needed: it stops every name matching every other one."""
    assert similar.closeness(similar.plain("Tee Zitrone"), similar.plain("Tee Kamille")) == 0


def test_the_floor_is_what_is_doing_the_work():
    """Without it the first test passes anyway only if the names are close by letters, which these are not. This
    fails if somebody lowers MOSTLY to let more through, which is the change that put the 48% back."""
    assert similar.MOSTLY >= 0.6, "a shared word may now be a small part of a long name again"


def test_the_shared_word_is_measured_at_its_shorter_spelling():
    """`shared_word` returns the shorter of the two spellings, so the floor is judged on the part they really have
    in common. Taking the longer one instead quietly lowers the floor, and the first tests here do not notice:
    their words are spelled the same either way. Here Banane is 6 letters and Bananen is 7, the floor is 6.75, so
    which one is measured decides it. Found by putting that fault in and seeing every test still pass."""
    assert similar.closeness(similar.plain("Banane Tee"), similar.plain("Bananen Saft")) == 0
    assert similar.shared_word("banane tee", "bananen saft") == "banane"


def test_how_wrong_it_can_be_is_recorded_not_guessed():
    """The benchmark behind every figure above runs on any database holding `market_products`, so they can be
    produced again rather than taken on trust. It is never run against the family's own database."""
    import pathlib
    bench = pathlib.Path(__file__).resolve().parent.parent / "proof" / "bench_similar.py"
    assert bench.exists(), "the benchmark behind the numbers in the docstring is gone"
    assert "mode=ro" in bench.read_text(), "the benchmark could write to the database it is pointed at"
    assert "barcode" in bench.read_text(), "the labels are somebody's judgement again"
