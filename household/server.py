# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The web server: every device on the home network gets the same app, with full access."""

import contextvars
import hashlib
import json
import os
import logging
import mimetypes
import pathlib
import re
import secrets
import socket
import sqlite3
import statistics
import threading
import time
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from typing import Annotated
from urllib.parse import urlparse

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from . import calendar as cal
from . import backups, db, deposit, hosts, market, names, routine_icons, routines
from .details import COUNTRIES, LANGS, OTHER_COUNTRY, home_currency, home_exponent, home_languages, language_is_fixed, local_language, other_slot, slot, slot_language, slot_languages  # noqa: F401
from . import models as fitting
from . import moving, online, packs, pin, place, secure, training, worded
from .learn import matcher
from .models import Models, hardware
from .receipts import CATEGORIES, Reader, ReaderError

MAX_UPLOAD = 25 * 1024 * 1024
MAX_BACKUP = 4 * 1024 ** 3  # a backup with market data can be hundreds of MB
MAX_MARKET_FILE = 300 * 1024 * 1024  # a whole country's product list is tens of MB
MAX_BODY = MAX_MARKET_FILE + 16 * 1024 * 1024  # the largest upload but a restore; anything bigger is refused unread
NAMES_AT_ONCE = 15
WEB = pathlib.Path(__file__).parent / "web"
mimetypes.add_type("application/manifest+json", ".webmanifest")  # the installable app (P3)
from .schemas import AdditionIn, ConfirmIn, Item, StockEdit


job_ticket: contextvars.ContextVar[str | None] = contextvars.ContextVar("job_ticket", default=None)
job_owner: contextvars.ContextVar[tuple | None] = contextvars.ContextVar("job_owner", default=None)


def own_address() -> str:
    """This computer's address on the home network. The UDP socket sends nothing. In a container that would be the
    container's own address, so Docker sets HOUSEHOLD_ADDRESS to the host's."""
    if os.environ.get("HOUSEHOLD_ADDRESS"):
        return os.environ["HOUSEHOLD_ADDRESS"].strip()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def already_saved(conn, photo_hash: str, draft: dict) -> int | None:
    """The receipt this looks like a repeat of: the very same photo, or the same store, date and total."""
    row = conn.execute("SELECT e.receipt_id FROM extractions e JOIN receipts r ON r.id = e.receipt_id "
                       "WHERE e.photo_sha256 = ? AND e.status = 'confirmed' AND r.voided_at IS NULL LIMIT 1",
                       (photo_hash,)).fetchone()
    if row:
        return row["receipt_id"]
    if draft["store"] and draft["date"] and draft["total_cents"] is not None:
        row = conn.execute("SELECT id FROM receipts WHERE store = ? COLLATE NOCASE AND purchased_on = ? AND total_cents = ? AND voided_at IS NULL",
                           (draft["store"], draft["date"], draft["total_cents"])).fetchone()
        if row:
            return row["id"]
    return None


def compare(found: list[dict], kept: list) -> dict:
    """How far the people changed the model's lines: this is the running measure of its accuracy."""
    left = {}
    for line in found:
        left.setdefault(line["raw_name"], []).append(line)
    unchanged = edited = added = 0
    for line in kept:
        match = left.get(line.read_as or line.raw_name) or []  # a corrected printed text is still the line the AI read
        if not match:
            added += 1
            continue
        was = match.pop()
        same = was["price_cents"] == line.price_cents and was["quantity"] == line.quantity and not line.read_as
        unchanged += same
        edited += not same
    return {"lines_unchanged": unchanged, "lines_edited": edited, "lines_added": added,
            "lines_removed": sum(len(v) for v in left.values())}


def known_names(conn, draft: dict) -> dict:
    """Fill in what we've learned about each receipt name (HH-REC-06)."""
    for line in draft["lines"]:
        row = conn.execute("SELECT p.id, p.name, p.category, p.unit, p.brand, p.barcode, p.pack_amount, p.pack_unit FROM aliases a "
                           "JOIN products p ON p.id = a.product_id WHERE a.raw_name = ?", (line["raw_name"],)).fetchone()
        if not row and line["barcode"]:  # a known barcode names the product better than a shortened receipt line
            row = product_by_barcode(conn, line["barcode"])
        if row:
            line |= {"name": row["name"], "category": row["category"], "unit": line["unit"] or row["unit"],
                     "brand": row["brand"] or line["brand"], "barcode": line["barcode"] or row["barcode"], "known": True}
            # Counted in packs last time and nothing printed now: the size a person once put right is filled in (FN-20).
            if not line["unit"] and not line.get("pack_amount") and row["category"] != deposit.CATEGORY:
                line |= packs.shown(conn, row)
    return draft


def base_amount(quantity: float, amount: float | None, unit: str | None) -> tuple[float, str] | None:
    """A pack on one scale: kilos, litres or pieces."""
    if not amount or not unit:
        return None
    factor, base = {"g": (0.001, "kg"), "kg": (1, "kg"), "ml": (0.001, "l"), "cl": (0.01, "l"), "l": (1, "l"),
                    "piece": (1, "piece")}[unit]
    return quantity * amount * factor, base


def estimate_price(conn, product_id: int | None, name: str, category: str, quantity: float,
                   pack_amount: float | None, pack_unit: str | None) -> tuple[int | None, str | None, int]:
    """A labelled estimate for an item with no receipt, from what this family has paid before. It never
    becomes a real price. The same product is best; otherwise products sharing a word in the same category."""
    if product_id:
        last = conn.execute("SELECT p.price_cents, p.quantity FROM purchases p JOIN receipts r ON r.id = p.receipt_id "
                            "WHERE p.product_id = ? AND p.price_cents > 0 AND r.voided_at IS NULL ORDER BY r.purchased_on DESC, p.id DESC LIMIT 1",
                            (product_id,)).fetchone()
        if last:
            return round(last["price_cents"] / last["quantity"] * quantity), "same_product", 1
    words = {w for w in re.findall(r"\w+", name.casefold()) if len(w) >= 4}
    rows = conn.execute("SELECT product, cents_per_unit, base_unit, cents_per_base_unit FROM v_price_history "
                        "JOIN products d ON d.id = product_id WHERE d.category = ?", (category,)).fetchall()
    similar = [r for r in rows if words & set(re.findall(r"\w+", r["product"].casefold()))]
    wanted = base_amount(quantity, pack_amount, pack_unit)
    if wanted:
        prices = [r["cents_per_base_unit"] for r in similar if r["base_unit"] == wanted[1] and r["cents_per_base_unit"]]
        if len(prices) >= 2:
            return round(statistics.median(prices) * wanted[0]), "similar_products", len(prices)
    prices = [r["cents_per_unit"] for r in similar]
    if len(prices) >= 2:
        return round(statistics.median(prices) * quantity), "similar_products", len(prices)
    return None, None, 0


def product_by_barcode(conn, barcode: str | None):
    """The product with this barcode. A product keeps one barcode, so the same milk from another shop is found by
    the latest receipt line or addition that was saved with it."""
    if not barcode:
        return None
    return conn.execute("SELECT * FROM products WHERE barcode = ?", (barcode,)).fetchone() or conn.execute(
        "SELECT d.* FROM (SELECT p.product_id, r.purchased_on || 'T' AS at FROM purchases p JOIN receipts r ON r.id = p.receipt_id "
        "WHERE p.barcode = ? AND r.voided_at IS NULL UNION ALL SELECT a.product_id, a.at FROM additions a WHERE a.barcode = ? "
        "AND a.id NOT IN (SELECT addition_id FROM additions_voided)) u JOIN products d ON d.id = u.product_id "
        "ORDER BY u.at DESC LIMIT 1", (barcode, barcode)).fetchone()


def find_product(conn, barcode: str | None, name: str | None):
    """A barcode identifies a product better than a name does, and a name counts in either language."""
    row = product_by_barcode(conn, barcode)
    for spelling in names.spellings(conn, name):
        row = row or conn.execute("SELECT * FROM products WHERE name = ?", (spelling,)).fetchone()
    return row


def home_country(conn) -> str:
    """The home's country. Until someone chooses one, a home reads receipts as it always did: a € home as German
    receipts (Germany), any other currency as another country."""
    row = conn.execute("SELECT value FROM settings WHERE key = 'country'").fetchone()
    if row and (row["value"] in COUNTRIES or row["value"] == OTHER_COUNTRY):
        return row["value"]
    return "DE" if home_currency(conn) == "EUR" else OTHER_COUNTRY


def receipt_country(conn) -> dict:
    """What the reader needs to know about the home's receipts: their language (None: as printed) and date order."""
    code, exponent = home_country(conn), home_exponent(conn)
    if code not in COUNTRIES:
        return {"code": code, "language": None, "day_first": False, "exponent": exponent}
    return {"code": code, "language": COUNTRIES[code][1], "day_first": COUNTRIES[code][2], "exponent": exponent}


