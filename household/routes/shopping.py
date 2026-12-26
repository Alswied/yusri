# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The shopping list, its plan, and the shopping and deposit settings. Registered by create_app in household/server.py; see household/routes/__init__.py."""

from datetime import date

from fastapi import APIRouter, HTTPException

from .. import db, deposit, names, pin
from ..schemas import AdditionIn, BuyingIn, DepositIn, ShoppingChange, ShoppingDay, ShoppingIn, ToStock
from ..server import estimate_price, find_product, list_suggestions, lots_left, rename_list_item, save_addition, shopping_settings
from ..shopping import NEVER_LISTED, plan, to_decide


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db

    def usual_markets(c) -> tuple[dict[int, str], list[str]]:
        """Where the family buys each product most, from its receipts (the latest wins a tie), and every market known,
        most used first. Spellings are matched without case, and the most used one is shown."""
        rows = c.execute("SELECT p.product_id, trim(r.store) AS store, COUNT(*) AS n, MAX(r.purchased_on) AS last FROM purchases p "
                         "JOIN receipts r ON r.id = p.receipt_id WHERE r.voided_at IS NULL AND trim(COALESCE(r.store, '')) != '' "
                         "GROUP BY p.product_id, lower(trim(r.store)) ORDER BY n DESC, last DESC").fetchall()
        usual: dict[int, str] = {}
        for r in rows:
            usual.setdefault(r["product_id"], r["store"])
        counts: dict[str, list] = {}
        for (store,) in c.execute("SELECT trim(store) FROM receipts WHERE voided_at IS NULL AND trim(COALESCE(store, '')) != '' "
                                  "UNION ALL SELECT market FROM products WHERE market IS NOT NULL "
                                  "UNION ALL SELECT market FROM shopping_items WHERE market IS NOT NULL AND status IN ('open', 'ticked')"):
            counts.setdefault(store.lower(), [store, 0])[1] += 1
        spelled = {k: v[0] for k, v in counts.items()}
        usual = {pid: spelled.get(s.lower(), s) for pid, s in usual.items()}
        return usual, [v[0] for v in sorted(counts.values(), key=lambda v: -v[1])]

    def shopping_view(c) -> dict:
        settings = shopping_settings(c)
        usual, markets = usual_markets(c)
        calculated = plan(c, date.today(), settings["days"], settings["buffer_days"], lots_left, settings["method"])
        rows = []
        for row in c.execute("SELECT * FROM shopping_items WHERE status IN ('open', 'ticked') ORDER BY status = 'ticked', "
                             "runs_out IS NULL, runs_out, id"):
            item = dict(row)
            chosen = row["market"]
            if row["product_id"]:
                product = c.execute("SELECT category, market FROM products WHERE id = ?", (row["product_id"],)).fetchone()
                chosen = chosen or product["market"]
                item["estimate_cents"] = estimate_price(c, row["product_id"], row["name"], product["category"],
                                                        row["quantity"], None, None)[0]
            item["market"] = chosen or usual.get(row["product_id"])
            item["market_from"] = "chosen" if chosen else "usual" if item["market"] else None
            if not pin.child_sees_money():
                item.pop("estimate_cents", None)
            rows.append(item)
        waiting = {i["product_id"] for i in rows}
        return {"settings": settings, "next_trip": calculated["next_trip"], "days_to_trip": calculated["days_to_trip"], "items": rows, "markets": markets,
                "new_suggestions": sum(i["product_id"] not in waiting for i in calculated["items"]),
                "to_decide": [r for r in to_decide(c, date.today()) if r["product_id"] not in waiting],
                "runs_out_before_trip": sum(i["before_trip"] for i in calculated["items"])}

    @router.get("/api/shopping")
    def shopping(c: Db):
        """The shopping list."""
        return shopping_view(c)

    @router.post("/api/shopping", status_code=201)
    def add_to_list(body: ShoppingIn, c: Db):
        """Adds a product or a typed line to the shopping list."""
        known = find_product(c, None, body.name)
        same = names.spellings(c, body.name)
        open_row = c.execute(f"SELECT id FROM shopping_items WHERE status = 'open' AND (product_id = ? OR name COLLATE NOCASE IN ({','.join('?' * len(same))}))",
                             (known["id"] if known else None, *same)).fetchone()
        if open_row:  # already on the list: two people adding milk means more milk, not two lines
            c.execute("UPDATE shopping_items SET quantity = quantity + ? WHERE id = ?", (body.quantity, open_row["id"]))
            return {"id": open_row["id"]}
        sid = c.execute("INSERT INTO shopping_items (product_id, name, quantity, unit, note, added_by, added_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?)", (known["id"] if known else None, known["name"] if known else body.name,
                                                         body.quantity, body.unit, body.note, pin.actor(body.person_id), db.now())).lastrowid
        return {"id": sid}

    @router.post("/api/shopping/generate", status_code=201)
    def generate_list(c: Db, body: ToStock | None = None):
        """The one button. Instant, with no AI: the calculation adds what's needed until the next trip."""
        with db.tx(c):
            settings = shopping_settings(c)
            calculated = plan(c, date.today(), settings["days"], settings["buffer_days"], lots_left, settings["method"])
            at = db.now()
            wanted = [item["product_id"] for item in calculated["items"]]
            # The list follows the plan: a suggestion it no longer stands behind goes, and what people added stays.
            c.execute(f"UPDATE shopping_items SET status = 'removed', closed_at = ? WHERE source = 'suggested' AND status = 'open' "
                      f"AND product_id NOT IN ({','.join('?' * len(wanted))})", (at, *wanted))
            added = list_suggestions(c, calculated["items"], body.person_id if body else None, at)
            return {"added": added, **shopping_view(c)}

    @router.post("/api/products/{pid}/buying")
    def decide_buying(pid: int, body: BuyingIn, c: Db):
        """The answer to "will you need this again?". Always keep puts it on the list straight away, if it's needed."""
        with db.tx(c):
            product = c.execute("SELECT category FROM products WHERE id = ?", (pid,)).fetchone()
            if not product:
                raise HTTPException(404, "not_found")
            if product["category"] in NEVER_LISTED:
                raise HTTPException(422, "medicine_not_listed")
            c.execute("UPDATE products SET buying = ? WHERE id = ?", (body.buying, pid))
            settings = shopping_settings(c)
            items = plan(c, date.today(), settings["days"], settings["buffer_days"], lots_left, settings["method"])["items"]
            return {"added": list_suggestions(c, [i for i in items if i["product_id"] == pid], body.person_id, db.now())}

    @router.patch("/api/shopping/{sid}")
    def change_list_item(sid: int, body: ShoppingChange, c: Db):
        """Ticks a list line or changes its amount, name or note."""
        me = pin.signed_in.get()
        if body.model_fields_set - {"ticked", "op"} and not pin.signed_in_reaches("shopping", "all"):
            raise HTTPException(403, "child_not_allowed" if me["child"] else "member_not_allowed")
        with db.tx(c):
            if body.op and c.execute("SELECT 1 FROM done_ops WHERE op = ?", (body.op,)).fetchone():
                return {"ok": True, "again": True}  # this tick arrived before: a phone back from the shop sent it twice
            if not c.execute("SELECT 1 FROM shopping_items WHERE id = ? AND status IN ('open', 'ticked')", (sid,)).fetchone():
                raise HTTPException(404, "not_found")
            if body.op:
                c.execute("INSERT INTO done_ops (op, at) VALUES (?, ?)", (body.op, db.now()))
            if body.ticked is not None:
                c.execute("UPDATE shopping_items SET status = ? WHERE id = ?", ("ticked" if body.ticked else "open", sid))
            if body.quantity:
                c.execute("UPDATE shopping_items SET quantity = ? WHERE id = ?", (body.quantity, sid))
            for field in {"unit", "note"} & body.model_fields_set:  # sent empty, it's cleared
                c.execute(f"UPDATE shopping_items SET {field} = ? WHERE id = ?", (getattr(body, field) or None, sid))
            if "market" in body.model_fields_set:
                market = (body.market or "").strip() or None
                c.execute("UPDATE shopping_items SET market = ? WHERE id = ?", (market, sid))
                # Remembered for the product, so it's in that market next time too
                c.execute("UPDATE products SET market = ? WHERE id = (SELECT product_id FROM shopping_items WHERE id = ?)", (market, sid))
            if body.name:
                rename_list_item(c, sid, body.name)
            return {"ok": True}

    @router.delete("/api/shopping/{sid}")
    def remove_from_list(sid: int, c: Db):
        """Off the list for now. An Always keep product comes back the next time the list is made, if it's still needed."""
        if not c.execute("UPDATE shopping_items SET status = 'removed', closed_at = ? WHERE id = ? AND status IN ('open', 'ticked')",
                         (db.now(), sid)).rowcount:
            raise HTTPException(404, "not_found")
        return {"ok": True}

    @router.post("/api/shopping/{sid}/restore")
    def back_on_list(sid: int, c: Db):
        """A line taken off by mistake comes back as it was. If the same thing was added again meanwhile, the two become one."""
        with db.tx(c):
            row = c.execute("SELECT * FROM shopping_items WHERE id = ? AND status IN ('removed', 'open', 'ticked')", (sid,)).fetchone()
            if not row:
                raise HTTPException(404, "not_found")
            if row["status"] != "removed":  # sent twice: it is back already
                return {"id": sid}
            same = c.execute("SELECT id FROM shopping_items WHERE status = 'open' AND (product_id = ? OR name = ? COLLATE NOCASE)",
                             (row["product_id"], row["name"])).fetchone()
            if same:
                once = f"restore:{sid}:{row['closed_at']}"  # a double tap or a retry on bad Wi-Fi adds the amount once
                if not c.execute("INSERT INTO done_ops (op, at) VALUES (?, ?) ON CONFLICT (op) DO NOTHING", (once, db.now())).rowcount:
                    return {"id": same["id"]}
                c.execute("UPDATE shopping_items SET quantity = quantity + ? WHERE id = ?", (row["quantity"], same["id"]))
                return {"id": same["id"]}
            c.execute("UPDATE shopping_items SET status = 'open', closed_at = NULL WHERE id = ?", (sid,))
            return {"id": sid}

    @router.post("/api/shopping/{sid}/never")
    def never_suggest(sid: int, c: Db):
        """"I won't need this again": it leaves the list and isn't suggested any more, until someone says otherwise."""
        with db.tx(c):
            row = c.execute("SELECT product_id FROM shopping_items WHERE id = ? AND status IN ('open', 'ticked')", (sid,)).fetchone()
            if not row:
                raise HTTPException(404, "not_found")
            if row["product_id"]:
                c.execute("UPDATE products SET buying = 'one_off' WHERE id = ?", (row["product_id"],))
            c.execute("UPDATE shopping_items SET status = 'removed', closed_at = ? WHERE id = ?", (db.now(), sid))
            return {"ok": True}

    @router.post("/api/shopping/to-stock")
    def ticked_to_stock(body: ToStock, c: Db):
        """No receipt: ticked items go into stock, with a labelled estimate where one is possible.
        A medicine needs its expiry date, so it stays ticked for someone to add properly."""
        at = db.now()
        added = skipped = 0
        with db.tx(c):
            for row in c.execute("SELECT * FROM shopping_items WHERE status = 'ticked'").fetchall():
                product = c.execute("SELECT * FROM products WHERE id = ?", (row["product_id"],)).fetchone() if row["product_id"] else None
                category = product["category"] if product else "other"
                if category in NEVER_LISTED:  # a medicine needs its expiry date, and a deposit isn't stock
                    skipped += 1
                    continue
                save_addition(c, AdditionIn(name=row["name"], quantity=row["quantity"], category=category, unit=row["unit"],
                                            person_id=body.person_id), at)
                c.execute("UPDATE shopping_items SET status = 'bought', closed_at = ? WHERE id = ?", (at, row["id"]))
                added += 1
        return {"added": added, "skipped": skipped}

    @router.get("/api/settings/deposit")
    def get_deposit_settings(c: Db):
        """The bottle-deposit words and whether deposit counts as spending."""
        return deposit.settings(c)

    @router.put("/api/settings/deposit")
    def set_deposit_settings(body: DepositIn, c: Db):
        """Changes the bottle-deposit settings."""
        return deposit.save_settings(c, body.words, body.count)

    @router.get("/api/settings/shopping")
    def get_shopping_settings(c: Db):
        """How the shopping list is made: days ahead, buffer and method."""
        return shopping_settings(c)

    @router.put("/api/settings/shopping")
    def set_shopping_settings(body: ShoppingDay, c: Db):
        """Changes how the shopping list is made."""
        c.execute("INSERT INTO settings (key, value, updated_at) VALUES ('shopping', ?, ?) ON CONFLICT (key) DO UPDATE "
                  "SET value = excluded.value, updated_at = excluded.updated_at", (body.model_dump_json(), db.now()))
        return shopping_settings(c)

    app.include_router(router)
    # What the other routers call
    ctx.add_to_list = add_to_list
    ctx.shopping_view = shopping_view
