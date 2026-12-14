# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What stands out (ML7): checks in code, with no AI, over the family's own purchases and stock.

1. A price jump: a product's latest price at a shop against its earlier prices there, by a robust z-score (median and
   the median absolute deviation), with at least 5 earlier prices and a change of at least 10%.
2. A likely duplicate receipt: same shop, same total, at most a day apart, from another photo.
3. A shelf life learned from past best-before dates per product (at least 3), to prefill the expiry date.
4. A product often thrown away: at least 2 times and 30% of what was bought in half a year, with "buy a smaller pack?".

Each finding carries its numbers and a key, so the page words it, and a person can dismiss it with ✕. A finding is
new for 14 days after what caused it.
"""

import statistics
from datetime import date, timedelta

MIN_PRICES, Z, JUMP = 5, 3.5, 0.10
MIN_SHELF = 3
THROWN_DAYS, THROWN_TIMES, THROWN_SHARE = 180, 2, 0.30
NEW_DAYS = 14


def robust_z(value: float, earlier: list[float]) -> tuple[float, float]:
    """How unusual a value is against earlier ones, and their median. The spread is the median absolute deviation,
    scaled to match a standard deviation, and never under 2% of the median, so identical earlier prices still allow
    a real change to show and a cent's rounding doesn't."""
    middle = statistics.median(earlier)
    mad = statistics.median(abs(x - middle) for x in earlier)
    spread = max(1.4826 * mad, 0.02 * middle, 1)
    return (value - middle) / spread, middle


def price_jumps(conn, today: date) -> list[dict]:
    rows = conn.execute(
        "SELECT p.id, p.product_id, d.name AS product, r.store, r.purchased_on, (p.price_cents + p.discount_cents) / p.quantity AS each "
        "FROM purchases p JOIN receipts r ON r.id = p.receipt_id JOIN products d ON d.id = p.product_id "
        "WHERE r.voided_at IS NULL AND r.store IS NOT NULL AND r.purchased_on IS NOT NULL AND p.price_cents > 0 "
        "ORDER BY p.product_id, lower(r.store), r.purchased_on, p.id").fetchall()
    groups: dict[tuple, list] = {}
    for r in rows:
        groups.setdefault((r["product_id"], r["store"].casefold()), []).append(r)
    out = []
    for history in groups.values():
        last, earlier = history[-1], [x["each"] for x in history[:-1]]
        if len(earlier) < MIN_PRICES or last["purchased_on"] < (today - timedelta(days=60)).isoformat():
            continue
        z, usual = robust_z(last["each"], earlier)
        if abs(z) >= Z and abs(last["each"] - usual) / usual >= JUMP:
            out.append({"kind": "price", "key": f"price:{last['id']}", "on": last["purchased_on"], "product_id": last["product_id"],
                        "product": last["product"], "store": last["store"], "cents": round(last["each"]), "usual_cents": round(usual),
                        "percent": round((last["each"] - usual) / usual * 100), "earlier": len(earlier)})
    return out


def duplicates(conn, today: date) -> list[dict]:
    rows = conn.execute(
        "SELECT r.id, r.store, r.purchased_on, r.total_cents, r.replaces, r.replaced_by, substr(r.created_at, 1, 10) AS added, "
        "(SELECT e.photo_sha256 FROM extractions e WHERE e.receipt_id = r.id ORDER BY e.id LIMIT 1) AS photo "
        "FROM receipts r WHERE r.voided_at IS NULL AND r.store IS NOT NULL AND r.purchased_on IS NOT NULL AND r.total_cents IS NOT NULL "
        "ORDER BY r.id").fetchall()
    out = []
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if (a["store"].casefold() != b["store"].casefold() or a["total_cents"] != b["total_cents"]
                    or abs((date.fromisoformat(a["purchased_on"]) - date.fromisoformat(b["purchased_on"])).days) > 1
                    or (a["photo"] and a["photo"] == b["photo"]) or b["replaces"] == a["id"]):
                continue  # a different shop, total or day, the very same photo, or a corrected receipt
            out.append({"kind": "duplicate", "key": f"duplicate:{a['id']}:{b['id']}", "on": b["added"], "store": b["store"],
                        "cents": b["total_cents"], "first_id": a["id"], "second_id": b["id"],
                        "first_on": a["purchased_on"], "second_on": b["purchased_on"]})
    return out


def shelf_life(conn) -> dict[int, dict]:
    """Per product, how many days from buying to best-before it usually has: the median of at least 3 earlier ones."""
    days: dict[int, list[int]] = {}
    for r in conn.execute(
            "SELECT p.product_id, r.purchased_on AS bought, p.expires_on FROM purchases p JOIN receipts r ON r.id = p.receipt_id "
            "WHERE r.voided_at IS NULL AND p.expires_on IS NOT NULL AND r.purchased_on IS NOT NULL "
            "UNION ALL SELECT a.product_id, substr(a.at, 1, 10), a.expires_on FROM additions a "
            "WHERE a.expires_on IS NOT NULL AND a.id NOT IN (SELECT addition_id FROM additions_voided)"):
        try:
            span = (date.fromisoformat(r["expires_on"]) - date.fromisoformat(r["bought"])).days
        except ValueError:
            continue
        if 0 < span <= 3650:
            days.setdefault(r["product_id"], []).append(span)
    names = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM products")}
    return {pid: {"product_id": pid, "product": names.get(pid), "days": round(statistics.median(spans)), "from": len(spans)}
            for pid, spans in days.items() if len(spans) >= MIN_SHELF}


def prefill_expiry(conn, draft: dict, today: date | None = None) -> dict:
    """A known product with no best-before date gets the one its earlier packs usually had, counted from the receipt's
    date, marked `expiry_guess` so the review says where it came from. A person still checks the pack."""
    lives = {v["product"].casefold(): v for v in shelf_life(conn).values() if v["product"]}
    try:
        bought = date.fromisoformat(str(draft.get("date") or ""))
    except ValueError:
        bought = today or date.today()
    for line in draft.get("lines", []):
        life = lives.get(str(line.get("name") or "").casefold())
        if line.get("known") and life and not line.get("expires_on") and line.get("price_cents", 0) > 0:
            line["expires_on"] = (bought + timedelta(days=life["days"])).isoformat()
            line["expiry_guess"] = {"days": life["days"], "from": life["from"]}
    return draft


def often_thrown(conn, today: date) -> list[dict]:
    since = (today - timedelta(days=THROWN_DAYS)).isoformat()
    out = []
    for r in conn.execute(
            "SELECT e.product_id, d.name AS product, d.unit, "
            "SUM(CASE WHEN e.reason = 'bought' THEN e.change ELSE 0 END) AS bought, "
            "-SUM(CASE WHEN e.reason = 'thrown' THEN e.change ELSE 0 END) AS thrown, "
            "SUM(e.reason = 'thrown') AS times, MAX(CASE WHEN e.reason = 'thrown' THEN substr(e.at, 1, 10) END) AS last "
            "FROM stock_events e JOIN products d ON d.id = e.product_id WHERE e.at >= ? GROUP BY e.product_id", (since,)):
        if r["times"] >= THROWN_TIMES and r["bought"] > 0 and r["thrown"] / r["bought"] >= THROWN_SHARE:
            out.append({"kind": "thrown", "key": f"thrown:{r['product_id']}:{r['last'][:7]}", "on": r["last"], "product_id": r["product_id"],
                        "product": r["product"], "unit": r["unit"], "thrown": round(r["thrown"], 2), "bought": round(r["bought"], 2),
                        "times": r["times"], "percent": round(r["thrown"] / r["bought"] * 100), "days": THROWN_DAYS})
    return out


def findings(conn, today: date | None = None) -> dict:
    """Everything that stands out and isn't dismissed, newest first, and how many are new."""
    today = today or date.today()
    gone = {r[0] for r in conn.execute("SELECT key FROM insights_dismissed")}
    found = [f for f in price_jumps(conn, today) + duplicates(conn, today) + often_thrown(conn, today) if f["key"] not in gone]
    fresh = (today - timedelta(days=NEW_DAYS)).isoformat()
    for f in found:
        f["new"] = f["on"] >= fresh
    found.sort(key=lambda f: f["on"], reverse=True)
    return {"items": found, "new": sum(f["new"] for f in found)}