def week_start(conn) -> int:
    """The family's first day of the week for the calendar: 0 Sunday, 1 Monday (the default) … 6 Saturday."""
    row = conn.execute("SELECT value FROM settings WHERE key = 'week_start'").fetchone()
    return int(row["value"]) if row else 1


def currency_is_fixed(conn) -> bool:
    """Once money is stored, a new currency would relabel old amounts as something they never were."""
    return bool(conn.execute("SELECT EXISTS (SELECT 1 FROM receipts) OR EXISTS (SELECT 1 FROM additions "
                             "WHERE price_cents IS NOT NULL OR estimated_cents IS NOT NULL) "
                             "OR EXISTS (SELECT 1 FROM contract_prices) OR EXISTS (SELECT 1 FROM market_prices)").fetchone()[0])


def custom_categories(conn) -> list[str]:
    return [r["name"] for r in conn.execute("SELECT name FROM categories ORDER BY name COLLATE NOCASE")]


def settle_category(conn, item: Item, at: str) -> None:
    """A new name joins the list. "garden" and "Garden" are one category, spelled as it was first typed."""
    if item.category not in CATEGORIES and item.category != deposit.CATEGORY:
        # Both sides start as the typed word, so it reads as typed until the AI or a person translates it (categories.py).
        conn.execute("INSERT INTO categories (name, en, de, created_at) VALUES (?, ?, ?, ?) ON CONFLICT (name) DO NOTHING",
                     (item.category, item.category, item.category, at))
        item.category = conn.execute("SELECT name FROM categories WHERE name = ?", (item.category,)).fetchone()["name"]


def product_id_for(conn, item: Item, at: str) -> int:
    settle_category(conn, item, at)
    row = find_product(conn, item.barcode, item.name)
    pid = row["id"] if row else conn.execute("INSERT INTO products (name, category, unit, created_at) VALUES (?, ?, ?, ?)",
                                             (item.name, item.category, item.unit, at)).lastrowid
    conn.execute("UPDATE products SET category = ?, unit = COALESCE(?, unit), brand = COALESCE(?, brand), "
                 "barcode = COALESCE(?, barcode) WHERE id = ?", (item.category, item.unit, item.brand, item.barcode, pid))
    return pid


def lots_left(conn, product_id: int) -> list[dict]:
    """What's still on the shelf, oldest expiry first: use is taken from the earliest lot."""
    # A replaced receipt's stock and the events reversing it cancel out, so neither counts as a lot or as use.
    rows = conn.execute("SELECT * FROM (SELECT e.id, e.change, e.at, CASE WHEN d.event_id IS NULL THEN COALESCE(p.expires_on, a.expires_on) "
                        "ELSE d.expires_on END AS expires_on FROM stock_events e "
                        "LEFT JOIN purchases p ON p.id = e.purchase_id LEFT JOIN receipts r ON r.id = p.receipt_id "
                        "LEFT JOIN additions a ON a.id = e.addition_id LEFT JOIN lot_dates d ON d.event_id = e.id "
                        "WHERE e.product_id = ? AND e.change > 0 AND r.voided_at IS NULL "
                        "AND (e.addition_id IS NULL OR e.addition_id NOT IN (SELECT addition_id FROM additions_voided))) "
                        "ORDER BY expires_on IS NULL, expires_on, at", (product_id,)).fetchall()
    gone = -conn.execute("SELECT COALESCE(SUM(change), 0) FROM stock_events WHERE product_id = ? AND change < 0 "
                         "AND NOT (reason = 'corrected' AND (purchase_id IS NOT NULL OR addition_id IS NOT NULL))", (product_id,)).fetchone()[0]
    lots = []
    for row in rows:
        taken = min(gone, row["change"])
        gone -= taken
        if row["change"] > taken:
            lots.append({"event_id": row["id"], "quantity": row["change"] - taken, "expires_on": row["expires_on"], "bought_on": row["at"][:10]})
    return lots


DEFAULT_WARNING_DAYS = {"food": 3, "drinks": 7, "household": 30, "medicine": 30, "hygiene": 30, "other": 7}


def warning_days(conn) -> dict:
    row = conn.execute("SELECT value FROM settings WHERE key = 'warning_days'").fetchone()
    custom = {name: 7 for name in custom_categories(conn)}
    return DEFAULT_WARNING_DAYS | custom | (json.loads(row["value"]) if row else {})


def due_reminders(conn, today: date) -> list[dict]:
    """Worked out fresh from stock each time, in code, so it needs no AI and stops by itself once
    an item is used up or thrown away. Anything expiring and not yet consumed is included."""
    days = warning_days(conn)
    products = conn.execute("SELECT d.id, d.name, d.category, d.unit FROM products d JOIN stock_events e ON e.product_id = d.id "
                            "GROUP BY d.id HAVING SUM(e.change) > 0").fetchall()
    out = []
    for product in products:
        lots: dict[str, float] = {}
        for lot in lots_left(conn, product["id"]):
            if lot["expires_on"]:
                lots[lot["expires_on"]] = lots.get(lot["expires_on"], 0) + lot["quantity"]
        for expires_on, quantity in lots.items():
            left = (date.fromisoformat(expires_on) - today).days
            if left > days[product["category"]]:
                continue
            last = conn.execute("SELECT action, until FROM reminder_actions WHERE product_id = ? AND expires_on = ? "
                                "ORDER BY id DESC LIMIT 1", (product["id"], expires_on)).fetchone()
            # A dismissed reminder comes back once it has expired: that's a new reason to look.
            if last and last["action"] == "dismissed" and left >= 0:
                continue
            if last and last["action"] == "dismissed" and last["until"] == "expired":
                continue
            if last and last["action"] == "snoozed" and last["until"] > today.isoformat():
                continue
            out.append({"product_id": product["id"], "name": product["name"], "category": product["category"],
                        "unit": product["unit"], "quantity": quantity, "expires_on": expires_on, "days_left": left})
    return sorted(out, key=lambda r: r["days_left"])


def agenda(conn, first: date, last: date, person_id: int | None = None, subject_id: int | None = None) -> dict:
    """Everything on between two dates, as `person_id` sees it (db.scope), narrowed to `subject_id` if a page
    filtered by name. For everyone only when nobody is signed in."""
    who, extra = db.scope(conn, person_id, subject_id)
    days: dict[str, dict] = {(first + timedelta(days=n)).isoformat(): {"date": (first + timedelta(days=n)).isoformat(), "events": [], "tasks": []}
                             for n in range((last - first).days + 1)}
    for row in conn.execute(f"SELECT * FROM events WHERE removed_at IS NULL AND starts_on <= ?{who}", (last.isoformat(), *extra)):
        until = date.fromisoformat(row["until"]) if row["until"] else None
        for when in cal.occurrences(date.fromisoformat(row["starts_on"]), row["repeat"], until, first, last):
            days[when.isoformat()]["events"].append(dict(row))
    for row in conn.execute(f"SELECT * FROM tasks WHERE status = 'open' AND due_on BETWEEN ? AND ?{who}", (first.isoformat(), last.isoformat(), *extra)):
        days[row["due_on"]]["tasks"].append(dict(row))
    # A repeating task is one row that moves on when ticked. Its later dates show too, marked `later`, so next week's
    # is seen; only the current one (due_on) can be ticked. None on or before today: ticking skips those anyway.
    after = max(first, date.today() + timedelta(days=1))
    for row in conn.execute(f"SELECT * FROM tasks WHERE status = 'open' AND repeat != 'none' AND due_on IS NOT NULL AND due_on < ?{who}",
                            (last.isoformat(), *extra)):
        due = date.fromisoformat(row["due_on"])
        for when in cal.occurrences(due, row["repeat"], None, max(after, due + timedelta(days=1)), last):
            days[when.isoformat()]["tasks"].append(dict(row) | {"later": when.isoformat()})
    # What was ticked done, on the day it was due (an undated task: the day it was ticked), so a tick by mistake can be
    # seen and taken back (the last one only).
    for day in days.values():
        day["tasks"].sort(key=lambda task: (task.get("start_time") is None, task.get("start_time") or "", task["id"]))
        day["done"] = []
    latest = {r[0]: r[1] for r in conn.execute("SELECT task_id, MAX(id) FROM task_completions WHERE id NOT IN "
                                               "(SELECT completion_id FROM task_undos) GROUP BY task_id")}
    for row in conn.execute(f"SELECT c.id AS completion_id, c.at, c.due_on AS done_due, c.person_id AS done_by, t.id, t.title, t.person_id, t.for_ids, "
                            f"t.priority, t.repeat, t.note FROM task_completions c JOIN tasks t ON t.id = c.task_id "
                            f"WHERE (c.due_on BETWEEN ? AND ? OR (c.due_on IS NULL AND c.at >= ?)) AND t.status != 'removed' AND c.id NOT IN (SELECT completion_id FROM task_undos)"
                            f"{who.replace('person_id', 't.person_id').replace('for_ids', 't.for_ids')} ORDER BY c.id",
                            (first.isoformat(), last.isoformat(), (first - timedelta(days=1)).isoformat(), *extra)):
        on = row["done_due"] or datetime.fromisoformat(row["at"]).astimezone().date().isoformat()
        if on in days:
            days[on]["done"].append(dict(row) | {"can_undo": latest.get(row["id"]) == row["completion_id"]})
    for day in days.values():
        day["events"].sort(key=lambda e: (e["start_time"] is not None, e["start_time"] or ""))
    overdue = [dict(r) for r in conn.execute(f"SELECT * FROM tasks WHERE status = 'open' AND due_on < ?{who} ORDER BY due_on",
                                             (date.today().isoformat(), *extra))]
    undated = [dict(r) for r in conn.execute(f"SELECT * FROM tasks WHERE status = 'open' AND due_on IS NULL{who} ORDER BY id", extra)]
    reader = (pin.signed_in.get() or {}).get("language")  # Yusri's own reminders in the reader's language
    worded.in_language(conn, [t for d in days.values() for t in d["tasks"]] + overdue + undated, reader)
    return {"days": list(days.values()), "overdue": overdue, "undated": undated}


