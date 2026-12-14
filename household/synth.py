# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Made-up receipts for testing the reader without anyone's real receipts (ML0).

    .venv/bin/python proof/synth_receipts.py [--count 50] [--first 1] [--out proof/synth]

It lives in the app because the AI model page's self-test (AI3) reads a few of them with a new model, so a model is
judged on this computer without the family's photos.

Each receipt is drawn with Pillow in the layout of a German chain (Rewe, Lidl, Aldi, Netto, Edeka, dm, a fuel
station): invented products with real-looking abbreviations, counts, bottle deposit, coupons and money back for
empties, and a total that adds up to the cent. Then it gets photo problems: tilt, perspective, crumples, a shadow,
blur, low light and cut-off edges. Everything comes from the receipt's seed, so `receipt(seed)` gives the same image
and answer again on the same Pillow. The font is the one Pillow brings (open licence), so no system font is needed.

Each image has its answer beside it, in the shape `bench_receipts.py` scores (`<name>.json`). The images are made
on demand into proof/synth/ (not committed: only real-looking pictures, but the repository keeps no pictures); the
seeds are the set, so anyone can rebuild it exactly. `bench_receipts.py run LABEL --set synth` measures against it.
Synthetic receipts are cleaner than real ones: compare scores on both before trusting a change (the proof test).
"""

import argparse
import io
import json
import pathlib
import random
from datetime import date, timedelta
from decimal import Decimal

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

OUT = pathlib.Path(__file__).parent.parent / "proof" / "synth"
WIDTH = 576  # an 80 mm till roll at 203 dpi

# Invented products: (printed name, everyday name, price range in cents, deposit in cents or 0). The printed names
# shorten words as tills do; none is a real product.
GOODS = [
    ("BIO VOLLM. 1,5%", "Vollmilch", (99, 149), 0), ("H-MILCH 3,5% 1L", "H-Milch", (89, 119), 0),
    ("BUTTER IRISCH 250G", "Butter", (199, 299), 0), ("GOUDA JUNG SCHEIB.", "Gouda", (149, 229), 0),
    ("JOGH. NATUR 500G", "Joghurt", (59, 99), 0), ("EIER FREIL. 10ST", "Eier", (249, 349), 0),
    ("ROGGENMISCHBROT", "Brot", (149, 259), 0), ("TOASTBR. WEIZEN", "Toastbrot", (89, 149), 0),
    ("BANANEN LOSE", "Bananen", (119, 199), 0), ("AEPFEL ROT 1KG", "Äpfel", (199, 299), 0),
    ("TOMATEN RISPE", "Tomaten", (179, 299), 0), ("GURKE STK", "Gurke", (49, 89), 0),
    ("KARTOFFELN FK 2KG", "Kartoffeln", (199, 349), 0), ("ZWIEBELN 1KG", "Zwiebeln", (99, 159), 0),
    ("SPAGHETTI 500G", "Spaghetti", (79, 179), 0), ("REIS LANGK. 1KG", "Reis", (139, 249), 0),
    ("PASS. TOMATEN", "Passierte Tomaten", (59, 99), 0), ("HAEHN.BRUSTFIL.", "Hähnchenbrust", (499, 799), 0),
    ("MINERALW. MEDIUM", "Mineralwasser", (19, 49), 25), ("APFELSCHORLE 1L", "Apfelschorle", (79, 119), 25),
    ("COLA 1,25L", "Cola", (99, 159), 25), ("KAFFEE GEMAHLEN", "Kaffee", (499, 799), 0),
    ("SPUELMITTEL 450ML", "Spülmittel", (89, 169), 0), ("KUECHENROLLE 4ER", "Küchenrolle", (199, 299), 0),
    ("ZAHNCREME 75ML", "Zahncreme", (59, 129), 0), ("DUSCHGEL SENS.", "Duschgel", (79, 199), 0),
    ("WINDELN GR.4", "Windeln", (499, 899), 0), ("TASCHENTUECHER", "Taschentücher", (99, 199), 0),
]
DRUGSTORE = [g for g in GOODS if g[1] in ("Spülmittel", "Küchenrolle", "Zahncreme", "Duschgel", "Windeln", "Taschentücher", "Kaffee")]

# How each chain prints: the name at the top, the tax mark after a price, where a count goes, the total's word.
CHAINS = {
    "REWE": {"tax": " B", "count": "above", "total": "SUMME", "coupon": "REWE BONUS COUPON"},
    "LIDL": {"tax": " A", "count": "below", "total": "zu zahlen", "coupon": "Lidl Plus Rabatt"},
    "ALDI SUED": {"tax": " A", "count": "inline", "total": "Summe", "coupon": "Rabatt"},
    "NETTO": {"tax": " 1", "count": "above", "total": "SUMME EUR", "coupon": "Coupon"},
    "EDEKA": {"tax": " B", "count": "above", "total": "SUMME", "coupon": "Coupon Rabatt"},
    "dm-drogerie": {"tax": " 1", "count": "inline", "total": "SUMME EUR", "coupon": "dm Coupon"},
    "TANKSTELLE": {"tax": " A", "count": "inline", "total": "Gesamt", "coupon": ""},
}


def money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100},{abs(cents) % 100:02d}"


def plan(seed: int) -> dict:
    """The receipt's content and its answer, from the seed alone."""
    rnd = random.Random(seed)
    chain = rnd.choice(list(CHAINS))
    style = CHAINS[chain]
    day = date(2026, 1, 1) + timedelta(days=rnd.randrange(330))
    lines, items = [], []
    if chain == "TANKSTELLE":
        litres, price = Decimal(rnd.randrange(2000, 5500)) / 100, Decimal(rnd.randrange(1659, 1899)) / 1000
        cents = int((litres * price * 100).quantize(Decimal(1), "ROUND_HALF_UP"))
        lines.append({"text": "Super E10", "cents": cents, "detail": f"{str(litres).replace('.', ',')} l x {str(price).replace('.', ',')} EUR/l"})
        items.append({"name": "Super E10", "everyday": "Benzin", "price": cents / 100})
        if rnd.random() < 0.5:
            c2 = rnd.randrange(149, 349)
            lines.append({"text": "SCHOKORIEGEL", "cents": c2})
            items.append({"name": "SCHOKORIEGEL", "everyday": "Schokoriegel", "price": c2 / 100})
    else:
        pool = DRUGSTORE if chain == "dm-drogerie" else GOODS
        for printed, name, (low, high), deposit in rnd.sample(pool, rnd.randint(4, min(12, len(pool)))):
            each = rnd.randrange(low, high + 1)
            count = rnd.choice([1, 1, 1, 1, 2, 3]) if rnd.random() < 0.3 else 1
            line = {"text": printed, "cents": each * count, "count": count, "each": each}
            lines.append(line)
            item = {"name": printed, "everyday": name, "price": each * count / 100}
            if count > 1:
                item["quantity"] = count
            items.append(item)
            if deposit:
                lines.append({"text": "Pfand", "cents": deposit * count})
                items.append({"name": "Pfand", "price": deposit * count / 100})
        if style["coupon"] and rnd.random() < 0.35:
            off = -rnd.choice([30, 50, 100])
            lines.append({"text": style["coupon"], "cents": off})
            items.append({"name": style["coupon"], "price": off / 100, "coupon": True})
        if chain != "dm-drogerie" and rnd.random() < 0.25:
            back = -25 * rnd.randint(2, 8)
            lines.append({"text": "Leergut", "cents": back})
            items.append({"name": "Leergut", "price": back / 100})
    total = sum(x["cents"] for x in lines)
    return {"seed": seed, "chain": chain, "style": style, "day": day, "time": f"{rnd.randint(8, 20):02d}:{rnd.randrange(60):02d}",
            "lines": lines, "answer": {"store": chain.split()[0].split("-")[0], "date": day.isoformat(), "total": total / 100, "items": items}}


