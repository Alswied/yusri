# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Market data from files the family brings. Registered by create_app in household/server.py; see household/routes/__init__.py."""

import hashlib
import pathlib
from datetime import date, datetime

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from pydantic import ValidationError

from .. import db, market, packs, pin, price_levels, pricecheck
from ..schemas import MarketEntryEdit, MarketImportIn, MarketMatchIn, MarketOptions, PackSizeIn, real_date
from ..server import home_currency, MAX_MARKET_FILE


# Where the family gets a product or price list, now that Yusri ships none. The one place this address is written:
# the page shows it so it can be copied, and opens it in the family's own browser. Yusri never fetches it itself.
DATA = "https://github.com/Alswied/yusri/tree/data"


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    data_dir = ctx.data_dir

    # Market data: files a person brings. Dropped into data/import by hand (USB, AirDrop), or sent from the page.
    market_folder = data_dir / "import"
    market_uploads = market_folder / ".uploads"

    def market_file(source: str, name: str) -> pathlib.Path:
        folder = market_uploads if source == "upload" else market_folder
        file = folder / pathlib.Path(name).name  # a plain file name only, never a path
        if pathlib.Path(name).name != name or name.startswith(".") or not file.is_file():
            raise HTTPException(404, "market_no_file")
        if file.stat().st_size > MAX_MARKET_FILE:
            raise HTTPException(413, "too_large")
        return file

    def market_plan(c, file: pathlib.Path, shown_name: str, options: dict) -> tuple[dict, str]:
        data = file.read_bytes()
        try:
            kind, headers, rows = market.read_table(data, shown_name, options.get("sheet"))
            names = market.sheets(data) if kind == "xlsx" else []
        except market.MarketError as exc:
            raise HTTPException(422, exc.code) from exc
        if not options.get("app_language"):  # the names' language, when neither the file nor the words tell: the reader's
            options = options | {"app_language": (pin.signed_in.get() or {}).get("language")}
        planned = market.plan(c, headers, rows, options, date.today())
        sheet = next((n for n in names if n == options.get("sheet")), names[0] if names else None)
        return planned | {"format": kind, "sheets": names, "sheet": sheet}, hashlib.sha256(data).hexdigest()

    @router.get("/api/market")
    def market_overview(c: Db):
        """Market data the family imported: files, counts and matches."""
        files = []
        if market_folder.is_dir():
            for f in sorted(market_folder.iterdir(), key=lambda f: f.name.casefold()):
                if f.is_file() and not f.name.startswith("."):
                    files.append({"name": f.name, "size": f.stat().st_size, "modified": datetime.fromtimestamp(f.stat().st_mtime).date().isoformat()})
        return market.overview(c, date.today()) | {"files": files, "folder": str(market_folder), "data_url": DATA}

    @router.post("/api/market/preview")
    def market_preview(c: Db, file: UploadFile | None = File(None), source: str = Form("upload"), name: str = Form(""), options: str = Form("{}"),
                       modified: str = Form("")):
        """Reads a file and says what an import would do. Saves nothing but the sent file itself, until it's imported."""
        try:
            chosen = MarketOptions.model_validate_json(options).model_dump()
        except ValidationError as exc:
            raise HTTPException(422, "bad_file") from exc
        if file is not None:
            market_uploads.mkdir(parents=True, exist_ok=True)
            for old in market_uploads.iterdir():  # one waiting file at a time
                old.unlink()
            source, name = "upload", pathlib.Path(file.filename or "file.csv").name.lstrip(".") or "file.csv"
            size = 0
            with open(market_uploads / name, "wb") as out:
                while chunk := file.file.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_MARKET_FILE:
                        out.close()
                        (market_uploads / name).unlink()
                        raise HTTPException(413, "too_large")
                    out.write(chunk)
        path_ = market_file(source, name)
        try:
            file_date = real_date(modified[:10]) if modified else datetime.fromtimestamp(path_.stat().st_mtime).date().isoformat() if source == "folder" else None
        except ValueError:
            file_date = None
        if not chosen["data_date"]:
            chosen["data_date"] = file_date
        planned, sha = market_plan(c, path_, name, chosen)
        planned.pop("writes")
        return planned | {"source": source, "name": name, "size": path_.stat().st_size, "imported_before": market.imported_before(c, sha)}

    @router.post("/api/market/import", status_code=201)
    def market_import(body: MarketImportIn, c: Db):
        """Imports a market data file the family brought, as planned in the preview."""
        path_ = market_file(body.source, body.name)
        planned, sha = market_plan(c, path_, body.name, body.options.model_dump())
        import_id = market.apply(c, planned, body.name, sha, body.person_id, db.now())
        if body.source == "upload":
            path_.unlink()  # the copy that was sent; a file put into the folder by hand is the family's and stays
        planned.pop("writes")
        return {"id": import_id, "counts": planned["counts"], "skipped": planned["skipped"], "products": planned["products"], "kind": planned["kind"], "no_price": planned["no_price"]}

    @router.post("/api/market/imports/{import_id}/undo")
    def market_undo(import_id: int, c: Db):
        """Takes back one market data import: the newest exactly, an older one by removing what only it brought. Market data only."""
        try:
            gone = market.undo(c, import_id, db.now())
        except market.MarketError as exc:
            raise HTTPException(404 if exc.code == "not_found" else 409, exc.code) from exc
        return {"ok": True, "removed": gone}

    @router.get("/api/market/entries")
    def market_entries(c: Db, q: str = Query("", max_length=80), show: str = Query("all", pattern="^(all|fixed|no_name|no_pack)$")):
        """Stored market entries: a search by name, brand or barcode, and one filter."""
        return market.entries(c, q, show)

    @router.get("/api/market/entry")
    def market_entry(c: Db, key: str = Query(min_length=2, max_length=400)):
        """One market entry, with its prices."""
        found = market.entry(c, key)
        if found is None:
            raise HTTPException(404, "not_found")
        return found

    @router.put("/api/market/entry")
    def market_entry_edit(body: MarketEntryEdit, c: Db):
        """An admin corrects a market entry by hand. What they typed stays: no import changes it."""
        ctx.admin_or_403(c, body.by)
        try:
            return market.edit(c, body.key, body.model_dump(include={"name", "brand", "pack", "category"}), body.release, body.by, db.now())
        except market.MarketError as exc:
            raise HTTPException(404, exc.code) from exc

    @router.get("/api/market/compare")
    def market_compare(product_id: int, c: Db):
        """Compares a product's price with the imported market prices: the price check, with the family's full price history."""
        found = pricecheck.compared(c, product_id, date.today(), home_currency(c) == "EUR")
        if found is None:
            raise HTTPException(404, "not_found")
        return found

    @router.get("/api/market/scan")
    def market_scan(product_id: int, c: Db, barcode: str = Query(max_length=40)):
        """Scan to confirm: which entry of the price list a scanned barcode is. Saves nothing; the answer goes to /api/market/matches."""
        found = pricecheck.scan(c, product_id, barcode, date.today())
        if found is None:
            raise HTTPException(404, "not_found")
        return found

    @router.get("/api/market/check")
    def market_check(c: Db):
        """Price check: every bought product the market data knows, grouped and ranked by what could be saved a year."""
        return pricecheck.overview(c, date.today(), home_currency(c) == "EUR")

    @router.put("/api/market/pack/{product_id}")
    def market_pack(product_id: int, body: PackSizeIn, c: Db):
        """A grown-up says what one pack of a bought product holds. It's kept on the product, so Price check can compare
        the purchases that had no size; the receipts themselves stay as they are. `key`: the size was taken over from that market
        entry after "same" and goes again when that answer does."""
        if not c.execute("SELECT 1 FROM products WHERE id = ?", (product_id,)).fetchone():
            raise HTTPException(404, "not_found")
        with db.tx(c):
            c.execute("UPDATE products SET pack_amount = ?, pack_unit = ? WHERE id = ?", (round(body.pack_amount, 3), body.pack_unit, product_id))
            packs.say_single(c, product_id, False)
            price_levels.pack_taken(c, product_id, body.key, round(body.pack_amount, 3), body.pack_unit)
        return {"ok": True, "pack_amount": round(body.pack_amount, 3), "pack_unit": body.pack_unit}

    @router.post("/api/market/matches", status_code=201)
    def market_match(body: MarketMatchIn, c: Db):
        """A person's own answer: this market entry is our product, or it isn't. Kept for good. With the `barcode` that was scanned
        to confirm it, the two are identical; a barcode that isn't the entry's answers 422 `barcode_differs`."""
        if body.barcode is not None and (not body.same or body.key != "b" + (market.canonical(body.barcode) or "")):
            raise HTTPException(422, "barcode_differs")
        if not c.execute("SELECT 1 FROM products WHERE id = ?", (body.product_id,)).fetchone() or not c.execute("SELECT 1 FROM market_products WHERE key = ?", (body.key,)).fetchone():
            raise HTTPException(404, "not_found")
        with db.tx(c):
            c.execute("INSERT OR REPLACE INTO market_matches (product_id, key, same, person_id, at) VALUES (?, ?, ?, ?, ?)",
                      (body.product_id, body.key, int(body.same), body.person_id, db.now()))
            price_levels.say_scanned(c, body.product_id, body.key, body.barcode is not None)
            if not body.same:
                price_levels.pack_goes(c, body.product_id, body.key)
        return {"ok": True}

    @router.delete("/api/market/matches")
    def market_unmatch(product_id: int, key: str, c: Db, pack: bool = False):
        """Takes such an answer back, so Price check asks again. A pack size taken over with it goes too, unless somebody has
        changed it since; `pack` says so for an app that did not name the entry when it took the size over."""
        with db.tx(c):
            if not c.execute("DELETE FROM market_matches WHERE product_id = ? AND key = ?", (product_id, key)).rowcount:
                raise HTTPException(404, "not_found")
            price_levels.say_scanned(c, product_id, key, False)
            price_levels.pack_goes(c, product_id, key)
            if pack:
                c.execute("UPDATE products SET pack_amount = NULL, pack_unit = NULL WHERE id = ? AND (pack_amount, pack_unit) = "
                          "(SELECT pack_amount, pack_unit FROM market_products WHERE key = ?)", (product_id, key))
        return {"ok": True}

    app.include_router(router)