FIND_LIMIT = 50


def find_entries(conn, q: str, person_id: int | None, today: date, subject_id: int | None = None) -> dict:
    """Events and tasks whose title, place, note or person (or one of its several people) holds every typed word, from
    all time. A repeating event is dated by its next time, or its last one if it has ended. A task ticked done is found
    too, under earlier, on the day of its last tick (marked done), so "when did we last…?" has an answer.
    A family member's name also finds what is for the whole family, nobody named (PLAN-D6): it is theirs too. When there
    is more than fits, those give way first, so a person's own entries are never pushed out by them."""
    words = q.casefold().split()
    if not words or len("".join(words)) < 2:
        return {"upcoming": [], "past": [], "undated": []}
    who, extra = db.scope(conn, person_id, subject_id)
    names = {r["id"]: r["name"] for r in conn.execute("SELECT id, nickname AS name FROM people")}
    called = {w for r in conn.execute("SELECT nickname FROM people WHERE removed_at IS NULL") for w in r["nickname"].casefold().split()}
    other_words = [w for w in words if w not in called]  # a whole name, not a part of one or any other word
    def hits(row, *fields) -> dict | None:
        """None, or how it was found: `shared` when only the whole family is meant, not the person typed."""
        # Who it is for: one person, or each of several (`for_ids`, PLAN-D6), so a name finds every entry naming them.
        named = [row["person_id"], *(int(x) for x in (row["for_ids"] or "").split(",") if x.strip().isdigit())]
        text = " ".join(str(row[f]) for f in fields if row[f]) + " " + " ".join(names.get(pid, "") for pid in named)
        if all(w in text.casefold() for w in words):
            return {"shared": False}
        return {"shared": True} if named == [None] and all(w in text.casefold() for w in other_words) else None
    def fits(found: list[dict]) -> list[dict]:
        keep = {id(x) for x in sorted(found, key=lambda x: x["shared"])[:FIND_LIMIT]}  # stable: soonest first within both
        return [{k: v for k, v in x.items() if k != "shared"} for x in found if id(x) in keep]
    upcoming, past, undated = [], [], []
    for row in conn.execute(f"SELECT * FROM events WHERE removed_at IS NULL{who}", extra):
        if not (hit := hits(row, "title", "location", "note")):
            continue
        start, until = date.fromisoformat(row["starts_on"]), date.fromisoformat(row["until"]) if row["until"] else None
        nxt = ([start] if start >= today else []) if row["repeat"] == "none" else cal.occurrences(start, row["repeat"], until, today, today + timedelta(days=400))
        if nxt:
            upcoming.append(dict(row) | hit | {"on": nxt[0].isoformat()})
        else:
            before = cal.occurrences(start, row["repeat"], until, min(start, today - timedelta(days=400)), today - timedelta(days=1))
            past.append(dict(row) | hit | {"on": (before[-1] if before else start).isoformat()})
    for row in conn.execute(f"SELECT * FROM tasks WHERE status = 'open'{who}", extra):
        if hit := hits(row, "title", "note"):
            (undated if not row["due_on"] else upcoming if row["due_on"] >= today.isoformat() else past).append(dict(row) | hit | {"on": row["due_on"]})
    seen = set()
    for row in conn.execute(f"SELECT c.at, c.due_on AS done_due, c.person_id AS done_by, t.id, t.title, t.note, t.person_id, t.for_ids, t.repeat "
                            f"FROM task_completions c JOIN tasks t ON t.id = c.task_id WHERE t.status != 'removed' "
                            f"AND c.id NOT IN (SELECT completion_id FROM task_undos)"
                            f"{who.replace('person_id', 't.person_id').replace('for_ids', 't.for_ids')} ORDER BY c.id DESC", extra):
        if row["id"] in seen or not (hit := hits(row, "title", "note")):
            continue
        seen.add(row["id"])  # its last tick only; that one can still be taken back
        on = row["done_due"] or datetime.fromisoformat(row["at"]).astimezone().date().isoformat()
        past.append(dict(row) | hit | {"on": on, "done": True, "can_undo": True})
    worded.in_language(conn, [x for x in upcoming + past + undated if "due_on" in x], (pin.signed_in.get() or {}).get("language"))
    upcoming.sort(key=lambda x: (x["on"], x.get("start_time") or ""))
    past.sort(key=lambda x: (x["on"], x.get("start_time") or ""), reverse=True)
    return {"upcoming": fits(upcoming), "past": fits(past), "undated": fits(undated)}


def save_receipt(conn, body: ConfirmIn, at: str, replaces: int | None = None, row_uuid: str | None = None) -> int:
    """A receipt, a purchase per line and a stock event per stocked line. Runs inside the caller's transaction.
    `row_uuid` is a phone's own name for a receipt it read itself (FN-07): written with the row, so its sync line is
    an ordinary insert (migration 67's trigger) and the same receipt sent twice is found again."""
    rid = conn.execute("INSERT INTO receipts (store, branch, currency, purchased_on, total_cents, lines_cents, person_id, created_at, "
                       "replaces, uuid, changed_at, changed_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (body.store, body.branch, home_currency(conn), body.date, body.total_cents,
                        sum(x.price_cents for x in body.lines), body.person_id, at, replaces,
                        row_uuid, at if row_uuid else None, "server" if row_uuid else None)).lastrowid
    printed = receipt_country(conn)["language"] or home_languages(conn)[0]  # another country: the boxes follow the main language
    for line in body.lines:
        pid = product_id_for(conn, line, at)
        if line.other_name and line.other_name.strip() and printed in LANGS:
            # Both names as the person left them on the check screen (Hadi, 10 Dec 2026): the receipt's language in
            # Product, the other in the box beside it. Kept as written, so nothing goes to the AI afterwards.
            stored = conn.execute("SELECT name FROM products WHERE id = ?", (pid,)).fetchone()["name"]
            if names.rows_for(conn, stored) or stored.casefold() == line.name.casefold():
                try:
                    set_other_name(conn, stored, line.other_name.strip(), printed, other_language(conn, printed), at)
                except names.NameTaken:
                    pass  # another product goes by that name: the receipt is saved, this translation stays as it was
        for printed_as in dict.fromkeys(filter(None, (line.raw_name, line.read_as))):  # the misreading too, so it still matches
            conn.execute("INSERT INTO aliases (raw_name, product_id) VALUES (?, ?) "
                         "ON CONFLICT (raw_name) DO UPDATE SET product_id = excluded.product_id", (printed_as, pid))
        bought = conn.execute(
            "INSERT INTO purchases (receipt_id, product_id, raw_name, category, quantity, unit, price_cents, produced_on, "
            "expires_on, note, brand, barcode, pack_amount, pack_unit, price_terms, discount_cents) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (rid, pid, line.raw_name, line.category, line.quantity, line.unit, line.price_cents, line.produced_on,
             line.expires_on, line.note, line.brand, line.barcode, line.pack_amount, line.pack_unit, line.price_terms, line.discount_cents)).lastrowid
        if line.in_stock and line.price_cents >= 0 and line.category != deposit.CATEGORY:
            conn.execute("INSERT INTO stock_events (product_id, purchase_id, change, reason, person_id, at) "
                         "VALUES (?, ?, ?, 'bought', ?, ?)", (pid, bought, line.quantity, body.person_id, at))
            # What's on the receipt has been bought, so it leaves the shopping list.
            conn.execute("UPDATE shopping_items SET status = 'bought', receipt_id = ?, closed_at = ? "
                         "WHERE product_id = ? AND status IN ('open', 'ticked')", (rid, at, pid))
    return rid


