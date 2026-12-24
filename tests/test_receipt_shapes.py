# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The made-up receipts A to D (R1 to R5): what the AI copies from such a photo, and what code must make of it. The
truth is in the receipts themselves: the articles, their sum and the printed total. Same rules as the iPhone's reader
(PhoneReaders.swift). Made-up store and prices only."""
import pytest

from household import receipts

MILK, BREAD, BUTTER, PASTA = ("Vollmilch 3,5%", "1,19"), ("Roggenbrot", "2,49"), ("Butter", "2,19"), ("Spaghetti", "1,29")
TILL = [("ZU BEZAHLEN", None), ("Girocard", None), ("Trans-Nr 004711", None)]  # each copied with the total


def form(rows, total):
    """The model's form: (name, price) rows; a price of None on a till line means it copied the total there."""
    return {"store": "Testmarkt", "branch": None, "date": "23.12.2026", "total": total,
            "items": [{"name": n, "price": total if p is None and n in dict(TILL) else p} for n, p in rows]}


def article_lines(draft):
    return [(x["name"], x["price_cents"]) for x in draft["lines"]]


A_ROWS = [MILK, ("Bio Bananen", "1,68"), ("0,842 kg x 1,99 EUR/kg", None), BREAD, ("Aepfel Elstar", "3,08"),
          ("1,236 kg x 2,49 EUR/kg", None), ("Joghurt Natur 4 Stk x 0,59", "2,36"), ("Haehnchenbrust", "5,53"),
          ("0,615 kg x 8,99 EUR/kg", None), PASTA, ("Tomaten passiert 2 Stk x 0,89", "1,78"), ("Gouda mittelalt", "2,83"),
          ("0,238 kg x 11,90 EUR/kg", None), BUTTER]
A_TRUE = [("Vollmilch 3,5%", 119), ("Bio Bananen", 168), ("Roggenbrot", 249), ("Aepfel Elstar", 308), ("Joghurt Natur", 236),
          ("Haehnchenbrust", 553), ("Spaghetti", 129), ("Tomaten passiert", 178), ("Gouda mittelalt", 283), ("Butter", 219)]
WEIGHTS = {"Bio Bananen": 0.842, "Aepfel Elstar": 1.236, "Haehnchenbrust": 0.615, "Gouda mittelalt": 0.238}


@pytest.mark.parametrize("tax", ["A: 7% 22,82 1,60", "A: 78 22,82 1,60"])  # receipt A, and C with the misread rate
@pytest.mark.parametrize("where", ["name", "price"])
def test_tax_row_and_till_lines_are_never_articles(tax, where):
    """R1, R2: the tax row above the total, ZU BEZAHLEN, Girocard and Trans-Nr each came out as an article costing the
    total, so a receipt of 78,12 added up to 299,72. The row is known by its shape, even with 7% misread as 78."""
    row = (f"{tax} 24,42", "") if where == "name" else (tax, "24,42")
    draft = receipts.draft_from(form(A_ROWS + [row] + TILL, "24,42"))
    assert article_lines(draft) == A_TRUE
    assert sum(x["price_cents"] for x in draft["lines"]) == draft["total_cents"] == 2442
    assert {x["name"]: x["quantity"] for x in draft["lines"] if x["unit"] == "kg"} == WEIGHTS
    assert "left_out" not in draft  # nothing needed the safeguard: each was known for what it is


def test_one_article_equal_to_the_total_stays():
    """Receipt B: one article whose price is the total is an article, not a total."""
    draft = receipts.draft_from(form([("Kaffee gemahlen 500g", "6,49"), ("A: 7% 6,07 0,42", "6,49")] + TILL, "6,49"))
    assert article_lines(draft) == [("Kaffee gemahlen 500g", 649)] and "left_out" not in draft
    assert "doubt" not in draft["lines"][0]


