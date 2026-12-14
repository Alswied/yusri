# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""How fast the family uses a product, and how sure Yusri can be it lasts (ML4).

Household use is intermittent: milk most days, washing powder once a month, in lumps. Croston's method (the SBA
variant) estimates the size of a use and the gap between uses separately and divides them, which follows such a
series better than an average over days. How sure stock lasts comes from the product's own past: Yusri replays its
real gaps and sizes many times (a fixed seed per product, so the answer doesn't change between two looks) and reads the
day by which stock runs out in only 1 in 10 replays. Steady products get a short reserve, erratic ones a longer one.
"""

import math
import random
from datetime import date, datetime, timedelta

HISTORY_DAYS = 120  # longer than the plain method's four weeks: gaps of a month need a few months to be seen
MIN_USES = 3
ALPHA = 0.15  # how quickly the estimate follows a change of habit
RUNS = 400


def uses(conn, product_id: int, until: date, days: int = HISTORY_DAYS) -> list[tuple[date, float]]:
    """Each day something was used, and how much, from the stock events (stored in UTC, read as local days)."""
    since = (until - timedelta(days=days)).isoformat()
    out: dict[date, float] = {}
    for r in conn.execute("SELECT -change AS amount, at FROM stock_events WHERE product_id = ? AND reason = 'used' AND at >= ? AND at < ? "
                          "ORDER BY at", (product_id, since, (until + timedelta(days=1)).isoformat())):
        day = datetime.fromisoformat(r["at"]).astimezone().date()
        if day <= until:
            out[day] = out.get(day, 0) + r["amount"]
    return sorted(out.items())


def croston_sba(series: list[tuple[date, float]], alpha: float = ALPHA) -> dict | None:
    """Use per day from the days with a use: the smoothed size of a use over the smoothed gap between uses, times the
    SBA correction (1 - alpha/2). None with too few uses to say anything."""
    if len(series) < MIN_USES:
        return None
    size, gap = series[0][1], None
    gaps, sizes = [], [series[0][1]]
    for (before, _), (day, amount) in zip(series, series[1:]):
        g = (day - before).days
        gaps.append(g)
        sizes.append(amount)
        gap = g if gap is None else gap + alpha * (g - gap)
        size = size + alpha * (amount - size)
    rate = (1 - alpha / 2) * size / gap
    return {"rate": rate, "size": size, "gap": gap, "gaps": gaps, "sizes": sizes}


def _replays(seed: int):
    """The same replays every time for the same product: its id is the seed."""
    rnd = random.Random(seed)
    for _ in range(RUNS):
        yield rnd


def lasts_days(fit: dict, usable: float, sure: float, seed: int, since_last: int = 0) -> int:
    """Days the usable stock lasts in all but (1 - sure) of the replays. Each replay draws the product's real gaps and
    sizes; the first use comes after what is left of a drawn gap since the last one."""
    if usable <= 0:
        return 0
    ends = []
    for rnd in _replays(seed):
        left, day = usable, max(rnd.choice(fit["gaps"]) - since_last, 0)
        while day < 3650:
            left -= rnd.choice(fit["sizes"])
            if left < -1e-9:
                break
            day += max(rnd.choice(fit["gaps"]), 1)
        ends.append(day)
    ends.sort()
    return ends[min(len(ends) - 1, int(len(ends) * (1 - sure)))]


def needed(fit: dict, days: int, sure: float, seed: int, since_last: int = 0) -> float:
    """How much is used in the next `days` days in all but (1 - sure) of the replays."""
    totals = []
    for rnd in _replays(seed):
        total, day = 0.0, max(rnd.choice(fit["gaps"]) - since_last, 0)
        while day < days:
            total += rnd.choice(fit["sizes"])
            day += max(rnd.choice(fit["gaps"]), 1)
        totals.append(total)
    totals.sort()
    return totals[min(len(totals) - 1, math.ceil(len(totals) * sure) - 1)]
