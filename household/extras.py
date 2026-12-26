# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Extras at home (H1–H5): small features a family may switch on, each off on a new home and switched only by an admin
under More → Extras. The app works the same with every one of them off. None needs the internet, so none is an online
extra (household/online.py); the Home Assistant link answers only on the home network, like the rest of Yusri.

Every number here is counted by code. Only the "Use first" ideas ask the AI, and only for words: the items come from
code and a number the data doesn't hold stops the answer.
"""

import hmac
import json
import re
import secrets
from datetime import date, timedelta
from statistics import median

from . import analytics, kids, routines, waste

# key → what it is, in the order the page shows them.
EXTRAS = ["ha", "use_first", "cheapest", "digest", "kids_view"]

USE_FIRST_DAYS = 3  # items expiring within this many days
CHEAPEST_DAYS = 90  # receipts looked at for the usual basket
BASKET_MIN = 2  # bought at least this often in those days to be in the usual basket
HA_READ_EVERY = 60  # seconds: when HA last read is saved at most this often


def _key(name: str) -> str:
    return f"extra_{name}"


def _get(conn, key: str) -> dict:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return json.loads(row[0]) if row else {}


def _put(conn, key: str, value: dict, at: str) -> None:
    conn.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) ON CONFLICT (key) DO UPDATE SET "
                 "value = excluded.value, updated_at = excluded.updated_at", (key, json.dumps(value), at))


def is_on(conn, name: str) -> bool:
    if name not in EXTRAS:
        raise KeyError(name)
    return bool(_get(conn, _key(name)).get("on"))


def state(conn) -> list[dict]:
    out = []
    for name in EXTRAS:
        value = _get(conn, _key(name))
        out.append({"key": name, "on": bool(value.get("on")), "by": value.get("by"), "at": value.get("at")})
    return out


def switch(conn, name: str, on: bool, by: int, at: str) -> None:
    """On or off. Switching the Home Assistant link off forgets its token, so an old one never works again."""
    if name not in EXTRAS:
        raise KeyError(name)
    if on:
        _put(conn, _key(name), {"on": True, "by": by, "at": at}, at)
        if name == "ha" and not _get(conn, "ha_link").get("token"):
            new_token(conn, at)
    else:
        conn.execute("DELETE FROM settings WHERE key = ?", (_key(name),))
        if name == "ha":
            conn.execute("DELETE FROM settings WHERE key = 'ha_link'")


# --- H1: the Home Assistant link. HA reads; Yusri never calls HA and never waits for it.

def new_token(conn, at: str) -> str:
    token = secrets.token_urlsafe(32)
    _put(conn, "ha_link", {"token": token, "made": at, "read": None}, at)
    return token


def link(conn) -> dict:
    return _get(conn, "ha_link")


def token_ok(conn, given: str | None) -> bool:
    token = link(conn).get("token")
    return bool(token and given and hmac.compare_digest(token.encode(), given.encode()))


def mark_read(conn, at: str, now_seconds: float, last_saved: dict) -> None:
    """When HA last read the summary. Saved at most once a minute, so a sensor polling every 30 s writes little."""
    if now_seconds - last_saved.get("t", 0) < HA_READ_EVERY:
        return
    last_saved["t"] = now_seconds
    value = link(conn)
    if value:
        _put(conn, "ha_link", value | {"read": at}, at)


def _bins(conn, day: date) -> dict:
    chosen = {b["key"]: b for b in waste.settings(conn)["bins"] if b.get("on")}
    keys = dict.fromkeys(r["bin"] for r in conn.execute("SELECT bin FROM waste_pickups WHERE removed_at IS NULL AND day = ? ORDER BY id",
                                                         (day.isoformat(),)) if r["bin"] in chosen)
    return {"en": [chosen[k]["name_en"] for k in keys], "de": [chosen[k]["name_de"] for k in keys]}


def expiring(reminders: list[dict], days: int, food_only: bool = False) -> list[dict]:
    """Stock still at home that expires within `days` (or has expired), from the same reminders Home shows."""
    out = [r for r in reminders if r["days_left"] <= days and (not food_only or r["category"] == "food")]
    return sorted(out, key=lambda r: (r["days_left"], r["name"]))


def next_checkup(conn, today: date) -> dict | None:
    """The first child check-up to book or due, across the children."""
    found = []
    for p in conn.execute("SELECT id FROM people WHERE born_on IS NOT NULL AND removed_at IS NULL"):
        child = kids.child_view(conn, p["id"], today)
        for i in (child or {}).get("items", []):
            if i["status"] in ("due", "book"):
                found.append({"child": child["name"], "name_en": i["name_en"], "name_de": i["name_de"], "status": i["status"],
                              "from": i["from"], "until": i["until"]})
    return min(found, key=lambda x: (x["from"] or "", x["child"])) if found else None


def imported_on(conn, first: date, last: date) -> list[dict]:
    rows = conn.execute("SELECT r.title, r.starts_on, r.kind, s.name AS source FROM imported_rows r JOIN import_sources s ON s.id = r.source_id "
                        "WHERE r.removed_at IS NULL AND r.choice <> 'skip' AND r.starts_on BETWEEN ? AND ? ORDER BY r.starts_on, r.id",
                        (first.isoformat(), last.isoformat())).fetchall()
    return [dict(r) for r in rows]


def tasks_today(conn, today: date) -> dict:
    """Open tasks due today, and overdue ones, per person; a task with no person is the whole family's."""
    names = {r["id"]: r["name"] for r in conn.execute("SELECT id, nickname AS name FROM people")}
    out: dict[str, dict] = {}
    for r in conn.execute("SELECT title, due_on, person_id FROM tasks WHERE status = 'open' AND due_on IS NOT NULL AND due_on <= ? "
                          "ORDER BY due_on, id", (today.isoformat(),)):
        who = names.get(r["person_id"], "family")
        entry = out.setdefault(who, {"today": [], "overdue": 0})
        if r["due_on"] == today.isoformat():
            entry["today"].append(r["title"])
        else:
            entry["overdue"] += 1
    return out


