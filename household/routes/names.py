# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Product and category names in two languages, and the AI's spelling and translation suggestions. Registered by create_app in household/server.py; see household/routes/__init__.py."""

import threading

from fastapi import APIRouter, HTTPException

from .. import categories, db, names
from ..details import one_language, slot_pair
from ..receipts import ReaderError, local_kw
from ..schemas import CategoryNameIn, CategorySuggestIn, NameIn, SuggestIn, TextFixIn
from ..server import NAMES_AT_ONCE


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    path = ctx.path
    reader = ctx.reader

    naming = threading.Lock()  # several phones may ask at once: one is enough

    def translate(wanted: list[str]) -> int:
        """Fills in the other language, a few names at a time. Stops if the model is off: the names stay as they are
        and are tried again later. Runs on its own connection, because it's called from worker threads."""
        c, done = db.connect(path), 0
        pair = slot_pair(c)
        try:
            if one_language(c):
                return 0  # one language: nothing to translate into
            for start in range(0, len(wanted), NAMES_AT_ONCE):
                for found in reader.translate(wanted[start:start + NAMES_AT_ONCE], **local_kw(*pair)):
                    done += names.remember(c, found["name"], found, reader.model)
        finally:
            c.close()
        return done

    @router.get("/api/names")
    def all_names(c: Db):
        """Every product name in English and German, to show each page in the reader's language."""
        return [dict(r) | {"used": names.in_use(c, r), "same": names.same(r)}
                for r in c.execute("SELECT id, en, de, source FROM names ORDER BY en COLLATE NOCASE").fetchall()]

    @router.put("/api/names/printed")
    def fix_printed(body: TextFixIn, c: Db):
        """Correct a receipt text on Stock translation: the lines keep what was read, the page shows the correction, and either spelling matches the product."""
        try:
            names.fix_text(c, body.old, body.new, db.now())
        except LookupError:
            raise HTTPException(404, "not_found") from None
        except ValueError:
            raise HTTPException(409, "text_taken") from None
        return {"ok": True}

    @router.get("/api/names/links")
    def name_links(c: Db):
        """For the Stock translation page: whether each name is used, the products it reaches and how they were printed on receipts."""
        rows = c.execute("SELECT id, en, de FROM names").fetchall()
        return {str(r["id"]): names.links(c, r) | {"used": names.in_use(c, r)} for r in rows}

    @router.post("/api/names/{nid}/suggest")
    def suggest_name(nid: int, body: SuggestIn, c: Db):
        """A suggestion for one name, asked for with its translate button. First a near twin among the saved names
        ("Zwieblen" beside "Zwiebeln"), else the AI. Turned-down suggestions are sent back each time and avoided;
        nothing is stored, so a person can ask again as often as they like. Nothing changes until they take one."""
        if one_language(c):
            raise HTTPException(409, "one_language")
        saved = c.execute("SELECT id, en, de FROM names WHERE id = ?", (nid,)).fetchone()
        if not saved:
            raise HTTPException(404, "not_found")
        row = {"id": nid, "en": (body.en or saved["en"]).strip(), "de": (body.de or saved["de"]).strip()}
        avoid = {a.casefold() for a in body.avoid}
        seen = lambda f: f"{f['en']}|{f['de']}".casefold() in avoid  # noqa: E731
        twin = names.lookalike(c.execute("SELECT id, en, de FROM names WHERE id <> ?", (nid,)).fetchall(), row)
        if twin and not seen(twin) and not body.again:
            return twin
        try:
            found = reader.suggest_name(row["en"], row["de"], list(body.avoid), body.again, **local_kw(*slot_pair(c)))
        except ReaderError as exc:
            raise HTTPException(503, str(exc)) from exc
        better = names.differs(row, found)
        if better and not seen(better):
            return better | {"by": "ai"}
        return {"en": row["en"], "de": row["de"], "fine": True}  # nothing better: it says so, every time

    @router.post("/api/names/fill")
    def fill_names(c: Db):
        """The page calls this after saving, so saving is never held up by the AI."""
        if not naming.acquire(blocking=False):
            return {"filled": 0}
        try:
            return {"filled": translate(names.missing(c))}
        except ReaderError:
            return {"filled": 0}
        finally:
            naming.release()

    @router.put("/api/names/{nid}")
    def correct_name(nid: int, body: NameIn, c: Db):
        """Corrects a product's English or German name."""
        with db.tx(c):
            row = c.execute("SELECT * FROM names WHERE id = ?", (nid,)).fetchone()
            if not row:
                raise HTTPException(404, "not_found")
            names.change(c, row, body.en, body.de, db.now())
            return {"ok": True}

    @router.delete("/api/names/{nid}")
    def remove_name(nid: int, c: Db):
        """Only the translation goes. A name still in use is translated again the next time names are filled in."""
        if not c.execute("DELETE FROM names WHERE id = ?", (nid,)).rowcount:
            raise HTTPException(404, "not_found")
        return {"ok": True}

    def translate_categories(wanted: list[str]) -> int:
        """The same for the family's own categories. Their stored word never changes: only the sides a person reads."""
        c, done = db.connect(path), 0
        pair = slot_pair(c)
        try:
            if one_language(c):
                return 0  # one language: nothing to translate into
            for start in range(0, len(wanted), NAMES_AT_ONCE):
                for found in reader.translate(wanted[start:start + NAMES_AT_ONCE], **local_kw(*pair)):
                    done += categories.remember(c, found["name"], found, reader.model)
        finally:
            c.close()
        return done

    @router.post("/api/categories/suggest")
    def suggest_category(body: CategorySuggestIn, c: Db):
        """A suggestion for one family-made category, asked for with its translate button. Same as for a product name:
        turned-down wordings are sent back each time and avoided, and nothing changes until a person takes one."""
        if one_language(c):
            raise HTTPException(409, "one_language")
        saved = categories.row_for(c, body.name)
        if not saved:
            raise HTTPException(404, "not_found")
        row = {"en": (body.en or saved["en"] or saved["name"]).strip(), "de": (body.de or saved["de"] or saved["name"]).strip()}
        avoid = {a.casefold() for a in body.avoid}
        try:
            found = reader.suggest_name(row["en"], row["de"], list(body.avoid), body.again, **local_kw(*slot_pair(c)))
        except ReaderError as exc:
            raise HTTPException(503, str(exc)) from exc
        better = names.differs(row, found)
        if better and f"{better['en']}|{better['de']}".casefold() not in avoid:
            return better | {"by": "ai"}
        return {"en": row["en"], "de": row["de"], "fine": True}

    @router.post("/api/categories/fill")
    def fill_categories(c: Db):
        """Fills in the categories nothing has translated yet. The page calls this after saving, as for names."""
        if not naming.acquire(blocking=False):
            return {"filled": 0}
        try:
            return {"filled": translate_categories(categories.missing(c))}
        except ReaderError:
            return {"filled": 0}
        finally:
            naming.release()

    @router.put("/api/categories")
    def correct_category(body: CategoryNameIn, c: Db):
        """Corrects what a family-made category reads in English or German. The stored word stays as it is."""
        with db.tx(c):
            row = categories.row_for(c, body.name)
            if not row:
                raise HTTPException(404, "not_found")
            categories.change(c, row, body.en, body.de, db.now())
            return {"ok": True}

    app.include_router(router)
    # What the other routers call
    ctx.translate = translate
