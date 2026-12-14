# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Score the running app, not a copy of its code: send each test receipt through /api/scan.

    .venv/bin/python proof/app_receipts.py http://192.168.x.x:8080
"""

import json
import pathlib
import sys
import time

import httpx

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from scoring import score_lines

base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080"
folder = pathlib.Path(__file__).parent / "receipts"
tally = {"receipts": 0, "perfect": 0, "lines": 0, "right": 0, "extra": 0, "totals": 0, "added_up": 0, "category_food": 0}
for answers in sorted(folder.glob("*.json")):
    photo = next(p for p in folder.glob(answers.stem + ".*") if p.suffix != ".json")
    want = json.loads(answers.read_text("utf-8"))
    start = time.time()
    r = httpx.post(f"{base}/api/scan", files={"file": (photo.name, photo.read_bytes())}, timeout=200)
    seconds = time.time() - start
    if r.status_code != 200:
        print(photo.name, r.status_code, r.text[:80])
        continue
    d = r.json()
    httpx.delete(f"{base}/api/drafts/{d['id']}")
    # The review screen shows coupons shared out, so a line is scored at its printed price and coupons aren't lines.
    lines = [{"name": x["raw_name"], "cents": x["price_cents"] + x.get("discount_cents", 0), "quantity": x["quantity"],
              "barcode": x["barcode"]} for x in d["lines"]]
    goods = [x for x in want["items"] if not x.get("coupon")]
    score = score_lines(lines, goods)
    right, extra = score["right"], score["got"] - score["right"]
    total_ok = d["total_cents"] == round(want["total"] * 100)
    tally["receipts"] += 1
    tally["lines"] += len(goods)
    tally["right"] += right
    tally["extra"] += extra
    tally["totals"] += total_ok
    tally["added_up"] += bool(d["adds_up"])
    tally["perfect"] += right == len(goods) and not extra and total_ok
    print(f"{photo.name}: {seconds:.0f}s lines {right}/{len(goods)} extra {extra} total {'ok' if total_ok else 'WRONG'} "
          f"adds_up {d['adds_up']} categories {sorted({x['category'] for x in d['lines']})}", flush=True)
print(tally)