def summary(conn, today: date, reminders: list[dict], on_list: int) -> dict:
    """What Home Assistant may read: counted by code, the same counts as Home. No money, no medicine names, no notes."""
    soon = expiring(reminders, USE_FIRST_DAYS)
    tomorrow = today + timedelta(days=1)
    out = {
        "date": today.isoformat(),
        "bins_tonight": _bins(conn, tomorrow),  # collected tomorrow: out tonight
        "bins_tomorrow": _bins(conn, today + timedelta(days=2)),  # collected the day after: out tomorrow evening
        "expiring_3_days": len(soon),
        "expiring_items": [r["name"] for r in soon if r["category"] != "medicine"][:10],
        "tasks_today": tasks_today(conn, today),
        "next_checkup": next_checkup(conn, today),
        "plans_tomorrow": [{"title": r["title"], "source": r["source"], "closed": r["kind"] == "closed"} for r in imported_on(conn, tomorrow, tomorrow)],
        "on_list": on_list,
    }
    out["state"] = len(out["bins_tonight"]["en"])  # the sensor's own value: bins to put out tonight
    if is_on(conn, "digest"):
        out["digest"] = digest(conn, today)
    return out


# --- H2: "Use first" ideas. Code picks the items; the AI writes two dishes; a number not in the data stops it.

USE_FIRST_PROMPT = """You are Yusri, a helper for one family's kitchen. In {language}, suggest exactly two simple dishes that use up the items below,
which expire soon. One short line per dish: its name, then which of the items it uses.
Use only these items and everyday basics (salt, oil, water). No amounts, no numbers, no prices. Never give medical or diet advice. Plain text only.

Items to use first:
{items}"""

NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def use_first_items(reminders: list[dict]) -> list[dict]:
    """Food only: a medicine is never something to cook with."""
    return [{"name": r["name"], "days_left": r["days_left"], "quantity": r["quantity"], "unit": r.get("unit")}
            for r in expiring(reminders, USE_FIRST_DAYS, food_only=True) if r["days_left"] >= 0]


def use_first_ideas(write, items: list[dict], language: str) -> str | None:
    """Two dishes from the AI, or None when it answered nothing or wrote a number the items don't hold."""
    if not items:
        return None
    listed = "\n".join(f"- {i['name']}" for i in items[:8])
    text = (write(USE_FIRST_PROMPT.format(language={"de": "German (say du, never Sie)", "fr": "French", "es": "Spanish", "ar": "Arabic"}.get(language, "English"), items=listed), listed) or "").strip()
    allowed = set(NUMBER.findall(listed))
    if not text or any(n not in allowed for n in NUMBER.findall(text)):
        return None
    return text


# --- H3: the cheapest shop for the usual basket, from the family's own receipts. Code only.

