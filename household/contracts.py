# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contracts, papers and warranties (C1–C7): what the family pays, until when, and whether it was cancelled.

Yusri keeps only what the family typed in or confirmed from their own documents. It knows no legal rules, works out
no special rights and writes no letters: the last day to cancel is plain date arithmetic on the contract's own term
end and notice period (or the date the family typed). Missing data stays missing; nothing is guessed.

Costs are spread evenly over the months a contract runs (a yearly 120 € is 10 € a month), at the price valid on the
first of each month, so a price change counts from its own date. They stay apart from receipt spending."""

import calendar
import re
from datetime import date, timedelta

KINDS = ("contract", "paper", "warranty")
CATEGORIES = {
    "contract": ("subscription", "phone", "energy", "insurance", "health", "other"),
    "paper": ("id_card", "passport", "licence", "residence", "car_check", "other"),
    "warranty": ("other",),
}
UNITS = ("days", "weeks", "months")
EVERY = (1, 3, 6, 12)
HOW = ("phone", "email", "post", "online", "in_person")
SOON_DAYS = 30           # a last day to cancel within this many days shows on Home and in red
PAPER_REMIND = 3         # months before a paper expires, unless the family chose otherwise


def add_months(day: date, n: int) -> date:
    """The same day n months later (or earlier), or the month's last day when it has fewer days: 31 Jan + 1 = 28/29 Feb."""
    total = day.year * 12 + day.month - 1 + n
    year, month = divmod(total, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def before(day: date, count: int, unit: str) -> date:
    """`count` days, weeks or months before `day`."""
    if unit == "days":
        return day - timedelta(days=count)
    if unit == "weeks":
        return day - timedelta(weeks=count)
    return add_months(day, -count)


def _day(text: str | None) -> date | None:
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None


def status_on(row, today: date) -> str:
    """A cancelled contract becomes ended on its end date, by itself."""
    end = _day(row["ends_on"])
    if row["status"] == "cancelled" and end and end < today:
        return "ended"
    return row["status"]


def deadline(row, today: date) -> dict:
    """The last day to cancel, from the family's own data: the date they typed, else the term end minus the notice.
    A contract that renews rolls on to the next term end while its last day has passed. `missing` names what the
    family still has to add; nothing is guessed."""
    out = {"cancel_by": None, "term_ends_on": row["term_ends_on"], "missing": [], "passed": False}
    if row["kind"] != "contract" or status_on(row, today) != "running":
        return out
    typed = _day(row["cancel_by"])
    if typed:
        out["cancel_by"] = typed.isoformat()
        out["passed"] = typed < today
        return out
    term = _day(row["term_ends_on"])
    if not term:
        out["missing"].append("term_ends_on")
    if row["notice_count"] is None or not row["notice_unit"]:
        out["missing"].append("notice")
    if out["missing"]:
        return out
    first, last, steps = term, before(term, row["notice_count"], row["notice_unit"]), 0
    while last < today and row["renews_months"] and steps < 1200:  # 100 years of monthly renewals at most
        steps += 1  # counted from the first term end, so 31 Jan doesn't drift to the 28th after February
        term = add_months(first, steps * row["renews_months"])
        last = before(term, row["notice_count"], row["notice_unit"])
    out["term_ends_on"] = term.isoformat()
    out["cancel_by"] = last.isoformat()
    out["passed"] = last < today
    return out


def reminder_day(row) -> date | None:
    """When a paper or a warranty is first shown as coming up: some months before it expires."""
    end = _day(row["expires_on"])
    if not end or row["kind"] == "contract":
        return None
    months = row["remind_months"]
    if row["kind"] == "warranty" and not months:
        return None  # a warranty reminds only when the family asked for it
    return add_months(end, -(months if months is not None else PAPER_REMIND))


def prices_of(conn, cid: int) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT price_cents, from_on FROM contract_prices WHERE contract_id = ? ORDER BY from_on, id", (cid,))]


def price_on(prices: list[dict], day: date) -> int | None:
    """The price valid on a day: the newest one from that day or before, else the first one."""
    if not prices:
        return None
    valid = [p for p in prices if p["from_on"] <= day.isoformat()]
    return (valid[-1] if valid else prices[0])["price_cents"]


def _first_month(row, prices) -> date | None:
    start = _day(row["starts_on"]) or (_day(prices[0]["from_on"]) if prices else None)
    return start.replace(day=1) if start else None


def cost_between(row, prices: list[dict], first: date, last: date) -> float:
    """What a contract costs between two dates, spread evenly over the months it runs, in cents (not rounded yet)."""
    if row["kind"] != "contract" or not prices:
        return 0.0
    start = _first_month(row, prices)
    end = _day(row["ends_on"]) if row["status"] in ("cancelled", "ended") else None
    month, total = first.replace(day=1), 0.0
    while month <= last:
        if (start is None or month >= start) and (end is None or month <= end):
            total += price_on(prices, month) / row["every_months"]
        month = add_months(month, 1)
    return total


def monthly(row, prices: list[dict], today: date) -> float:
    """What a running contract costs a month now, at today's price."""
    if row["kind"] != "contract" or status_on(row, today) == "ended" or not prices:
        return 0.0
    return price_on(prices, today) / row["every_months"]


def view(conn, row, today: date) -> dict:
    prices = prices_of(conn, row["id"])
    out = dict(row) | {"status": status_on(row, today), "prices": prices, "price_cents": price_on(prices, today),
                       "monthly_cents": round(monthly(row, prices, today)), "remind_on": None, "receipt_id": None}
    if row["purchase_id"]:  # a warranty opens its receipt
        line = conn.execute("SELECT receipt_id FROM purchases WHERE id = ?", (row["purchase_id"],)).fetchone()
        out["receipt_id"] = line["receipt_id"] if line else None
    due = deadline(row, today)  # the family's own term end and typed day stay as they are; the worked-out ones beside them
    out |= {"cancel_by": due["cancel_by"], "missing": due["missing"], "passed": due["passed"],
            "next_term_ends_on": due["term_ends_on"], "typed_cancel_by": row["cancel_by"]}
    remind = reminder_day(row)
    out["remind_on"] = remind.isoformat() if remind else None
    return out


def listing(conn, today: date) -> dict:
    """Every contract, paper and warranty, with the totals for the contracts still running."""
    rows = conn.execute("SELECT * FROM contracts WHERE removed_at IS NULL ORDER BY kind, name COLLATE NOCASE").fetchall()
    items = [view(conn, r, today) for r in rows]
    month = sum(i["monthly_cents"] for i in items)
    return {"items": items, "per_month_cents": round(month), "per_year_cents": round(month * 12)}


def coming(conn, today: date, days: int = SOON_DAYS) -> list[dict]:
    """What Home shows: last days to cancel within `days`, and papers and warranties in their reminder time, soonest first."""
    out = []
    for item in listing(conn, today)["items"]:
        if item["kind"] == "contract":
            day = _day(item["cancel_by"])
            if day and today <= day <= today + timedelta(days=days):
                out.append({"id": item["id"], "kind": "contract", "name": item["name"], "day": day.isoformat()})
        elif item["remind_on"] and item["remind_on"] <= today.isoformat() <= item["expires_on"]:
            out.append({"id": item["id"], "kind": item["kind"], "name": item["name"], "day": item["expires_on"]})
    return sorted(out, key=lambda x: x["day"])


def year_rows(conn, year: int) -> list[dict]:
    """What each contract cost in one year, for the family's own papers. Sums only."""
    first, last = date(year, 1, 1), date(year, 12, 31)
    out = []
    for r in conn.execute("SELECT * FROM contracts WHERE removed_at IS NULL AND kind = 'contract' ORDER BY category = 'insurance' DESC, name COLLATE NOCASE"):
        cents = round(cost_between(r, prices_of(conn, r["id"]), first, last))
        if cents:
            out.append({"id": r["id"], "name": r["name"], "provider": r["provider"], "category": r["category"], "cents": cents})
    return out


def total_between(conn, first: date, last: date) -> int:
    """All contracts' costs in a period, for Statistics: their own group, never added to receipt spending."""
    rows = conn.execute("SELECT * FROM contracts WHERE removed_at IS NULL AND kind = 'contract'").fetchall()
    return round(sum(cost_between(r, prices_of(conn, r["id"]), first, last) for r in rows))


# Scanning a contract (C2): the AI copies the text it sees and fills the fields; code keeps a field only when its
# value really stands in that text, and leaves the rest empty for the family to add.
READ_SCHEMA = {
    "type": "object",
    "properties": {
        "text": {"type": "string"},
        "name": {"type": "string"}, "provider": {"type": "string"}, "number": {"type": "string"},
        "price": {"type": "string"}, "every_months": {"type": "integer"},
        "starts_on": {"type": "string"}, "term_ends_on": {"type": "string"},
        "notice_count": {"type": "integer"}, "notice_unit": {"type": "string", "enum": ["days", "weeks", "months", ""]},
        "renews_months": {"type": "integer"},
    },
    "required": ["text", "name", "provider", "number", "price", "every_months", "starts_on", "term_ends_on", "notice_count", "notice_unit", "renews_months"],
}
# A PDF with real text: its text is already known, so the model only fills the fields.
TEXT_SCHEMA = {"type": "object", "properties": {k: v for k, v in READ_SCHEMA["properties"].items() if k != "text"},
               "required": [k for k in READ_SCHEMA["required"] if k != "text"]}
READ_PROMPT = """This is a page of a contract, an insurance policy or a confirmation letter. First copy its text into "text", line by line, exactly as written.
Then fill the fields only from what the page says; leave a field empty ("" or 0) when the page doesn't say it. Never guess.
name: what the contract is for, in a few words (such as Fitness studio, Mobile phone, Liability insurance).
provider: the company. number: the customer, contract or policy number, exactly as printed.
price: the regular amount with its decimals, as printed (such as 29,90). every_months: 1 for monthly, 3 quarterly, 6 half-yearly, 12 yearly.
starts_on and term_ends_on: dates as printed (such as 01.01.2025): the start, and when the current minimum term ends.
notice_count and notice_unit: the notice period (such as 1 and months). renews_months: by how many months it renews after the term, 0 if not said."""

_DATE = re.compile(r"\b(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{4}|\d{2})\b|\b(\d{4})-(\d{2})-(\d{2})\b")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").casefold()


def _date_from(value: str, text: str) -> str | None:
    """A date the AI gave, kept only when the same date stands in the copied text."""
    m = _DATE.search(value or "")
    if not m:
        return None
    try:
        if m.group(4):
            d = date(int(m.group(4)), int(m.group(5)), int(m.group(6)))
        else:
            year = int(m.group(3))
            d = date(year + 2000 if year < 100 else year, int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None
    for found in _DATE.finditer(text or ""):
        try:
            if found.group(4):
                other = date(int(found.group(4)), int(found.group(5)), int(found.group(6)))
            else:
                y = int(found.group(3))
                other = date(y + 2000 if y < 100 else y, int(found.group(2)), int(found.group(1)))
        except ValueError:
            continue
        if other == d:
            return d.isoformat()
    return None


def _amount(s: str, exponent: int = 2) -> int | None:
    """One written amount in the smallest unit: 1.234,56 or 1234,56 or 29.90 or 30 (two decimals); with none, 1.234 is 1234."""
    s = s.strip().rstrip(".,")
    d = exponent
    if d == 0:
        return int(re.sub(r"[.,]", "", s)) if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+|\d{1,9}", s) else None
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d{%d}|\d+,\d{%d}" % (d, d), s):
        return int(s.replace(".", "").replace(",", ""))
    if re.fullmatch(r"\d+\.\d{%d}" % d, s):
        return int(s.replace(".", ""))
    if re.fullmatch(r"\d{1,6}", s):
        return int(s) * 10 ** d
    return None


def _cents_from(value: str, text: str, exponent: int = 2) -> int | None:
    """An amount the AI gave, kept only when the same amount stands in the copied text."""
    m = re.search(r"\d[\d.,]*", (value or "").replace(" ", ""))
    cents = _amount(m.group(), exponent) if m else None
    if not cents:
        return None
    return cents if any(_amount(found.group(), exponent) == cents for found in re.finditer(r"\d[\d.,]*", text or "")) else None


def parse_read(raw: dict, exponent: int = 2) -> dict:
    """The fields a person checks before saving. Each one is kept only when code finds it in the copied text."""
    text = raw.get("text") or ""
    plain = _norm(text)
    word = lambda v: (v or "").strip()[:120] if (v or "").strip() and _norm(v).strip() in plain else None  # noqa: E731
    unit = raw.get("notice_unit") if raw.get("notice_unit") in UNITS else None
    count = raw.get("notice_count") if isinstance(raw.get("notice_count"), int) and raw.get("notice_count") > 0 else None
    # A notice period counts only when its number stands in the text next to its unit's word.
    words = {"days": r"tag|tage|day", "weeks": r"woche|week", "months": r"monat|month"}
    if not (count and unit and re.search(rf"\b{count}\s*(?:\w+\s+)?(?:{words[unit]})", plain)):
        count, unit = None, None
    every = raw.get("every_months") if raw.get("every_months") in EVERY else None
    renews = raw.get("renews_months") if isinstance(raw.get("renews_months"), int) and 0 < raw.get("renews_months") <= 60 else None
    if renews and not re.search(rf"\b{renews}\s*(?:\w+\s+)?(?:monat|month)", plain):
        renews = None
    return {"name": word(raw.get("name")) or (raw.get("name") or "").strip()[:120] or None,  # the name is a short label, typed if wrong
            "provider": word(raw.get("provider")), "number": word(raw.get("number")),
            "price_cents": _cents_from(raw.get("price") or "", text, exponent), "every_months": every,
            "starts_on": _date_from(raw.get("starts_on") or "", text), "term_ends_on": _date_from(raw.get("term_ends_on") or "", text),
            "notice_count": count, "notice_unit": unit, "renews_months": renews}
