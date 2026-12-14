# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A product matcher that learns from the family's confirmed receipts (ML1), and the category guesser on the same
features (ML2).

Every saved receipt line teaches it a pair: what the till printed ("BIO VOLLM 1,5%") at a shop, and the product the
family confirmed ("Bio-Vollmilch"). A new line is compared with all of them by its letters: TF-IDF over 2 to 4 letter
pieces, so "BIO VOLLM. 1,5% 1L" and "BIOVOLLMILCH 1,5" are close, with the shop as one more feature, since the same
shop prints the same way. The nearest earlier lines vote. It only suggests above a confidence threshold, says why
("from 6 earlier REWE receipts"), and a person confirms. Plain Python: it retrains from the database in milliseconds
whenever a receipt was saved.

`evaluate` replays the family's own history (train on the older 80% of receipts, test on the newest 20%) against
today's matching, so it is only switched on when it wins.
"""

import math
import re
import unicodedata
from collections import Counter, defaultdict

SURE = 0.55  # cosine similarity of the best earlier line
MARGIN = 0.08  # ahead of the best other product by at least this much
STORE_BONUS = 0.05  # the same shop only breaks a near tie: letters decide
_cache: dict[tuple, "Matcher"] = {}


def clean(text: str) -> str:
    text = unicodedata.normalize("NFKD", (text or "").casefold().replace("ß", "ss"))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def grams(text: str) -> Counter:
    """2 to 4 letter pieces of each word, with its edges marked, so word starts count most."""
    out = Counter()
    for word in clean(text).split():
        padded = f" {word} "
        for n in (2, 3, 4):
            out.update(padded[i:i + n] for i in range(len(padded) - n + 1))
    return out


def shop(store: str | None) -> str:
    return clean(store or "").split(" ")[0] if store else ""


class Matcher:
    """Earlier confirmed lines as normalised TF-IDF vectors, and what each became."""

    def __init__(self, examples: list[dict]):
        self.examples = examples
        df = Counter()
        bags = [grams(e["raw"]) for e in examples]
        for bag in bags:
            df.update(bag.keys())
        n = max(len(examples), 1)
        self.idf = {g: math.log((1 + n) / (1 + d)) + 1 for g, d in df.items()}
        self.vectors = [self.vector(bag) for bag in bags]
        self.index = defaultdict(list)  # gram → example numbers, so only lines sharing a piece are compared
        for i, v in enumerate(self.vectors):
            for g in v:
                self.index[g].append(i)

    def vector(self, bag: Counter) -> dict:
        v = {g: (1 + math.log(c)) * self.idf.get(g, math.log(1 + max(len(self.examples), 1)) + 1) for g, c in bag.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1
        return {g: x / norm for g, x in v.items()}

    def scores(self, raw: str, store: str | None) -> list[tuple[float, dict]]:
        query = self.vector(grams(raw))
        near: dict[int, float] = defaultdict(float)
        for g, w in query.items():
            for i in self.index.get(g, ()):
                near[i] += w * self.vectors[i][g]
        here = shop(store)
        out = []
        for i, letters in near.items():
            e = self.examples[i]
            same_shop = bool(here) and e["shop"] == here
            out.append((letters + (STORE_BONUS if same_shop else 0), e))
        out.sort(key=lambda x: -x[0])
        return out

    def best(self, raw: str, store: str | None, key: str = "product_id") -> dict | None:
        """The product (or category, with key='category') the nearest earlier lines point to, if sure enough."""
        scored = self.scores(raw, store)
        if not scored:
            return None
        votes: dict = {}
        for score, e in scored[:25]:
            votes.setdefault(e[key], []).append((score, e))
        ranked = sorted(votes.items(), key=lambda kv: -kv[1][0][0])
        top_score = ranked[0][1][0][0]
        second = ranked[1][1][0][0] if len(ranked) > 1 else 0
        if top_score < SURE or top_score - second < MARGIN:
            return None
        value, hits = ranked[0]
        here = shop(store)
        from_shop = sum(1 for s, e in hits if e["shop"] == here and s >= SURE)
        e = hits[0][1]
        return {key: value, "product": e["product"], "category": e["category"], "score": round(top_score, 3),
                "why_count": from_shop or sum(1 for s, _ in hits if s >= SURE), "why_store": e["store"] if from_shop else None}


def examples(conn, before: str | None = None) -> list[dict]:
    """Confirmed receipt lines: what was printed, at which shop, and what it was saved as."""
    sql = ("SELECT p.raw_name, r.store, p.product_id, d.name AS product, p.category, r.purchased_on FROM purchases p "
           "JOIN receipts r ON r.id = p.receipt_id JOIN products d ON d.id = p.product_id "
           "WHERE r.voided_at IS NULL AND p.raw_name IS NOT NULL AND p.raw_name <> '' AND p.category <> 'deposit'")
    rows = conn.execute(sql + (" AND r.purchased_on < ?" if before else "") + " ORDER BY r.purchased_on, p.id", (before,) if before else ()).fetchall()
    return [{"raw": r["raw_name"], "store": r["store"], "shop": shop(r["store"]), "product_id": r["product_id"], "product": r["product"],
             "category": r["category"], "on": r["purchased_on"]} for r in rows]


def model(conn) -> Matcher:
    """The matcher for this database, rebuilt only after a receipt was saved or changed."""
    file = next((r[2] for r in conn.execute("PRAGMA database_list") if r[1] == "main"), "")
    sign = (file, *conn.execute("SELECT COUNT(*), MAX(id) FROM purchases").fetchone(),
            conn.execute("SELECT COUNT(*) FROM receipts WHERE voided_at IS NOT NULL").fetchone()[0])
    if sign not in _cache:
        for old in [k for k in _cache if k[0] == file]:
            del _cache[old]
        _cache[sign] = Matcher(examples(conn))
    return _cache[sign]


def evaluate(conn, baseline) -> dict:
    """Train on the older 80% of receipt lines, test on the newest 20%: how often the top answer is right, and how
    often it is wrong while sure, for the matcher and for `baseline(raw, store, older) -> product_id or None`."""
    rows = examples(conn)
    if len(rows) < 20:
        return {"enough": False, "reason": "too_few", "lines": len(rows)}
    cut = int(len(rows) * 0.8)
    older, newer = rows[:cut], rows[cut:]
    # A line can only be matched to a product the older lines already taught. When the newest lines are all products
    # the older ones never held, every answer is "no answer" for the matcher and for today's matching alike, and a
    # score of three zeros would read as if the helpers had lost a fair test. They did not: there was no test
    # (M-6, measured 9 December 2026 on a household where 0 of 11 test lines shared a product with the 42 learned from).
    taught = {e["product_id"] for e in older}
    shared = sum(e["product_id"] in taught for e in newer)
    if not shared:
        return {"enough": False, "reason": "no_shared_products", "lines": len(rows), "tested": len(newer), "shared": 0}
    learned = Matcher(older)
    result = {"enough": True, "lines": len(rows), "tested": len(newer), "shared": shared}
    for name, guess in (("matcher", lambda e: (learned.best(e["raw"], e["store"]) or {}).get("product_id")),
                        ("today", lambda e: baseline(e["raw"], e["store"], older))):
        answers = [(guess(e), e["product_id"]) for e in newer]
        result[name] = {"right": sum(a == b for a, b in answers), "wrong_while_sure": sum(a is not None and a != b for a, b in answers),
                        "no_answer": sum(a is None for a, _ in answers)}
    cats = [((learned.best(e["raw"], e["store"], "category") or {}).get("category"), e["category"]) for e in newer]
    result["category"] = {"right": sum(a == b for a, b in cats), "wrong_while_sure": sum(a is not None and a != b for a, b in cats),
                          "no_answer": sum(a is None for a, _ in cats)}
    m, t = result["matcher"], result["today"]
    result["matcher_wins"] = m["right"] > t["right"] and m["wrong_while_sure"] <= t["wrong_while_sure"] + max(1, len(newer) // 50)
    return result
