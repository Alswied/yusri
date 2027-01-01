# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""One flexible question over spending: this measure, by that group, for these days, with these filters.

Every figure comes from the `v_spending` view, so voided receipts are left out everywhere, and bottle deposit unless
the family counts it. Spending means receipts only.
The names of measures and groups are chosen from the lists below, never built from what a request sent. No AI is involved.
"""

import calendar
from datetime import date, timedelta

from . import db

MEASURES = {
    "spent": "COALESCE(SUM(v.price_cents), 0)",
    "saved": "COALESCE(SUM(p.discount_cents), 0)",
    "items": "COALESCE(SUM(CASE WHEN v.price_cents > 0 THEN v.quantity ELSE 0 END), 0)",
    "receipts": "COUNT(DISTINCT v.receipt_id)",
}
GROUPS = {
    "month": "substr(v.purchased_on, 1, 7)",
    "week": "date(v.purchased_on, 'weekday 0', '-6 days')",
    "weekday": "CAST((CAST(strftime('%w', v.purchased_on) AS INTEGER) + 6) % 7 AS TEXT)",
    "category": "v.category",
    "store": "COALESCE(v.store, '?')",
    "product": "v.product",
    "person": "COALESCE(v.person, '')",
}
TIME_GROUPS = ("month", "week")
SHOWN_LINES = 50


def months_back(day: date, months: int) -> date:
    index = day.year * 12 + day.month - 1 - months
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def first_day(conn, last: date) -> date:
    """Where "all time" starts: the earliest purchase, not some far-off date that would draw empty years."""
    day = conn.execute("SELECT MIN(purchased_on) AS d FROM v_spending").fetchone()["d"]
    return min(date.fromisoformat(day), last) if day else last


def previous_period(first: date, last: date) -> tuple[date, date]:
    """The stretch to compare with. Whole months compare with the months before, so 1 to 7 November meets 1 to 7 October."""
    if first.day == 1:
        months = (last.year - first.year) * 12 + last.month - first.month + 1
        return months_back(first, months), months_back(last, months)
    days = (last - first).days + 1
    return first - timedelta(days=days), last - timedelta(days=days)


def where(first: date, last: date, store: str | None, category: str | None, person: str | None) -> tuple[str, list]:
    sql, args = ["v.purchased_on BETWEEN ? AND ?"], [first.isoformat(), last.isoformat()]
    for column, value in (("v.store", store), ("v.category", category), ("v.person", person)):
        if value:
            sql.append(f"{column} = ?")
            args.append(value)
    return " AND ".join(sql), args


FROM = "FROM v_spending v JOIN purchases p ON p.id = v.purchase_id"


def grouped(conn, measure: str, by: str, first: date, last: date, store=None, category=None, person=None) -> dict[str, float]:
    clause, args = where(first, last, store, category, person)
    sql = f"SELECT {GROUPS[by]} AS k, {MEASURES[measure]} AS n {FROM} WHERE {clause} GROUP BY k"
    return {r["k"]: r["n"] for r in conn.execute(sql, args)}


def total(conn, measure: str, first: date, last: date, store=None, category=None, person=None) -> float:
    clause, args = where(first, last, store, category, person)
    return conn.execute(f"SELECT {MEASURES[measure]} AS n {FROM} WHERE {clause}", args).fetchone()["n"]


def time_keys(by: str, first: date, last: date) -> list[str]:
    """Every month or week in the stretch, so a gap with nothing bought still shows."""
    keys = []
    if by == "month":
        day = first.replace(day=1)
        while day <= last:
            keys.append(day.isoformat()[:7])
            day = (day + timedelta(days=32)).replace(day=1)
    else:
        day = first - timedelta(days=first.weekday())
        while day <= last:
            keys.append(day.isoformat())
            day += timedelta(days=7)
    return keys


def breakdown(conn, measure: str, by: str, first: date, last: date, store=None, category=None, person=None) -> dict:
    now = grouped(conn, measure, by, first, last, store, category, person)
    earlier = previous_period(first, last)
    before = {} if by in TIME_GROUPS else grouped(conn, measure, by, *earlier, store, category, person)
    if by in TIME_GROUPS:
        keys = time_keys(by, first, last)
    elif by == "weekday":
        keys = [str(n) for n in range(7)]
    else:
        keys = sorted(now, key=lambda k: (-now[k], k))
    whole = total(conn, measure, first, last, store, category, person)
    rows = [{"key": k, "value": now.get(k, 0), "before": before.get(k), "share": round(now.get(k, 0) / whole * 100) if whole else 0} for k in keys]
    return {"rows": rows, "total": whole, "hidden": max(len(rows) - SHOWN_LINES, 0) if by not in TIME_GROUPS else 0}


def waste_cents(conn, first: date, last: date, category=None) -> int:
    """Thrown-away stock at its latest price. A store or person can't be told from a stock event, so those filters skip this."""
    sql = ("SELECT COALESCE(SUM(-e.change * COALESCE((SELECT CAST(x.price_cents AS REAL) / x.quantity FROM purchases x JOIN receipts r ON r.id = x.receipt_id "
           "WHERE x.product_id = e.product_id AND x.price_cents > 0 AND r.voided_at IS NULL ORDER BY r.purchased_on DESC, x.id DESC LIMIT 1), 0)), 0) AS cents "
           "FROM stock_events e JOIN products d ON d.id = e.product_id WHERE e.reason = 'thrown' "
           f"AND {db.home_day('e.at')} BETWEEN ? AND ?")
    args = [first.isoformat(), last.isoformat()]
    if category:
        sql += " AND d.category = ?"
        args.append(category)
    return round(conn.execute(sql, args).fetchone()["cents"])


