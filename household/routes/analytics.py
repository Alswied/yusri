# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Statistics and analytics. Registered by create_app in household/server.py; see household/routes/__init__.py."""

import csv
import io
from datetime import date

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import analytics, categories, db, insights
from ..details import home_currency, minor
from ..server import price_history, statistics_for


class DismissIn(BaseModel):
    key: str = Field(min_length=3, max_length=120)
    person_id: int | None = None


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db

    @router.get("/api/insights")
    def standing_out(c: Db):
        """What stands out (ML7): price jumps, likely duplicate receipts and products often thrown away, by code."""
        return insights.findings(c)

    @router.post("/api/insights/dismiss")
    def dismiss_insight(body: DismissIn, c: Db):
        """Hides one 'what stands out' note."""
        with db.tx(c):
            c.execute("INSERT OR IGNORE INTO insights_dismissed (key, person_id, at) VALUES (?, ?, ?)", (body.key, body.person_id, db.now()))
        return {"ok": True}

    @router.get("/api/insights/shelf-life")
    def shelf_lives(c: Db):
        """How long each product usually keeps, from its past best-before dates, for prefilling an expiry date."""
        return list(insights.shelf_life(c).values())

    @router.get("/api/stats")
    def stats(c: Db, months: int = 0, first: str | None = None, last: str | None = None,
              store: str | None = None, category: str | None = None, person: str | None = None):
        """Statistics for a period: spending, use, waste, routines and tasks, counted by code, narrowed by the filter."""
        if months not in (0, 1, 3, 6, 12):
            raise HTTPException(422, "bad_period")
        return statistics_for(c, date.today(), months, (first[:7], last[:7]) if first and last else None, store or None, category or None, person or None)

    def analytics_query(c, first, last, measure, by):
        try:
            end = date.fromisoformat(last)
            start = date.fromisoformat(first) if first else analytics.first_day(c, end)
        except (TypeError, ValueError) as exc:
            raise HTTPException(422, "bad_period") from exc
        if end < start or measure not in analytics.MEASURES or by not in analytics.GROUPS:
            raise HTTPException(422, "bad_period")
        return start, end

    @router.get("/api/analytics")
    def analytics_report(c: Db, last: str, first: str | None = None, measure: str = "spent", by: str = "category",
                         store: str | None = None, category: str | None = None, person: str | None = None):
        """One flexible question: any measure, by any group, for any days, with any filters. No AI."""
        start, end = analytics_query(c, first, last, measure, by)
        return analytics.report(c, start, end, measure, by, store, category, person)

    @router.get("/api/analytics.csv")
    def analytics_csv(c: Db, last: str, first: str | None = None, measure: str = "spent", by: str = "category",
                      store: str | None = None, category: str | None = None, person: str | None = None):
        """The statistics as a CSV file."""
        start, end = analytics_query(c, first, last, measure, by)
        view = analytics.breakdown(c, measure, by, start, end, store, category, person)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow([by, measure, "share_percent", "previous_period"])
        money = measure in ("spent", "saved")
        writer.writerows([r["key"], r["value"] / minor(home_currency(c)) if money else r["value"], r["share"], "" if r["before"] is None else (r["before"] / minor(home_currency(c)) if money else r["before"])] for r in view["rows"])
        return Response(out.getvalue(), media_type="text/csv", headers={"content-disposition": f'attachment; filename="yusri-{measure}-by-{by}.csv"'})

    @router.get("/api/stats/price/{product_id}")
    def stats_price(product_id: int, c: Db):
        """One product's price over time, per kg, litre or piece where the pack is known."""
        return price_history(c, product_id)

    @router.get("/api/categories")
    def own_categories(c: Db):
        """The family's own product categories, each in English and German, to show every list in the reader's language."""
        return [dict(r) | {"used": categories.in_use(c, r), "same": categories.same(r)} for r in categories.rows(c)]

    app.include_router(router)
