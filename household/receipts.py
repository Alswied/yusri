# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reads a receipt into a draft. The AI classifies and copies; code does everything exact.

Images stay in memory and are dropped when reading ends (HH-REC-05).
"""

import base64
import io
import itertools
import json
import os
import logging
import re
import threading
import time

import httpx
import pi_heif
import pypdfium2

from . import prep
from PIL import Image, ImageOps, UnidentifiedImageError

pi_heif.register_heif_opener()  # iPhone photos, the same on every system; read only, so no GPL encoder

MODEL = "qwen3.5:4b"
PROMPT_VERSION = 8  # raise it when PROMPT or SCHEMA changes, so results stay comparable
OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")  # Docker: the host's or a second container's Ollama
MAX_SIDE = 1600
# A receipt whose lines don't add up is read once more from a sharper picture. At 1600 the model joined Bizim's small
# "F-Lebensmittel 0,20" to the line above and skipped "aabrot 8,00"; at 2400 it read all 10 lines (Hadi, 11 Dec 2026).
SHARP_SIDE = 2400
BOOKLET_SIDE = 2000  # handwritten booklet dates need more detail than a receipt: 17 of 17 read right instead of 15 (measured)
CATEGORIES = ["food", "drinks", "household", "medicine", "hygiene", "other"]
# Keep this form small. Adding a per-line category here made the model stop after the first line
# (22/74 lines against 72/74), so anything beyond copying happens in later steps.
SCHEMA = {
    "type": "object",
    "properties": {
        "store": {"type": ["string", "null"]},
        "branch": {"type": ["string", "null"], "description": "the shop's full address: street, number, postcode and town"},
        "date": {"type": ["string", "null"], "description": "as printed"},
        "total": {"type": ["string", "null"], "description": "exactly as printed"},
        "items": {"type": "array", "items": {
            "type": "object",
            "properties": {"quantity": {"type": ["number", "null"], "description": "the number before X, such as 3 in 3X, or the number after the price"},
                           "barcode": {"type": ["string", "null"], "description": "the long article number, if printed"},
                           "name": {"type": "string"},
                           "price": {"type": "string", "description": "the amount in the last column of the line, the total for the line"}},
            "required": ["name", "price"]}},
    },
    "required": ["store", "branch", "date", "total", "items"],
}
PROMPT = """Read this receipt or invoice from the very first article. Copy every purchased line, in order, exactly as
printed. A name can be on the line below its article number. For 3X with two prices, the price is the last one, for all 3.
A number after a price, such as the 2 in 3,00 2, is the quantity. A letter after a price is a tax code. Coupons, discounts and money back
for empties (Leergut, Pfand) are lines too. Copy prices
and the total exactly as printed, such as 1,29 or -1,00. Skip tax summaries, payment lines and card details.
The branch is the shop's own street, postcode and town, usually at the top or bottom, not the company name.
After the articles, add each coupon saving as its own line with a minus price. Keep the 3X and 2X counts in quantity."""
# Two short follow-ups. Asked in one go, the model drops these to get through the articles.
SAVINGS_PROMPT = """This receipt lists coupons or savings after the articles, such as under Coupon-Ersparnis, or money back for
empties, such as Mehrwegleergut or Einwegleergut with a minus amount. Copy each one with its amount. Don't include the article
lines or the total saved."""
SAVINGS_SCHEMA = {"type": "object", "properties": {"savings": {"type": "array", "items": {"type": "object", "properties": {
    "name": {"type": "string"}, "amount": {"type": "string"}}, "required": ["name", "amount"]}}}, "required": ["savings"]}
# One question for all of these, because each extra look at the photo costs about 6 seconds. Measured in the proof test.
DETAILS_PROMPT = """For each numbered article below, copy from this receipt: the long number printed next to it (barcode), the digit printed
right after its price (digit), a count printed on its own line just above or below it, such as 2 x 0,39, with the price of one
(count, each), and a weight with its price per kilo, such as 0,352 kg * 3,99 €/kg (weight, per_kg). Use null for what isn't printed.\n"""
DETAILS_SCHEMA = {"type": "object", "properties": {"lines": {"type": "array", "items": {"type": "object", "properties": {
    "number": {"type": "integer"}, "barcode": {"type": ["string", "null"]}, "digit": {"type": ["string", "null"]},
    "count": {"type": ["number", "null"]}, "each": {"type": ["string", "null"]},
    "weight": {"type": ["string", "null"]}, "per_kg": {"type": ["string", "null"]}},
    "required": ["number", "barcode", "digit", "count", "each", "weight", "per_kg"]}}}, "required": ["lines"]}
SORT_PROMPT = """Sort these product lines from {}shopping receipt. For each line give its number and a category.
food: things to eat. drinks: anything to drink, including alcohol. medicine: medicines and pharmacy items.
hygiene: body care, nappies, toilet paper. household: cleaning, tools, repairs, paper. other: anything else."""
SORT_SCHEMA = {"type": "object", "properties": {"lines": {"type": "array", "items": {
    "type": "object", "properties": {"number": {"type": "integer"}, "category": {"enum": CATEGORIES}},
    "required": ["number", "category"]}}}, "required": ["lines"]}
RECEIPT_LANGUAGE = {"de": "a German ", "en": "an English ", "fr": "a French ", "es": "a Spanish ", "ar": "an Arabic "}  # the home's country says it (details.COUNTRIES); unknown: no word


def sort_prompt(language: str | None = "de") -> str:
    """The sorting prompt for the home's receipts. German is the one measured; it reads as it always did."""
    return SORT_PROMPT.format(RECEIPT_LANGUAGE.get(language, "a "))


PACK = re.compile(r"(?<![\d,.])(\d+(?:[.,]\d+)?)\s*(kg|g|l|ml|cl|st(?:ü|ue)?c?k?|er)\b(?!\s*%)", re.I)
COUNT_LINE = re.compile(r"^\W*(\d{1,2})\s*(?:st(?:ü|ue)?c?k?\.?)?\s*[x×*]\s*(\d+[.,]\d{2})?\W*(?:€|eur)?\W*$", re.I)  # 2 x 0,39 alone
WEIGHT_LINE = re.compile(r"^\W*\d+[.,]\d+\s*kg\s*[x×*]", re.I)  # 1,272 kg x 1,29 EUR/kg: part of the line above
# A weighed article: its weight and price per kilo, as tills print them under or beside the name. The model drops that
# line, prints it as a line of its own, or puts the weight in quantity, so code finds it wherever it ended up and keeps
# it only when weight times price per kilo is the line's price (Hadi, 11 Dec 2026: Zucchini 0,610 kg was saved as 1).
WEIGHED = re.compile(r"\(?\s*(?<![\d.,])(\d+[.,]\d{1,3})\s*kg\s*[x×*]\s*(?:€|eur)?\s*(\d+[.,]\d{2})\s*(?:€|eur)?\s*/\s*kg\s*\)?", re.I)
PER_KG = re.compile(r"(\d+[.,]\d{2})\s*(?:€|eur)?\s*/\s*kg", re.I)
COUNT_IN_NAME = re.compile(r"(?<![\d.,])(\d{1,3})\s*(?:st(?:ü|ue)?c?k?\.?)?\s*[*x×à@]\s*(?:€|eur)?\s*(\d+[.,]\d{2})", re.I)  # Bizim: (2St *1,20 €/St)
# The same count and price of one, as text to take out of the name: "Brot 5 x 0,80 €/St" is bread. Some tills print
# it beside the name, and the model kept it there (Hadi, 10 Dec 2026). raw_name keeps the line as printed.
COUNT_TEXT = re.compile(r"\s*\(?\s*(?<![\d.,])\d{1,3}\s*(?:st(?:ü|ue)?c?k?\.?)?\s*[*x×à@]\s*(?:€|eur)?\s*\d+[.,]\d{2}\s*(?:€|eur)?"
                        r"\s*(?:/\s*(?:st(?:ü|ue)?c?k?|stück|pc|pcs|each)\.?)?\s*\)?", re.I)
