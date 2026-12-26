# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stock and products: barcodes, look-ups, additions, amounts and data quality. Registered by create_app in household/server.py; see household/routes/__init__.py.

The work itself lives in `household/stock.py`. What is left here is what a handler is
for: read the request, decide who may see what, call one of those, shape the answer.
"""

from datetime import date

from fastapi import APIRouter, File, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from .. import db, packs, pin, similar, stock as stock_logic
from ..barcode import read_barcode
from ..receipts import ReaderError
from ..schemas import AdditionIn, ChangeIn, StockEdit
from ..server import correct_stock, MAX_UPLOAD, save_addition


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db

    @router.post("/api/barcode/read")
    async def barcode_read(file: UploadFile = File(...)):
        """A photo of a barcode in, its number out. The photo isn't stored."""
        data = await file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "too_large")
        try:
            code = await run_in_threadpool(read_barcode, data, file.filename or "")
        except ReaderError as exc:
            raise HTTPException(422, str(exc)) from exc
        if not code:
            raise HTTPException(422, "no_barcode")
        return {"barcode": code}

    @router.get("/api/lookup")
    def lookup(c: Db, barcode: str | None = None, name: str | None = None, category: str = "other", quantity: float = 1,
               pack_amount: float | None = None, pack_unit: str | None = None):
        """What we already know about a product, a price estimate if there's no price, and its prices in imported market lists."""
        me = pin.signed_in.get()
        return stock_logic.looked_up(c, barcode, name, category, quantity, pack_amount, pack_unit,
                                     pin.child_sees_money(), bool(me and me["child"]), date.today())

    @router.get("/api/products/similar")
    def products_similar(c: Db, name: str = ""):
        """Saved products with nearly this name, so a new one isn't a second copy of an old one."""
        return similar.similar(c, name.strip()[:200])

    @router.post("/api/additions", status_code=201)
    def add_stock(body: AdditionIn, c: Db):
        """Stock with no receipt. A missing price stays missing, or gets a labelled estimate."""
        if not pin.child_sees_money() and body.price_cents is not None:
            raise HTTPException(403, "child_not_allowed")
        body.person_id = pin.actor(body.person_id)
        at = db.now()
        with db.tx(c):
            added, pid, estimate, basis = save_addition(c, body, at)
            if body.pack_amount:  # a person typed a pack: that is the newer choice
                packs.say_single(c, pid, False)
        return {"id": added, "product_id": pid, "estimated_cents": estimate if pin.child_sees_money() else None,
                "estimate_basis": basis if pin.child_sees_money() else None}

    @router.get("/api/stock")
    def stock(c: Db):
        """Everything in stock, with amounts, expiry dates and categories."""
        return stock_logic.listed(c, True, pin.child_sees_money())

    @router.get("/api/products")
    def products(c: Db):
        """Every product, including what's used up, so its details can be corrected."""
        return stock_logic.listed(c, False, pin.child_sees_money())

    @router.post("/api/stock/{pid}", status_code=201)
    def change_stock(pid: int, body: ChangeIn, c: Db):
        """Used, thrown away or corrected: always a new event, never an edit, so consumption can be charted."""
        if not stock_logic.exists(c, pid):
            raise HTTPException(404, "not_found")
        stock_logic.used(c, pid, body.change, body.reason, body.person_id, db.now())
        return {"ok": True}

    @router.patch("/api/stock/{pid}")
    def edit_stock(pid: int, body: StockEdit, c: Db):
        """Past receipts and events stay as they are: a changed amount is a new event, and a changed date sits beside the lot."""
        product = c.execute("SELECT * FROM products WHERE id = ?", (pid,)).fetchone()
        if not product:
            raise HTTPException(404, "not_found")
        with db.tx(c):
            correct_stock(c, product, body, db.now())
        return {"ok": True}

    @router.get("/api/quality")
    def quality(c: Db):
        """The health of the pipeline: how well the model does, and what in the data needs a look."""
        return stock_logic.quality(c)

    app.include_router(router)
    # What the other routers call
    ctx.add_stock = add_stock
    ctx.change_stock = change_stock
    ctx.stock = stock