def cheapest(conn, today: date, shown=lambda name: name) -> dict:
    """Per product and shop, the median price per kg, litre or piece over the last 90 days. The usual basket is what was
    bought at least twice. Shops are compared only on the basket products every compared shop has a price for, so no
    shop wins by missing the dear items."""
    first = (today - timedelta(days=CHEAPEST_DAYS)).isoformat()
    rows = conn.execute("SELECT h.product_id, h.product, h.store, h.quantity, h.base_unit, h.cents_per_unit, h.cents_per_base_unit FROM v_price_history h "
                        "JOIN products d ON d.id = h.product_id WHERE h.purchased_on BETWEEN ? AND ? AND h.store IS NOT NULL AND h.store <> '' "
                        "AND d.category NOT IN ('deposit', 'medicine')", (first, today.isoformat())).fetchall()
    bought: dict[int, int] = {}
    prices: dict[int, dict[str, list[int]]] = {}
    unit_of: dict[int, str] = {}
    names: dict[int, str] = {}
    amount: dict[int, list[float]] = {}
    for r in rows:
        pid = r["product_id"]
        bought[pid] = bought.get(pid, 0) + 1
        names[pid] = r["product"]
        unit = r["base_unit"] if r["cents_per_base_unit"] else "piece"
        if unit_of.setdefault(pid, unit) != unit:
            continue  # the same product once by weight and once by piece: keep the first way only
        prices.setdefault(pid, {}).setdefault(r["store"], []).append(r["cents_per_base_unit"] if r["cents_per_base_unit"] else r["cents_per_unit"])
        amount.setdefault(pid, []).append(r["quantity"])
    basket = [pid for pid, n in bought.items() if n >= BASKET_MIN and len(prices.get(pid, {})) >= 1]
    shops: dict[str, set[int]] = {}
    for pid in basket:
        for store in prices[pid]:
            shops.setdefault(store, set()).add(pid)
    # Compare the shops that have at least half of the basket's products with more than one shop.
    shared = [pid for pid in basket if len(prices[pid]) >= 2]
    if not shared:
        return {"days": CHEAPEST_DAYS, "basket": len(basket), "compared": 0, "shops": [], "cheapest": None, "items": []}
    keep = [s for s, have in shops.items() if len(have & set(shared)) * 2 >= len(shared)]
    common = [pid for pid in shared if all(s in prices[pid] for s in keep)] if len(keep) >= 2 else []
    if len(keep) < 2 or not common:
        return {"days": CHEAPEST_DAYS, "basket": len(basket), "compared": 0, "shops": [], "cheapest": None, "items": []}
    totals = {}
    for s in keep:
        totals[s] = round(sum(median(prices[pid][s]) * median(amount[pid]) for pid in common))
    order = sorted(keep, key=lambda s: (totals[s], s))
    best = order[0]
    items = [{"name": shown(names[pid]), "unit": unit_of[pid], "prices": {s: round(median(prices[pid][s])) for s in order}} for pid in common]
    return {"days": CHEAPEST_DAYS, "basket": len(basket), "compared": len(common),
            "shops": [{"store": s, "cents": totals[s], "more_cents": totals[s] - totals[best]} for s in order],
            "cheapest": best, "items": sorted(items, key=lambda i: i["name"].lower())}


# --- H4: the Sunday family digest. Every number from code.

def week_of(today: date) -> tuple[date, date]:
    first = routines.monday_of(today)
    return first, first + timedelta(days=6)


def digest(conn, today: date) -> dict:
    """This week so far (Monday to today) and the coming seven days."""
    first, _ = week_of(today)
    kept = planned = 0
    for r in conn.execute("SELECT * FROM routines WHERE removed_at IS NULL").fetchall():
        p = routines.between(conn, r, first, today, today)
        kept += p["done"]
        planned += p["planned_so_far"]
    coming_first, coming_last = today + timedelta(days=1), today + timedelta(days=7)
    bins = []
    names = {b["key"]: b for b in waste.settings(conn)["bins"]}
    for r in conn.execute("SELECT day, bin FROM waste_pickups WHERE removed_at IS NULL AND day BETWEEN ? AND ? ORDER BY day, id",
                          (coming_first.isoformat(), coming_last.isoformat())):
        b = names.get(r["bin"])
        if b:
            bins.append({"day": r["day"], "name_en": b["name_en"], "name_de": b["name_de"], "color": b.get("color")})
    checkups = []
    for p in conn.execute("SELECT id FROM people WHERE born_on IS NOT NULL AND removed_at IS NULL"):
        child = kids.child_view(conn, p["id"], today)
        nxt = [i for i in (child or {}).get("items", []) if i["status"] in ("due", "book", "later")]
        if nxt:
            i = min(nxt, key=lambda x: x["from"] or "")
            checkups.append({"child": child["name"], "name_en": i["name_en"], "name_de": i["name_de"], "status": i["status"], "from": i["from"]})
    return {"first": first.isoformat(), "last": today.isoformat(),
            "spent_cents": round(analytics.total(conn, "spent", first, today) or 0),
            "receipts": round(analytics.total(conn, "receipts", first, today) or 0),
            "waste_cents": analytics.waste_cents(conn, first, today),
            "routines_done": kept, "routines_planned": planned,
            "checkups": checkups, "bins": bins,
            "plans": [{"title": r["title"], "starts_on": r["starts_on"], "source": r["source"], "closed": r["kind"] == "closed"}
                      for r in imported_on(conn, coming_first, coming_last)]}


# --- H5: the kids' view. Their routines as stickers with a streak; nothing about money or medicine.

def stickers(conn, routine_rows, today: date, days: int = 7) -> list[dict]:
    out = []
    for r in routine_rows:
        if not routines.is_due(r, today):
            continue
        ticks = routines.ticked(conn, r["id"])
        total = len(routines.slots_of(r))
        week = []
        day = today
        while len(week) < days and day >= date.fromisoformat(r["starts_on"]):
            if routines.is_due(r, day):
                week.append({"day": day.isoformat(), "done": routines.done_on(r, ticks, day) == total})
            day -= timedelta(days=1)
        out.append(dict(r) | routines.day_view(conn, r, today) | {"streak": routines.streak(r, ticks, today), "stickers": list(reversed(week))})
    return out