def draw(content: dict) -> Image.Image:
    """The clean receipt, as a till prints it."""
    style, rows = content["style"], []
    big, font = ImageFont.load_default(size=30), ImageFont.load_default(size=22)
    rows.append(("center", content["chain"], big))
    rows += [("center", "Musterstrasse 12", font), ("center", "12345 Musterstadt", font), ("center", "UID Nr. DE000000000", font), ("gap",)]
    rows.append(("right", "EUR", font))
    for line in content["lines"]:
        count, price = line.get("count", 1), money(line["cents"]) + (style["tax"] if line["cents"] > 0 else "")
        if count > 1 and style["count"] == "above":
            rows.append(("left", f"  {count} Stk x {money(line['each'])}", font))
        name = f"{count} x {line['text']}" if count > 1 and style["count"] == "inline" else line["text"]
        rows.append(("both", name, price, font))
        if count > 1 and style["count"] == "below":
            rows.append(("left", f"  {count} x {money(line['each'])}", font))
        if line.get("detail"):
            rows.append(("left", f"  {line['detail']}", font))
    rows += [("rule",), ("both", style["total"], money(sum(x["cents"] for x in content["lines"])), big), ("gap",),
             ("both", "Geg. EC-Karte", money(sum(x["cents"] for x in content["lines"])), font), ("gap",),
             ("left", f"{content['day']:%d.%m.%Y}  {content['time']}  Bon-Nr. {content['seed'] % 9000 + 1000}", font),
             ("center", "Vielen Dank fuer Ihren Einkauf", font)]
    height = 40 + sum(44 if r[0] in ("gap", "rule") else (40 if r[-1] is big else 30) for r in rows)
    image = Image.new("L", (WIDTH, height), 250)
    pen, y = ImageDraw.Draw(image), 20
    for r in rows:
        if r[0] == "gap":
            y += 20
            continue
        if r[0] == "rule":
            pen.line((20, y + 10, WIDTH - 20, y + 10), fill=40, width=2)
            y += 24
            continue
        f = r[-1]
        if r[0] == "center":
            pen.text(((WIDTH - pen.textlength(r[1], font=f)) / 2, y), r[1], font=f, fill=20)
        elif r[0] == "left":
            pen.text((24, y), r[1], font=f, fill=20)
        elif r[0] == "right":
            pen.text((WIDTH - 24 - pen.textlength(r[1], font=f), y), r[1], font=f, fill=20)
        else:
            pen.text((24, y), r[1], font=f, fill=20)
            pen.text((WIDTH - 24 - pen.textlength(r[2], font=f), y), r[2], font=f, fill=20)
        y += 40 if f is big else 30
    return image


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination for the 8 perspective coefficients, so no numpy is needed."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(m[r][col]))
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(n):
            if r != col and m[col][col]:
                f = m[r][col] / m[col][col]
                m[r] = [x - f * y for x, y in zip(m[r], m[col])]
    return [m[i][n] / m[i][i] for i in range(n)]


