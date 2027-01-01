# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Receipts: scanning, drafts, confirming, the purchases list and corrections. Registered by create_app in household/server.py; see household/routes/__init__.py."""

import functools
import hashlib
import json
import time

import asyncio
from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile
from starlette.concurrency import run_in_threadpool

from .. import db, deposit, insights, names, packs, pin, similar, sync, training
from ..learn import matcher
from ..details import LANGS, home_exponent, home_languages, one_language, slot_pair
from ..receipts import PROMPT_VERSION, ReaderError, local_kw
from ..schemas import AdditionIn, ConfirmIn, LineTranslateIn, ReceiptIn
from ..server import other_language, already_saved, carry_use_over, compare, find_product, home_currency, job_owner, job_ticket, known_names, MAX_UPLOAD, receipt_country, rename_if_alone, save_addition, save_receipt, settle_negative, void_addition, void_receipt

NEWEST = 2000  # lines the list of purchases starts with


def packs_read(found: list[dict], kept: list) -> list[tuple | None]:
    """The pack size each kept line had when it was read, or None for a line a person added. Matched as `compare` does."""
    left: dict = {}
    for line in found:
        left.setdefault(line["raw_name"], []).append(line)
    out = []
    for line in kept:
        same = left.get(line.read_as or line.raw_name)
        was = same.pop() if same else None
        out.append((was.get("pack_amount"), was.get("pack_unit")) if was else None)
    return out


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    ai_host = ctx.ai_host
    reader = ctx.reader
    with_ai = ctx.with_ai
    translate = lambda *a, **k: ctx.translate(*a, **k)  # noqa: E731
    held = ctx.held  # ML8: a photo kept for training waits here, in memory, until its receipt is confirmed

    @router.get("/api/scan/status")
    def scan_status(job: str | None = None):
        """The line of AI jobs (Q3): whether the AI is busy, how many wait, how many are ahead of this page's job, and
        which computer reads. Receipts, booklets, bin calendars and plans all stand in the same line."""
        return ctx.ai_line(job) | {"reading": ctx.reading_now()}

    # How each scan ended, by the page's ticket: a phone whose screen went off loses the answer, but Yusri reads on
    # and saves the draft, so the page asks here when it wakes instead of sending the photo again. Newest 50 kept.
    outcomes: dict[tuple, dict] = {}

    def outcome(ticket: str | None, result: dict) -> None:
        if ticket:
            outcomes[(job_owner.get(), ticket)] = result
            while len(outcomes) > 50:
                outcomes.pop(next(iter(outcomes)))

    @router.get("/api/scan/result")
    def scan_result(c: Db, job: str):
        """Where a scan is: waiting or reading (with how many jobs are ahead), done with its draft, failed, or unknown."""
        found = outcomes.get((job_owner.get(), job))
        if found and found["state"] == "done":
            row = c.execute("SELECT id, data FROM drafts WHERE id = ?", (found["id"],)).fetchone()
            return {"state": "done", "draft": {"id": row["id"], **json.loads(row["data"])}} if row else {"state": "gone"}
        if found:
            return found if found["state"] == "failed" else {"state": "reading", "ahead": ctx.ai_line(job)["ahead"] or 0}
        return {"state": "gone"}

    @router.post("/api/scan")
    async def scan(file: UploadFile = File(...), person_id: int | None = Form(None), language: str | None = Form(None)):
        """Photo in, draft out. The photo isn't written anywhere and is gone when this returns. The reading goes on
        even if the phone drops the connection (its screen went off): it has its own database connection and saves
        the draft, which the page then fetches from /api/scan/result."""
        data = await file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "too_large")
        ticket = job_ticket.get()
        outcome(ticket, {"state": "reading"})
        task = asyncio.ensure_future(read_on(ticket, data, file.filename or "", person_id, language))
        running.add(task)
        task.add_done_callback(running.discard)
        return await asyncio.shield(task)

    running: set = set()  # held, so a reading whose page went away isn't collected before it finishes

    async def read_on(ticket, data, filename, person_id, language):
        c = db.connect(ctx.path)
        try:
            result = await read_receipt(c, data, filename, person_id, language)
        except HTTPException as exc:
            outcome(ticket, {"state": "failed", "code": exc.detail})
            raise
        except Exception as exc:
            outcome(ticket, {"state": "failed", "code": "disk_full" if db.is_disk_full(exc, ctx.data_dir) else "other"})
            raise
        finally:
            c.close()
        ctx.changes["n"] += 1
        outcome(ticket, {"state": "done", "id": result["id"]})
        return result

    async def read_receipt(c, data, filename, person_id, language):
        photo_hash = hashlib.sha256(data).hexdigest()  # recognises a repeat; the photo can't be rebuilt from it
        started = time.monotonic()
        try:
            country = receipt_country(c)
            draft, used = await run_in_threadpool(with_ai(functools.partial(reader.read, country=country), data, filename))
        except ReaderError as exc:
            raise HTTPException(422 if str(exc) == "unreadable_image" else 503, str(exc)) from exc
        seconds = round(time.monotonic() - started, 1)
        photo = data if training.keeps_photos(c) and not training.is_child(c, person_id) else None
        del data
        raw = draft.pop("raw", {})
        if not draft["lines"]:
            raise HTTPException(422, "nothing_found")
        draft = insights.prefill_expiry(c, known_names(c, draft)) | {"currency": home_currency(c)}
        language = language if language in LANGS else "de"
        printed = country["language"] or home_languages(c)[0]  # another country's receipts are kept as printed; the boxes follow the main language
        # Hadi, 10 Dec 2026: the check screen shows each name in the receipt's own language, whatever the reader's, so a
        # misread is corrected against the paper; the other language sits in a second box beside it. Here it comes only
        # from saved names, by code: the page asks for the rest while the person checks, so reading never waits for a
        # translation.
        other = other_language(c, printed)
        for x in draft["lines"]:
            x["name"] = names.shown(c, x["name"], printed)
            x["other_name"] = names.shown(c, x["name"], other) if names.rows_for(c, x["name"]) else None
        words = deposit.settings(c)["words"]
        use_matcher = ctx.learned(c)["matcher"]
        learned_model = matcher.model(c) if use_matcher else None
        for x in draft["lines"]:
            if deposit.is_deposit(x["raw_name"], words) or deposit.is_deposit(x["name"], words):
                x |= {"category": deposit.CATEGORY, "in_stock": False, "price_terms": "normal"}  # shown on the line, and a person can change it
            elif not x.get("known"):  # only suggested: a person decides whether it's the same product
                x["similar"] = similar.similar(c, x["name"]) or similar.similar(c, x["raw_name"])
                if use_matcher and (best := learned_model.best(x["raw_name"], draft.get("store"))):
                    row = c.execute("SELECT id, name, category, unit, brand, barcode, pack_amount, pack_unit FROM products WHERE id = ?",
                                    (best["product_id"],)).fetchone()
                    if row:  # ML1: the family's earlier receipts point here; first among the suggestions, with the reason
                        x["learned"] = {"product": row["name"], "count": best["why_count"], "store": best["why_store"]}
                        x["similar"] = [dict(row)] + [s for s in x["similar"] if s["id"] != row["id"]][:2]
        lines_cents = sum(x["price_cents"] for x in draft["lines"])
        draft["adds_up"] = lines_cents == draft["total_cents"]
        draft["repeat_of"] = already_saved(c, photo_hash, draft)
        at = db.now()
        with db.tx(c):
            did = c.execute("INSERT INTO drafts (person_id, data, created_at) VALUES (?, ?, ?)",
                            (person_id, json.dumps(draft, ensure_ascii=False), at)).lastrowid
            c.execute("INSERT INTO extractions (draft_id, model, prompt_version, seconds, photo_sha256, raw, lines_found, "
                      "adds_up, created_at, ai_host) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      (did, used["model"] if used else getattr(reader, "model", "unknown"), PROMPT_VERSION, seconds, photo_hash,
                       json.dumps(raw, ensure_ascii=False), len(draft["lines"]), draft["adds_up"], at, ai_host(used)))
        if photo is not None:
            held.hold(did, photo)  # memory only: written to disk on confirm, forgotten on discard or restart
        return {"id": did, **draft, "ai": used}

    @router.post("/api/scan/translate")
    def translate_line(body: LineTranslateIn, c: Db):
        """One receipt line's name in the other language, while a person checks the receipt and types in one of its two
        boxes: a saved name first, else the AI. Nothing is stored here: the box only suggests until the receipt is saved."""
        if one_language(c):
            raise HTTPException(409, "one_language")  # a home with one language has no second box to fill
        if names.rows_for(c, body.name):
            return {"name": names.in_slot(c, body.name, body.to), "by": "saved"}
        try:
            found = next(iter(reader.translate([body.name], **local_kw(*slot_pair(c)))), None)
        except ReaderError as exc:
            raise HTTPException(503, str(exc)) from exc
        text = str((found or {}).get(body.to) or "").strip()
        if not text or len(text) > 200:
            raise HTTPException(503, "not_understood")
        if len(body.name.split()) > 1 and text.casefold() == " ".join(body.name.split()).casefold():
            # A small model copies the name instead of translating it and calls that an answer (qwen3.5:2b with German
            # receipts and a French second language, 19 Dec 2026): nothing is filled and the page says so. One word
            # alone may be the same in both languages (a brand), so only a name of several words counts as copied.
            raise HTTPException(503, "not_translated")
        return {"name": text, "by": "ai"}

    @router.get("/api/drafts")
    def drafts(c: Db):
        """Receipts read but not yet confirmed. A child sees them only when a parent lets them scan (they hold prices)."""
        if not pin.child_may_scan():
            return []
        return [{"id": r["id"], "created_at": r["created_at"], **json.loads(r["data"])}
                for r in c.execute("SELECT * FROM drafts ORDER BY id DESC")]

    @router.delete("/api/drafts/{did}")
    def drop_draft(did: int, c: Db):
        """Throws away a receipt read but not confirmed."""
        with db.tx(c):
            if not c.execute("DELETE FROM drafts WHERE id = ?", (did,)).rowcount:
                raise HTTPException(404, "not_found")
            held.drop(did)
            c.execute("UPDATE extractions SET status = 'discarded', finished_at = ? WHERE draft_id = ? AND status = 'waiting'",
                      (db.now(), did))
            return {"ok": True}

    @router.post("/api/drafts/{did}/confirm", status_code=201)
    def confirm(did: int, body: ConfirmIn, c: Db):
        """The one place a receipt becomes data: a purchase row per line and a stock event per stocked line."""
        waiting = c.execute("SELECT data FROM drafts WHERE id = ?", (did,)).fetchone()
        if not waiting:
            raise HTTPException(404, "not_found")
        found = json.loads(waiting["data"])
        changes = compare(found["lines"], body.lines)
        header_edited = (found["store"], found.get("branch"), found["date"], found["total_cents"]) != (
            body.store, body.branch, body.date, body.total_cents)
        at = db.now()
        with db.tx(c):
            rid = save_receipt(c, body, at)
            packs.typed(c, rid, body.lines, packs_read(found["lines"], body.lines))
            c.execute("DELETE FROM drafts WHERE id = ?", (did,))
            c.execute("UPDATE extractions SET status = 'confirmed', receipt_id = ?, lines_unchanged = ?, lines_edited = ?, "
                      "lines_added = ?, lines_removed = ?, header_edited = ?, finished_at = ? WHERE draft_id = ? AND status = 'waiting'",
                      (rid, changes["lines_unchanged"], changes["lines_edited"], changes["lines_added"],
                       changes["lines_removed"], header_edited, at, did))
        photo = held.take(did)
        if photo and training.keeps_photos(c) and not training.is_child(c, body.person_id):
            training.keep(ctx.data_dir, rid, photo, body, home_exponent(c))  # ML8: only now, with what the person saved
        return {"id": rid}

    @router.post("/api/receipts", status_code=201)
    def add_receipt(body: ReceiptIn, c: Db, response: Response):
        """A receipt the phone read itself, saved in one step like a confirmed draft (FN-07). Sent again with the same
        `uuid`, it saves nothing new and answers the first receipt's id with `again: true`. A currency that isn't the
        home's answers 422 `other_currency`: its amounts would be saved as the home's money."""
        body.person_id = pin.actor(body.person_id)  # saved by the signed-in caller, never on someone else's name
        row_uuid = body.uuid.lower() if body.uuid else None
        with db.tx(c):
            if row_uuid:
                kept = c.execute("SELECT id FROM receipts WHERE uuid = ?", (row_uuid,)).fetchone()
                if kept:
                    response.status_code = 200
                    return {"id": kept["id"], "again": True}
                if sync.erased(c, row_uuid):
                    raise HTTPException(410, "not_found")  # deleted for good on another device: it does not come back
            if body.currency and body.currency != home_currency(c):
                raise HTTPException(422, "other_currency")
            rid = save_receipt(c, body, db.now(), row_uuid=row_uuid)
        return {"id": rid, "again": False}

    @router.get("/api/stores")
    def stores(c: Db):
        """Each store and address from saved receipts, most used first, so the review screen can offer them."""
        return [dict(r) for r in c.execute(
            "SELECT store, NULLIF(TRIM(branch), '') AS branch, COUNT(*) AS receipts, MAX(purchased_on) AS last FROM receipts "
            "WHERE voided_at IS NULL AND TRIM(COALESCE(store, '')) <> '' GROUP BY store COLLATE NOCASE, NULLIF(TRIM(branch), '') COLLATE NOCASE "
            "ORDER BY receipts DESC, last DESC")]

    @router.get("/api/receipts")
    def receipts(c: Db):
        """Saved receipts, newest first."""
        return [dict(r) for r in c.execute(
            "SELECT r.id, r.store, r.purchased_on, r.total_cents, r.lines_cents, COUNT(p.id) AS lines, h.nickname AS person "
            "FROM receipts r LEFT JOIN purchases p ON p.receipt_id = r.id LEFT JOIN people h ON h.id = r.person_id "
            "WHERE r.voided_at IS NULL GROUP BY r.id ORDER BY COALESCE(r.purchased_on, r.created_at) DESC, r.id DESC LIMIT 200")]

    @router.get("/api/receipts/{rid}")
    def receipt(rid: int, c: Db):
        """One saved receipt with its lines."""
        head = c.execute("SELECT * FROM receipts WHERE id = ?", (rid,)).fetchone()
        if not head:
            raise HTTPException(404, "not_found")
        lines = c.execute("SELECT p.*, d.name FROM purchases p JOIN products d ON d.id = p.product_id "
                          "WHERE p.receipt_id = ? ORDER BY p.id", (rid,)).fetchall()
        out = [dict(x) | {"in_stock": bool(c.execute("SELECT 1 FROM stock_events WHERE purchase_id = ? AND reason = 'bought'", (x["id"],)).fetchone())}
               for x in lines]
        return {**dict(head), "lines": out}

    @router.get("/api/purchases")
    def purchases(c: Db, offset: int = Query(0, ge=0)):
        """Everything bought, newest first: receipt lines and stock with no receipt, with the expiry date in force. The newest
        2,000 lines; with `offset` all the lines after so many. What they add up to is in `/api/purchases/totals`."""
        return [dict(r) for r in c.execute(
            "SELECT 'receipt' AS kind, v.purchase_id AS id, v.receipt_id, v.purchased_on AS date, v.store, v.product AS name, v.brand, v.barcode, "
            "v.category, v.quantity, v.unit, v.pack_amount, v.pack_unit, v.price_cents, NULL AS estimated_cents, 'receipt' AS price_source, "
            "NULL AS produced_on, CASE WHEN d.event_id IS NULL THEN v.expires_on ELSE d.expires_on END AS expires_on, v.note, v.person "
            "FROM v_purchases v LEFT JOIN stock_events e ON e.purchase_id = v.purchase_id AND e.reason = 'bought' "
            "LEFT JOIN lot_dates d ON d.event_id = e.id "
            f"UNION ALL SELECT 'addition', v.addition_id, NULL, {db.home_day('a.at')}, NULL, v.product, v.brand, v.barcode, v.category, v.quantity, v.unit, "
            "v.pack_amount, v.pack_unit, v.price_cents, v.estimated_cents, v.price_source, v.produced_on, "
            "CASE WHEN d.event_id IS NULL THEN v.expires_on ELSE d.expires_on END, v.note, v.person "
            "FROM v_additions v JOIN additions a ON a.id = v.addition_id LEFT JOIN stock_events e ON e.addition_id = v.addition_id AND e.reason = 'bought' "
            "LEFT JOIN lot_dates d ON d.event_id = e.id ORDER BY date DESC, id DESC, kind LIMIT ? OFFSET ?", (-1 if offset else NEWEST, offset))]

    @router.get("/api/purchases/totals")
    def purchase_totals(c: Db):
        """How many purchases there are and what they cost, and every month, store, category and person among them, for a list
        that shows only the newest."""
        rows = "(SELECT 'receipt' AS kind, receipt_id, purchased_on AS date, store, category, price_cents, person FROM v_purchases " \
               f"UNION ALL SELECT 'addition', NULL, {db.home_day('a.at')}, NULL, v.category, v.price_cents, v.person FROM v_additions v JOIN additions a ON a.id = v.addition_id)"
        head = c.execute("SELECT COUNT(*) AS lines, COALESCE(SUM(price_cents), 0) AS cents, COUNT(DISTINCT receipt_id) AS receipts, "
                         f"COALESCE(SUM(CASE WHEN kind = 'receipt' THEN price_cents END), 0) AS receipt_cents FROM {rows}").fetchone()
        every = lambda what, way="": [r[0] for r in c.execute(f"SELECT DISTINCT {what} AS x FROM {rows} WHERE x IS NOT NULL AND x <> '' ORDER BY x {way}")]  # noqa: E731
        return {**dict(head), "months": every("substr(date, 1, 7)", "DESC"), "stores": every("store"), "categories": every("category"), "people": every("person")}

    @router.put("/api/additions/{aid}")
    def correct_addition(aid: int, body: AdditionIn, c: Db):
        """As with a receipt: the old row stays, marked as replaced, and the corrected one keeps its original date."""
        at = db.now()
        with db.tx(c):
            old = c.execute("SELECT a.*, d.name FROM additions a JOIN products d ON d.id = a.product_id WHERE a.id = ?", (aid,)).fetchone()
            if not old:
                raise HTTPException(404, "not_found")
            if c.execute("SELECT 1 FROM additions_voided WHERE addition_id = ?", (aid,)).fetchone():
                raise HTTPException(409, "already_changed")
            known = find_product(c, None, body.name)
            changed = not known or known["id"] != old["product_id"]
            moved = changed and not rename_if_alone(c, old["product_id"], 0, body.name, aid)
            new, *_ = save_addition(c, body, old["at"])
            void_addition(c, aid, "corrected", body.person_id, at, replaced_by=new)
            if moved:
                carry_use_over(c, old["product_id"], body.name, body.person_id, at)
            settle_negative(c, [old["product_id"]], body.person_id, at)
        return {"id": new}

    @router.delete("/api/additions/{aid}")
    def delete_addition(aid: int, c: Db, person_id: int | None = None):
        """Takes back a product added by hand."""
        at = db.now()
        with db.tx(c):
            old = c.execute("SELECT product_id FROM additions WHERE id = ?", (aid,)).fetchone()
            if not old:
                raise HTTPException(404, "not_found")
            if c.execute("SELECT 1 FROM additions_voided WHERE addition_id = ?", (aid,)).fetchone():
                raise HTTPException(409, "already_changed")
            void_addition(c, aid, "deleted", person_id, at)
            settle_negative(c, [old["product_id"]], person_id, at)
        return {"ok": True}

    @router.put("/api/receipts/{rid}")
    def correct_receipt(rid: int, body: ConfirmIn, c: Db):
        """History isn't rewritten: the saved receipt is marked as replaced, its stock is reversed, and
        the corrected one is saved in its place. All of it happens, or none of it."""
        at = db.now()
        with db.tx(c):
            old = c.execute("SELECT * FROM receipts WHERE id = ?", (rid,)).fetchone()
            if not old:
                raise HTTPException(404, "not_found")
            if old["voided_at"]:
                raise HTTPException(409, "already_changed")
            was = {r["id"]: r for r in c.execute("SELECT p.id, p.product_id, p.pack_amount, p.pack_unit, d.name FROM purchases p JOIN products d ON d.id = p.product_id "
                                                 "WHERE p.receipt_id = ?", (rid,))}
            moved: dict[int, str] = {}
            for line in body.lines:
                previous = was.get(line.purchase_id)
                if previous and previous["name"].casefold() != line.name.casefold():
                    if not rename_if_alone(c, previous["product_id"], rid, line.name, barcode=line.barcode):
                        moved[previous["product_id"]] = line.name
            new = save_receipt(c, body, at, replaces=rid)
            before = [was.get(line.purchase_id) for line in body.lines]
            packs.typed(c, new, body.lines, [(x["pack_amount"], x["pack_unit"]) if x else None for x in before])
            void_receipt(c, rid, "corrected", body.person_id, at, replaced_by=new)
            for product_id, name in moved.items():
                carry_use_over(c, product_id, name, body.person_id, at)
            settle_negative(c, [r["product_id"] for r in was.values()], body.person_id, at)
        training.moved(ctx.data_dir, rid, new, body)  # a photo kept for training follows, with the corrected answer
        return {"id": new}

    @router.delete("/api/receipts/{rid}")
    def delete_receipt(rid: int, c: Db, person_id: int | None = None):
        """For a receipt scanned twice or by mistake. Nothing is erased: it leaves every total and its stock is reversed."""
        at = db.now()
        with db.tx(c):
            old = c.execute("SELECT voided_at FROM receipts WHERE id = ?", (rid,)).fetchone()
            if not old:
                raise HTTPException(404, "not_found")
            if old["voided_at"]:
                raise HTTPException(409, "already_changed")
            products = [r["product_id"] for r in c.execute("SELECT product_id FROM purchases WHERE receipt_id = ?", (rid,))]
            void_receipt(c, rid, "deleted", person_id, at)
            settle_negative(c, products, person_id, at)
        training.forget(ctx.data_dir, rid)  # its kept photo, if any, goes too
        return {"ok": True}

    app.include_router(router)
