# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contracts, papers and warranties (C1–C7): costs, the last day to cancel, what was cancelled, papers' expiry dates
and warranties from receipts. A child never reaches any of it (pin.CHILD_NEVER). Registered by create_app in
household/server.py; see household/routes/__init__.py."""

import csv
import io
from datetime import date

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from .. import contracts, db, pin
from ..details import home_currency, home_exponent, minor
from ..receipts import ReaderError
from ..schemas import ContractCancelIn, ContractIn, ContractPriceIn
from ..server import MAX_UPLOAD


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    reader = ctx.reader
    with_ai = ctx.with_ai

    def one(c, cid: int):
        row = c.execute("SELECT * FROM contracts WHERE id = ? AND removed_at IS NULL", (cid,)).fetchone()
        if not row:
            raise HTTPException(404, "not_found")
        return row

    def check_person(c, pid: int | None) -> None:
        if pid is not None and not c.execute("SELECT 1 FROM people WHERE id = ?", (pid,)).fetchone():
            raise HTTPException(422, "unknown_person")

    def check_purchase(c, body: ContractIn) -> None:
        if body.purchase_id is not None and (body.kind != "warranty" or not c.execute("SELECT 1 FROM purchases WHERE id = ?", (body.purchase_id,)).fetchone()):
            raise HTTPException(422, "unknown_purchase")

    FIELDS = ("kind", "category", "name", "provider", "person_id", "every_months", "starts_on", "term_ends_on", "renews_months",
              "notice_count", "notice_unit", "cancel_by", "number", "note", "expires_on", "remind_months", "purchase_id")

    def values(body: ContractIn) -> tuple:
        v = body.model_dump()
        if body.kind != "contract":  # papers and warranties carry no price and no notice: nothing is counted twice
            v |= {"every_months": 1, "renews_months": 0, "notice_count": None, "notice_unit": None, "cancel_by": None, "term_ends_on": None, "starts_on": None}
        if v["notice_count"] is None or v["notice_unit"] is None:
            v["notice_count"] = v["notice_unit"] = None
        return tuple(v[k] for k in FIELDS)

    @router.get("/api/contracts")
    def list_contracts(c: Db):
        """Every contract, paper and warranty, with the last day to cancel worked out by code, and the totals."""
        return contracts.listing(c, date.today())

    @router.get("/api/contracts/coming")
    def coming_contracts(c: Db):
        """Home's card: last days to cancel within 30 days, and papers and warranties coming up."""
        return contracts.coming(c, date.today())

    @router.get("/api/contracts/costs")
    def contract_costs(c: Db, first: str, last: str):
        """What contracts cost in a period, for Statistics: their own group, never part of receipt spending."""
        try:
            a, b = date.fromisoformat(first) if first else date(2000, 1, 1), date.fromisoformat(last)
        except ValueError as exc:
            raise HTTPException(422, "bad_date") from exc
        return {"cents": contracts.total_between(c, a, b)}

    @router.get("/api/contracts/year/{year}")
    def contract_year(year: int, c: Db):
        """What each contract cost in one year, for the family's own papers. Sums only, no tax estimate."""
        if not 2000 <= year <= 2100:
            raise HTTPException(422, "bad_date")
        rows = contracts.year_rows(c, year)
        return {"year": year, "rows": rows, "cents": sum(r["cents"] for r in rows)}

    @router.get("/api/export/contracts.csv")
    def export_contracts(c: Db, year: int | None = None):
        """Contracts, papers and warranties as a CSV file; with a year, what each contract cost in that year."""
        out = io.StringIO()
        writer = csv.writer(out)
        if year is not None:
            if not 2000 <= year <= 2100:
                raise HTTPException(422, "bad_date")
            writer.writerow(["year", "name", "provider", "category", "cost"])
            writer.writerows([year, r["name"], r["provider"] or "", r["category"], f"{r['cents'] / minor(home_currency(c)):.{home_exponent(c)}f}"] for r in contracts.year_rows(c, year))
            name = f"yusri-contracts-{year}.csv"
        else:
            writer.writerow(["kind", "category", "name", "provider", "person", "price", "every_months", "starts_on", "term_ends_on", "renews_months",
                             "notice", "last_day_to_cancel", "number", "status", "cancelled_on", "cancelled_how", "confirmed", "ends_on", "expires_on", "note"])
            names = {r["id"]: r["name"] for r in c.execute("SELECT id, nickname AS name FROM people")}
            for i in contracts.listing(c, date.today())["items"]:
                writer.writerow([i["kind"], i["category"], i["name"], i["provider"] or "", names.get(i["person_id"], ""),
                                 "" if i["price_cents"] is None else f"{i['price_cents'] / minor(home_currency(c)):.{home_exponent(c)}f}", i["every_months"], i["starts_on"] or "", i["term_ends_on"] or "",
                                 i["renews_months"], f"{i['notice_count']} {i['notice_unit']}" if i["notice_unit"] else "", i["cancel_by"] or "", i["number"] or "",
                                 i["status"], i["cancelled_on"] or "", i["cancelled_how"] or "", int(i["confirmed"]), i["ends_on"] or "", i["expires_on"] or "", i["note"] or ""])
            name = "yusri-contracts.csv"
        return Response(out.getvalue(), media_type="text/csv", headers={"content-disposition": f'attachment; filename="{name}"'})

    @router.get("/api/contracts/{cid}")
    def get_contract(cid: int, c: Db):
        """One contract, paper or warranty, with its price history."""
        return contracts.view(c, one(c, cid), date.today())

    @router.post("/api/contracts", status_code=201)
    def add_contract(body: ContractIn, c: Db):
        """Adds a contract, paper or warranty. A contract's first price counts from its start (or today)."""
        check_person(c, body.person_id)
        check_purchase(c, body)
        with db.tx(c):
            cid = c.execute(f"INSERT INTO contracts ({', '.join(FIELDS)}, created_by, created_at) VALUES ({', '.join('?' * (len(FIELDS) + 2))})",
                            (*values(body), pin.actor(body.created_by), db.now())).lastrowid  # money: whoever really entered it
            if body.kind == "contract" and body.price_cents is not None:
                c.execute("INSERT INTO contract_prices (contract_id, price_cents, from_on, created_at) VALUES (?, ?, ?, ?)",
                          (cid, body.price_cents, body.starts_on or date.today().isoformat(), db.now()))
        return {"id": cid}

    @router.put("/api/contracts/{cid}")
    def edit_contract(cid: int, body: ContractIn, c: Db):
        """Changes what was typed. A changed price here corrects the price now in force; Price keeps a history instead."""
        old = one(c, cid)
        if body.kind != old["kind"]:
            raise HTTPException(422, "bad_kind")
        check_person(c, body.person_id)
        check_purchase(c, body)
        with db.tx(c):
            c.execute(f"UPDATE contracts SET {', '.join(k + ' = ?' for k in FIELDS)} WHERE id = ?", (*values(body), cid))
            if body.kind == "contract" and body.price_cents is not None:
                prices = c.execute("SELECT id, price_cents FROM contract_prices WHERE contract_id = ? ORDER BY from_on, id", (cid,)).fetchall()
                today = date.today().isoformat()
                current = [p for p in c.execute("SELECT id, price_cents FROM contract_prices WHERE contract_id = ? AND from_on <= ? ORDER BY from_on, id", (cid, today))]
                target = (current or prices or [None])[-1]
                if target is None:
                    c.execute("INSERT INTO contract_prices (contract_id, price_cents, from_on, created_at) VALUES (?, ?, ?, ?)",
                              (cid, body.price_cents, body.starts_on or today, db.now()))
                elif target["price_cents"] != body.price_cents:
                    c.execute("UPDATE contract_prices SET price_cents = ? WHERE id = ?", (body.price_cents, target["id"]))
        return {"ok": True}

    @router.post("/api/contracts/{cid}/prices", status_code=201)
    def new_price(cid: int, body: ContractPriceIn, c: Db):
        """A new price from a date (C3). Totals and Statistics use each price from its own date."""
        if one(c, cid)["kind"] != "contract":
            raise HTTPException(422, "bad_kind")
        c.execute("INSERT INTO contract_prices (contract_id, price_cents, from_on, created_at) VALUES (?, ?, ?, ?)",
                  (cid, body.price_cents, body.from_on, db.now()))
        return {"ok": True}

    @router.put("/api/contracts/{cid}/cancelled")
    def cancelled(cid: int, body: ContractCancelIn, c: Db):
        """Records what the family did to cancel (C4). On its end date the contract ends by itself and leaves the totals."""
        if one(c, cid)["kind"] != "contract":
            raise HTTPException(422, "bad_kind")
        if body.ends_on and body.ends_on < body.cancelled_on:
            raise HTTPException(422, "ends_before")
        c.execute("UPDATE contracts SET status = 'cancelled', cancelled_on = ?, cancelled_how = ?, ends_on = ?, confirmed = ? WHERE id = ?",
                  (body.cancelled_on, body.cancelled_how, body.ends_on, int(body.confirmed), cid))
        return {"ok": True}

    @router.delete("/api/contracts/{cid}/cancelled")
    def not_cancelled(cid: int, c: Db):
        """Takes a cancellation back: the contract runs again."""
        one(c, cid)
        c.execute("UPDATE contracts SET status = 'running', cancelled_on = NULL, cancelled_how = NULL, ends_on = NULL, confirmed = 0 WHERE id = ?", (cid,))
        return {"ok": True}

    @router.post("/api/contracts/{cid}/ended")
    def ended(cid: int, c: Db):
        """It has ended: it leaves the totals and Home. Its costs until today stay in Statistics."""
        row = one(c, cid)
        c.execute("UPDATE contracts SET status = 'ended', ends_on = COALESCE(ends_on, ?) WHERE id = ?", (date.today().isoformat(), cid))
        return {"ok": True, "kind": row["kind"]}

    @router.delete("/api/contracts/{cid}")
    def remove_contract(cid: int, c: Db):
        """Removes it from every list, the totals and Statistics."""
        one(c, cid)
        c.execute("UPDATE contracts SET removed_at = ? WHERE id = ?", (db.now(), cid))
        return {"ok": True}

    @router.post("/api/contracts/read")
    async def read_contract(c: Db, file: UploadFile = File(...)):
        """A contract page in, the fields it states out (C2). The file is read in memory and not kept. Code keeps a
        field only when its value stands in the page's text; a person checks everything before saving."""
        data = await file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "too_large")
        try:
            raw, used = await run_in_threadpool(with_ai(reader.read_contract, data, file.filename or ""))
        except ReaderError as exc:
            raise HTTPException(422 if str(exc) in ("unreadable_image", "unreadable_file") else 503, str(exc)) from exc
        del data
        found = contracts.parse_read(raw, home_exponent(c))
        if not any(v for k, v in found.items() if k != "name"):
            raise HTTPException(422, "nothing_found")
        return found | {"ai": used}

    app.include_router(router)