def test_weighed_goods_printed_the_other_way_are_not_lost():
    """Receipt D: weight first, then name and amount; or the name alone with the amount only on the weight line.
    Either way the article would be lost."""
    rows = [MILK, ("0,842 kg x 1,99 EUR/kg", None), ("BIO BANANEN", "1,68"), ("1,236 kg x 2,49 EUR/kg", None),
            ("AEPFEL ELSTAR", "3,08"), ("HAEHNCHENBRUST", None), ("0,615 kg x 8,99 EUR/kg", "5,53"), BREAD,
            ("GOUDA MITTELALT", None), ("0,238 kg x 11,90 EUR/kg", "2,83"), BUTTER, ("A: 7% 17,75 1,24", "18,99")] + TILL
    draft = receipts.draft_from(form(rows, "18,99"))
    assert article_lines(draft) == [("Vollmilch 3,5%", 119), ("BIO BANANEN", 168), ("AEPFEL ELSTAR", 308), ("HAEHNCHENBRUST", 553),
                                    ("Roggenbrot", 249), ("GOUDA MITTELALT", 283), ("Butter", 219)]
    assert sum(x["price_cents"] for x in draft["lines"]) == 1899
    assert {x["name"]: x["quantity"] for x in draft["lines"] if x["unit"] == "kg"} == {
        "BIO BANANEN": 0.842, "AEPFEL ELSTAR": 1.236, "HAEHNCHENBRUST": 0.615, "GOUDA MITTELALT": 0.238}


def test_a_line_costing_the_total_is_left_out_when_the_rest_adds_up_and_said_so():
    """R3: a line no rule knows, costing exactly the total, on a receipt with other articles: left out because the rest
    adds up without it, and named in the draft so the review screen says so. Never silently."""
    draft = receipts.draft_from(form([MILK, BREAD, ("KASSE 3 BED 12", "3,68")], "3,68"))
    assert article_lines(draft) == [("Vollmilch 3,5%", 119), ("Roggenbrot", 249)]
    assert draft["left_out"] == [{"name": "KASSE 3 BED 12", "price_cents": 368}]


def test_the_total_mark_stands_beside_a_mark_the_line_already_has():
    lines = [{"raw_name": "A", "price_cents": 119}, {"raw_name": "B", "price_cents": 500, "doubt": {"name": "BB"}}]
    assert receipts.total_lines(lines, 500) == []
    assert lines[1]["doubt"] == {"name": "BB", "total": True} and "doubt" not in lines[0]


def test_a_line_costing_the_total_is_marked_when_the_rest_does_not_add_up():
    draft = receipts.draft_from(form([MILK, BREAD, ("KASSE 3 BED 12", "5,00")], "5,00"))
    assert [x["name"] for x in draft["lines"]] == ["Vollmilch 3,5%", "Roggenbrot", "KASSE 3 BED 12"] and "left_out" not in draft
    assert draft["lines"][2]["doubt"] == {"total": True} and "doubt" not in draft["lines"][0]


def test_lines_that_add_up_are_never_doubted():
    """Two coffees and one free: each costs what the receipt costs, and the sum is right, so nothing is touched."""
    draft = receipts.draft_from(form([("Kaffee", "6,49"), ("Kaffee", "6,49"), ("COUPON", "-6,49")], "6,49"))
    assert article_lines(draft) == [("Kaffee", 649), ("Kaffee", 649), ("COUPON", -649)]
    assert "left_out" not in draft and not any("doubt" in x for x in draft["lines"])


def test_of_several_lines_costing_the_total_and_nothing_else_the_first_is_the_article():
    """Receipt B from a blurred photo: the till's words are garbled, so no rule knows them. They are named, not kept."""
    rows = [("KAFFEE GEMAHLEN", "6,49"), ("ZU BEZAMLEN", "6,49"), ("G1rocard", "6,49"), ("Trons-Nr", "6,49")]
    draft = receipts.draft_from(form(rows, "6,49"))
    assert article_lines(draft) == [("KAFFEE GEMAHLEN", 649)] and "doubt" not in draft["lines"][0]
    assert draft["left_out"] == [{"name": "G1rocard", "price_cents": 649}, {"name": "Trons-Nr", "price_cents": 649}]  # ZU BEZAMLEN is known for what it is


def test_the_line_left_out_is_the_later_one_even_when_both_read_alike():
    lines = [{"raw_name": "X", "price_cents": 500, "at": n} for n in (1, 2)]
    assert receipts.total_lines(lines, 500) == [{"name": "X", "price_cents": 500}] and [x["at"] for x in lines] == [1]


@pytest.mark.parametrize("rows, total", [([("A: 7% 22,82 1,60", "24,42")], 2442), ([("A: 7% 9,35 0,65", "10,00"), ("B: 19% 10,00 1,90", "11,90")], 2190),
                                         ([("A: 7%", "24,42")], None), ([], None)])
def test_without_a_readable_total_the_tax_table_says_what_was_paid(rows, total):
    draft = receipts.draft_from(form([MILK, BREAD] + rows, None))
    assert draft["total_cents"] == total and len(draft["lines"]) == 2