BARCODE = re.compile(r"(?<!\d)(\d{13}|\d{8})(?!\d)")
UNIT = {"kg": "kg", "g": "g", "l": "l", "ml": "ml", "cl": "cl", "er": "piece"}
PRICE_TERMS = (("member", re.compile(r"lidl\s*plus|payback|deutschlandcard|kundenkarte|mitglied|treue", re.I)),
               ("coupon", re.compile(r"coupon|gutschein|voucher|\bbon\b", re.I)),
               ("discount", re.compile(r"rabatt|nachlass|preisvorteil|aktion|reduziert", re.I)))
# Lines that are never an article: totals, payment, the tax table and what the till prints below the articles. The
# same words as the iPhone's reader (PhoneReaders.swift `summary`), so both read a receipt the same way (R1, R5).
SUMMARY_LINE = re.compile(r"^\W*(?:zwi\w*\.?\s*summe|zwischensumme|summe|sub-?total|gesamt\w*|total\w*|zu\s*zahlen|"
                          r"zu\s*bezahlen|zahlbetrag|amount due|to pay|bar|bargeld|cash|gegeben|zur(?:[üu]|ue)ck|r(?:[üu]|ue)ckgeld|change|"
                          r"karte|card|ec[- ]?cash|ec[- ]?karte|girocard|visa|mastercard|maestro|mwst|ust|vat|tax|netto|brutto|"
                          r"steuer|total à payer|montant|à payer|importe|a pagar|"
                          r"trans(?:aktion\w*)?[- ]?(?:nr|num)\w*|signatur\w*|process\s?data|kassenbeleg\w*|kundenbeleg|tse\w*|"
                          r"serien\w*|terminal\w*|beleg(?:[- ]?(?:nr|nummer))?|kartenzahlung|kontaktlos)\b", re.I)
# A row of the tax table, "A: 7% 22,82 1,60 24,42": a tax letter with a rate, or a rate and three amounts where net and
# tax make the gross. By its shape too, because a scan read "A: 7%" as "A: 78" (R2), and then only the sum tells.
TAX_RATE = re.compile(r"^\W*[A-E]\s*[:=]?\s*\d{1,2}(?:[.,]\d{1,2})?\s?%", re.I)
TAX_SHAPE = re.compile(r"^\W*(?:[A-E]\s*[:=]?\s*)?\d{1,2}(?:[.,]\d{1,2})?\s?%?\s+(-?\d+[.,]\d{2})\s+(-?\d+[.,]\d{2})\s+(-?\d+[.,]\d{2})\b", re.I)

TAX_SUM = re.compile(r"(-?\d+[.,]\d{2})\s+(-?\d+[.,]\d{2})\s+(-?\d+[.,]\d{2})\s*$")  # net, tax and gross, whatever stands before them
TAX_WORD = re.compile(r"\b(?:\w*(?:steuer|umsatz|mwst)\w*|(?:netto|brutto|waren)\w*|erm(?:äßigt|aessigt|\.)\w*|taux|base|imponible|cuota|rate|excl|hors|taxes?)\b", re.I)  # beside TILL_WORDS, after a rate only

# Where a shaken photo spoilt both the rate and the sum, its look still tells: one or two letters, a colon and three
# amounts or more, "Ac: 788 22,82 2,80 24,42". The same rule as the iPhone's `taxLook` (PhoneReaders.swift).
TAX_LOOK = re.compile(r"^\W*[^\W\d_]{1,2}\d?\s*[:;](?:[\W\d_]*?\d+[.,]\s?\d+){3}")


def tax_row(name: str, price) -> bool:
    """Whether a line the model copied is a row of the tax table, wherever it put the gross amount."""
    text = f"{name} {price or ''}".strip()[:200]
    if TAX_LOOK.match(text) or tax_gross(name, price) is not None:
        return True
    # "E 45% Gouda 2,19", "B 3,5% Milch 1,19" begin like one and are food: a rate alone is a tax row only while nothing but the
    # till's words follow, or net and tax that make the gross. An article dropped here would be missing without a word.
    rate = TAX_RATE.match(text)
    return bool(rate) and (not says_more(TAX_WORD.sub(" ", text[rate.end():])) or bool(TAX_SUM.search(text)) and sums_up(TAX_SUM.search(text)))


def sums_up(found) -> bool:
    net, tax, gross = (cents(x) for x in found.groups())
    return None not in (net, tax, gross) and abs(net + tax - gross) <= 1


def tax_gross(name: str, price) -> int | None:
    """The gross amount of a tax row known by its sum: what was paid at that rate."""
    shape = TAX_SHAPE.match(f"{name} {price or ''}".strip())
    if not shape:
        return None
    return cents(shape[3]) if sums_up(shape) else None


# A photo held askew puts the address beside the shop's name. It begins at a street with its number, a number with its
# street, or a postcode with its town. The same rules as the iPhone's `shopName` (PhoneReaders.swift).
_NUMBER_FIRST = (r"\d{1,4}\s?[a-z]?,?\s+(?:(?:rue|avenue|boulevard|chemin|impasse)\b|[^\W\d_]+\s+(?:street|road|avenue|lane)\b)")
ADDRESS_IN_NAME = re.compile(
    r"[\s,]+[^\W\d_](?:[^\W\d_]|[.\-])*(?:str|straße|strasse|weg|platz|allee|gasse|damm|ufer|chaussee|street|road|avenue)\.?\s*\d{1,4}\s?[a-z]?\b.*$"
    r"|[\s,]+(?:rue|avenue|boulevard|calle|plaza|avenida)\s+[^\W\d_].*\d.*$|[\s,]+\d{5}\s+[^\W\d_].*$|[\s,]+" + _NUMBER_FIRST + ".*$", re.I)
ADDRESS_ALONE = re.compile("^" + _NUMBER_FIRST + r"|[^\W\d_].*\s\d{1,4}\s?[a-z]?\s*(?:,|$)|\b\d{4,5}\s+[^\W\d_]", re.I)


def shop_and_address(line) -> tuple[str | None, str | None]:
    """The shop's name without its address, and the address that was cut off. A name that holds a number itself
    ("Shop 24", "Studio 54") keeps it, and a name always keeps something with letters."""
    pieces = [x.strip() for x in re.split(r"\s*\n\s*|\s{2,}", str(line or "")[:300]) if x.strip()]  # what stood apart on the paper
    if not pieces:
        return None, None
    at = next((n for n, piece in enumerate(pieces) if n and ADDRESS_ALONE.search(piece)), len(pieces))
    name, address = " ".join(pieces[:at]), pieces[at:]
    if cut := ADDRESS_IN_NAME.search(name):
        bare = name[:cut.start()].strip(" ,;-")
        if re.search(r"[^\W\d_]", bare):
            name, address = bare, [cut[0].strip(" ,;-"), *address]
    return name, ", ".join(address) or None


# The words that say what is to be paid, with one letter misread: "ZU BEZAMLEN" (the iPhone's almostTotal).
PAY_WORDS = ("bezahlen", "zahlbetrag", "gesamtbetrag", "gesamtsumme", "summe")


def almost_total(name: str) -> bool:
    return any(len(word) == len(known) and word[0] == known[0] and sum(a != b for a, b in zip(word, known)) <= 1
               for word in re.findall(r"[^\W_]+", name.casefold())[:2] for known in PAY_WORDS)


def till_words(name: str) -> bool:
    """A total, a payment or the till's own line, by how it begins."""
    return bool(SUMMARY_LINE.match(name)) or almost_total(name)


def till_line(name: str, price) -> bool:
    """A total, a payment, the till's own line or a tax row: never an article (R1, R2)."""
    return till_words(name) or tax_row(name, price)


class ReaderError(Exception):
    pass


# Reasons the AI can't answer at all. The screens say so and keep working without it (HH-AI-05).
UNAVAILABLE = {"model_unavailable", "not_enough_memory", "other_model_missing"}


def real_barcode(code) -> bool:
    """EAN codes carry a check digit. A misread digit fails it, and a blank is better than a wrong barcode."""
    code = str(code or "")
    if len(code) not in (8, 13) or not code.isdigit():
        return False
    return sum(int(d) * (3 if (len(code) - i) % 2 == 0 else 1) for i, d in enumerate(code)) % 10 == 0


DEPOSIT = re.compile(r"pf\w{0,3}nd|einweg|mehrweg|leergut", re.I)


