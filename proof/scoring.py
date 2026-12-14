# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Scores one read of a receipt against its hand-checked answers, at each layer of the pipeline.

A: what the model copied in its first look. B: after code and the later passes, before coupons are shared out.
C: what the review screen gets. Raw names are compared, so a saved product name can't hide a misread or count as one.
Money is compared as whole cents, from Decimal, so no rounding of floats is involved.
"""

from decimal import Decimal


def want_cents(price) -> int:
    return int((Decimal(str(price)) * 100).to_integral_value())


def key(name: str) -> str:
    """The same test as the older scorers, so scores stay comparable: the first word of the answer is in the name."""
    return name.split()[0].casefold()


def score_lines(got: list[dict], truth: list[dict]) -> dict:
    """`got` holds name, cents, and optionally quantity and barcode. Each printed line can be matched only once."""
    open_truth = [dict(t, cents=want_cents(t["price"])) for t in truth]
    pairs, rest = [], []
    for g in sorted(got, key=lambda x: x.get("barcode") is None):  # a line with its barcode claims its own answer first
        same = [t for t in open_truth if t["cents"] == g["cents"] and key(t["name"]) in g["name"].casefold()]
        match = next((t for t in same if t.get("barcode") and t.get("barcode") == g.get("barcode")), same[0] if same else None)
        if match:
            open_truth.remove(match)
            pairs.append((g, match))
        else:
            rest.append(g)
    wrong_price, misread, duplicates, extra = 0, 0, 0, 0
    for g in rest:
        named = next((t for t in open_truth if key(t["name"]) in g["name"].casefold()), None)
        priced = next((t for t in open_truth if t["cents"] == g["cents"]), None)
        if named:
            open_truth.remove(named)
            wrong_price += 1
        elif priced:  # the line was found and its price is right, but a letter of the name was misread
            open_truth.remove(priced)
            misread += 1
        elif any(p[1]["cents"] == g["cents"] and key(p[1]["name"]) in g["name"].casefold() for p in pairs):
            duplicates += 1
        else:
            extra += 1
    counted = [(g, t) for g, t in pairs if "quantity" in t]
    coded = [(g, t) for g, t in pairs if t.get("barcode")]
    return {"truth": len(truth), "got": len(got), "right": len(pairs), "omitted": len(open_truth), "wrong_price": wrong_price, "misread_name": misread,
            "duplicates": duplicates, "extra": extra,
            "quantity_checked": len(counted), "quantity_right": sum((g.get("quantity") or 1) == t["quantity"] for g, t in counted),
            "barcode_checked": len(coded), "barcode_right": sum(g.get("barcode") == t["barcode"] for g, t in coded),
            "barcode_missing": sum(not g.get("barcode") for g, _ in coded),
            "barcode_wrong": sum(bool(g.get("barcode")) and g["barcode"] != t["barcode"] for g, t in coded),
            "barcode_invented": sum(bool(g.get("barcode")) for g, t in pairs if "barcode" in t and not t["barcode"])}


def lines_clean(s: dict) -> bool:
    return s["right"] == s["truth"] and not (s["wrong_price"] or s["misread_name"] or s["duplicates"] or s["extra"])


def score_receipt(raw: list[dict], before: list[dict], final: dict, truth: dict, expected_shares: list[int]) -> dict:
    """`expected_shares` is what code should take off each line if every coupon was read right."""
    goods = [t for t in truth["items"] if not t.get("coupon")]
    a, b = score_lines(raw, truth["items"]), score_lines(before, truth["items"])
    total = final.get("total_cents") == want_cents(truth["total"])
    date = truth.get("date") is None or final.get("date") == truth["date"]
    store = truth["store"].casefold() in str(final.get("store")).casefold()
    branch = None
    if truth.get("branch"):
        branch = all(part.strip().casefold() in str(final.get("branch")).casefold() for part in truth["branch"].split(","))
    shares = sorted(x.get("discount_cents", 0) for x in final["lines"] if x.get("discount_cents"))
    coupons = None if not any(t.get("coupon") for t in truth["items"]) else shares == sorted(expected_shares)
    fields = lines_clean(b) and total and date and b["quantity_right"] == b["quantity_checked"] and b["barcode_right"] == b["barcode_checked"]
    return {"A": a, "B": b, "total": total, "date": date, "store": store, "branch": branch, "coupons": coupons,
            "adds_up": bool(final.get("adds_up")), "perfect": bool(fields and coupons is not False and final.get("adds_up")), "goods": len(goods)}