def test_a_printed_total_wins_over_the_tax_table():
    assert receipts.draft_from(form([MILK, ("A: 7% 22,82 1,60", "24,42")], "1,19"))["total_cents"] == 119


@pytest.mark.parametrize("name", ["ZU BEZAMLEN:", "Zu bezahlem", "SUNME", "Gesamtbetrog", "ZAHLBETR4G"])
def test_a_total_with_one_letter_misread_is_still_a_total(name):
    assert receipts.till_line(name, "24,42")


@pytest.mark.parametrize("name", ["Vollmilch 3,5%", "Milch 1,5% Fett", "Bio Eier 10 Stk", "Kartoffeln 2,5 kg", "Cardamom gemahlen", "Barilla Spaghetti",
                                  "Toastbrot", "20% Rabatt", "Sumach", "Hummus", "Suppe", "Cola 6 x 0,33 l", "Bezahlkarte Kino"])
def test_ordinary_articles_are_not_taken_for_till_or_tax_lines(name):
    assert not receipts.till_line(name, "1,99")


@pytest.mark.parametrize("text, price", [("A: 7% 73,01 5,11", "78,12"), ("A: 78 73,01 5,11 78,12", ""), ("B 19% 10,00 1,90", "11,90"),
                                         ("7% 73,01 5,11 78,12", "")])
def test_a_tax_row_is_known_by_its_rate_or_its_sum(text, price):
    assert receipts.tax_row(text, price)


LIKE_TILL = [("TOTALREINIGER", "3,99"), ("GESAMTSCHULE HEFT", "1,79"), ("CARD HOLDER", "12,95"), ("CHANGE JACKE", "39,90"), ("TERMINALIA TEE", "4,49")]
MONEY = [("Zwischensumme", "3,68"), ("Netto", "7,17"), ("MwSt 7%", "0,50"), ("Bar", "20,00"), ("Rückgeld", "12,33")]


def in_euros(cents):
    return f"{cents // 100},{cents % 100:02}"


@pytest.mark.parametrize("name, price", LIKE_TILL)
def test_an_article_named_like_a_till_line_is_put_back_when_the_sum_needs_it(name, price):
    total = in_euros(119 + 249 + receipts.cents(price))
    draft = receipts.draft_from(form([MILK, (name, price), BREAD] + MONEY + TILL, total))
    assert article_lines(draft) == [("Vollmilch 3,5%", 119), (name, receipts.cents(price)), ("Roggenbrot", 249)]  # where it stood
    assert "dropped" not in draft and "left_out" not in draft and not any("doubt" in x for x in draft["lines"])


def test_several_of_them_come_back_in_their_order():
    rows = [LIKE_TILL[0], LIKE_TILL[1], MILK, LIKE_TILL[2], LIKE_TILL[3], LIKE_TILL[4]]
    draft = receipts.draft_from(form(rows + TILL, in_euros(sum(receipts.cents(p) for _, p in rows))))
    assert [n for n, _ in article_lines(draft)] == [n for n, _ in rows]


@pytest.mark.parametrize("rows, total", [
    ([MILK, BREAD] + MONEY, "3,68"),                          # the articles add up: nothing is tried
    ([MILK, BREAD] + MONEY, "7,67"),                          # an article was not read, and no till line fills the gap
    ([MILK, BREAD, ("CARD HOLDER", "5,00"), ("TOTAL CLEAN", "5,00")], "8,68"),  # two ways to fill it: nobody can say which
    ([MILK, BREAD, ("CARD HOLDER", "9,00")], "9,00"),                # costs the total: stays out, as before
])
def test_till_lines_stay_out_unless_one_choice_makes_the_sum(rows, total):
    draft = receipts.draft_from(form(rows + TILL, total))
    assert article_lines(draft) == [("Vollmilch 3,5%", 119), ("Roggenbrot", 249)]
    assert "dropped" not in draft


def test_net_and_tax_never_become_the_articles_of_a_receipt_with_none():
    draft = receipts.draft_from(form([("Netto", "22,82"), ("MwSt 7%", "1,60"), ("Bar", "30,00"), ("Rückgeld", "-5,58")], "24,42"))
    assert draft["lines"] == []


PLAIN_TILL = ["MwSt", "Netto 7%", "Bar", "Rückgeld", "RUECKGELD EUR", "Girocard 1234", "Girocard ****1234", "Summe EUR", "Zu bezamlen EUR", "Trans-Nr 004711",
              "Zwi. Summe", "MwSt A 7,00%", "Total à payer", "Bar gegeben", "TSE-Signatur 8fA3xk", "Terminal-ID 5512", "Gesamt inkl. MwSt", "Summe (3 Artikel)", "Visa Debit"]