def coupon_targets(coupon: dict, lines: list[dict]) -> list[dict]:
    """Which lines a coupon belongs to: by name, then by the price of one, or else the whole receipt."""
    words = [w for w in re.findall(r"[\w&]+", coupon["name"].casefold()) if not re.fullmatch(r"\d+|coupon\w*|rabatt|aktion|couponaktion", w)]
    def named(line: dict) -> bool:
        text = re.sub(r"\s*&\s*", "&", line["name"].casefold())
        for word in words:
            short = "&".join(part[0] for part in word.split("&") if part) if "&" in word else None  # Head&Shoulders prints as H&S
            if (len(word) >= 3 and (word in text or any(w.startswith(word[:6]) for w in text.split()))) or (short and short in text):
                return True
        return False
    return ([x for x in lines if named(x)] or [x for x in lines if x["price_cents"] == -coupon["price_cents"] * x["quantity"]] or lines)


def apply_coupons(draft: dict) -> None:
    """A coupon isn't a product. It comes off the lines it belongs to, shared by price, so the receipt still adds up to the cent.
    The bottle deposit is never discounted, and money back for empties (Leergut) is not a coupon."""
    coupons = [x for x in draft["lines"] if x["price_terms"] == "coupon" and x["price_cents"] < 0 and not DEPOSIT.search(x["name"])]
    goods = [x for x in draft["lines"] if x not in coupons and x["price_cents"] > 0 and not DEPOSIT.search(x["name"])]
    if not coupons or not goods:
        return
    for coupon in coupons:
        targets = coupon_targets(coupon, goods)
        base = sum(x["price_cents"] for x in targets)
        left = -coupon["price_cents"]
        if left > base:
            continue  # it can't be right, so it stays visible as its own line
        for i, line in enumerate(targets):
            share = left if i == len(targets) - 1 else round(-coupon["price_cents"] * line["price_cents"] / base)
            if not share:
                continue  # nothing came off it: it has no coupon
            line["price_cents"] -= share
            line["discount_cents"] = line.get("discount_cents", 0) + share
            line["price_terms"] = "coupon"
            left -= share
        draft["lines"].remove(coupon)


def keep_barcodes(found: list[dict], lines: list[dict]) -> None:
    """A number that fails its check digit is dropped. A till that prints article numbers prints them on most lines, so a stray
    one or two are ignored: a card terminal's ID passed the check digit by chance, and a wrong barcode is worse than a blank."""
    codes = {r["number"]: r["barcode"] for r in found if 0 <= r.get("number", -1) < len(lines) and real_barcode(r.get("barcode"))}
    if len(codes) * 2 >= len(lines):
        for number, code in codes.items():
            lines[number]["barcode"] = code


def keep_counts(found: list[dict], lines: list[dict]) -> None:
    """Tills that print the count after the price. Most lines say 1, so a reply giving something else for most is ignored."""
    counts = {r["number"]: int(r["digit"]) for r in found if re.fullmatch(r"\d{1,2}", str(r.get("digit"))) and 0 <= r.get("number", -1) < len(lines)}
    if len(counts) < len(lines) or sum(n == 1 for n in counts.values()) * 2 < len(lines):
        return  # not a till that prints counts this way
    for number, count in counts.items():
        if count > 1 and lines[number].get("unit") != "kg":  # a weighed article has no count
            lines[number]["quantity"] = count


def keep_count_lines(found: list[dict], lines: list[dict], exponent: int = 2) -> None:
    """Tills that print "2 x 0,39" on a line of its own: Netto above the article, others below it. The model may tie the
    count to the wrong neighbour, so code decides: the count goes to the article it names or the one next to it, whichever
    costs exactly count times the price of one. If none does, nothing changes. Weights such as 1,272 kg aren't counts."""
    for r in found:
        count, each, number = r.get("count"), cents(r.get("each"), exponent), r.get("number", -1)
        if not (isinstance(count, (int, float)) and count == int(count) and 2 <= count <= 99 and each and each > 0):
            continue
        for near in (number, number - 1, number + 1):
            if 0 <= near < len(lines) and lines[near].get("unit") != "kg" and lines[near]["price_cents"] == int(count) * each:
                lines[near] |= {"quantity": int(count), "each_cents": each}
                break


def kilos(text) -> float | None:
    """A weight as printed, 0,352 or 1.522, in kg."""
    m = re.fullmatch(r"\s*(\d+[.,]\d{1,3}|\d+)\s*(?:kg)?\s*", str(text if text is not None else ""), re.I)
    return float(m[1].replace(",", ".")) if m else None


def by_weight(weight, per_kg_cents, price_cents) -> bool:
    """True when weight times the price per kilo is the line's price, give or take the till's rounding."""
    return (isinstance(weight, (int, float)) and 0 < weight < 100 and bool(per_kg_cents) and per_kg_cents > 0
            and bool(price_cents) and price_cents > 0 and abs(round(weight * per_kg_cents) - price_cents) <= 1)


def weigh(line: dict, weight: float, per_kg_cents: int) -> None:
    line["quantity"], line["unit"] = round(weight, 3), "kg"
    line["each_cents"] = per_kg_cents  # as printed: worked out from the total it can be a cent off (D10)
    if line.get("pack_unit") in ("kg", "g"):
        line["pack_amount"] = line["pack_unit"] = None  # the weight, not a pack size


def keep_weights(found: list[dict], lines: list[dict], exponent: int = 2) -> None:
    """The weight the details question found for each article. The model may tie it to the wrong neighbour, so code
    decides: it goes to the article it names or the one next to it, whichever costs exactly weight times price per kilo."""
    for r in found:
        weight, per, number = kilos(r.get("weight")), cents(r.get("per_kg"), exponent), r.get("number", -1)
        if not weight:
            continue
        for near in (number, number - 1, number + 1):
            if 0 <= near < len(lines) and lines[near].get("unit") != "kg" and by_weight(weight, per, lines[near]["price_cents"]):
                weigh(lines[near], weight, per)
                break


def adds_up(draft: dict) -> bool:
    return sum(line["price_cents"] for line in draft["lines"]) == draft["total_cents"]


def cents(text, exponent: int = 2) -> int | None:
    """Money as whole smallest units, from whatever was copied: "1,29 B", "-1,00", "1,00-" or "1.234,56". The exponent
    is the currency's (2 for euros: cents; 0 for yen: "1.234" is 1234; 3 for dinars: "1.250" is 1250 fils)."""
    t = str(text if text is not None else "")
    if exponent == 0:
        m = re.search(r"\d{1,3}(?:[.,\s]\d{3})+|\d+", t)
        digits = re.sub(r"[.,\s]", "", m[0]) if m else ""
    else:
        m = re.search(r"(\d{1,3}(?:[.\s]\d{3})*)[.,](\d{" + str(exponent) + r"})|\d+", t)  # the last group is the decimals
        digits = (re.sub(r"[.\s]", "", m[1]) + "." + m[2] if m[1] is not None else m[0]) if m else ""
    if not m:
        return None
    negative = "-" in t[:m.start()] or t[m.end():].lstrip().startswith("-")
    value = round(float(digits) * 10 ** exponent)
    return -value if negative else value


MONTHS = {name: n for n, names in enumerate((
    "jan januar january", "feb februar february", "mär mar maerz märz march", "apr april", "mai may", "jun juni june",
    "jul juli july", "aug august", "sep sept september", "okt oct oktober october", "nov november", "dez dec dezember december"), 1)
    for name in names.split()}


def iso_date(text, day_first: bool = False) -> str | None:
    """Dates as tills print them: 2026-11-07, 07.11.2026, 7.11.26, 07.November.2026, and 11/7/2026, which is month first
    unless the home's country writes the day first (Britain, Germany: 7 November)."""
    t = str(text or "")
    if m := re.search(r"\b(\d{4})[-./](\d{2})[-./](\d{2})\b", t):
        return f"{m[1]}-{m[2]}-{m[3]}"
    if m := re.search(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})\b", t):
        return f"{m[3] if len(m[3]) == 4 else '20' + m[3]}-{int(m[2]):02}-{int(m[1]):02}"
    if (m := re.search(r"\b(\d{1,2})\.?\s*([a-zäöü]+)\.?\s*(\d{4})\b", t, re.I)) and m[2].casefold() in MONTHS:
        return f"{m[3]}-{MONTHS[m[2].casefold()]:02}-{int(m[1]):02}"
    if m := re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})\b", t):
        day, month = (m[1], m[2]) if day_first else (m[2], m[1])
        if int(month) > 12 >= int(day):
            day, month = month, day  # 11/25/2026 can only be month first, wherever it was printed
        year = m[3] if len(m[3]) == 4 else "20" + m[3]
        return f"{year}-{int(month):02}-{int(day):02}" if 1 <= int(month) <= 12 and 1 <= int(day) <= 31 else None
    return None


