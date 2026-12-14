# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Works out what to buy so the family shops as rarely as possible. Pure calculation from stock events:
no AI, so the one-button list is instant and works with the model off.

A person decides what comes back, not a hidden rule: a product is "always keep" (`products.buying = 'regular'`) or
"only once" (`one_off`). Only always-keep products are listed. One used up with no decision is asked about once.
"""

import math
from datetime import date, datetime, timedelta

from .learn import forecast

WINDOW_DAYS = 28  # the pace comes from the last four weeks, so it follows changing habits
MIN_USES = 3  # fewer than this says nothing about a habit
MIN_SPAN_DAYS = 7
ASK_DAYS = 30  # something used up longer ago than this isn't worth asking about
NEVER_LISTED = ("medicine", "deposit")  # no medical advice, and a bottle deposit is not shopping


def next_trip(today: date, shopping_day) -> date:
    """The next regular shopping day after today (0 is Monday). On the day itself, that's the one after: a week away
    with one shopping day, sooner with several."""
    days = [shopping_day] if isinstance(shopping_day, int) else list(shopping_day) or [5]
    return today + timedelta(days=min((d - today.weekday() - 1) % 7 + 1 for d in days))


METHODS = ("reserve", "sure")
SURE = 0.9


def plan(conn, today: date, shopping_day, buffer_days: float, lots_left, method: str = "reserve", sure: float = SURE) -> dict:
    """What the always-keep products need until the next trip, each with its reason. A product goes on the list when
    it falls to its own level, or sooner if the pace of use says it won't last.

    `reserve` (the plain way): the pace over four weeks, and a fixed reserve of `buffer_days`. `sure` (ML4): Croston's
    pace over four months, and enough to last until the next trip `sure` of the time, from the product's own gaps and
    sizes, so a steady product needs little reserve and an erratic one more. A product with too little history for
    that is planned the plain way."""
    trip = next_trip(today, shopping_day)
    days = (trip - today).days
    since = (today - timedelta(days=WINDOW_DAYS)).isoformat()
    products = conn.execute("SELECT d.id, d.name, d.category, d.unit, d.reorder_at FROM products d "
                            "WHERE d.buying = 'regular' AND d.category NOT IN (?, ?)", NEVER_LISTED).fetchall()
    items = []
    for product in products:
        # Only what will still be good on the next trip can be counted on.
        usable = sum(lot["quantity"] for lot in lots_left(conn, product["id"])
                     if not lot["expires_on"] or lot["expires_on"] >= trip.isoformat())
        if method == "sure" and (item := sure_item(conn, product, today, trip, usable, sure)):
            if item["quantity"] > 0:
                items.append(item)
            continue
        uses = conn.execute("SELECT -change AS amount, at FROM stock_events WHERE product_id = ? AND reason = 'used' AND at >= ? "
                            "ORDER BY at", (product["id"], since)).fetchall()
        # Events are stored in UTC and `today` is local: compare like with like, or the pace is a day out after midnight.
        span = (today - datetime.fromisoformat(uses[0]["at"]).astimezone().date()).days if uses else 0
        pace = sum(u["amount"] for u in uses) / span if len(uses) >= MIN_USES and span >= MIN_SPAN_DAYS else 0
        need = math.ceil(round(pace * (days + buffer_days) - usable, 6)) if pace else 0
        low = usable <= product["reorder_at"]
        if need <= 0 and not low:
            continue
        runs_out = today + timedelta(days=math.floor(usable / pace)) if pace and need > 0 else None
        items.append({"product_id": product["id"], "name": product["name"], "unit": product["unit"],
                      "quantity": max(need, math.ceil(round(product["reorder_at"] - usable, 6)), 1),
                      "reason": "runs_out" if runs_out else "ran_out" if usable <= 0 else "low",
                      "runs_out": runs_out.isoformat() if runs_out else None, "before_trip": bool(runs_out and runs_out < trip),
                      "pace_per_week": round(pace * 7, 1) if pace else None, "category": product["category"]})
    items.sort(key=lambda i: (i["runs_out"] is None, i["runs_out"] or "", i["name"]))
    return {"next_trip": trip.isoformat(), "days_to_trip": days, "items": items}


def sure_item(conn, product, today: date, trip: date, usable: float, sure: float) -> dict | None:
    """One list line planned by how sure stock lasts until the next trip, or None with too little history."""
    series = forecast.uses(conn, product["id"], today)
    fit = forecast.croston_sba(series)
    if not fit:
        return None
    since_last = (today - series[-1][0]).days
    days = (trip - today).days
    need = math.ceil(round(forecast.needed(fit, days, sure, product["id"], since_last) - usable, 6))
    low = usable <= product["reorder_at"]
    lasts = forecast.lasts_days(fit, usable, sure, product["id"], since_last)
    sure_until = today + timedelta(days=lasts)
    quantity = max(need, math.ceil(round(product["reorder_at"] - usable, 6)), 1) if need > 0 or low else 0
    return {"product_id": product["id"], "name": product["name"], "unit": product["unit"], "quantity": quantity,
            "reason": "ran_out" if usable <= 0 else "sure",
            "runs_out": sure_until.isoformat() if usable > 0 else None, "before_trip": sure_until < trip,
            "pace_per_week": round(fit["rate"] * 7, 1), "category": product["category"],
            "method": "sure", "sure": round(sure * 100), "sure_until": sure_until.isoformat() if usable > 0 else None}


def to_decide(conn, today: date) -> list[dict]:
    """Used up recently with no decision yet, so a person is asked once: always keep, or only once?"""
    since = (today - timedelta(days=ASK_DAYS)).isoformat()
    return [dict(r) for r in conn.execute(
        "SELECT d.id AS product_id, d.name FROM products d JOIN stock_events e ON e.product_id = d.id "
        "WHERE d.buying IS NULL AND d.category NOT IN (?, ?) GROUP BY d.id HAVING SUM(e.change) <= 0 "
        "AND MAX(CASE WHEN e.reason = 'used' THEN e.at END) >= ? ORDER BY d.name COLLATE NOCASE", (*NEVER_LISTED, since))]
