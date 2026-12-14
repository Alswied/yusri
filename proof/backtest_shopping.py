# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compares the plain shopping plan with "how sure" (ML4) on a copy of the family's stock history.

    .venv/bin/python proof/backtest_shopping.py /path/to/copy/household.db [--days 120] [--last 2026-11-14]

Reads only: run it on a copy (the house rules, Checking a change for real). Prints, per method, the days a wanted product had
run out, how much was bought and the trips, and whether "how sure" runs out less without buying more than 10% extra.
Record the result in the proof test before suggesting the family switch.
"""

import argparse
import json
import pathlib
import sqlite3
import sys
from datetime import date, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from household.learn import backtest  # noqa: E402


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("database")
    args.add_argument("--days", type=int, default=120)
    args.add_argument("--last", default=None)
    a = args.parse_args()
    conn = sqlite3.connect(f"file:{a.database}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT value FROM settings WHERE key = 'shopping'").fetchone()
    saved = json.loads(row["value"]) if row else {}
    days, reserve = saved.get("days") or [saved.get("day", 5)], saved.get("buffer_days", 1.5)
    last = date.fromisoformat(a.last) if a.last else date.today() - timedelta(days=1)
    result = backtest.replay(conn, last - timedelta(days=a.days), last, days, reserve)
    for method in ("reserve", "sure"):
        r = result[method]
        print(f"{method:8} ran out on {r['ran_out_days']} product-days, bought {r['bought']}, {r['trips']} trips")
    print("how sure is better" if result["sure_is_better"] else "keep the plain reserve")


if __name__ == "__main__":
    main()