def first_page(data: bytes, largest: int) -> Image.Image:
    """The first page of a PDF, drawn at the size it will be used, in memory only."""
    pdf = pypdfium2.PdfDocument(data)
    try:
        page = pdf[0]
        return page.render(scale=largest / max(page.get_size())).to_pil().copy()
    finally:
        pdf.close()


def prepare(data: bytes, filename: str = "", largest: int = MAX_SIDE, part: tuple[float, float, float, float] | None = None) -> bytes:
    """Any accepted upload as PNG bytes, no larger than `largest` on its long side. `part` cuts out a share of the
    picture first (left, top, right, bottom, from 0 to 1), so that part is read in more detail."""
    try:
        if data.startswith(b"%PDF") or filename.casefold().endswith(".pdf"):
            image = first_page(data, largest).convert("RGB")
        else:
            image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, IndexError, pypdfium2.PdfiumError) as exc:
        raise ReaderError("unreadable_image") from exc
    if part:
        w, h = image.size
        image = image.crop((int(w * part[0]), int(h * part[1]), int(w * part[2]), int(h * part[3])))
    image.thumbnail((largest, largest))
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def pack_size(name: str) -> tuple[float | None, str | None]:
    """"Butter Irische 250g" is a 250 g pack. Needed to compare prices fairly across sizes."""
    m = PACK.search(name)
    if not m:
        return None, None
    return float(m[1].replace(",", ".")), UNIT.get(m[2].casefold(), "piece")


def price_terms(name: str, price: int) -> str:
    """Public price, member price, coupon or discount, as far as the receipt shows it."""
    for term, pattern in PRICE_TERMS:
        if pattern.search(name):
            return term
    return "discount" if price < 0 else "normal"


def total_lines(lines: list[dict], total: int | None) -> list[dict]:
    """R3, the same rule as the iPhone's (withoutTotalLines): a line that costs exactly the printed total is most likely
    the total itself, a payment or a tax row read as an article. Lines that already add up are never doubted. If the
    rest adds up without such lines, they are left out and returned, so the review screen says so. If the rest is
    nothing, one article cost the whole receipt: the first is the article, the others are what the till printed under
    it. Otherwise they stay and are marked, for a person to decide. Never dropped silently."""
    if not total or total <= 0 or sum(line["price_cents"] for line in lines) == total:
        return []
    same = [line for line in lines if line["price_cents"] == total]
    rest = sum(line["price_cents"] for line in lines) - total * len(same)
    out = same if rest == total else same[1:] if rest == 0 else []
    if not out:
        for line in same:
            line["doubt"] = (line.get("doubt") or {}) | {"total": True}  # beside a mark it already has, never in its place
        return []
    lines[:] = [line for line in lines if not any(line is x for x in out)]
    return [{"name": line["raw_name"], "price_cents": line["price_cents"]} for line in out]


# Every word a till line is made of. A dropped line comes back only when it says something besides these: "MwSt" or
# "Netto 7%" may cost exactly what an article nobody read cost, and would then hide that it is missing.
TILL_WORDS = frozenset("""summe zwi zwischensumme sub subtotal gesamt gesamtbetrag gesamtsumme total totalbetrag betrag zu zahlen bezahlen zahlbetrag
zahlung amount due to pay paid bar bargeld cash gegeben zurück zurueck rückgeld rueckgeld change karte karten card ec eccash eckarte girocard
visa mastercard maestro debit debitkarte credit kredit kreditkarte vpay mwst ust vat tax netto brutto steuer steuern steuersatz satz payer montant tva
ttc ht importe pagar iva trans transaktion transaktionsnr transaktionsnummer transnr nr num nummer no signatur signaturzähler zähler process data
processdata kassenbeleg kundenbeleg händlerbeleg tse serien seriennr seriennummer terminal terminalid id beleg belegnr belegnummer kartenzahlung
kontaktlos contactless eur euro usd chf gbp inkl incl inklusive exkl enthalten artikel posten pos anzahl stk stück mit von und der die das in am
""".split())


def says_more(name: str) -> bool:
    """Whether a line that begins like the till's own names something besides it: TOTALREINIGER, CARD HOLDER. Numbers,
    rates, card digits, single letters and anything with a digit in it are the till's."""
    return any(len(word) > 1 and word.isalpha() and word not in TILL_WORDS and not almost_total(word)
               for word in re.findall(r"[^\W_]+", name.casefold()))


MOST_DROPPED = 12  # till lines tried together: 4,096 sums at most


def put_back(lines: list[dict], dropped: list[tuple], total: int | None) -> None:
    """TOTALREINIGER, CARD HOLDER: an article can begin like a till line, and was dropped for its words. When the articles
    don't add up and exactly one choice of the fewest dropped lines makes the sum right to the cent, those were
    articles and go back where they stood. A line of nothing but till words is never one (says_more). A line costing the total stays out, and with nothing else to add to, nothing is
    tried: net and tax, or cash less change, always make the total too."""
    have = sum(line["price_cents"] for line in lines)
    if not total or not have or have == total:
        return
    could = [(after, line) for after, line in dropped if line["price_cents"] not in (0, total) and says_more(line["raw_name"])][:MOST_DROPPED]
    for size in range(1, len(could) + 1):
        fits = [some for some in itertools.combinations(could, size) if have + sum(line["price_cents"] for _, line in some) == total]
        if len(fits) > 1:
            return  # two ways to make the sum: nobody can say which one was bought
        if fits:
            for after, line in reversed(fits[0]):  # the later one first, so two after the same article keep their order
                # a strip's own copy of a seam line may be gone after joining: then the equal one is meant
                at = next((n + 1 for same in (lambda x: x is after, lambda x: x == after) for n, x in enumerate(lines) if same(x)), len(lines))
                lines.insert(0 if after is None else at, line)
            return


def seen_once(strips: list[list[tuple]]) -> list[tuple]:
    """The dropped lines of a receipt read in strips, a line both strips saw at their seam kept once."""
    out: list[tuple] = []
    for strip in strips:
        known = {(line["raw_name"], line["price_cents"]) for _, line in out}
        out += [d for d in strip if (d[1]["raw_name"], d[1]["price_cents"]) not in known]
    return out


def only_by_total(draft: dict) -> bool:
    """One line that costs what the receipt costs only because settle_total gave it the total. As a second reading it proves
    nothing: any single line would add up like that, and must not take the place of the articles the first one read."""
    return len(draft["lines"]) == 1 and "one_article" in (draft["lines"][0].get("doubt") or {})


def settle_total(draft: dict) -> dict:
    """Holds the lines of a whole receipt against its total, once every line is there (a long receipt is read in
    strips, and one strip alone says nothing about the sum)."""
    lines, total = draft["lines"], draft["total_cents"]
    put_back(lines, draft.pop("dropped", []), total)
    if len(lines) == 1 and total and total > 0 and lines[0]["price_cents"] != total:
        # One article costs the whole receipt; the other number was a price per m² or kilo. Or an article was not read:
        # the price that was read goes along, so the check screen says so and the sum hides nothing.
        lines[0]["doubt"] = (lines[0].get("doubt") or {}) | {"one_article": lines[0]["price_cents"]}
        lines[0]["price_cents"] = total
    draft.pop("left_out", None)
    if left_out := total_lines(lines, total):
        draft["left_out"] = left_out
    return draft