@pytest.mark.parametrize("name", PLAIN_TILL)
def test_a_line_of_nothing_but_till_words_never_fills_a_gap(name):
    """An article for 1,19 was not read, and a till line costs just that. The sum must keep showing the gap."""
    assert receipts.till_words(name) and not receipts.says_more(name)
    draft = receipts.draft_from(form([BREAD, ("Butter", "2,19"), (name, "1,19")], "5,87"))
    assert article_lines(draft) == [("Roggenbrot", 249), ("Butter", 219)] and not receipts.adds_up(draft)


def test_a_plain_till_line_does_not_stand_in_the_way_of_an_article():
    draft = receipts.draft_from(form([MILK, BREAD, ("CARD HOLDER", "5,00"), ("Bar", "5,00")], "8,68"))
    assert article_lines(draft)[2] == ("CARD HOLDER", 500)


@pytest.mark.parametrize("name", [n for n, _ in LIKE_TILL])
def test_an_article_named_like_a_till_line_says_more(name):
    assert receipts.till_words(name) and receipts.says_more(name)


def test_the_only_article_that_gets_the_total_says_what_was_read():
    """BROT 2,49 and a second article nobody read: the sum must not look right without a word."""
    draft = receipts.draft_from(form([("BROT", "2,49"), ("MwSt", "1,19")], "3,68"))
    assert article_lines(draft) == [("BROT", 368)] and draft["lines"][0]["doubt"] == {"one_article": 249}
    same = receipts.draft_from(form([("BROT", "3,68"), ("MwSt", "0,24")], "3,68"))
    assert article_lines(same) == [("BROT", 368)] and "doubt" not in same["lines"][0]


# The next cases are the iPhone's own (RecordingFaultsTests.swift), so both read a receipt the same way.
@pytest.mark.parametrize("line, name, address", [
    ("KORNBLUME MARKT (made up)  Beispielweg 1, 00000 Musterstadt", "KORNBLUME MARKT (made up)", "Beispielweg 1, 00000 Musterstadt"),
    ("KORNBLUMEMARKmadeup)  Beispielweg 1, 00000 Musterstadt", "KORNBLUMEMARKmadeup)", "Beispielweg 1, 00000 Musterstadt"),
    ("Kornblume Markt Beispielstraße 12a, 00000 Musterstadt", "Kornblume Markt", "Beispielstraße 12a, 00000 Musterstadt"),
    ("Kornblume Markt, Beispielstr. 12", "Kornblume Markt", "Beispielstr. 12"), ("Kornblume  00000 Musterstadt", "Kornblume", "00000 Musterstadt"),
    ("Le Bleuet  12 rue des Exemples", "Le Bleuet", "12 rue des Exemples"), ("Cornflower Market 12 Example Street", "Cornflower Market", "12 Example Street"),
    ("La Flor calle Ejemplo 5", "La Flor", "calle Ejemplo 5"), ("Kornblume\nBeispielweg 1\n00000 Musterstadt", "Kornblume", "Beispielweg 1, 00000 Musterstadt"),
    # A number of its own is not an address.
    ("Shop 24", "Shop 24", None), ("Studio 54", "Studio 54", None), ("7 Zwerge Laden", "7 Zwerge Laden", None), ("Markt 1000", "Markt 1000", None),
    ("SHOP 24  Beispielweg 1, 00000 Musterstadt", "SHOP 24", "Beispielweg 1, 00000 Musterstadt"), ("Kornblume  Markt", "Kornblume Markt", None),
    ("Seeweg 5", "Seeweg 5", None), ("بقالة النور", "بقالة النور", None), ("", None, None), (None, None, None)])
def test_the_shop_keeps_its_name_and_not_its_address(line, name, address):
    assert receipts.shop_and_address(line) == (name, address)


def test_the_address_goes_into_branch_only_when_that_is_empty():
    found = form([MILK], "1,19") | {"store": "Kornblume  Beispielweg 1"}
    drafts = [receipts.draft_from(found | {"branch": b}) for b in (None, "", "Musterallee 2")]
    assert [(d["store"], d["branch"]) for d in drafts] == [("Kornblume", "Beispielweg 1"), ("Kornblume", "Beispielweg 1"), ("Kornblume", "Musterallee 2")]