def void_receipt(conn, rid: int, reason: str, person_id: int | None, at: str, replaced_by: int | None = None) -> None:
    """Take a receipt out of everything: reverse its stock with new events and mark it. Its rows stay."""
    for event in conn.execute("SELECT e.product_id, e.purchase_id, e.change FROM stock_events e JOIN purchases p ON p.id = e.purchase_id "
                              "WHERE p.receipt_id = ? AND e.reason = 'bought'", (rid,)).fetchall():
        conn.execute("INSERT INTO stock_events (product_id, purchase_id, change, reason, person_id, at) VALUES (?, ?, ?, 'corrected', ?, ?)",
                     (event["product_id"], event["purchase_id"], -event["change"], person_id, at))
    conn.execute("UPDATE receipts SET voided_at = ?, voided_by = ?, void_reason = ?, replaced_by = ? WHERE id = ?",
                 (at, person_id, reason, replaced_by, rid))


def void_addition(conn, aid: int, reason: str, person_id: int | None, at: str, replaced_by: int | None = None) -> None:
    """Stock with no receipt, taken out as a void receipt is: nothing is erased, and its stock is reversed."""
    for event in conn.execute("SELECT product_id, change FROM stock_events WHERE addition_id = ? AND change > 0", (aid,)).fetchall():
        conn.execute("INSERT INTO stock_events (product_id, addition_id, change, reason, person_id, at) VALUES (?, ?, ?, 'corrected', ?, ?)",
                     (event["product_id"], aid, -event["change"], person_id, at))
    conn.execute("INSERT INTO additions_voided (addition_id, replaced_by, reason, person_id, at) VALUES (?, ?, ?, ?, ?)",
                 (aid, replaced_by, reason, person_id, at))


def rename_if_alone(conn, product_id: int, rid: int, name: str, addition: int = 0, barcode: str | None = None) -> bool:
    """A typo fixed on the only receipt with this product is a rename, so its use history stays with it. So is a new
    name on a line that keeps the product's barcode: the barcode is the product, only its name was read wrong.
    A receipt's own earlier versions (replaced by a correction) don't count as other receipts (Hadi, 10 Dec 2026:
    after one correction, "BR" could never become Brot again). The old name's translation goes with it."""
    old = conn.execute("SELECT name, barcode FROM products WHERE id = ?", (product_id,)).fetchone()
    same_code = bool(barcode) and old["barcode"] == barcode
    others = 0 if same_code else conn.execute(
        "SELECT (SELECT COUNT(*) FROM purchases WHERE product_id = ? AND receipt_id <> ? "
        "AND receipt_id NOT IN (SELECT id FROM receipts WHERE voided_at IS NOT NULL)) + "
        "(SELECT COUNT(*) FROM additions WHERE product_id = ? AND id <> ? AND id NOT IN (SELECT addition_id FROM additions_voided))",
        (product_id, rid, product_id, addition)).fetchone()[0]
    if others or conn.execute("SELECT 1 FROM products WHERE name = ? AND id <> ?", (name, product_id)).fetchone():
        return False
    for row in names.rows_for(conn, old["name"]):
        conn.execute("DELETE FROM names WHERE id = ?", (row["id"],))
    conn.execute("UPDATE products SET name = ? WHERE id = ?", (name, product_id))
    return True


def carry_use_over(conn, old_product: int, new_name: str, person_id: int | None, at: str) -> None:
    """If the line really was another product, what was already used of it belongs to that product, and so do the answers
    given on Price check."""
    balance = conn.execute("SELECT COALESCE(SUM(change), 0) FROM stock_events WHERE product_id = ?", (old_product,)).fetchone()[0]
    target = conn.execute("SELECT id FROM products WHERE name = ?", (new_name,)).fetchone()
    if balance < 0 and target:
        for product, change in ((old_product, -balance), (target["id"], balance)):
            conn.execute("INSERT INTO stock_events (product_id, change, reason, person_id, at) VALUES (?, ?, 'corrected', ?, ?)",
                         (product, change, person_id, at))
    if target:
        market.carry_answers(conn, old_product, target["id"])


def settle_negative(conn, products: list[int], person_id: int | None, at: str) -> None:
    """Stock can't be below zero: if more was used than is left after a correction, the count was wrong."""
    for product in set(products):
        balance = conn.execute("SELECT COALESCE(SUM(change), 0) FROM stock_events WHERE product_id = ?", (product,)).fetchone()[0]
        if balance < 0:
            conn.execute("INSERT INTO stock_events (product_id, change, reason, person_id, at) VALUES (?, ?, 'corrected', ?, ?)",
                         (product, -balance, person_id, at))


def first_month(today: date, months: int) -> str:
    """The first calendar month of a period ending this month. 0 means all time."""
    if not months:
        return "0000-00"
    index = today.year * 12 + today.month - 1 - (months - 1)
    return f"{index // 12}-{index % 12 + 1:02d}"


def statistics_for(conn, today: date, months: int, span: tuple[str, str] | None = None,
                   store: str | None = None, category: str | None = None, person: str | None = None) -> dict:
    """Every figure comes from a view, in code. Spending means receipts only: anything typed in or
    estimated for stock with no receipt is reported beside it, never inside it. A span of months overrides `months`.
    The Statistics filter narrows what fits each part: use and waste by category and person (who took it out),
    tasks by person, the products with price changes by store and category."""
    since, until = span or (first_month(today, months), "9999-12")
    rows = lambda sql, *args: [dict(r) for r in conn.execute(sql, (since, until, *args))]
    total = conn.execute("SELECT COALESCE(SUM(price_cents), 0) AS cents, COUNT(DISTINCT receipt_id) AS receipts FROM v_spending "
                         "WHERE month BETWEEN ? AND ?", (since, until)).fetchone()
    this_month = today.strftime("%Y-%m")
    last = first_month(today, 2)
    compared = {r["month"]: r["cents"] for r in conn.execute(
        "SELECT month, SUM(price_cents) AS cents FROM v_spending WHERE month IN (?, ?) GROUP BY month", (this_month, last))}
    narrow, narrow_args = "", []  # the filter's category and person, for what left the stock
    if category:
        narrow += " AND v.category = ?"; narrow_args.append(category)
    if person:
        narrow += " AND v.person = ?"; narrow_args.append(person)
    used = rows("SELECT v.product, v.unit, SUM(CASE WHEN v.reason = 'used' THEN -v.change ELSE 0 END) AS used, "
                "SUM(CASE WHEN v.reason = 'thrown' THEN -v.change ELSE 0 END) AS thrown FROM v_stock_events v "
                f"WHERE v.change < 0 AND v.reason IN ('used', 'thrown') AND {db.home_month('v.at')} BETWEEN ? AND ?{narrow} GROUP BY v.product_id "
                "ORDER BY used + thrown DESC, v.product LIMIT 12", *narrow_args)
    waste = conn.execute(
        "SELECT COALESCE(SUM(-v.change * COALESCE((SELECT CAST(p.price_cents AS REAL) / p.quantity FROM purchases p JOIN receipts r ON r.id = p.receipt_id "
        "WHERE p.product_id = v.product_id AND p.price_cents > 0 AND r.voided_at IS NULL ORDER BY r.purchased_on DESC, p.id DESC LIMIT 1), 0)), 0) AS cents, COUNT(*) AS events "
        f"FROM v_stock_events v WHERE v.reason = 'thrown' AND {db.home_month('v.at')} BETWEEN ? AND ?{narrow}", (since, until, *narrow_args)).fetchone()
    no_receipt = conn.execute("SELECT COALESCE(SUM(v.price_cents), 0) AS entered, COALESCE(SUM(CASE WHEN v.price_cents IS NULL THEN v.estimated_cents END), 0) AS estimated, "
                              "COALESCE(SUM(v.price_source = 'unknown'), 0) AS unknown FROM v_additions v JOIN additions a ON a.id = v.addition_id "
                              f"WHERE {db.home_month('a.at')} BETWEEN ? AND ?", (since, until)).fetchone()
    expiring = [dict(r) for r in conn.execute(
        "SELECT DISTINCT product, expires_on FROM v_purchases WHERE category = 'medicine' AND expires_on IS NOT NULL")]
    return {
        "total_cents": total["cents"], "receipts": total["receipts"],
        "average_cents": round(total["cents"] / total["receipts"]) if total["receipts"] else None,
        "this_month_cents": compared.get(this_month, 0), "last_month_cents": compared.get(last, 0),
        "monthly": rows("SELECT month, SUM(price_cents) AS cents FROM v_spending WHERE month BETWEEN ? AND ? GROUP BY month ORDER BY month"),
        "by_category": rows("SELECT category AS label, SUM(price_cents) AS cents FROM v_spending WHERE month BETWEEN ? AND ? GROUP BY category ORDER BY cents DESC"),
        "by_store": rows("SELECT COALESCE(store, '?') AS label, SUM(price_cents) AS cents FROM v_spending WHERE month BETWEEN ? AND ? GROUP BY store ORDER BY cents DESC LIMIT 8"),
        # Amounts in kg or l add up to float noise (2.2720000000000002): three decimals are plenty for a person.
        "consumption": [{**u, "used": round(u["used"], 3), "thrown": round(u["thrown"], 3)} for u in used], "waste_cents": round(waste["cents"]), "waste_events": waste["events"],
        "no_receipt": dict(no_receipt),
        "tasks": [{"label": r["person"] or "", "count": r["n"]} for r in conn.execute(
            f"SELECT person, COUNT(*) AS n FROM v_task_completions WHERE {db.home_month('at')} BETWEEN ? AND ? AND (? IS NULL OR person = ?) GROUP BY person ORDER BY n DESC",
            (since, until, person, person))],
        "medicines_expiring": sorted([m for m in expiring if m["expires_on"] <= (today + timedelta(days=90)).isoformat()],
                                     key=lambda m: m["expires_on"])[:20],
        "price_products": [dict(r) for r in conn.execute(
            "SELECT product_id, product, COUNT(*) AS n FROM v_purchases WHERE price_cents > 0 AND (? IS NULL OR store = ?) AND (? IS NULL OR category = ?) "
            "GROUP BY product_id HAVING n >= 2 ORDER BY product", (store, store, category, category))],
    }