def draft_from(found: dict, day_first: bool = False, exponent: int = 2, whole: bool = True) -> dict:
    """Turn the model's form into a draft for people to check: code converts every value. `whole` is False for one strip
    of a long receipt: the lines are held against the total once the strips are joined (settle_total)."""
    cents_ = lambda text: cents(text, exponent)  # noqa: E731  the home currency's own smallest unit
    lines, count_lines, weight_lines = [], [], []
    dropped = []  # (the article before it, the line) for each line dropped only for its words: see put_back
    alone = None  # a name printed on its own line: its weight and amount stand on the line below (R4)
    items = found.get("items") or []
    for at, item in enumerate(items):
        price = cents_(item.get("price"))
        name = str(item.get("name") or "").replace("\n", " ").strip()
        named, alone = alone, None
        if WEIGHT_LINE.match(name):
            weighed = WEIGHED.search(name)
            after = items[at + 1] if at + 1 < len(items) else {}
            named_after = cents_(after.get("price")) == price and not WEIGHT_LINE.match(str(after.get("name") or ""))  # weight first, then name and amount
            if named and price and price > 0 and not named_after and weighed and by_weight(float(weighed[1].replace(",", ".")), cents_(weighed[2]), price):
                item, name = item | {"name": f"{named} {name}"}, f"{named} {name}"  # "HAEHNCHENBRUST" / "0,615 kg x 8,99 EUR/kg 5,53"
            else:
                if weighed:  # belongs to the article above it, or below on some tills
                    weight_lines.append((len(lines), float(weighed[1].replace(",", ".")), cents_(weighed[2])))
                continue
        if (counted_alone := COUNT_LINE.match(name)) and price:
            count_lines.append((len(lines), int(counted_alone[1]), cents_(counted_alone[2]) or price))  # sits before lines[len(lines)]
            continue
        if price is None and name and re.search(r"[^\W\d_]", name) and not till_line(name, None):
            alone = name  # perhaps the name of a weighed article whose amount is on the next line
            continue
        if price is None or not name or tax_row(name, item.get("price")):
            continue
        if exponent == 2 and re.search(r"\d[.,]\d{3}(?![\d.,])", str(item.get("price"))):
            continue  # three decimals is a price per litre or kilo, such as Price / L 1.969, not a line (not for yen or dinars: 1.250 is a price)
        like_till = till_words(name)
        barcode = BARCODE.search(str(item.get("barcode") or "")) or BARCODE.search(name)
        name = BARCODE.sub("", name).strip() or name
        weighed = WEIGHED.search(name)
        weight = float(weighed[1].replace(",", ".")) if weighed and by_weight(float(weighed[1].replace(",", ".")), cents_(weighed[2]), price) else None
        kilo = cents_(weighed[2]) if weight else None
        if weight is None and isinstance(item.get("quantity"), (int, float)) and item["quantity"] != int(item["quantity"]):
            per = PER_KG.search(" ".join(str(item.get(k) or "") for k in ("name", "barcode", "price")))  # the model's own split
            kilo = cents_(per[1]) if per else None
            weight = item["quantity"] if by_weight(item["quantity"], kilo, price) else None
        amount, unit = pack_size(WEIGHED.sub(" ", name))
        terms = price_terms(name, price)
        if terms in ("coupon", "discount") and price > 0:
            price = -price  # a saving printed as a plain amount still lowers the total
        counted = item.get("quantity") if isinstance(item.get("quantity"), (int, float)) and item.get("quantity") > 0 else None
        after = re.search(r"\d[.,]\d{2}\s+(\d{1,2})\s*$", str(item.get("price") or ""))  # some tills print the count after the price
        each = None
        counted = counted if counted and counted > 1 else (int(after[1]) if after and int(after[1]) > 0 else counted)
        if (inside := COUNT_IN_NAME.search(name)) and int(inside[1]) * cents_(inside[2]) == price:
            counted, each = int(inside[1]), cents_(inside[2])  # printed in the name and it adds up, so it wins over a guess
        elif counted and counted == int(counted) and counted > 1 and price % int(counted):
            counted = 1  # 3,99 can't be 2 of anything: the count belongs to another line
        # one space each before the patterns: they try every stretch of spaces anew, and a line of 1,500 took seconds
        shown = COUNT_TEXT.sub(" ", WEIGHED.sub(" ", " ".join(name.split()))).strip(" ,;-") or name
        shown = " ".join(shown.split())
        line = {"raw_name": name, "name": shown, "brand": None, "barcode": barcode[1] if barcode and real_barcode(barcode[1]) else None,
                "quantity": counted or 1, "unit": None, "pack_amount": amount, "pack_unit": unit,
                "price_cents": price, "price_terms": terms, "category": "other",
                "expires_on": None, "produced_on": None, "note": None}
        if each:
            line["each_cents"] = each  # the price of one as printed, beside quantity and price
        if weight:
            weigh(line, weight, kilo)
        if like_till:
            dropped.append((lines[-1] if lines else None, line))
        else:
            lines.append(line)
    for after, weight, per in weight_lines:  # most tills print it below the article, a few above
        for near in (after - 1, after):
            if 0 <= near < len(lines) and lines[near]["unit"] != "kg" and by_weight(weight, per, lines[near]["price_cents"]):
                weigh(lines[near], weight, per)
                break
    for after, count, each in count_lines:  # Netto prints it above the article, others below: the one that adds up gets it
        for near in (after, after - 1):
            if 0 <= near < len(lines) and lines[near]["price_cents"] == count * each:
                lines[near] |= {"quantity": count, "each_cents": each}
                break
    total = cents_(found.get("total"))
    if total is None and exponent == 2:  # no total could be read: the tax table's gross amounts are what was paid
        gross = [g for item in items if (g := tax_gross(str(item.get("name") or ""), item.get("price"))) is not None]
        total = sum(gross) if gross else None
    branch = ", ".join(x.strip() for x in str(found.get("branch") or "").splitlines() if x.strip()) or None
    store, beside = shop_and_address(found.get("store"))
    draft = {"store": store, "branch": branch or beside, "date": iso_date(found.get("date"), day_first),
             "total_cents": total, "currency": "EUR", "lines": lines, "raw": found, "dropped": dropped}
    return settle_total(draft) if whole else draft


TRANSLATE_SCHEMA = {"type": "object", "properties": {"lines": {"type": "array", "items": {
    "type": "object", "properties": {"number": {"type": "integer"}, "language": {"enum": ["en", "de"]},
                                     "en": {"type": "string"}, "de": {"type": "string"}},
    "required": ["number", "language", "en", "de"]}}}, "required": ["lines"]}
# The home's local language fills {l}; with German the words are exactly the measured ones. The second stored slot is
# `de` in every home: it holds the local language, whichever it is.
LOCAL_WORD = {"de": "German", "fr": "French", "es": "Spanish", "ar": "Arabic", "en": "English"}
TRANSLATE_TEMPLATE = """These are product names from a family's shopping lists and receipts, in {a} or {l}. For each
number give the language it's written in and the usual name in {a} and in {l}. Spell out receipt abbreviations
("BIO VOLLM" is "organic whole milk"). Keep brand names and pack sizes unchanged. Answer every number."""
TRANSLATE_PROMPT = TRANSLATE_TEMPLATE.format(a="English", l="German")

CHECK_SCHEMA = {"type": "object", "properties": {"lines": {"type": "array", "items": {
    "type": "object", "properties": {"number": {"type": "integer"}, "en": {"type": "string"}, "de": {"type": "string"}},
    "required": ["number", "en", "de"]}}}, "required": ["lines"]}
SUGGEST_SCHEMA = {"type": "object", "properties": {"en": {"type": "string"}, "de": {"type": "string"}}, "required": ["en", "de"]}
SUGGEST_TEMPLATE = """A family saved this product name in {a} and {l} as "{a} | {l}". It may be misspelled{example}, in the wrong language, or the same in both languages although each language has its own word. Give the correct
usual name in {a} and in {l}. Keep brand names, sizes and numbers. If it is already right, give it back unchanged."""
SUGGEST_PROMPT = SUGGEST_TEMPLATE.format(a="English", l="German", example=' ("Zwieblen" is\n"Zwiebeln")')


def pair_schema(schema: dict, local: str, first: str) -> dict:
    """The translate and suggest schemas name their two fields `en` and `de`. A model reads `en` as English whatever the
    prompt says, so a home whose slots hold other languages gets fields named by the real languages ("ar" and "de"):
    found 19 Dec 2026 with the real model, which wrote English into the Arabic field of a German and Arabic home. The
    answer is renamed back to the slots by `slot_answer`. German with English keeps its measured schema."""
    if (local, first) == ("de", "en"):
        return schema
    names = {"en": first, "de": local}

    def walk(node):
        if isinstance(node, dict):
            return {(names.get(k, k) if k in ("properties",) else k): (
                {names.get(n, n): walk(v) for n, v in node[k].items()} if k == "properties" else walk(v)) for k, v in node.items()
                if k != "required"} | ({"required": [names.get(n, n) for n in node["required"]]} if "required" in node else {})
        if isinstance(node, list):
            return [names.get(x, x) if isinstance(x, str) else walk(x) for x in node]
        return node
    return walk(schema)