def perspective(image: Image.Image, rnd: random.Random, strength: float) -> Image.Image:
    w, h = image.size
    d = lambda: rnd.uniform(0, strength) * w  # noqa: E731
    target = [(d(), d()), (w - d(), d()), (w - d(), h - d()), (d(), h - d())]
    source = [(0, 0), (w, 0), (w, h), (0, h)]
    rows, rhs = [], []
    for (x, y), (u, v) in zip(target, source):
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        rhs += [u, v]
    return image.transform((w, h), Image.Transform.PERSPECTIVE, _solve(rows, rhs), Image.Resampling.BICUBIC, fillcolor=110)


def crumple(image: Image.Image, rnd: random.Random, amount: float) -> Image.Image:
    """A creased paper: a grid over the picture, each inner point nudged a little."""
    w, h = image.size
    xs = list(range(0, w, 96)) + [w]
    ys = list(range(0, h, 96)) + [h]
    point = {(i, j): (x + (rnd.uniform(-amount, amount) if 0 < i < len(xs) - 1 else 0),
                      y + (rnd.uniform(-amount, amount) if 0 < j < len(ys) - 1 else 0))
             for i, x in enumerate(xs) for j, y in enumerate(ys)}
    mesh = []
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            quad = point[(i, j)] + point[(i, j + 1)] + point[(i + 1, j + 1)] + point[(i + 1, j)]
            mesh.append(((xs[i], ys[j], xs[i + 1], ys[j + 1]), quad))
    return image.transform((w, h), Image.Transform.MESH, mesh, Image.Resampling.BICUBIC, fillcolor=250)