def price_history(conn, product_id: int) -> list[dict]:
    """On one scale, per kg, litre or piece if the pack is known, so different sizes compare fairly."""
    return [dict(r) for r in conn.execute(
        "SELECT purchased_on, store, price_terms, COALESCE(cents_per_base_unit, cents_per_unit) AS cents, "
        "CASE WHEN cents_per_base_unit IS NULL THEN NULL ELSE base_unit END AS per FROM v_price_history "
        "WHERE product_id = ? AND purchased_on IS NOT NULL ORDER BY purchased_on", (product_id,))]


def rename_product(conn, product, name: str, lang: str, at: str) -> None:
    """The name someone sees may be a translation. Then only the translation changes, and what's stored stays. A changed
    stored name is a new name, so its old translation goes and the page asks for a new one."""
    lang = slot(lang, conn)
    row = next(iter(names.rows_for(conn, product["name"])), None)
    if row and row[lang].casefold() != product["name"].casefold():
        names.change(conn, row, **({"en": row["en"], "de": row["de"]} | {lang: name}), at=at)
        return
    if conn.execute("SELECT 1 FROM products WHERE name = ? AND id <> ?", (name, product["id"])).fetchone():
        raise HTTPException(409, "name_taken")
    conn.execute("UPDATE products SET name = ? WHERE id = ?", (name, product["id"]))
    if row:
        conn.execute("DELETE FROM names WHERE id = ?", (row["id"],))


def other_language(conn, lang: str) -> str:
    """The language held in the slot that `lang` does not read: a name typed in one box is saved with the other box's."""
    return slot_languages(conn)[other_slot(lang, conn)]


def set_other_name(conn, stored: str, name: str, lang: str, other: str, at: str) -> None:
    """A person's spelling for the other language, on the row for this product or on a new one."""
    lang, other = slot(lang, conn), slot(other, conn)
    row = next(iter(names.rows_for(conn, stored)), None)
    if row:
        names.change(conn, row, **({"en": row["en"], "de": row["de"]} | {other: name}), at=at)
    else:
        conn.execute(f"INSERT INTO names ({lang}, {other}, source, updated_at) VALUES (?, ?, 'person', ?)", (stored, name, at))


def correct_stock(conn, product, body: StockEdit, at: str) -> None:
    pid = product["id"]
    if body.name:
        rename_product(conn, product, body.name, body.language, at)
    if body.other_name:
        stored = conn.execute("SELECT name FROM products WHERE id = ?", (pid,)).fetchone()["name"]
        set_other_name(conn, stored, body.other_name, body.language, other_language(conn, body.language), at)
    if body.category:
        item = SimpleNamespace(category=body.category)
        settle_category(conn, item, at)
        conn.execute("UPDATE products SET category = ? WHERE id = ?", (item.category, pid))
    if body.barcode and conn.execute("SELECT 1 FROM products WHERE barcode = ? AND id <> ?", (body.barcode, pid)).fetchone():
        raise HTTPException(409, "barcode_taken")
    if "pack_amount" in body.model_fields_set:  # a size taken away is a choice: single pieces, not "nobody said" (D14)
        if body.pack_amount:
            packs.say_single(conn, pid, False)
        elif packs.shown(conn, product):
            packs.say_single(conn, pid, True)
    for field in {"unit", "note", "buying", "brand", "barcode", "pack_amount", "pack_unit"} & body.model_fields_set:  # sent empty, it's cleared
        conn.execute(f"UPDATE products SET {field} = ? WHERE id = ?", (getattr(body, field) or None, pid))
    if body.reorder_at is not None:
        conn.execute("UPDATE products SET reorder_at = ? WHERE id = ?", (body.reorder_at, pid))
    for lot in body.lots:
        if not conn.execute("SELECT 1 FROM stock_events WHERE id = ? AND product_id = ? AND change > 0", (lot.event_id, pid)).fetchone():
            raise HTTPException(404, "not_found")
        conn.execute("INSERT INTO lot_dates (event_id, expires_on, person_id, at) VALUES (?, ?, ?, ?) ON CONFLICT (event_id) DO UPDATE SET "
                     "expires_on = excluded.expires_on, person_id = excluded.person_id, at = excluded.at", (lot.event_id, lot.expires_on, body.person_id, at))
    if body.quantity is not None:
        change = round(body.quantity - conn.execute("SELECT COALESCE(SUM(change), 0) FROM stock_events WHERE product_id = ?", (pid,)).fetchone()[0], 6)
        latest = next((lot["expires_on"] for lot in reversed(lots_left(conn, pid)) if lot["expires_on"]), None)
        if change:
            event = conn.execute("INSERT INTO stock_events (product_id, change, reason, person_id, at) VALUES (?, ?, 'corrected', ?, ?)",
                                 (pid, change, body.person_id, at)).lastrowid
            if change > 0 and latest:  # what was added is taken to be like what's there
                conn.execute("INSERT INTO lot_dates (event_id, expires_on, person_id, at) VALUES (?, ?, ?, ?)", (event, latest, body.person_id, at))
    category = conn.execute("SELECT category FROM products WHERE id = ?", (pid,)).fetchone()["category"]
    if category == "medicine" and any(not lot["expires_on"] for lot in lots_left(conn, pid)):
        raise HTTPException(422, "medicine_needs_expiry")


def rename_list_item(conn, sid: int, name: str) -> None:
    """A new name is a new thing to buy, so it's matched afresh and the old reason goes. If that thing is already on
    the list, the two become one line, as when two people add milk."""
    known = find_product(conn, None, name)
    same = names.spellings(conn, name)
    other = conn.execute(f"SELECT id FROM shopping_items WHERE status = 'open' AND id <> ? AND (product_id = ? OR name COLLATE NOCASE IN "
                         f"({','.join('?' * len(same))}))", (sid, known["id"] if known else None, *same)).fetchone()
    if other:
        conn.execute("UPDATE shopping_items SET quantity = quantity + (SELECT quantity FROM shopping_items WHERE id = ?) WHERE id = ?", (sid, other["id"]))
        conn.execute("UPDATE shopping_items SET status = 'removed', closed_at = ? WHERE id = ?", (db.now(), sid))
        return
    conn.execute("UPDATE shopping_items SET product_id = ?, name = ?, source = 'manual', reason = NULL, runs_out = NULL WHERE id = ?",
                 (known["id"] if known else None, known["name"] if known else name, sid))


def list_suggestions(conn, items: list[dict], person_id: int | None, at: str) -> int:
    added = 0
    for item in items:
        same = names.spellings(conn, item["name"])  # "Bread" typed by hand and the product "Brot" are one line
        if conn.execute(f"SELECT 1 FROM shopping_items WHERE status IN ('open', 'ticked') AND (product_id = ? OR name COLLATE NOCASE IN "
                        f"({','.join('?' * len(same))}))", (item["product_id"], *same)).fetchone():
            continue
        conn.execute("INSERT INTO shopping_items (product_id, name, quantity, unit, source, reason, runs_out, pace_per_week, added_by, added_at) "
                     "VALUES (?, ?, ?, ?, 'suggested', ?, ?, ?, ?, ?)",
                     (item["product_id"], item["name"], item["quantity"], item["unit"], item["reason"], item["runs_out"],
                      item.get("pace_per_week"), person_id, at))
        added += 1
    return added


def shopping_settings(conn) -> dict:
    row = conn.execute("SELECT value FROM settings WHERE key = 'shopping'").fetchone()
    saved = {"day": 5, "buffer_days": 1.5, "method": "reserve"} | (json.loads(row["value"]) if row else {})  # Saturday by default
    return saved | {"days": saved.get("days") or [saved["day"]]}  # a setting saved before several days were possible has one


