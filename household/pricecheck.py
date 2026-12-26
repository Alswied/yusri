# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Price check: what the family pays for a product against the market data it brought. Code only, no AI.

Every figure is worked out here from the family's own purchases and the imported market prices; the page only draws it.
The rules (the data scientist's spec, Market data → Price check):

- A product counts when it was bought at least once (a receipt line in EUR with a price, or an item added by hand with a
  price someone typed, never an estimate) and a market entry is the same product (the same barcode, unless a person said
  it isn't, or one a person said is the same) with a price that can be used. Others are only counted.
- Prices are compared per kg, litre or piece. When the pack size is unknown, or the market's size is in another unit,
  nothing is compared: both are shown side by side and no saving is worked out. A purchase without its own size takes
  the product's pack size, once a person typed it on Price check.
- Typical = the median price per kg, litre or piece of the last 3 purchases. Best = the lowest usable market price.
  Gap = typical - best, at least 0.
- A year's amount comes from the last 365 days, scaled to a year when the first purchase is younger, and only with at
  least 3 purchases spread over 60 days or more. Saving a year = (typical - lowest normal price) x that amount. Offers
  never count in a saving; under 2 € a year none is shown.
- A bought product no list entry is known for may still have a near name there (household/same_name.py). It is asked about
  under `maybe`, most bought first, and counts in no price, group or saving until a person says it is the same.
- How sure a match is, is said with it (household/price_levels.py): identical, confirmed by a person, or only similar, when a shop's
  own brand is on one side. A similar one is compared per kg, litre or piece, never per pack and never without its own size.
- A market price older than 26 weeks is old: shown greyed, never the best. One older than 8 weeks may be out of date.
  An offer that ended is never shown; one with no end date counts for 14 days from its date.
- Receipts, spending and stock are only read, never changed.
"""

from datetime import date, timedelta
from statistics import median

from . import market, packs
from .details import home_currency, minor
from .price_levels import Levels, own_number, same_shop

TYPICAL_LAST = 3
OLD_DAYS, OFFER_OPEN_DAYS = market.OLD_DAYS, market.OFFER_OPEN_DAYS  # half a year; two weeks
STALE_DAYS = market.STALE_DAYS  # 8 weeks: "may be out of date"
YEAR = 365
YEAR_LEAST = 3  # purchases needed for a year's amount
YEAR_SPREAD = 60  # days those purchases must spread over
CHANGE_DAYS = 30  # a price change needs purchases this far apart
CHANGE_LEAST = 0.10  # and at least this much change
SAVING_LEAST = 200  # cents a year; a smaller saving isn't shown
CHART_DAYS = 365
SHOPS_MOST = 4
SPARK_MOST = 12
FACTOR = {"g": (0.001, "kg"), "kg": (1, "kg"), "ml": (0.001, "l"), "cl": (0.01, "l"), "l": (1, "l"), "piece": (1, "piece")}


def _base(quantity: float, unit, pack_amount, pack_unit) -> tuple[float, str | None, tuple | None]:
    """(amount in kg, litres or pieces, that unit, the pack size) for one line. Unknown size: (packs, None, None)."""
    if pack_amount and pack_amount > 0 and pack_unit in FACTOR:
        factor, base = FACTOR[pack_unit]
        return quantity * pack_amount * factor, base, (pack_amount, pack_unit)
    plain = (unit or "").strip().casefold()
    if plain in FACTOR and plain != "piece":  # sold by weight or volume: the quantity is the amount
        factor, base = FACTOR[plain]
        return quantity * factor, base, None
    return quantity, None, None


def purchases(conn, product_id: int, euro_home: bool) -> list[dict]:
    """The family's own prices for one product, oldest first: receipt lines in EUR with a price, and items added by
    hand with a typed price. No refund, no deposit, no estimate."""
    rows = conn.execute(
        "SELECT purchased_on AS day, store, quantity, unit, pack_amount, pack_unit, price_cents, 'receipt' AS source FROM v_purchases "
        "WHERE product_id = ? AND price_cents > 0 AND quantity > 0 AND currency = 'EUR' AND COALESCE(category, '') <> 'deposit' AND purchased_on IS NOT NULL "
        + ("UNION ALL SELECT added_on, NULL, quantity, unit, pack_amount, pack_unit, price_cents, 'added' FROM v_additions "
           "WHERE product_id = ? AND price_source = 'entered' AND price_cents > 0 AND quantity > 0 AND COALESCE(category, '') <> 'deposit' " if euro_home else "")
        + "ORDER BY day", (product_id, product_id) if euro_home else (product_id,)).fetchall()
    # A line without its own size takes the product's, when a person typed it (Price check) or it's known from stock.
    known = conn.execute("SELECT pack_amount, pack_unit FROM products WHERE id = ?", (product_id,)).fetchone()
    out = []
    for r in rows:
        amount, unit, size = _base(r["quantity"], r["unit"], r["pack_amount"], r["pack_unit"])
        if unit is None and known and known["pack_amount"]:
            amount, unit, size = _base(r["quantity"], r["unit"], known["pack_amount"], known["pack_unit"])
        out.append({"day": r["day"][:10], "store": r["store"], "source": r["source"], "cents": r["price_cents"], "quantity": r["quantity"],
                    "amount": amount, "unit": unit, "size": size, "per": r["price_cents"] / amount, "item": r["price_cents"] / r["quantity"]})
    return out


def _market(conn, product_id: int, barcode, own_size, today: date, levels: Levels | None = None) -> list[dict]:
    """Every market price for this product, with whether it can be used and its price per kg, litre or piece. With `levels`
    also how sure it is that this is the product."""
    keys, _ = market.matched_keys(conn, product_id, barcode)
    if not keys:
        return []
    marks = ", ".join("?" * len(keys))
    rows = conn.execute(
        f"SELECT r.key, r.market, r.kind, r.price_cents, r.valid_from, r.valid_to, r.data_date, p.pack_amount, p.pack_unit, p.brand, i.filename "
        f"FROM market_prices r JOIN market_products p ON p.key = r.key LEFT JOIN market_imports i ON i.id = r.import_id WHERE r.key IN ({marks})", keys).fetchall()
    old, stale, open_end = ((today - timedelta(days=d)).isoformat() for d in (OLD_DAYS, STALE_DAYS, OFFER_OPEN_DAYS))
    level = {(k, b): levels.of(product_id, k, b, True) for k, b in {(r["key"], r["brand"]) for r in rows}} if levels else {}
    out = []
    for r in rows:
        offer, sure = r["kind"] == "offer", level.get((r["key"], r["brand"]))
        if offer and ((r["valid_to"] and r["valid_to"] < today.isoformat()) or (r["valid_from"] and r["valid_from"] > today.isoformat())):
            continue  # an offer that ended, or hasn't started: never shown
        size = (r["pack_amount"], r["pack_unit"]) if r["pack_amount"] and r["pack_unit"] in FACTOR else own_size if r["key"][0] == "b" and sure != "similar" else None
        amount, unit, _ = _base(1, None, *size) if size else (1, None, None)
        too_old = r["data_date"] < old or (offer and not r["valid_to"] and r["data_date"] < open_end)
        out.append({"market": r["market"], "kind": r["kind"], "price_cents": r["price_cents"], "valid_to": r["valid_to"], "data_date": r["data_date"],
                    "weeks": (today - date.fromisoformat(r["data_date"])).days // 7, "old": too_old, "stale": r["data_date"] < stale,
                    "size": list(size) if size else None, "unit": unit, "per": r["price_cents"] / amount if unit else None, "source": r["filename"], "level": sure})
    return out


def _years_amount(own: list[dict], today: date) -> float | None:
    """How much a year, in kg, litres, pieces or packs: the last 365 days, scaled up when the first purchase is younger.
    None with fewer than 3 purchases or ones spread over less than 60 days."""
    since = (today - timedelta(days=YEAR)).isoformat()
    recent = [r for r in own if r["day"] >= since]
    if len(recent) < YEAR_LEAST or (date.fromisoformat(recent[-1]["day"]) - date.fromisoformat(recent[0]["day"])).days < YEAR_SPREAD:
        return None
    amount = sum(r["amount"] for r in recent)
    days = (today - date.fromisoformat(own[0]["day"])).days
    return amount * YEAR / days if 0 < days < YEAR else amount


def assess(conn, product_id: int, today: date, euro_home: bool = True, levels: Levels | None = None) -> dict | None:
    """One product's price check, or None when the family never paid a price for it or no market price can be used."""
    product = conn.execute("SELECT id, name, barcode FROM products WHERE id = ?", (product_id,)).fetchone()
    if product is None:
        return None
    every = purchases(conn, product_id, euro_home)
    if not every:
        return None
    # One scale: the newest purchase with a known size (kg, litre or piece). Purchases without a size, or in another
    # unit, stay in the history but out of every figure. Only when none has a size is nothing compared.
    sized = [r for r in every if r["unit"]]
    unit = sized[-1]["unit"] if sized else None
    own = [r for r in every if r["unit"] == unit]
    sizes = {r["size"] for r in own}
    one_size = next(iter(sizes)) if unit and len(sizes) == 1 and None not in sizes else None
    # Shown per pack when every purchase had the same size (a 250 g butter is 1,79 €, not 7,16 €/kg), else per kg, litre or piece.
    scale = _base(1, None, *one_size)[0] if one_size else 1
    show = lambda per: round(per * scale) if per is not None else None  # noqa: E731
    prices = _market(conn, product_id, product["barcode"], one_size or own[-1]["size"], today, levels or Levels(conn, [product_id]))
    usable = [p for p in prices if not p["old"]]
    if not usable:
        return None  # no market data to compare with: only counted
    comparable = [p for p in usable if unit and p["unit"] == unit]
    typical = median(r["per"] for r in own[-TYPICAL_LAST:])
    latest = own[-1]
    best = min(comparable, key=lambda p: (p["per"], p["kind"] == "offer")) if comparable else None
    best_normal = min((p for p in comparable if p["kind"] == "normal"), key=lambda p: p["per"], default=None)
    best_offer = min((p for p in comparable if p["kind"] == "offer"), key=lambda p: p["per"], default=None)
    if any(p and p["level"] == "similar" for p in (best, best_normal)):
        one_size, scale = None, 1  # another shop's own brand: packs differ, so the figures are per kg, litre or piece
    # Give the list a clear source date and evidence basis. This is deliberately not a confidence score:
    # the number of comparable purchases and age of the imported data are the facts a family can judge.
    market_reference = best_normal or best or max(usable, key=lambda p: (p["data_date"], p["market"].casefold()))
    # The group, the ranking and the saving come from normal prices only: an offer never makes a saving or a group.
    gap_normal = max(0.0, typical - best_normal["per"]) if best_normal else None
    gap = gap_normal if best_normal else max(0.0, typical - best["per"]) if best else None
    per_year = _years_amount(own, today) if unit else None
    cents_year = gap_normal * per_year if gap_normal is not None and per_year is not None else None
    whole = minor(home_currency(conn))  # the smallest units that make one whole one: 100 for euros
    least = SAVING_LEAST * whole // 100
    small = cents_year is not None and 0 < cents_year < least  # known, but too little to name
    saving = round(cents_year / whole) if cents_year is not None and cents_year >= least else None
    # Cheapest overall: the best market price, or the family's own last price when that's lower (Hadi, 4 Dec 2026).
    cheapest = None
    if best:
        cheapest = ({"market": latest["store"], "value": show(latest["per"]), "own": True, "on": latest["day"]} if latest["per"] < best["per"]
                    else {"market": best["market"], "value": show(best["per"]), "own": False, "on": best["data_date"]})
    group = "unclear" if best is None else "cheaper" if gap_normal else "cheap"
    why = None if best else "size_unknown" if not unit or any(p["unit"] is None for p in usable) else "size_differs"
    for p in prices:
        p["value"] = show(p["per"]) if unit and p["unit"] == unit else None
    insights = []
    normal_cheaper = best_normal if gap_normal else None
    offer_cheaper = best_offer if best_offer and best_offer["per"] < typical and (not best_normal or best_offer["per"] < best_normal["per"]) else None
    if normal_cheaper or offer_cheaper:
        insights.append({"kind": "cheaper", "paid": show(latest["per"]), "store": latest["store"], "on": latest["day"], "typical": show(typical),
                         "normal": normal_cheaper and {"market": normal_cheaper["market"], "price": show(normal_cheaper["per"]), "data_date": normal_cheaper["data_date"],
                                                       "weeks": normal_cheaper["weeks"], "stale": normal_cheaper["stale"]},
                         "offer": offer_cheaper and {"market": offer_cheaper["market"], "price": show(offer_cheaper["per"]), "valid_to": offer_cheaper["valid_to"]},
                         "saving_year": saving})
    change = _change(own, today)
    if change and unit:
        insights.append(change | {"from": show(change["from"]), "to": show(change["to"])})
    shops = _shops(own)
    if shops:
        insights.append({"kind": "shops", "shops": [s | {"price": show(s["price"])} for s in shops]})
    chart_from = (today - timedelta(days=CHART_DAYS)).isoformat()
    left_out = lambda r: None if r["unit"] == unit else "unknown" if r["unit"] is None else "other"  # noqa: E731
    return {
        "product_id": product_id, "name": product["name"], "group": group, "why": why, "unit": unit,
        "per": ({"pack": True, "size": list(one_size)} if one_size else {"pack": True, "size": None} if not unit else {"pack": False, "unit": unit}),
        "typical": show(typical), "paid": {"value": show(latest["per"]), "store": latest["store"], "on": latest["day"], "item": round(latest["item"])},
        "best": best and {"market": best["market"], "value": show(best["per"]), "offer": best["kind"] == "offer", "valid_to": best["valid_to"],
                          "data_date": best["data_date"], "stale": best["stale"], "similar": best["level"] == "similar"},
        "cheapest": cheapest,
        "best_normal": best_normal and {"market": best_normal["market"], "value": show(best_normal["per"]), "data_date": best_normal["data_date"], "similar": best_normal["level"] == "similar"},
        "evidence": {"typical_purchases": min(len(own), TYPICAL_LAST), "market": market_reference["market"],
                     "data_date": market_reference["data_date"], "weeks": market_reference["weeks"], "stale": market_reference["stale"]},
        "gap": show(gap) if gap is not None else None, "per_year": round(per_year, 3) if per_year is not None else None,
        "score": gap * per_year if gap is not None and per_year is not None else None, "saving_year": saving, "saving_small": small,
        "purchases": len(own), "all_purchases": len(every), "few": len(own) < TYPICAL_LAST, "insights": insights[:3],
        "history": [{"day": r["day"], "store": r["store"], "source": r["source"], "value": show(r["per"]) if not left_out(r) else None, "item": round(r["item"]),
                     "quantity": r["quantity"], "left_out": left_out(r)} for r in every],
        "chart": [{"day": r["day"], "store": r["store"], "value": show(r["per"])} for r in own if r["day"] >= chart_from],
        "spark": [show(r["per"]) for r in own[-SPARK_MOST:]],
        "prices": sorted(prices, key=lambda p: (p["old"], p["value"] if p["value"] is not None else p["price_cents"], p["market"].casefold())),
        "sources": sorted({(p["source"], p["data_date"]) for p in usable if p["source"]}, key=lambda s: s[1], reverse=True)[:3],
    }


def _change(own: list[dict], today: date) -> dict | None:
    """The price since the first purchase of the last year: only 30 days or more apart, and 10 % or more."""
    since = (today - timedelta(days=YEAR)).isoformat()
    recent = [r for r in own if r["day"] >= since]
    if len(recent) < 2:
        return None
    first, last = recent[0], recent[-1]
    if (date.fromisoformat(last["day"]) - date.fromisoformat(first["day"])).days < CHANGE_DAYS or not first["per"]:
        return None
    change = (last["per"] - first["per"]) / first["per"]
    if abs(change) < CHANGE_LEAST:
        return None
    return {"kind": "change", "since": first["day"], "percent": round(abs(change) * 100), "up": change > 0, "from": first["per"], "to": last["per"]}


def _shops(own: list[dict]) -> list[dict] | None:
    """Where it was cheapest, with how often it was bought there. Only with two shops or more."""
    by_shop: dict[str, list[float]] = {}
    for r in own:
        if r["store"]:
            by_shop.setdefault(r["store"], []).append(r["per"])
    if len(by_shop) < 2:
        return None
    shops = sorted(({"store": s, "count": len(v), "price": median(v)} for s, v in by_shop.items()), key=lambda s: (s["price"], s["store"].casefold()))
    return shops[:SHOPS_MOST]


def overview(conn, today: date, euro_home: bool = True) -> dict:
    """Every product the family bought that the market data knows, grouped and ranked, and how many it doesn't know."""
    bought = [r["id"] for r in conn.execute(
        "SELECT DISTINCT product_id AS id FROM v_purchases WHERE price_cents > 0 AND quantity > 0 AND currency = 'EUR' AND COALESCE(category, '') <> 'deposit' "
        + ("UNION SELECT product_id FROM v_additions WHERE price_source = 'entered' AND price_cents > 0 AND COALESCE(category, '') <> 'deposit'" if euro_home else ""))]
    rows, without = [], []
    barcodes = {r["id"]: r["barcode"] for r in conn.execute("SELECT id, barcode FROM products")}
    levels = Levels(conn, bought)
    for pid in bought:
        # The market side first: a product with no usable market price is only counted, without reading its purchases.
        if not any(not p["old"] for p in _market(conn, pid, barcodes.get(pid), None, today)):
            without.append(pid)
            continue
        found = assess(conn, pid, today, euro_home, levels)
        if found is None:
            without.append(pid)
            continue
        rows.append({k: found[k] for k in ("product_id", "name", "group", "why", "per", "typical", "paid", "best", "best_normal", "evidence", "gap", "saving_year", "saving_small", "score", "purchases", "all_purchases", "few")}
                    | {"spark": found["spark"] if found["group"] == "cheaper" else None,
                       "side": None if found["best"] else [{"market": p["market"], "price_cents": p["price_cents"], "size": p["size"]}
                                                          for p in found["prices"] if not p["old"]][:2]})
    groups = {"cheaper": [], "cheap": [], "unclear": []}
    for r in rows:
        groups[r["group"]].append(r)
    groups["cheaper"].sort(key=lambda r: (r["score"] is None, -(r["score"] or 0), -(r["gap"] or 0), r["name"].casefold()))
    for g in ("cheap", "unclear"):
        groups[g].sort(key=lambda r: r["name"].casefold())
    savings = [r["saving_year"] for r in groups["cheaper"] if r["saving_year"]]
    sources = [dict(r) for r in conn.execute("SELECT filename, data_date FROM market_imports WHERE undone_at IS NULL AND kind = 'prices' ORDER BY id DESC LIMIT 3")]
    maybe = _maybe(conn, without, today, euro_home, levels)
    return {"groups": groups, "possible_year": sum(savings), "possible_count": len(savings), "without": len(without), "sources": sources,
            "maybe": maybe, "why_empty": None if rows or maybe else _why_empty(conn, bool(bought), today, euro_home)}


def _maybe(conn, products: list[int], today: date, euro_home: bool, levels: Levels) -> list[dict]:
    """The bought products with an entry that may be the same thing, most bought first, each with what was paid last and what
    the entry costs, so a person can tell. Nothing of this is in a group or a saving."""
    marks = ", ".join("?" * len(products))
    asked = [dict(r) for r in conn.execute(f"SELECT id, name, brand, pack_amount, pack_unit FROM products WHERE id IN ({marks})", products)]
    questions = market.ask_about(conn, asked, today)
    out = []
    for p in asked:
        if p["id"] not in questions:
            continue
        own = purchases(conn, p["id"], euro_home)
        _mark(conn, p["id"], questions[p["id"]], own, levels)
        for entry in questions[p["id"]]:
            entry["prices"] = [{"market": r["market"], "price_cents": r["price_cents"], "kind": r["kind"]} for r in _priced_at(conn, entry["key"], today)[:2]]
        out.append({"product_id": p["id"], "name": p["name"], "times": len(own), "size": [p["pack_amount"], p["pack_unit"]] if p["pack_amount"] else own[-1]["size"],
                    "paid": {"store": own[-1]["store"], "on": own[-1]["day"], "item": round(own[-1]["item"])}, "entries": questions[p["id"]]})
    out.sort(key=lambda r: r["name"].casefold())
    out.sort(key=lambda r: (r["times"], r["paid"]["on"]), reverse=True)
    return out


def _mark(conn, product_id: int, entries: list[dict], own: list[dict], levels: Levels) -> None:
    """What a question says besides the name: `similar`, when yes can only mean alike (a shop's own brand), and `takes_pack`, when
    the entry's pack size may be taken over after "same", because nothing says what one pack of ours holds."""
    known = any(r["unit"] for r in own) or product_id in packs.singles(conn) or conn.execute("SELECT pack_amount FROM products WHERE id = ?", (product_id,)).fetchone()[0]
    for e in entries:
        e["level"], e["similar"] = "probable", levels.similar(product_id, e["key"], e["brand"])
        e["takes_pack"] = bool(not known and not e["similar"] and e["pack_amount"] and e["pack_unit"] in FACTOR)


def compared(conn, product_id: int, today: date, euro_home: bool) -> dict | None:
    """One product against the market data (market.compare), with the price check and how sure each match is."""
    found = market.compare(conn, product_id, today)
    if found is None:
        return None
    levels = Levels(conn, [product_id])
    for m in found["matched"]:
        m["level"] = levels.of(product_id, m["key"], m["brand"], True)
    _mark(conn, product_id, found["suggestions"], purchases(conn, product_id, euro_home), levels)
    return found | {"check": assess(conn, product_id, today, euro_home, levels)}


def scan(conn, product_id: int, barcode: str, today: date) -> dict | None:
    """What a barcode scanned to confirm a question leads to. Only an answer: a person's tap saves it. `asked`: it is one of the entries
    asked about, so identical. `other`: the list knows it as another entry, so the person is asked. `not_in_list`, `weighed` (a code
    from a shop's scale) and `unreadable` (a wrong check digit) confirm nothing."""
    product = conn.execute("SELECT id, name, brand, pack_amount, pack_unit FROM products WHERE id = ?", (product_id,)).fetchone()
    if product is None:
        return None
    code = market.canonical(barcode)
    if not code or market.in_store(code):
        return {"result": "weighed" if code else "unreadable", "entry": None}
    row = conn.execute("SELECT key, barcode, name, brand, pack_amount, pack_unit, pack_text FROM market_products WHERE key = ?", ("b" + code,)).fetchone()
    if row is None:
        return {"result": "not_in_list", "entry": None}
    asked = {e["key"] for e in market.ask_about(conn, [product], today).get(product_id, [])}
    levels = Levels(conn, [product_id])
    shops = {r["market"] for r in conn.execute("SELECT DISTINCT market FROM market_prices WHERE key = ?", (row["key"],))}
    foreign = own_number(code) and not same_shop(levels.ours(product_id)["shops"], shops)  # another shop's own number may be anything
    return {"result": "asked" if row["key"] in asked and not foreign else "other", "entry": dict(row)}


def _priced_at(conn, key: str, today: date) -> list:
    """The entry's prices that still count, cheapest first."""
    old, open_end = ((today - timedelta(days=d)).isoformat() for d in (OLD_DAYS, OFFER_OPEN_DAYS))
    return conn.execute("SELECT market, kind, price_cents FROM market_prices WHERE key = ? AND data_date >= ? AND (kind = 'normal' OR "
                        "(COALESCE(valid_from, '') <= ? AND CASE WHEN valid_to IS NULL THEN data_date >= ? ELSE valid_to >= ? END)) "
                        "ORDER BY price_cents, market COLLATE NOCASE", (key, old, today.isoformat(), open_end, today.isoformat())).fetchall()


def _why_empty(conn, bought: bool, today: date, euro_home: bool) -> str:
    """Why there is nothing to show, for the page and the iPhone app to say what to do about it. "euro_only": only euro
    prices are compared, and this home has none, however many receipts it scanned in its own money (T15)."""
    if not bought:
        other = not euro_home or conn.execute("SELECT EXISTS (SELECT 1 FROM v_purchases WHERE price_cents > 0 AND currency <> 'EUR')").fetchone()[0]
        return "euro_only" if other else "no_purchases"
    if not conn.execute("SELECT EXISTS (SELECT 1 FROM market_products)").fetchone()[0]:
        return "no_list"
    if not conn.execute("SELECT EXISTS (SELECT 1 FROM market_prices)").fetchone()[0]:
        return "no_prices"
    return "no_near" if market.priced(conn, today) else "old_prices"