def shadow(image: Image.Image, rnd: random.Random) -> Image.Image:
    """A hand or phone's shadow across one side, darker towards the edge."""
    w, h = image.size
    mask = Image.linear_gradient("L").resize((w, h)).rotate(rnd.choice([0, 90, 180, 270]), expand=False)
    dark = ImageEnhance.Brightness(image).enhance(rnd.uniform(0.45, 0.7))
    return Image.composite(dark, image, mask.point(lambda v: int(v * rnd.uniform(0.6, 0.9))))


PROBLEMS = ("tilt", "perspective", "crumple", "shadow", "blur", "low_light", "cut_edge")


def photograph(clean: Image.Image, rnd: random.Random) -> tuple[Image.Image, list[str]]:
    """Photo problems, chosen and sized by the seed, on a table-coloured background."""
    chosen = [p for p in PROBLEMS if rnd.random() < 0.4]
    image = ImageOps.expand(clean, border=40, fill=110)
    if "crumple" in chosen:
        image = crumple(image, rnd, rnd.uniform(3, 8))
    if "perspective" in chosen:
        image = perspective(image, rnd, rnd.uniform(0.02, 0.07))
    if "tilt" in chosen:
        image = image.rotate(rnd.uniform(-6, 6), resample=Image.Resampling.BICUBIC, expand=True, fillcolor=110)
    if "shadow" in chosen:
        image = shadow(image, rnd)
    if "blur" in chosen:
        image = image.filter(ImageFilter.GaussianBlur(rnd.uniform(0.6, 1.6)))
    if "low_light" in chosen:
        image = ImageEnhance.Brightness(image).enhance(rnd.uniform(0.5, 0.75))
        image = Image.blend(image, Image.effect_noise(image.size, rnd.uniform(12, 30)).point(lambda v: v // 2), 0.15)
    if "cut_edge" in chosen:  # a few millimetres of the side are off the picture, never a price
        w, h = image.size
        side = rnd.choice(["left", "top", "bottom"])
        cut = int(rnd.uniform(20, 45))
        image = image.crop((cut, 0, w, h) if side == "left" else (0, cut, w, h) if side == "top" else (0, 0, w, h - cut))
    return image.convert("RGB"), chosen


def receipt(seed: int) -> tuple[bytes, dict]:
    """One made-up receipt photo as JPEG bytes, and its answer."""
    content = plan(seed)
    image, problems = photograph(draw(content), random.Random(seed * 7919 + 1))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=88)
    return out.getvalue(), content["answer"] | {"seed": seed, "problems": problems, "synthetic": True}


def build(first: int, count: int, folder: pathlib.Path = OUT) -> list[pathlib.Path]:
    folder.mkdir(parents=True, exist_ok=True)
    made = []
    for seed in range(first, first + count):
        data, answer = receipt(seed)
        name = folder / f"synth-{seed:04d}"
        name.with_suffix(".jpg").write_bytes(data)
        name.with_suffix(".json").write_text(json.dumps(answer, ensure_ascii=False, indent=1), "utf-8")
        made.append(name.with_suffix(".jpg"))
    return made


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--count", type=int, default=50)
    args.add_argument("--first", type=int, default=1)
    args.add_argument("--out", default=str(OUT))
    a = args.parse_args()
    made = build(a.first, a.count, pathlib.Path(a.out))
    print(f"{len(made)} receipts in {a.out} (seeds {a.first} to {a.first + a.count - 1})")


if __name__ == "__main__":
    main()