def save_addition(conn, body: AdditionIn, at: str) -> tuple[int, int, int | None, str | None]:
    """Stock with no receipt: one row in additions and one stock event. Runs inside the caller's transaction."""
    pid = product_id_for(conn, body, at)
    estimate, basis = None, None
    if body.price_cents is None:
        estimate, basis, _ = estimate_price(conn, pid, body.name, body.category, body.quantity, body.pack_amount, body.pack_unit)
    added = conn.execute(
        "INSERT INTO additions (product_id, barcode, brand, category, quantity, unit, pack_amount, pack_unit, price_cents, "
        "estimated_cents, estimate_basis, produced_on, expires_on, note, person_id, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (pid, body.barcode, body.brand, body.category, body.quantity, body.unit, body.pack_amount, body.pack_unit,
         body.price_cents, estimate, basis, body.produced_on, body.expires_on, body.note, body.person_id, at)).lastrowid
    conn.execute("INSERT INTO stock_events (product_id, addition_id, change, reason, person_id, at) VALUES (?, ?, ?, 'bought', ?, ?)",
                 (pid, added, body.quantity, body.person_id, at))
    if body.other_name and body.other_name.strip():
        stored = conn.execute("SELECT name FROM products WHERE id = ?", (pid,)).fetchone()["name"]
        set_other_name(conn, stored, body.other_name.strip(), body.language, other_language(conn, body.language), at)
    return added, pid, estimate, basis


# What this home is, for the iPhone app (FN-08): this code is the server, so a home answered by it lives on a server,
# never on a phone alone. FEATURES names what this server can do that an older one could not, so the app asks for
# a word here instead of guessing from an error text. A server older than this sends neither: the app takes a missing
# `home` as "server" and a missing `features` as an empty list. A feature is added here in the same change that adds it.
HOME_KIND = "server"
FEATURES = (
    "receipts.save",  # POST /api/receipts: a receipt the phone read itself, saved in one step, once per uuid (FN-07)
    "restore.locked",  # POST /api/restore opens a backup the iPhone locked with a password (FN-10)
)


def what_home() -> dict:
    """The kind of home and its feature list, the same in /api/status and /api/version."""
    return {"home": HOME_KIND, "features": list(FEATURES)}


APP_FILES = (".html", ".js", ".css", ".svg", ".png", ".webp", ".webmanifest")


def app_files(web: pathlib.Path = WEB) -> dict:
    """What a phone keeps to open Yusri without asking the network: every page file but the service worker, with one
    fingerprint over their contents. Made once at start, so a new version gets a new fingerprint."""
    files = sorted(p for p in web.rglob("*") if p.is_file() and p.suffix in APP_FILES and p.name != "sw.js")
    digest = hashlib.sha256()
    for p in files:
        digest.update(str(p.relative_to(web)).encode() + b"\0" + p.read_bytes())
    paths = ["/" + str(p.relative_to(web)) for p in files if p.name != "index.html" or p.parent != web]
    # Each file's own fingerprint: a phone takes over what did not change instead of fetching it again. The page itself
    # ("/") is made anew for each version and has none.
    hashes = {"/" + str(p.relative_to(web)): hashlib.sha256(p.read_bytes()).hexdigest()[:16] for p in files if p.name != "index.html"}
    return {"version": digest.hexdigest()[:16], "files": ["/", *paths], "hashes": hashes}


def versioned_page(web: pathlib.Path = WEB) -> str:
    """index.html with this version stamped on every file it names, so a browser never mixes an old file with a new one.

    The page's scripts are ES modules: index.html names only main.js, and the other files are named inside the
    JavaScript, where this cannot reach. So the stamp for those is handed to the browser as an import map, built here
    from main.js's own import list: the browser then asks for core.js?v=... instead of core.js, and every file is
    stamped again exactly as before. Without it the entry alone would be stamped and the rest merely revalidated on
    every single page load (measured 10 December 2026: 33 extra requests).
    """
    from . import __version__
    page = (web / "index.html").read_text(encoding="utf-8")
    page = re.sub(r'((?:src|href)="(?!https?:|/)[^"?]+\.(?:js|css))"', rf'\1?v={__version__}"', page)
    return page.replace("<script type=\"module\"", module_map(web) + "    <script type=\"module\"", 1)


def module_map(web: pathlib.Path = WEB) -> str:
    """The import map: every file main.js brings in, with this version on it. Written as one line per file so a person
    reading the page's source can see what is loaded."""
    import json

    from . import __version__
    main = (web / "main.js").read_text(encoding="utf-8")
    files = re.findall(r'^import (?:\{[^}]*\} from )?"(\./[^"]+)";$', main, re.M)
    files.append("./start.js")  # named by main.js in its own import of boot()
    imports = {f: f"{f}?v={__version__}" for f in dict.fromkeys(files)}
    for f in list(imports):  # a page asks for its neighbours as ../x.js or ./x.js from its own folder
        if f.startswith("./pages/") or f.startswith("./i18n/"):
            continue
        imports[f"../{f[2:]}"] = imports[f]
    return (
        '    <script type="importmap">\n'
        + json.dumps({"imports": imports}, indent=6)
        + "\n    </script>\n"
    )


def cache_rule(request, response) -> str:
    """What a browser may keep. The family's data (/api/, the calendar feed, the page itself and every error) is never
    kept. The app's own files are: a script or style named with this version (core.js?v=0.1.7) never changes, so it is
    kept for a year; any other file (pictures, icons) is kept but checked each time, a cheap "not changed" answer when
    it is the same. A route that sets its own rule keeps it. Before, every file was downloaded again on every visit."""
    from . import __version__
    own = response.headers.get("cache-control")
    path = request.url.path
    if own:
        return own
    if response.status_code >= 400 or path.startswith(("/api/", "/cal/")) or path in ("/", "/index.html"):
        return "no-store"
    if request.query_params.get("v") == __version__:
        return "public, max-age=31536000, immutable"
    return "no-cache"


# Where "OLLAMA_URL" means this computer itself: not another one to hand the AI work to.
THIS_COMPUTER = {"127.0.0.1", "localhost", "::1", "0.0.0.0", "host.docker.internal", "ollama"}