def figures(conn, first: date, last: date, store=None, category=None, person=None) -> dict:
    spent, receipts = (total(conn, m, first, last, store, category, person) for m in ("spent", "receipts"))
    return {"spent": spent, "receipts": receipts, "items": total(conn, "items", first, last, store, category, person),
            "saved": total(conn, "saved", first, last, store, category, person), "average": round(spent / receipts) if receipts else None,
            "waste": None if store or person else waste_cents(conn, first, last, category)}


def findings(now: dict, before: dict, categories: list[dict], stores: list[dict], days: int) -> list[dict]:
    """Plain facts worth noticing. Each is worked out here, and the page only words it."""
    out = []
    if now["spent"] and before["spent"]:
        change = round((now["spent"] - before["spent"]) / before["spent"] * 100)
        if abs(change) >= 5:
            out.append({"kind": "change", "percent": change})
    if categories and categories[0]["value"] > 0:
        out.append({"kind": "top_category", "key": categories[0]["key"], "percent": categories[0]["share"]})
    if len(stores) > 1 and stores[0]["value"] > 0:
        out.append({"kind": "top_store", "key": stores[0]["key"], "percent": stores[0]["share"]})
    if now["saved"]:
        out.append({"kind": "saved", "cents": now["saved"]})
    if now["waste"]:
        out.append({"kind": "waste", "cents": now["waste"]})
    if now["spent"] and days >= 14:  # shorter, and the week would only repeat the total
        out.append({"kind": "per_week", "cents": round(now["spent"] / days * 7)})
    return out


def choices(conn) -> dict:
    """What can be filtered on, from what's really in the data."""
    column = lambda sql: [r[0] for r in conn.execute(sql) if r[0]]
    span = conn.execute("SELECT MIN(purchased_on) AS a, MAX(purchased_on) AS b FROM v_spending").fetchone()
    return {"stores": column("SELECT DISTINCT store FROM v_spending ORDER BY store COLLATE NOCASE"), "categories": column("SELECT DISTINCT category FROM v_spending ORDER BY category"),
            "people": column("SELECT DISTINCT person FROM v_spending ORDER BY person COLLATE NOCASE"), "first": span["a"], "last": span["b"]}


def report(conn, first: date, last: date, measure: str, by: str, store=None, category=None, person=None) -> dict:
    earlier = previous_period(first, last)
    now, before = figures(conn, first, last, store, category, person), figures(conn, *earlier, store, category, person)
    filters = (store, category, person)
    categories = breakdown(conn, "spent", "category", first, last, *filters)["rows"]
    stores = breakdown(conn, "spent", "store", first, last, *filters)["rows"]
    days = (last - first).days + 1
    trend = "week" if days <= 92 else "month"
    return {"first": first.isoformat(), "last": last.isoformat(), "before_first": earlier[0].isoformat(), "before_last": earlier[1].isoformat(),
            "now": now, "before": before, "findings": findings(now, before, categories, stores, days), "trend_by": trend,
            "trend": breakdown(conn, "spent", trend, first, last, *filters)["rows"], "view": breakdown(conn, measure, by, first, last, *filters), "choices": choices(conn)}
