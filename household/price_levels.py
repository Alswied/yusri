# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""How sure it is that an entry of a price list is a product of ours, for Price check (P4 and P5).

- `identical`: the same barcode, the product's own or one a person scanned to confirm.
- `confirmed`: a person said it is the same.
- `similar`: a person agreed, but one of the two is a shop's own brand and the other is not that brand. A shop's own brand has a
  barcode of its own and another shop sells something like it, never the same thing. It is compared per kg, litre or piece only.
- `probable`: a near name nobody has answered yet. It counts in nothing.

Code only, no AI. The iPhone app gives the same answers from the same rules (tests/pricecheck_levels.json).
What was scanned is kept in the setting `market_scanned`, and which pack size came with "same" in `market_packs`: a setting and no new column on purpose (see packs.py)."""

import json
import re

from . import db, market
from .same_name import letters

SCANNED = "market_scanned"
PACKS = "market_packs"


def _words(text: str | None) -> list[str]:
    return re.findall(r"[a-z0-9]+", letters(text or ""))


# Brands that belong to one chain and are sold nowhere else. A brand that is not here counts as any maker's; a number a shop gives
# itself (own_number) shows an own brand without this list.
OWN_BRANDS = frozenset(" ".join(_words(b)) for b in (
    "ja!", "REWE Beste Wahl", "REWE Bio", "REWE Feine Welt", "Gut & Günstig", "EDEKA", "K-Classic", "K-Bio", "K-Favourites", "Penny",
    "Milbona", "Freeway", "Cien", "Alesto", "Bellarom", "Combino", "Solevita", "Vemondo", "Dulano", "Kania", "Belbake", "Crownfield", "Saskia", "Formil",
    "Milsani", "Tandil", "Lacura", "My Vay", "Balea", "dmBio", "Denkmit", "babylove", "alverde", "Mivolis", "Dontodent", "Profissimo",
    "ISANA", "enerBiO", "domol", "altapharma", "Alterra", "Prokudent", "BioBio", "Carrefour", "Auchan", "Marque Repère", "Hacendado", "Deliplus", "Bosque Verde", "Eroski"))


def own_number(code: str | None) -> bool:
    """A number a shop gave itself: 8 digits starting with 2, or 13 starting with 20. Another shop may use the same one."""
    code = code or ""
    return len(code) == 8 and code[0] == "2" or len(code) == 13 and code[:2] == "20"


def own_brand(brand: str | None, code: str | None) -> bool:
    name = " ".join(_words(brand))
    return own_number(code) or any(name == b or name.startswith(b + " ") for b in OWN_BRANDS)


def same_shop(ours: set, theirs: set) -> bool:
    """"LIDL Berlin" on a receipt and "Lidl" in a list: the first word tells the chain."""
    first = lambda names: {_words(n)[0] for n in names if _words(n)}  # noqa: E731
    return bool(first(ours) & first(theirs))


def is_similar(ours: dict, entry: dict) -> bool:
    """Whether the two are only alike, because one is a shop's own brand and nothing says the other is that brand too.
    `ours`: brand, code, names (every way it is written), shops (where it was bought). `entry`: brand, code, shops (its prices)."""
    theirs, mine = own_brand(entry["brand"], entry["code"]), own_brand(ours["brand"], ours["code"])
    if not theirs and not mine:
        return False
    brand, own = set(_words(entry["brand"])), set(_words(ours["brand"]))
    if brand and (brand <= own or own and own <= brand or any(brand <= set(_words(n)) for n in ours["names"])):
        return False  # the same brand on both sides
    if theirs and not (own and brand) and same_shop(ours["shops"], entry["shops"]):
        return False  # a brand is missing on one side, but it was bought in the very shop whose brand it is
    return theirs or bool(brand)


def scanned(conn) -> set[tuple[int, str]]:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (SCANNED,)).fetchone()
    try:
        return {(int(p), str(k)) for p, k in json.loads(row["value"])} if row else set()
    except (ValueError, TypeError):
        return set()  # unreadable: as if nothing had been scanned, the answers themselves stay


def say_scanned(conn, product_id: int, key: str, on: bool) -> None:
    now, one = scanned(conn), (product_id, key)
    if (one in now) == on:
        return
    conn.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value, "
                 "updated_at = excluded.updated_at", (SCANNED, json.dumps(sorted(now | {one} if on else now - {one})), db.now()))


def _packs(conn) -> dict[str, list]:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (PACKS,)).fetchone()
    try:
        return {str(k): [float(v[0]), str(v[1])] for k, v in json.loads(row["value"]).items()} if row else {}
    except (ValueError, TypeError, AttributeError, IndexError, KeyError):
        return {}  # unreadable: as if no size had been taken over


def _keep_packs(conn, kept: dict) -> None:
    conn.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value, "
                 "updated_at = excluded.updated_at", (PACKS, json.dumps(kept, sort_keys=True), db.now()))


def pack_taken(conn, product_id: int, key: str | None, amount: float, unit: str) -> None:
    """The product has this pack size now: from the entry `key`, taken over after "same", or typed by a person (None), and then it
    belongs to no entry any more."""
    was = _packs(conn)
    now = {k: v for k, v in was.items() if not k.startswith(f"{product_id} ")}
    if key:
        now[f"{product_id} {key}"] = [amount, unit]
    if now != was:
        _keep_packs(conn, now)


def pack_goes(conn, product_id: int, key: str) -> None:
    """The answer "same" is gone, so the pack size that came with it goes too, unless somebody has changed it since."""
    kept = _packs(conn)
    taken = kept.pop(f"{product_id} {key}", None)
    if taken:
        conn.execute("UPDATE products SET pack_amount = NULL, pack_unit = NULL WHERE id = ? AND pack_amount = ? AND pack_unit = ?", (product_id, *taken))
        _keep_packs(conn, kept)


class Levels:
    """The levels for some products. What they need is read once, and only when a shop's own brand is in question."""

    def __init__(self, conn, product_ids: list[int]):
        self.conn, self.ids, self.scans = conn, list(product_ids), scanned(conn)
        self._ours: dict | None = None

    def ours(self, product_id: int) -> dict:
        if self._ours is None:
            marks = ", ".join("?" * len(self.ids))
            rows = self.conn.execute(f"SELECT id, name, brand, barcode FROM products WHERE id IN ({marks})", self.ids).fetchall()
            written = market._our_names(self.conn, rows)
            self._ours = {r["id"]: {"brand": r["brand"], "code": market.canonical(r["barcode"]), "names": written[r["id"]][:-1], "shops": set()} for r in rows}
            for r in self.conn.execute(f"SELECT DISTINCT product_id, store FROM v_purchases WHERE store IS NOT NULL AND product_id IN ({marks})", self.ids):
                self._ours[r["product_id"]]["shops"].add(r["store"])
        return self._ours[product_id]

    def similar(self, product_id: int, key: str, brand: str | None) -> bool:
        shops = {r["market"] for r in self.conn.execute("SELECT DISTINCT market FROM market_prices WHERE key = ?", (key,))}
        return is_similar(self.ours(product_id), {"brand": brand, "code": key[1:] if key[0] == "b" else None, "shops": shops})

    def of(self, product_id: int, key: str, brand: str | None, same: bool) -> str:
        """`same`: whether it is taken as this product, by its barcode or by an answer."""
        if not same:
            return "probable"
        if (product_id, key) in self.scans:
            return "identical"
        mine = self.ours(product_id)
        if key[0] == "b" and key[1:] == mine["code"]:
            if not own_number(mine["code"]):
                return "identical"
            shops = {r["market"] for r in self.conn.execute("SELECT DISTINCT market FROM market_prices WHERE key = ?", (key,))}
            return "identical" if not shops or not mine["shops"] or same_shop(mine["shops"], shops) else "similar"  # another shop's own number
        return "similar" if self.similar(product_id, key, brand) else "confirmed"
