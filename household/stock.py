# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stock and products: what is in the house, what a pack holds, and how healthy the data is.

Lifted out of `household/routes/stock.py`, which had all of this inside its request
handlers where nothing else could reach it or test it. The handlers now do what a
handler should: read the request, check who is asking, call one of these, shape the
answer. Behaviour is unchanged, and the SQL is the same word for word.

Two things that were read from the surroundings are now arguments: whether the person
asking may see money (`sees_money`) and whether they are a child. A function that
reads its answer from ambient state cannot be tested on its own, and cannot be
compared against another language's version of itself call for call.
"""

from datetime import date

from . import db, market, similar  # noqa: F401  similar is re-exported for the router
from .server import estimate_price, find_product, lots_left


def last_pack(c, product) -> dict:
    """What's in one pack: what a person set on the product comes first, then the newest receipt line or addition."""
    if product["pack_amount"]:
        return {}
    pack = c.execute("SELECT pack_amount, pack_unit FROM (SELECT id, product_id, pack_amount, pack_unit, 0 AS o FROM "
                     "purchases UNION ALL SELECT id, product_id, pack_amount, pack_unit, 1 FROM additions) "
                     "WHERE product_id = ? AND pack_amount IS NOT NULL ORDER BY o DESC, id DESC LIMIT 1", (product["id"],)).fetchone()
    return dict(pack) if pack else {}


def listed(c, only_in_stock: bool, sees_money: bool) -> list[dict]:
    """Every product, or only what is still in stock, with amounts, expiry dates and prices.

    `only_in_stock` was a piece of SQL handed in by the caller; it is a yes or no now,
    so no caller can reach into the query.
    """
    keep = "HAVING SUM(e.change) > 0" if only_in_stock else ""
    rows = c.execute(
        "SELECT d.id, d.name, d.category, d.unit, d.note, d.buying, d.reorder_at, d.brand, d.barcode, d.pack_amount, d.pack_unit, "
        "COALESCE(SUM(e.change), 0) AS quantity, "
        "(SELECT p.price_cents FROM purchases p JOIN receipts r ON r.id = p.receipt_id WHERE p.product_id = d.id AND r.voided_at IS NULL "
        "ORDER BY r.purchased_on DESC, p.id DESC LIMIT 1) AS last_price_cents, "
        "(SELECT COALESCE(a.price_cents, a.estimated_cents) FROM additions a WHERE a.product_id = d.id AND a.id NOT IN (SELECT addition_id FROM additions_voided) ORDER BY a.id DESC LIMIT 1) AS added_price_cents, "
        "(SELECT a.price_cents IS NULL FROM additions a WHERE a.product_id = d.id AND a.id NOT IN (SELECT addition_id FROM additions_voided) ORDER BY a.id DESC LIMIT 1) AS added_is_estimate "
        f"FROM products d LEFT JOIN stock_events e ON e.product_id = d.id GROUP BY d.id {keep} ORDER BY d.name COLLATE NOCASE").fetchall()
    out = []
    for row in rows:
        lots = lots_left(c, row["id"])
        dates = [lot["expires_on"] for lot in lots if lot["expires_on"]]
        item = {**dict(row), "lots": lots, "expires_on": min(dates) if dates else None, "price_is_estimate": False}
        item |= last_pack(c, item)  # a pack size from the receipt or the Add form shows on Stock, as Sold as
        if item["last_price_cents"] is None and item["added_price_cents"] is not None:
            item |= {"last_price_cents": item["added_price_cents"], "price_is_estimate": bool(item["added_is_estimate"])}
        if not sees_money:
            for key in ("last_price_cents", "added_price_cents", "added_is_estimate", "price_is_estimate"):
                item.pop(key, None)
        out.append(item)
    return out