def create_app(data_dir: pathlib.Path, reader=None) -> FastAPI:
    # openapi_url=None as well as the two pages: with only docs_url and redoc_url off, FastAPI still served
    # /openapi.json - 199 KB naming all 213 routes and the shape of all 115 requests. That address does not begin
    # with /api/, so the who_guard middleware never looked at it, and a home with PINs set handed the whole map to a
    # signed-out phone that every /api/ call refused. docs/dev/API.md is built by scripts/api_docs.py from
    # app.routes in process, so nothing the family or the project uses goes through this address.
    app = FastAPI(title="Yusri Household", docs_url=None, redoc_url=None, openapi_url=None)
    path = data_dir / "household.db"
    first_start = not path.exists()
    before_migration = db.create(path)
    if before_migration:
        backups.copy(data_dir, before_migration)
    own_reader = reader is None  # a reader handed in (tests, benchmarks) keeps its own model
    reader = reader or Reader()
    models = Models(getattr(reader, "url", "http://127.0.0.1:11434"))

    def setting(key: str) -> str | None:
        c = db.connect(path)
        row = c.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        c.close()
        return row["value"] if row else None

    def save_setting(c, key: str, value) -> None:
        c.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
                  "ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at", (key, str(value), db.now()))

    # Once, on the first start after this update: take the plain light background off routine pictures saved earlier.
    # They were uploaded before 0.1.162 cleaned pictures on the way in, so they still carry the white tile they were
    # drawn with, which shows on a theme whose cards aren't near-white. A copy of the database is written first, and
    # the marker makes sure this never runs twice (Hadi, 5 Dec 2026).
    if not first_start and setting(routine_icons.CLEANED_KEY) is None:
        c = db.connect(path)
        try:
            waiting = c.execute("SELECT COUNT(*) FROM routine_custom_icons").fetchone()[0]
            if waiting:
                db.backup(path, data_dir / "backups" / f"before-icon-clean-{datetime.now():%Y%m%d-%H%M%S}.db")
            looked, cleaned = routine_icons.clean_stored(c)
            save_setting(c, routine_icons.CLEANED_KEY, cleaned)
            c.commit()
            if cleaned:
                logging.getLogger("yusri").info("routine pictures: %s of %s had a plain background taken off", cleaned, looked)
        except db.DiskFull:  # pictures can wait for the next start; the family's home can't
            logging.getLogger("yusri").error("routine pictures not cleaned: the disk is full")
        finally:
            c.close()

    machine = hardware()
    if first_start and own_reader:  # a new home starts with the model that fits this computer (AI1)
        picked = fitting.pick(machine)
        c = db.connect(path)
        with db.tx(c):
            save_setting(c, "model", picked["id"])
            save_setting(c, "model_picked", picked["reason"])
        c.close()
    reader.model = setting("model") or reader.model  # one place for the choice: the settings table

    def reserve_gb() -> float:
        return float(setting("ai_reserve_gb") or fitting.reserve_default(machine))

    def keep_alive() -> int:  # an old 3-minute choice counts as the least, 10
        return max(int(setting("ai_keep_alive") or fitting.keep_alive_default(machine)), fitting.KEEP_ALIVE_LEAST)

    if hasattr(reader, "keep_alive"):
        reader.keep_alive = f"{keep_alive()}m"
    if hasattr(reader, "timeout"):
        reader.timeout = fitting.step_timeout(machine)

    def memory_guard(model_id: str) -> None:
        """Before the AI loads on this computer: refuse if less than the reserve would stay free for everything else."""
        try:
            if model_id in models.loaded():
                return
        except (httpx.HTTPError, ValueError, KeyError):
            return  # the call itself then says the AI isn't available
        refused = fitting.guard(model_id, fitting.free_gb(), reserve_gb())
        if refused:
            logging.getLogger("yusri").warning("AI not started, memory too low: %s", refused)
            raise ReaderError("not_enough_memory")

    if hasattr(reader, "guard"):
        reader.guard = memory_guard

    # Where the AI runs (AI2): this computer, or an AI server on the home network. Checked every minute while chosen.
    ai_place = {"check": None, "thread": None}
    others = {"models": None}

    def other_url() -> str | None:
        return setting("ai_other") if setting("ai_where") == "other" else None

    def apply_place() -> None:
        url = other_url()
        if hasattr(reader, "other"):
            # The server's own model: the family's choice there, or one picked from what is installed there at the
            # next check. Never this computer's pick, which may not be on the server at all.
            reader.other, reader.other_model = url, setting("model_other")
            reader.other_ok, reader.away_until = False, 0.0
        others["models"] = Models(url) if url else None
        if url and hasattr(reader, "other") and not ai_place["thread"]:
            ai_place["thread"] = threading.Thread(target=watch_other, daemon=True)
            ai_place["thread"].start()

    def check_other(speed: bool = False) -> dict | None:
        url = getattr(reader, "other", None) or other_url()
        if not url:
            ai_place["check"] = None
            return None
        result = place.check(url, setting("model_other"), speed)
        if not result.get("speed") and ai_place["check"]:
            result["speed"] = ai_place["check"].get("speed")  # the last speed test stays shown until the next one
        take_check(url, result)
        return result

    def take_check(url: str, result: dict) -> None:
        ai_place["check"] = result
        if hasattr(reader, "other") and reader.other == url:
            if result["ok"] and result.get("chosen") == "auto":
                reader.other_model = result["model"]  # nothing chosen there yet: the best one installed there
            reader.other_ok = bool(result["ok"] and result["installed"])
            if reader.other_ok:
                reader.away_until = 0.0  # back again: use it at once

    def watch_other() -> None:
        while True:
            try:
                check_other()
            except Exception:  # noqa: BLE001  the watcher must keep running
                logging.getLogger("yusri").exception("AI server check failed")
            time.sleep(place.EVERY)

    def adopt_ollama_url() -> None:
        """Started with OLLAMA_URL pointing at another computer, and nothing chosen yet on the AI model page: that is the
        choice. Without this the page said "This computer" and kept the model picked for this computer's memory (the
        small 2b, which cannot translate into Spanish, French or Arabic) while every call went to the other one; only
        Find AI servers fixed it (Hadi, 19 Dec 2026). The same check as Find then picks the best model installed there.
        A choice made on the page always stands, and this computer's own Ollama (127.0.0.1, the Docker host, the
        compose service) is not another computer. An address that isn't a home address is ignored."""
        env = os.environ.get("OLLAMA_URL", "").strip()
        if not env or setting("ai_where"):
            return
        if (urlparse(env if "://" in env else "http://" + env).hostname or "").lower() in THIS_COMPUTER:
            return
        try:
            url = hosts.home_url(env)
        except hosts.NotHome:
            logging.getLogger("yusri").warning("OLLAMA_URL is not a home address, so it is not used as the AI server")
            return
        c = db.connect(path)
        try:
            with db.tx(c):
                save_setting(c, "ai_where", "other")
                save_setting(c, "ai_other", url)
        finally:
            c.close()

    adopt_ollama_url()
    apply_place()

    def ai_used() -> dict | None:
        """Which computer answered this thread's last AI call. A fake reader in tests has none."""
        return reader.answered() if hasattr(reader, "answered") else None

    def ai_host(used: dict | None) -> str | None:
        return used["host"] if used else None

    # The AI reads one thing at a time (Q3). Each AI job joins this line in the order it came, under the ticket its page
    # sent (x-yusri-job), so a second phone can be told it is waiting for another job rather than wait in silence.
    ai_jobs: list[str] = []
    ai_jobs_lock = threading.Lock()

    def ai_line(ticket: str | None = None) -> dict:
        with ai_jobs_lock:
            line = list(ai_jobs)
        return {"busy": bool(line), "waiting": max(0, len(line) - 1), "ahead": line.index(ticket) if ticket in line else None}

    def with_ai(fn, *args):
        """Runs an AI call on a worker thread and reports which computer answered it, from that same thread. The call
        stands in the line of AI jobs while it waits and reads."""
        ticket = job_ticket.get() or secrets.token_hex(6)

        def run():
            with ai_jobs_lock:
                ai_jobs.append(ticket)
            try:
                if hasattr(reader, "forget"):
                    reader.forget()
                return fn(*args), ai_used()
            finally:
                with ai_jobs_lock:
                    ai_jobs.remove(ticket)
        return run
    start = db.connect(path)
    try:
        routines.save_file(start, data_dir / "exports", db.now())  # the file exists from the first start, not only after the next tick
    except OSError:
        logging.getLogger("yusri").exception("routines file not saved")
    start.close()

    # Counts saved changes, so every open screen can see another phone changed something and redraw (GET /api/changes).
    started = datetime.now(cal._local())  # "since when is the server running?" (yusri_questions)
    changes = {"boot": secrets.token_hex(4), "n": 0}

    def conn():
        c = db.connect(path)
        try:
            yield c
        finally:
            if c.total_changes:
                changes["n"] += 1
            c.close()

    Db = Annotated[object, Depends(conn)]

    @app.exception_handler(names.NameTaken)
    async def name_taken(request: Request, exc: names.NameTaken):
        return JSONResponse({"detail": "name_taken"}, status_code=409)

    async def no_room(request: Request, exc: Exception):
        """Any save on a full disk says so (507 `disk_full`), not only a backup. Its transaction is rolled back, so nothing is
        half-written. Every other database or file error stays what it was: an error in the log and a plain 500."""
        if not isinstance(exc, db.DiskFull) and not db.is_disk_full(exc, data_dir):
            raise exc
        logging.getLogger("yusri").error("the disk is full: %s %s saved nothing", request.method, request.url.path)
        return JSONResponse({"detail": "disk_full"}, status_code=507)

    for kind in (sqlite3.Error, OSError, db.DiskFull):
        app.add_exception_handler(kind, no_room)

    daily_lock, daily_failed = threading.Lock(), {"at": None}

    def daily_backup():
        with daily_lock:  # two phones opening the app at once make one backup
            if daily_failed["at"] is not None and time.monotonic() - daily_failed["at"] < 600:
                return  # not again on every tap: each try reads the whole database
            try:
                backups.daily(data_dir)
                daily_failed["at"] = None
            except db.DiskFull:
                daily_failed["at"] = time.monotonic()
                logging.getLogger("yusri").error("daily backup not made: the disk is full")
            except (OSError, sqlite3.Error):
                daily_failed["at"] = time.monotonic()
                logging.getLogger("yusri").exception("daily backup not made")

    @app.middleware("http")
    async def daily(request: Request, call_next):
        """The first request of each day makes that day's automatic backup, before anything changes."""
        last = backups.last_auto(data_dir)
        if not last or backups.made_on(last) < backups.today():
            await run_in_threadpool(daily_backup)
        return await call_next(request)

    @app.middleware("http")
    async def same_origin(request: Request, call_next):
        """No password here, so another website a family member visits mustn't be able to post to this one."""
        origin = request.headers.get("origin")
        if request.method not in ("GET", "HEAD") and origin and urlparse(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "other_origin"}, status_code=403)
        response = await call_next(request)
        response.headers["cache-control"] = cache_rule(request, response)
        response.headers["x-content-type-options"] = "nosniff"  # a file is only ever what it says it is
        response.headers["x-frame-options"] = "DENY"  # no other site can show Yusri inside its own page
        response.headers["referrer-policy"] = "no-referrer"  # a link out never tells the other site about this one
        return response

    @app.middleware("http")
    async def body_size(request: Request, call_next):
        """An upload is refused before it is received when it is bigger than any Yusri takes, so nobody on the Wi-Fi can
        fill the computer's disk with one. A restore is refused before its file arrives once the home has data."""
        if request.method in ("POST", "PUT", "PATCH"):
            restoring = request.url.path == "/api/restore"
            length = request.headers.get("content-length")
            if length is None and request.headers.get("transfer-encoding"):
                return JSONResponse({"detail": "length_needed"}, status_code=411)
            if length is not None and (not length.isdigit() or int(length) > (MAX_BACKUP if restoring else MAX_BODY)):
                return JSONResponse({"detail": "too_large"}, status_code=413)
            if restoring:
                c = db.connect(path)
                try:
                    if not moving.is_empty(c):
                        return JSONResponse({"detail": "home_not_empty"}, status_code=409)
                finally:
                    c.close()
        return await call_next(request)

    pin_tries = pin.Tries()

    @app.middleware("http")
    async def job_header(request: Request, call_next):
        """The ticket a page sends with an AI job (Q3), so it can ask where that job is in the line."""
        ticket = request.headers.get("x-yusri-job", "")
        token = job_ticket.set(ticket[:40] if re.fullmatch(r"[\w-]{6,40}", ticket) else None)
        owner = job_owner.set((hashlib.sha256(request.cookies.get(pin.COOKIE, "").encode()).hexdigest(),
                               (pin.signed_in.get() or {}).get("id")))
        try:
            return await call_next(request)
        finally:
            job_ticket.reset(token)
            job_owner.reset(owner)

    @app.middleware("http")
    async def moved_away(request: Request, call_next):
        """A home that moved to another computer is read only (FN-12): a change is refused with a reason the page
        shows, so nothing is typed here that the new computer would never get. Runs after the sign-in check."""
        if moving.refused_after_move(request.method, request.url.path):
            c = db.connect(path)
            try:
                gone = moving.moved_out(c)
            finally:
                c.close()
            if gone:
                return JSONResponse({"detail": "moved_away"}, status_code=409)
        return await call_next(request)

    @app.middleware("http")
    async def who_guard(request: Request, call_next):
        """Who this device is (P1): signed in as a person by choosing them, with their PIN if they have one. Once anyone
        has a PIN, only the sign-in answers a device that isn't signed in. Admin pages need an admin, and a child gets
        only what a parent allowed. Without PINs and signed out, everything works as before."""
        method, where = request.method, request.url.path
        if not where.startswith("/api/") or pin.open_route(method, where):
            return await call_next(request)
        c = db.connect(path)
        try:
            me, locked = pin.who(c, request.cookies.get(pin.COOKIE)), pin.any_pin(c)
        finally:
            c.close()
        if me is None and locked:
            return JSONResponse({"detail": "who_needed"}, status_code=401)
        if me and pin.admin_only(method, where) and me["role"] != "admin":
            return JSONResponse({"detail": "admin_only"}, status_code=403)
        if me and me["role"] != "admin" and not pin.member_may(method, where, me["may"], me["child"]):
            return JSONResponse({"detail": "child_not_allowed" if me["child"] else "member_not_allowed"}, status_code=403)
        token = pin.signed_in.set(me)
        try:
            return await call_next(request)
        finally:
            pin.signed_in.reset(token)

    home_names = hosts.extra_hosts()
    own_names = hosts.own_names() | {own_address()}  # the address it prints for phones, even if not private
    answered = {"names": home_names}

    if secure.given_tailnet_name():  # Docker: Tailscale Serve on the computer, its name given in the settings
        c = db.connect(path)
        try:
            with db.tx(c):
                secure.save_tailnet_name(c, secure.given_tailnet_name(), db.now())
        finally:
            c.close()

    def refresh_home_names() -> None:
        """This computer's Tailscale name joins the home names only while that online extra is on (P2, P4)."""
        c = db.connect(path)
        try:
            answered["names"] = home_names + secure.home_names(c, online.is_on(c, "tailscale"))
        finally:
            c.close()

    refresh_home_names()

    @app.middleware("http")
    async def home_host(request: Request, call_next):
        """Added last, so it runs first: a request for a name outside the home (DNS rebinding) gets nothing at all."""
        if not hosts.allowed(request.headers.get("host", ""), answered["names"], own_names):
            return JSONResponse({"detail": "unknown_host"}, status_code=400)
        return await call_next(request)

    shell = app_files()

    @app.get("/api/version")
    def version():
        """The app's own files and a fingerprint of them. A phone keeps them and opens Yusri from its copy; when the
        fingerprint changes, it fetches them all again, together, so a page never mixes two versions. Also the kind of
        home and what this server can do (FN-08)."""
        return shell | what_home()

    @app.get("/api/changes")
    def changed(request: Request, reply: Response, c: Db):
        """A number that grows with every saved change, so open pages know when to refresh. Asked by every open page, so
        it is also where a sign-in in a home without PINs is renewed. `ends_in`: the seconds until this sign-in ends by
        itself, so a page with something unsaved can ask in time."""
        me = pin.signed_in.get()  # so a page whose session was ended from another device closes by itself (T19)
        token = request.cookies.get(pin.COOKIE)
        if me and (age := pin.renew(c, token)):
            pin.set_cookie(reply, request, token, age)
        return {"at": f"{changes['boot']}-{changes['n']}", "who": me["id"] if me else None, "ends_in": pin.ends_in(c, token) if me else None}

    def measured_seconds(model: str) -> int | None:
        """How long this model really took for the family's own receipts: the middle of its last 10 reads, photo
        preparation included. Hadi, 10 Dec 2026: the scan screen said about 6 minutes, a figure measured on another
        computer, while a receipt here takes well under one."""
        c = db.connect(path)
        try:
            times = sorted(r[0] for r in c.execute("SELECT seconds FROM extractions WHERE model = ? AND seconds > 0 ORDER BY id DESC LIMIT 10", (model,)))
        finally:
            c.close()
        return round(times[len(times) // 2]) if times else None

    def reading_now() -> dict:
        """Who would read a receipt right now, and about how long it takes there, for the scan screen: what this home
        measured with that model when there is any, else the catalogue's figure for this kind of computer."""
        server = getattr(reader, "other", None) and getattr(reader, "other_model", None)
        if server and getattr(reader, "other_ok", False) and time.monotonic() >= getattr(reader, "away_until", 0):
            speed = ((ai_place["check"] or {}).get("speed") or {}).get("tokens_per_s")
            return {"where": "server", "model": reader.other_model, "away": False,
                    "seconds": measured_seconds(reader.other_model) or fitting.receipt_seconds("other", reader.other_model, speed)}
        return {"where": "here", "model": reader.model, "away": bool(server),
                "seconds": measured_seconds(reader.model) or fitting.receipt_seconds(machine["runs_on"], reader.model)}

    @app.get("/api/status")
    def status():
        """Whether the AI model is ready, this computer's home address, where receipts are read now, and the kind of
        home with what this server can do (FN-08)."""
        return {"model": reader.ready(), "active_model": reader.model, "address": own_address(), "reading": reading_now(),
                "moved_out_at": setting("moved_out_at")} | what_home()

    # Every feature's routes, one router each (household/routes). They share what is defined above.
    from .routes import register_all

    def learned(c) -> dict:
        """Which of Yusri's own small models (ML1, ML2) are switched on. Off until the family's history shows they win."""
        row = c.execute("SELECT value FROM settings WHERE key = 'learned'").fetchone()
        return {"matcher": False, "categories": False} | (json.loads(row["value"]) if row else {})

    def know_category(raw: str, store: str | None) -> str | None:
        """ML2: a category the family's own receipts settle surely, so the AI needn't be asked. Runs on the reading thread."""
        c = db.connect(path)
        try:
            if not learned(c)["categories"]:
                return None
            best = matcher.model(c).best(raw, store, "category")
            return best["category"] if best else None
        finally:
            c.close()
    reader.know_category = know_category

    def reading_setting(c) -> dict:
        """How a receipt photo is prepared before the AI reads it (ML5), and whether a reading that doesn't add up is
        read again. All off until the benchmark shows a step helps."""
        row = c.execute("SELECT value FROM settings WHERE key = 'reading'").fetchone()
        return {"steps": [], "reread": False, "bigger": None} | (json.loads(row["value"]) if row else {})

    def apply_reading(value: dict) -> None:
        reader.prep_steps, reader.reread, reader.bigger = list(value["steps"]), bool(value["reread"]), value.get("bigger") or None
    start = db.connect(path)
    try:
        apply_reading(reading_setting(start))
    finally:
        start.close()

    held = training.Held()  # receipt photos waiting for a confirm, in memory only, when kept for training (ML8)

    ctx = SimpleNamespace(**{k: v for k, v in locals().items() if k != "ctx"})
    register_all(app, ctx)
    app.state.ctx = ctx  # tests reach the routers' helpers, such as the push check (P3)

    @app.get("/", include_in_schema=False)
    @app.get("/index.html", include_in_schema=False)
    def page_itself():
        """The page, with each of its scripts and its style named by version (core.js?v=0.1.7). A home-screen app that
        stays open keeps loaded scripts in memory by name; a new name makes sure a new version never runs old ones."""
        return Response(versioned_page(), media_type="text/html; charset=utf-8", headers={"Cache-Control": "no-store"})

    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
    # Pages and answers go compressed: a phone away from home downloads about a quarter (P3). Small answers stay as they are.
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    return app
