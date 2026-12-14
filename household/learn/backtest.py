# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Replays the family's stock history day by day to compare the two ways of planning the list (ML4).

For each always-keep product the replay starts with the stock it really had, takes away each day what was really used
or thrown away, and on every shopping day buys what a method would have put on the list, knowing only the days before.
It counts the days a product the family wanted had run out, how much was bought, and the trips with something to buy.
"How sure" is only switched on when it runs out less without buying much more.
"""

import math
from datetime import date, datetime, timedelta

from .. import shopping
from . import forecast


def _day(at: str) -> date:
    return datetime.fromisoformat(at).astimezone().date()


def _reserve_need(events: list[tuple[date, float]], stock: float, day: date, trip: date, buffer_days: float, low: float) -> float:
    """Today's plain way, from what was known before `day`: the pace over four weeks and a fixed reserve."""
    since = day - timedelta(days=shopping.WINDOW_DAYS)
    used = [(d, a) for d, a in events if since <= d < day]
    span = (day - used[0][0]).days if used else 0
    pace = sum(a for _, a in used) / span if len(used) >= shopping.MIN_USES and span >= shopping.MIN_SPAN_DAYS else 0
    need = math.ceil(round(pace * ((trip - day).days + buffer_days) - stock, 6)) if pace else 0
    return max(need, math.ceil(round(low - stock, 6)), 1) if need > 0 or stock <= low else 0


def _sure_need(pid: int, events: list[tuple[date, float]], stock: float, day: date, trip: date, sure: float, low: float,
               buffer_days: float) -> float:
    series = [(d, a) for d, a in events if day - timedelta(days=forecast.HISTORY_DAYS) <= d < day]
    fit = forecast.croston_sba(series)
    if not fit:
        return _reserve_need(events, stock, day, trip, buffer_days, low)
    need = math.ceil(round(forecast.needed(fit, (trip - day).days, sure, pid, (day - series[-1][0]).days) - stock, 6))
    return max(need, math.ceil(round(low - stock, 6)), 1) if need > 0 or stock <= low else 0


def replay(conn, first: date, last: date, shopping_days, buffer_days: float = 1.5, sure: float = shopping.SURE) -> dict:
    """Both methods over the same days. The same database and dates always give the same counts."""
    products = conn.execute("SELECT id, reorder_at FROM products WHERE buying = 'regular' AND category NOT IN (?, ?) ORDER BY id",
                            shopping.NEVER_LISTED).fetchall()
    days = shopping_days if isinstance(shopping_days, (list, tuple)) else [shopping_days]
    result = {}
    for method in ("reserve", "sure"):
        ran_out = bought = 0
        trips = set()
        for p in products:
            rows = conn.execute("SELECT change, reason, at FROM stock_events WHERE product_id = ? ORDER BY at, id", (p["id"],)).fetchall()
            stock = sum(r["change"] for r in rows if _day(r["at"]) < first)
            used = [(_day(r["at"]), -r["change"]) for r in rows if r["reason"] == "used"]
            taken: dict[date, float] = {}
            for r in rows:
                if r["reason"] in ("used", "thrown") and first <= _day(r["at"]) <= last:
                    taken[_day(r["at"])] = taken.get(_day(r["at"]), 0) - r["change"]
            day = first
            while day <= last:
                if day.weekday() in days:
                    trip = shopping.next_trip(day, days)
                    need = (_sure_need(p["id"], used, stock, day, trip, sure, p["reorder_at"], buffer_days) if method == "sure"
                            else _reserve_need(used, stock, day, trip, buffer_days, p["reorder_at"]))
                    if need > 0:
                        stock += need
                        bought += need
                        trips.add(day)
                want = taken.get(day, 0)
                if want > stock + 1e-9:
                    ran_out += 1  # the family wanted some and there wasn't enough
                stock = max(stock - want, 0)
                day += timedelta(days=1)
        result[method] = {"ran_out_days": ran_out, "bought": round(bought, 2), "trips": len(trips)}
    r, s = result["reserve"], result["sure"]
    result["sure_is_better"] = s["ran_out_days"] < r["ran_out_days"] and s["bought"] <= r["bought"] * 1.1 or (
        s["ran_out_days"] == r["ran_out_days"] and s["bought"] < r["bought"])
    return result