@pytest.mark.parametrize("row", ["A6: 7% 220,82 4,680 24,42", "Ак: 74, 6,907 00,42 6,489", "Ас: 788 22,82 2,80 24,42", "Ac: 788 22,82 2,80 24,42", "Ас: 7% 207,75 24,24 188,99"])
def test_a_spoilt_tax_row_is_known_by_its_look_and_never_put_back(row):
    name, price = row.rsplit(" ", 1)
    assert receipts.tax_row(row, "") and receipts.tax_row(name, price)
    draft = receipts.draft_from(form([MILK, BREAD, (name, price)], in_euros(368 + (receipts.cents(price) or 0))))  # the sum would even need it
    assert article_lines(draft) == [("Vollmilch 3,5%", 119), ("Roggenbrot", 249)]


@pytest.mark.parametrize("row", ["Ei: 10 Stk 2,89", "Tee 3,5% 1,19 2,38", "Brot 2 x 1,25 2,50", "4 Stk x 0,59"])
def test_an_article_with_a_colon_or_amounts_is_no_tax_row(row):
    assert not receipts.tax_row(row, "")


@pytest.mark.parametrize("rows, each", [
    ([("BIO BANANEN", "1,68"), ("0,842 kg x 1,99 EUR/kg", "1,68")], 199), ([("BIO BANANEN 0,842 kg x 1,99 EUR/kg", "1,68")], 199),  # 1,68 / 0,842 is 2,00
    ([("HAEHNCHEN", None), ("0,615 kg x 8,99 EUR/kg", "5,53")], 899), ([("Baklava (2St *1,20 €/St)", "2,40")], 120),
    ([("2 x 0,39", "0,78"), ("Joghurt", "0,78")], 39), ([("BROT", "2,49")], None), ([("BIO BANANEN 0,842 kg x 1,99 EUR/kg", "3,00")], None)])
def test_the_printed_price_for_one_or_per_kilo_goes_along(rows, each):
    """D10: the same name the iPhone reads, `each_cents`."""
    line, = receipts.draft_from(form(rows, None))["lines"]
    assert line.get("each_cents") == each


def test_the_details_question_brings_the_printed_price_too():
    lines = [{"price_cents": 168, "quantity": 1, "unit": None}, {"price_cents": 236, "quantity": 1, "unit": None}]
    receipts.keep_weights([{"number": 0, "weight": "0,842", "per_kg": "1,99"}], lines)
    receipts.keep_count_lines([{"number": 1, "count": 4, "each": "0,59"}], lines)
    assert [(x["quantity"], x["each_cents"]) for x in lines] == [(0.842, 199), (4, 59)]


@pytest.mark.parametrize("name, price", [("E 45% Gouda", "2,19"), ("B 3,5% Milch", "1,19"), ("D 30% Schmand", "0,79"), ("A 7% Traubensaft 2 x 1,10", "2,20")])
def test_an_article_that_begins_with_a_letter_and_a_percentage_is_kept(name, price):
    """Gouda 2,19 and bread 2,00 make 4,19. The cheese vanished without a word, and the bread was given the whole 4,19."""
    assert not receipts.tax_row(name, price)
    draft = receipts.draft_from(form([(name, price), ("Brot", "2,00"), ("A: 7% 22,82 1,60", "24,42"), ("A 19% MwSt", "0,40")] + TILL, in_euros(200 + receipts.cents(price))))
    assert [(x["raw_name"], x["price_cents"]) for x in draft["lines"]] == [(name, receipts.cents(price)), ("Brot", 200)]
    assert receipts.adds_up(draft) and "left_out" not in draft and not any("doubt" in x for x in draft["lines"])


@pytest.mark.parametrize("name, price", [("A 19% MwSt", "3,99"), ("A: 7%", "24,42"), ("B 7,00% Umsatzsteuer", "1,60"), ("A 19% Nettoumsatz", "10,00"), ("C 5,5% TVA", "0,33"),
                                         ("A 7% ermäßigter Steuersatz", "1,60"), ("A 7% Lebensmittel 22,82 1,60", "24,42"), ("B 21% IVA cuota", "2,10"), ("A 19,00% MwSt-Betrag EUR", "1,90")])
def test_a_rate_with_the_tills_words_or_its_sum_stays_a_tax_row(name, price):
    assert receipts.tax_row(name, price)


def test_a_line_of_spaces_is_read_at_once():
    import time
    start = time.monotonic()
    draft = receipts.draft_from(form([("Brot" + " " * 1500 + "x", "2,00")], "2,00"))
    assert time.monotonic() - start < 1 and article_lines(draft) == [("Brot x", 200)]