def slot_answer(found: dict, local: str, first: str) -> dict:
    """One answer from `pair_schema` put back under the slots: the `en` slot holds `first`, the `de` slot `local`."""
    if (local, first) == ("de", "en"):
        return found
    out = {k: v for k, v in found.items() if k not in (first, local)}
    out["en"], out["de"] = found.get(first, ""), found.get(local, "")
    if "language" in found:
        out["language"] = "en" if found["language"] == first else "de"
    return out


def local_kw(local: str, first: str = "en") -> dict:
    """What a caller adds for a home whose two slots aren't English and German: nothing for that pair, so its calls
    read as before. `first` is the language of the `en` slot, `local` the one of the `de` slot."""
    return {} if (local, first) == ("de", "en") else {"local": local, "first": first}


def local_prompts(local: str, first: str = "en") -> tuple[str, str]:
    """The translate and suggest prompts for a home whose slots hold `first` (`en`) and `local` (`de`). English and
    German keep their measured words."""
    a, word = LOCAL_WORD.get(first, "English"), LOCAL_WORD.get(local, "German")
    if (a, word) == ("English", "German"):
        return TRANSLATE_PROMPT, SUGGEST_PROMPT
    return TRANSLATE_TEMPLATE.format(a=a, l=word), SUGGEST_TEMPLATE.format(a=a, l=word, example="")


# How much text one call may hold (PLAN-D4). Ollama refuses a call longer than the `num_ctx` it is sent (400), and
# Ask's facts about a home with many products passed 4096 tokens. A call that fits keeps 4096, as every measurement so
# far used; a longer one is sent with the next size up. Only two sizes, so the model is reloaded for a long question
# and not for every length; Ask keeps its facts short enough for the larger one (ask.FACTS_BUDGET).
CONTEXT_SIZES = (4096, 8192)
CHARS_PER_TOKEN = 3  # on the safe side: English runs near 4 characters a token, German and Arabic product names fewer
CONTEXT_SPARE = 256  # the chat template's own words around the messages


