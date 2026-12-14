# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""ML4: Croston's pace, how sure stock lasts, the "how sure" shopping plan and the backtest that compares it."""
import time
from datetime import date, datetime, timedelta, timezone

import pytest
from shared import *  # noqa: F403

from household import shopping
from household.learn import backtest, forecast

START = date(2026, 6, 1)  # a Monday


def series(pattern):
    """(day offset, amount) pairs from START."""
    return [(START + timedelta(days=d), a) for d, a in pattern]


def test_croston_follows_steady_bursty_and_weekday_use():
    daily = forecast.croston_sba(series([(d, 1) for d in range(40)]))
    weekly_lumps = forecast.croston_sba(series([(d, 7) for d in range(0, 84, 7)]))
    weekdays = forecast.croston_sba(series([(d, 2) for d in range(70) if (START + timedelta(days=d)).weekday() in (0, 3)]))
    sba = 1 - forecast.ALPHA / 2
    assert daily["rate"] == pytest.approx(sba * 1) and weekly_lumps["rate"] == pytest.approx(sba * 1)
    assert weekdays["rate"] == pytest.approx(sba * 2 / 3.5, rel=0.1)  # Monday and Thursday: 4 a week
    bursty = forecast.croston_sba(series([(0, 1), (2, 6), (3, 1), (15, 8), (16, 1), (30, 5)]))
    assert 0.2 < bursty["rate"] < 0.6 and forecast.croston_sba(series([(0, 1), (5, 1)])) is None  # too little to say


def test_how_sure_widens_when_gaps_vary():
    steady = forecast.croston_sba(series([(d, 1) for d in range(0, 70, 7)]))
    erratic = forecast.croston_sba(series([(d, 1) for d in (0, 2, 14, 17, 28, 30, 45, 48, 63)]))
    assert steady["gap"] == pytest.approx(7) and 6 <= erratic["gap"] <= 9
    assert forecast.lasts_days(erratic, 2, 0.9, seed=1) < forecast.lasts_days(steady, 2, 0.9, seed=1)
    assert forecast.needed(erratic, 7, 0.9, seed=1) > forecast.needed(steady, 7, 0.9, seed=1)
    assert forecast.lasts_days(steady, 2, 0.5, seed=1) >= forecast.lasts_days(steady, 2, 0.9, seed=1)  # surer means sooner
    assert forecast.needed(steady, 7, 0.9, seed=3) == forecast.needed(steady, 7, 0.9, seed=3)  # the same answer every look


def regular(con, name, reorder_at=0):
    return con.execute("INSERT INTO products (name, category, unit, buying, reorder_at, created_at) VALUES (?, 'food', 'piece', 'regular', ?, '2026-01-01')",
                       (name, reorder_at)).lastrowid


def event(con, pid, day, change, reason):
    at = datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc).isoformat()
    con.execute("INSERT INTO stock_events (product_id, change, reason, at) VALUES (?, ?, ?, ?)", (pid, change, reason, at))


def test_the_sure_plan_explains_each_line_and_the_list_keeps_it(client):
    c, folder = client
    con = db.connect(folder / "household.db")
    today = date.today()
    milk = regular(con, "Milch")
    event(con, milk, today - timedelta(days=60), 30, "bought")
    for d in range(56, 0, -2):
        event(con, milk, today - timedelta(days=d), -1, "used")
    con.commit()
    reserve = shopping.plan(con, today, [today.weekday()], 1.5, server.lots_left)
    sure = shopping.plan(con, today, [today.weekday()], 1.5, server.lots_left, method="sure")
    line = next(i for i in sure["items"] if i["name"] == "Milch")
    assert line["reason"] == "sure" and line["sure"] == 90 and line["pace_per_week"] == pytest.approx(3.2, abs=0.2)
    assert line["sure_until"] == line["runs_out"] and line["quantity"] >= 1
    assert any(i["name"] == "Milch" for i in reserve["items"])
    con.close()
    c.put("/api/settings/shopping", json={"days": [today.weekday()], "buffer_days": 1.5, "method": "sure"})
    listed = next(i for i in c.post("/api/shopping/generate", json={}).json()["items"] if i["name"] == "Milch")
    assert listed["reason"] == "sure" and listed["pace_per_week"] == line["pace_per_week"]
    assert c.put("/api/settings/shopping", json={"days": [1], "method": "guess"}).status_code == 422


def test_fill_my_list_stays_instant_with_how_sure(client):
    c, folder = client
    con = db.connect(folder / "household.db")
    today = date.today()
    for n in range(40):
        pid = regular(con, f"Produkt {n}")
        event(con, pid, today - timedelta(days=100), 50, "bought")
        for d in range(98, 0, -(n % 5 + 1)):
            event(con, pid, today - timedelta(days=d), -1, "used")
    con.commit()
    con.close()
    c.put("/api/settings/shopping", json={"days": [5], "method": "sure"})
    started = time.monotonic()
    assert c.post("/api/shopping/generate", json={}).status_code == 201
    assert time.monotonic() - started < 3  # 40 products with long histories, still a tap away


def test_the_backtest_is_reproducible_and_counts_run_outs(client):
    _, folder = client
    con = db.connect(folder / "household.db")
    steady, erratic = regular(con, "Brot"), regular(con, "Windeln")
    first = date(2026, 3, 2)
    event(con, steady, first - timedelta(days=1), 5, "bought")
    event(con, erratic, first - timedelta(days=1), 5, "bought")
    for d in range(0, 150):
        day = first + timedelta(days=d)
        if d % 2 == 0:
            event(con, steady, day, -1, "used")
        if d % 11 in (0, 1, 2):
            event(con, erratic, day, -2, "used")  # three heavy days, then a long gap
    con.commit()
    one = backtest.replay(con, first + timedelta(days=60), first + timedelta(days=149), [5], 0)
    two = backtest.replay(con, first + timedelta(days=60), first + timedelta(days=149), [5], 0)
    assert one == two
    assert set(one) == {"reserve", "sure", "sure_is_better"}
    assert all(isinstance(one[m][k], (int, float)) for m in ("reserve", "sure") for k in ("ran_out_days", "bought", "trips"))
    assert one["sure"]["ran_out_days"] <= one["reserve"]["ran_out_days"]  # with no fixed reserve, "how sure" covers the erratic one
    con.close()