def looked_up(c, barcode: str | None, name: str | None, category: str, quantity: float,
              pack_amount: float | None, pack_unit: str | None,
              sees_money: bool, child: bool, today: date) -> dict:
    """What we already know about a product, a price estimate if there's no price, and its prices in imported market lists."""
    row = find_product(c, barcode, name.strip() if name else None)
    product = dict(row) if row else None
    if product:
        product |= last_pack(c, product)
    cents, basis, count = estimate_price(c, row["id"] if row else None, row["name"] if row else (name or ""),
                                         row["category"] if row else category, max(quantity, 0.001),
                                         pack_amount or (product or {}).get("pack_amount"),
                                         pack_unit or (product or {}).get("pack_unit"))
    # A barcode the family never had: what an imported product list says about it, to fill in the form (offline).
    catalogue = None if product or not barcode else market.by_barcode(c, barcode)
    # Its prices in imported lists, as hints under the price boxes, also for a product the family has. Market data
    # is never a child's (pin.CHILD_NEVER), so a child gets none.
    hints = market.prices_for(c, barcode, today) if barcode and not child else []
    if not sees_money:
        cents, basis, count, catalogue = None, None, 0, None
    return {"product": product, "estimate": {"cents": cents, "basis": basis, "count": count},
            "market": catalogue, "market_prices": hints}


def exists(c, pid: int) -> bool:
    """Whether this product is one of ours, so a handler can answer 404 before writing."""
    return c.execute("SELECT 1 FROM products WHERE id = ?", (pid,)).fetchone() is not None


def used(c, pid: int, change: float, reason: str, person_id: int | None, at: str) -> None:
    """Used, thrown away or corrected: always a new event, never an edit, so consumption can be charted.

    `reason` is one of used, thrown or corrected, and the column refuses NULL.
    """
    c.execute("INSERT INTO stock_events (product_id, change, reason, person_id, at) VALUES (?, ?, ?, ?, ?)",
              (pid, change, reason, person_id, at))


def quality(c) -> dict:
    """The health of the pipeline: how well the model does, and what in the data needs a look."""
    reads = c.execute(
        "SELECT COUNT(*) AS reads, COALESCE(SUM(status = 'confirmed'), 0) AS confirmed, "
        "COALESCE(SUM(status = 'discarded'), 0) AS discarded, COALESCE(SUM(adds_up), 0) AS added_up, "
        "AVG(seconds) AS average_seconds, COALESCE(SUM(lines_unchanged), 0) AS lines_unchanged, "
        "COALESCE(SUM(lines_edited), 0) AS lines_edited, COALESCE(SUM(lines_added), 0) AS lines_added, "
        "COALESCE(SUM(lines_removed), 0) AS lines_removed FROM extractions").fetchone()
    checks = {
        "receipts_not_adding_up": "SELECT COUNT(*) FROM receipts WHERE voided_at IS NULL AND total_cents IS NOT NULL AND total_cents <> lines_cents",
        "receipts_without_date": "SELECT COUNT(*) FROM receipts WHERE voided_at IS NULL AND purchased_on IS NULL",
        "receipts_without_store": "SELECT COUNT(*) FROM receipts WHERE voided_at IS NULL AND (store IS NULL OR store = '')",
        "products_in_other": "SELECT COUNT(*) FROM products WHERE category = 'other'",
        "expiry_before_production": "SELECT COUNT(*) FROM v_purchases WHERE expires_on < produced_on",
        "stock_below_zero": "SELECT COUNT(*) FROM (SELECT SUM(change) AS q FROM stock_events GROUP BY product_id) WHERE q < 0",
        "items_with_estimated_price": "SELECT COUNT(*) FROM v_additions WHERE price_source = 'estimated'",
        "items_with_no_price": "SELECT COUNT(*) FROM v_additions WHERE price_source = 'unknown'",
    }
    total = sum(reads[k] for k in ("lines_unchanged", "lines_edited", "lines_added", "lines_removed"))
    corrected = c.execute("SELECT COUNT(*) FROM receipts WHERE void_reason = 'corrected'").fetchone()[0]
    return {**dict(reads), "corrected_after_saving": corrected,
            "line_accuracy": round(reads["lines_unchanged"] / total, 3) if total else None,
            "checks": {name: c.execute(sql).fetchone()[0] for name, sql in checks.items()}}