def context_for(messages: list[dict], predict: int) -> int:
    """The smallest context size that holds these messages and the answer. A call with a picture keeps the first size:
    a receipt's reading was measured with it, and a picture's tokens can't be counted from its bytes."""
    if any(m.get("images") for m in messages):
        return CONTEXT_SIZES[0]
    needed = -(-sum(len(m.get("content") or "") for m in messages) // CHARS_PER_TOKEN) + max(predict, 0) + CONTEXT_SPARE
    return next((size for size in CONTEXT_SIZES if needed <= size), CONTEXT_SIZES[-1])


class Reader:
    """Talks to the local model, one receipt at a time: this Mac has one GPU."""

    def __init__(self, url: str = OLLAMA, model: str = MODEL):
        self.url, self.model = url, model
        self.lock = threading.Lock()
        self.keep_alive = "10m"  # the app sets it from the settings (AI1)
        self.timeout = 180  # seconds for one step; longer on a computer without a graphics chip (AI1)
        self.guard = None  # called with the model before a call on this computer; raises ReaderError to refuse a load
        # An AI server on the home network that does the AI work (AI2), its model, and until when it counts as away
        # after it didn't answer, so a receipt's later steps don't each wait for it again.
        self.other, self.other_model, self.other_ok, self.away_until = None, None, False, 0.0
        self.seen = threading.local()  # which computer and model answered this thread's last call

    def held(self) -> str:
        """How long the model stays loaded after a call: the setting, but never less than one step may take, so it is
        still there for a receipt's next step."""
        try:
            minutes = int(str(self.keep_alive).rstrip("m"))
        except ValueError:
            return self.keep_alive
        return f"{max(minutes, -(-self.timeout // 60))}m"

    def answered(self) -> dict | None:
        """Which computer and model answered the last call made on this thread, and whether that was the fallback."""
        return getattr(self.seen, "last", None)

    def forget(self) -> None:
        self.seen.last = None

    def ready(self) -> bool:
        if self.other and self.other_ok and time.monotonic() >= self.away_until:
            return True
        try:
            names = [m["name"] for m in httpx.get(f"{self.url}/api/tags", timeout=3).json()["models"]]
        except (httpx.HTTPError, ValueError, KeyError):
            return False
        return self.model in names

    def send(self, body: dict) -> dict:
        """One model call. `proof/bench_receipts.py` times and varies calls here, so it measures this same code.
        With an AI server chosen, it goes there first; if that doesn't answer, this computer's model does it."""
        fell_back = False
        if self.other and self.other_model and time.monotonic() >= self.away_until:
            model = self.other_model or body["model"]
            try:
                r = httpx.post(f"{self.other}/api/chat", timeout=httpx.Timeout(180, connect=3), json=body | {"model": model})
                if r.status_code == 404:  # the model isn't there: say so, never swap in another one silently
                    logging.getLogger("yusri").warning("AI server %s has no model %s", self.other, model)
                    raise ReaderError("other_model_missing")
                if 400 <= r.status_code < 500:  # it answered, so it is there: it refused this call (PLAN-D4: too long)
                    logging.getLogger("yusri").warning("AI server %s refused a call (%s)", self.other, r.status_code)
                    raise ReaderError("model_unavailable")  # not "away": this computer would refuse it the same way
                r.raise_for_status()
                self.seen.last = {"host": self.other.split("://", 1)[-1], "model": model, "fell_back": False}
                logging.getLogger("yusri").info("AI answered by %s with %s", self.seen.last["host"], model)
                return r.json()
            except httpx.HTTPError as exc:
                logging.getLogger("yusri").warning("AI server %s didn't answer (%s), using this one", self.other, type(exc).__name__)
                self.away_until, self.other_ok = time.monotonic() + 60, False
                fell_back = True
        elif self.other and self.other_model:
            fell_back = True  # it didn't answer a moment ago
        if self.guard:
            self.guard(body["model"])
        r = httpx.post(f"{self.url}/api/chat", timeout=self.timeout, json=body)
        r.raise_for_status()
        self.seen.last = {"host": "here", "model": body["model"], "fell_back": fell_back}
        logging.getLogger("yusri").info("AI answered here with %s%s", body["model"], " (the AI server didn't answer)" if fell_back else "")
        return r.json()

    def ask(self, schema: dict, messages: list[dict], longest: int = -1, temperature: float = 0) -> dict:
        return json.loads(self.send({
            "model": self.model, "stream": False, "think": False, "format": schema, "keep_alive": self.held(),
            "options": {"temperature": temperature, "num_ctx": context_for(messages, longest), "num_predict": longest},
            "messages": messages})["message"]["content"])

    def fill(self, schema: dict, system: str, text: str) -> dict:
        """One short typed request. Waits for any receipt being read: there's one GPU. A form is a few words, so
        a reply that runs on is cut off rather than left to stall, and counts as not understood."""
        with self.lock:
            try:
                return self.ask(schema, [{"role": "system", "content": system}, {"role": "user", "content": text}], 150)
            except ValueError as exc:
                raise ReaderError("not_understood") from exc
            except (httpx.HTTPError, KeyError) as exc:
                raise ReaderError("model_unavailable") from exc

    def translate(self, names: list[str], local: str = "de", first: str = "en") -> list[dict]:
        """A batch of names in both languages. Goes back to its name by number, so one skipped line can't shift the rest."""
        listing = "\n".join(f"{i}. {name}" for i, name in enumerate(names))
        with self.lock:
            try:
                answer = self.ask(pair_schema(TRANSLATE_SCHEMA, local, first), [{"role": "system", "content": local_prompts(local, first)[0]}, {"role": "user", "content": listing}],
                                  (60 if (local, first) == ("de", "en") else 140) * max(2, len(names)))  # one name alone was cut off at 60: the answer's frame needs room too; Arabic and French answers run longer, and at 60 each the last name of four was cut off (19 Dec 2026)
            except ValueError as exc:
                raise ReaderError("not_understood") from exc
            except (httpx.HTTPError, KeyError) as exc:
                raise ReaderError("model_unavailable") from exc
        return [slot_answer(r, local, first) | {"name": names[r["number"]]} for r in answer.get("lines", [])
                if isinstance(r, dict) and 0 <= r.get("number", -1) < len(names)]

    def suggest_name(self, en: str, de: str, avoid: list[str] = (), again: bool = False, local: str = "de", first: str = "en") -> dict:
        """One saved name looked over for spelling and translation. Suggestions a person turned down are named, so the
        next one differs; after the first, the model may vary. Only offered: a person decides."""
        text = f"{en} | {de}" + (("\nNot any of these, which were turned down: " + "; ".join(avoid)) if avoid else "")
        with self.lock:
            try:
                return slot_answer(self.ask(pair_schema(SUGGEST_SCHEMA, local, first), [{"role": "system", "content": local_prompts(local, first)[1]}, {"role": "user", "content": text}], 80, 0.7 if avoid or again else 0), local, first)
            except ValueError as exc:
                raise ReaderError("not_understood") from exc
            except (httpx.HTTPError, KeyError) as exc:
                raise ReaderError("model_unavailable") from exc

    def write(self, system: str, text: str) -> str:
        """A short written answer, for advice. Everything else in this app is a form."""
        messages = [{"role": "system", "content": system}, {"role": "user", "content": text}]
        with self.lock:
            try:
                return self.send({
                    "model": self.model, "stream": False, "think": False, "keep_alive": self.held(),
                    "options": {"temperature": 0.2, "num_ctx": context_for(messages, 260), "num_predict": 260},
                    "messages": messages})["message"]["content"]
            except (httpx.HTTPError, ValueError, KeyError) as exc:
                raise ReaderError("model_unavailable") from exc

    def read_booklet(self, data: bytes, filename: str = "", largest: int = BOOKLET_SIDE, country: str | None = None) -> dict:
        """Pages of a child's health booklet, as the model copies them: name, birth date and each dated line. The
        prompt follows the child's country (`kids.booklet_prompt`): the German booklet has its own, every other
        country is read as printed. An Impfpass page is read a second time, its left-hand page alone (`left`), which
        finds stickers the first read skips. The photo is only in memory."""
        from .kids import BOOKLET_SCHEMA, LEFT_PROMPT, LEFT_SCHEMA, LEFT_SIDE, booklet_prompt, has_vaccines, pack
        image = base64.b64encode(prepare(data, filename, largest)).decode()
        with self.lock:
            try:
                raw = self.ask(BOOKLET_SCHEMA, [{"role": "user", "content": booklet_prompt(country), "images": [image]}], 1600)
                if pack(country) and has_vaccines(raw):  # the closer second read knows one country's booklet layout
                    near = base64.b64encode(prepare(data, filename, largest, LEFT_SIDE)).decode()
                    raw["left"] = self.ask(LEFT_SCHEMA, [{"role": "user", "content": LEFT_PROMPT, "images": [near]}], 1600)
                return raw
            except ValueError as exc:
                raise ReaderError("not_understood") from exc
            except (httpx.HTTPError, KeyError) as exc:
                raise ReaderError("model_unavailable") from exc

    def read_waste(self, data: bytes, filename: str = "", hint: str = "", largest: int = BOOKLET_SIDE) -> dict:
        """A waste calendar, or one month of it, as the model sees it: each day with its bins. Only in memory."""
        from .waste import READ_PROMPT, READ_SCHEMA
        image = base64.b64encode(prepare(data, filename, largest)).decode()
        with self.lock:
            try:
                return self.ask(READ_SCHEMA, [{"role": "user", "content": READ_PROMPT + (f"\n{hint}" if hint else ""), "images": [image]}], 2400)
            except ValueError as exc:
                raise ReaderError("not_understood") from exc
            except (httpx.HTTPError, KeyError) as exc:
                raise ReaderError("model_unavailable") from exc

    def read_plan(self, text: str) -> dict:
        """One page of a plan's text, with the dates code found on it, as rows. Code checks every date afterwards
        (plans.checked)."""
        from .plans import PROMPT as PLAN_PROMPT, SCHEMA as PLAN_SCHEMA
        with self.lock:
            try:
                return self.ask(PLAN_SCHEMA, [{"role": "system", "content": PLAN_PROMPT}, {"role": "user", "content": text}], 2400)
            except ValueError as exc:
                raise ReaderError("not_understood") from exc
            except (httpx.HTTPError, KeyError) as exc:
                raise ReaderError("model_unavailable") from exc

    def read_plan_photo(self, data: bytes, filename: str = "", largest: int = BOOKLET_SIDE) -> dict:
        """One page of a plan as a photo or a scanned page, copied by the model line by line. Only in memory."""
        from .plans import PHOTO_PROMPT, SCHEMA as PLAN_SCHEMA
        image = base64.b64encode(prepare(data, filename, largest)).decode()
        with self.lock:
            try:
                return self.ask(PLAN_SCHEMA, [{"role": "user", "content": PHOTO_PROMPT, "images": [image]}], 2400)
            except ValueError as exc:
                raise ReaderError("not_understood") from exc
            except (httpx.HTTPError, KeyError) as exc:
                raise ReaderError("model_unavailable") from exc

    def read_contract(self, data: bytes, filename: str = "", largest: int = BOOKLET_SIDE) -> dict:
        """The first page of a contract (C2): a PDF with text is read as text, a photo or a scanned page as a picture.
        The model copies the text and fills the fields; contracts.parse_read keeps only what stands in that text."""
        from .contracts import READ_PROMPT, READ_SCHEMA, TEXT_SCHEMA
        from .plans import is_pdf, page_texts
        text = ""
        if is_pdf(data, filename):
            try:
                text = "\n".join(page_texts(data)[:3]).strip()
            except ValueError as exc:
                raise ReaderError("unreadable_file") from exc
        words = len(text) > 80  # a PDF with real text: no picture needed, and its text is what code checks against
        image = None if words else base64.b64encode(prepare(data, filename, largest)).decode()
        with self.lock:
            try:
                if words:
                    raw = self.ask(TEXT_SCHEMA, [{"role": "system", "content": READ_PROMPT}, {"role": "user", "content": text[:12000]}], 800)
                    return raw | {"text": text}
                return self.ask(READ_SCHEMA, [{"role": "user", "content": READ_PROMPT, "images": [image]}], 2400)
            except ValueError as exc:
                raise ReaderError("not_understood") from exc
            except (httpx.HTTPError, KeyError) as exc:
                raise ReaderError("model_unavailable") from exc

    def pictures(self, data: bytes, filename: str, steps: list[str]) -> list[str]:
        """The photo as the AI sees it: prepared by the chosen steps (ML5), as one picture or several strips."""
        if steps and not (data.startswith(b"%PDF") or filename.casefold().endswith(".pdf")):
            try:
                return [base64.b64encode(prepare(piece, "piece.png")).decode() for piece in prep.prepare(data, steps)]
            except (UnidentifiedImageError, OSError, ValueError) as exc:
                raise ReaderError("unreadable_image") from exc
        return [base64.b64encode(prepare(data, filename)).decode()]

    def read(self, data: bytes, filename: str = "", country: dict | None = None) -> dict:
        """One receipt. `country` is the home's (server.receipt_country): the receipts' language and date order;
        without it, a German receipt as always."""
        country = country or {"language": "de", "day_first": False}
        day_first, exponent = bool(country.get("day_first")), int(country.get("exponent", 2))
        steps = [x for x in (getattr(self, "prep_steps", None) or []) if x in prep.STEPS]
        pieces = self.pictures(data, filename, steps)
        image = pieces[0] if len(pieces) == 1 else self.pictures(data, filename, [x for x in steps if x != "strips"])[0]
        with self.lock:
            self.receipt_language, self.day_first, self.exponent = country.get("language"), day_first, exponent  # for the steps below, one receipt at a time
            try:
                readings = [draft_from(self.ask(SCHEMA, [{"role": "user", "content": PROMPT, "images": [piece]}]), day_first, exponent, len(pieces) == 1) for piece in pieces]
            except (httpx.HTTPError, ValueError, KeyError) as exc:
                raise ReaderError("model_unavailable") from exc
            draft = readings[0]
            if len(readings) > 1:  # strips: one receipt again, a line read at a seam kept once, the total from the bottom
                draft["lines"] = prep.join_strips([r["lines"] for r in readings])
                draft["dropped"] = seen_once([r["dropped"] for r in readings])
                draft["total_cents"] = next((r["total_cents"] for r in reversed(readings) if r["total_cents"] is not None), None)
                settle_total(draft)
            self.sort(draft)
            if not adds_up(draft):
                self.find_savings(draft, image)
            if not adds_up(draft) and len(pieces) == 1:
                self.read_sharper(draft, data, filename, image)
            if not adds_up(draft) and getattr(self, "reread", False):
                self.read_again(draft, data, filename, steps)
            if not adds_up(draft) and getattr(self, "bigger", None) and self.bigger != (self.answered() or {}).get("model"):
                draft = self.cascade(draft, pieces, image)
            self.find_details(draft, image)
            apply_coupons(draft)
        return draft

    def cascade(self, draft: dict, pieces: list[str], image: str) -> dict:
        """ML6: the checks failed, so only this receipt goes to the bigger model, here or on the AI server, whichever
        reads now. Its reading is kept if it adds up; otherwise the first one stays. Either way the draft says so."""
        first = self.answered() or {}
        small, small_other = self.model, self.other_model
        self.model = self.bigger
        if self.other_model:
            self.other_model = self.bigger
        try:
            readings = [draft_from(self.ask(SCHEMA, [{"role": "user", "content": PROMPT, "images": [piece]}]), self.day_first, getattr(self, "exponent", 2), len(pieces) == 1) for piece in pieces]
            better = readings[0]
            if len(readings) > 1:
                better["lines"] = prep.join_strips([r["lines"] for r in readings])
                better["dropped"] = seen_once([r["dropped"] for r in readings])
                better["total_cents"] = next((r["total_cents"] for r in reversed(readings) if r["total_cents"] is not None), None)
                settle_total(better)
            self.sort(better)
            if not adds_up(better):
                self.find_savings(better, image)
        except (httpx.HTTPError, ValueError, KeyError, ReaderError) as exc:
            logging.getLogger("yusri").info("cascade to %s didn't answer (%s)", self.bigger, type(exc).__name__)
            draft["cascade"] = {"model": self.bigger, "why": "sum", "kept": False, "failed": True}
            return draft
        finally:
            self.model, self.other_model = small, small_other
        kept = adds_up(better) and not only_by_total(better)
        logging.getLogger("yusri").info("receipt didn't add up with %s; %s %s it", first.get("model"), self.bigger, "fixed" if kept else "didn't fix")
        if kept:
            return better | {"cascade": {"model": self.bigger, "why": "sum", "kept": True, "first": first.get("model")}}
        draft["cascade"] = {"model": self.bigger, "why": "sum", "kept": False}
        return draft

    def read_sharper(self, draft: dict, data: bytes, filename: str, image: str) -> None:
        """The lines don't add up: read the receipt once more from a sharper picture, where small lines and lines close
        together come apart. Its lines replace the first reading's only if they add up to the same total to the cent;
        the shop, date and address stay. A failure costs nothing."""
        total = draft.get("total_cents")
        if not total:
            return
        try:
            sharp = base64.b64encode(prepare(data, filename, SHARP_SIDE)).decode()
            again = draft_from(self.ask(SCHEMA, [{"role": "user", "content": PROMPT, "images": [sharp]}]), getattr(self, "day_first", False), getattr(self, "exponent", 2), False)
        except (httpx.HTTPError, ValueError, KeyError, ReaderError):
            return
        again["total_cents"] = total
        settle_total(again)
        if not again["lines"] or only_by_total(again):
            return
        if not adds_up(again):
            self.find_savings(again, image)
        if adds_up(again):
            self.sort(again)
            draft["lines"], draft["sharper"] = again["lines"], True
            draft.pop("left_out", None)  # what the first reading left out went with its lines; this one says its own
            if again.get("left_out"):
                draft["left_out"] = again["left_out"]

    def read_again(self, draft: dict, data: bytes, filename: str, steps: list[str]) -> None:
        """The lines still don't add up: read once more from a differently prepared picture (ML5), and mark on each
        line only the fields the two readings saw differently. A failure costs nothing."""
        other = [] if steps else ["crop", "contrast"]
        try:
            again = draft_from(self.ask(SCHEMA, [{"role": "user", "content": PROMPT, "images": [self.pictures(data, filename, other)[0]]}]), self.day_first, getattr(self, "exponent", 2))
        except (httpx.HTTPError, ValueError, KeyError, ReaderError):
            return
        prep.doubtful(draft["lines"], again["lines"])
        draft["read_twice"] = True

    def find_savings(self, draft: dict, image: str) -> None:
        """Coupons the first read left out. Kept only if they make the receipt add up, so nothing is guessed in."""
        try:
            found = self.ask(SAVINGS_SCHEMA, [{"role": "user", "content": SAVINGS_PROMPT, "images": [image]}], 400).get("savings", [])
        except (httpx.HTTPError, ValueError, KeyError):
            return
        lines = draft_from({"items": [{"name": s.get("name"), "price": s.get("amount")} for s in found]}, exponent=getattr(self, "exponent", 2))["lines"]
        for line in lines:
            line["price_cents"] = -abs(line["price_cents"])
            line["price_terms"] = "coupon"
        if sum(x["price_cents"] for x in draft["lines"] + lines) == draft["total_cents"]:
            draft["lines"] += lines
            for line in draft["lines"]:  # it adds up now, so a line costing the total is no longer in doubt for that
                if (line.get("doubt") or {}).pop("total", None) and not line["doubt"]:
                    del line["doubt"]

    def find_details(self, draft: dict, image: str) -> None:
        """Barcodes, the count after the price and the weight of weighed articles. A failure costs nothing: all stay as they are."""
        lines = [x for x in draft["lines"] if x["price_cents"] > 0 and x["price_terms"] != "coupon"]
        listing = "\n".join(f"{i}. {x['name']}" for i, x in enumerate(lines))
        ones = all(line["quantity"] == 1 or line.get("unit") == "kg" for line in draft["lines"])
        try:
            found = self.ask(DETAILS_SCHEMA, [{"role": "user", "content": DETAILS_PROMPT + listing, "images": [image]}], 80 * len(lines) + 40).get("lines", [])
        except (httpx.HTTPError, ValueError, KeyError):
            return
        keep_barcodes(found, lines)
        keep_weights(found, lines, getattr(self, "exponent", 2))
        if ones:
            keep_counts(found, lines)
        keep_count_lines(found, lines, getattr(self, "exponent", 2))

    def sort(self, draft: dict) -> None:
        """A category is a guess to save typing, so a failure here costs nothing. Brands aren't guessed: the model
        called "Irische Butter" a brand, and a wrong value saved unnoticed is worse than a blank."""
        names = list(dict.fromkeys(line["name"] for line in draft["lines"]))  # a repeated line is sorted once
        # ML2: names the family's own history already sorts surely skip the AI; only the rest are asked about.
        learned = {}
        if callable(getattr(self, "know_category", None)):
            for name in names:
                if (category := self.know_category(name, draft.get("store"))) in CATEGORIES:
                    learned[name] = category
        for line in draft["lines"]:
            if line["name"] in learned:
                line["category"] = learned[line["name"]]
        draft["sorted"] = {"learned": len(learned), "ai": len(names) - len(learned)}
        names = [n for n in names if n not in learned]
        if not names:
            return  # every line sorted from the family's own receipts: no AI call at all
        listing = "\n".join(f"{i}. {name}" for i, name in enumerate(names))
        try:
            answer = self.ask(SORT_SCHEMA, [{"role": "system", "content": sort_prompt(getattr(self, "receipt_language", "de"))}, {"role": "user", "content": listing}])
        except (httpx.HTTPError, ValueError, KeyError):
            return
        sorted_names = {names[r["number"]]: r for r in answer.get("lines", []) if 0 <= r.get("number", -1) < len(names)}
        for line in draft["lines"]:
            if row := sorted_names.get(line["name"]):
                line["category"] = row["category"]
