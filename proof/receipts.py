# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Proof test: can a small local model read receipts and Rechnungen?

    .venv/bin/python proof/receipts.py gemma4:e2b qwen3.5:4b

Put photos or PDFs in proof/receipts/ (never committed). Each reply is checked by adding up its lines
and comparing them with the total. A file named like a receipt plus `.json` holds the right answers.
"""

import base64
import io
import json
import pathlib
import re
import sys
import time

import httpx
from PIL import Image, ImageOps

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))  # the app itself, not a copy of it
from household.receipts import prepare  # noqa: E402

FOLDER = pathlib.Path(__file__).parent / "receipts"
OUT = pathlib.Path(__file__).parent / "results"
MAX_SIDE = 1600
SCHEMA = {
    "type": "object",
    "properties": {
        "store": {"type": ["string", "null"]},
        "date": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
        "total": {"type": ["string", "null"], "description": "exactly as printed"},
        "items": {"type": "array", "items": {
            "type": "object",
            "properties": {"name": {"type": "string"}, "quantity": {"type": ["number", "null"]},
                           "price": {"type": "string", "description": "line total, exactly as printed"}},
            "required": ["name", "price"]}},
    },
    "required": ["store", "date", "total", "items"],
}
PROMPT = """Read this receipt or invoice. Copy each purchased line exactly as printed, with its line total.
Copy prices and the total exactly as printed, such as 1,29 or -1,00. Skip tax summaries, payment lines and
card details."""


def euros(text):
    """Code turns printed prices into numbers: models cut "1,29" down to 1 when asked for a number.
    It finds the amount inside whatever was copied, such as "1,29 B", "-1,00" or "1,00-"."""
    t = str(text or "")
    m = re.search(r"\d{1,3}(?:[.\s]\d{3})*[.,]\d{2}|\d+", t)
    if not m:
        return None
    digits = re.sub(r"[.\s](?=\d{3}\b)", "", m[0]).replace(",", ".")
    negative = "-" in t[:m.start()] or t[m.end():].lstrip().startswith("-")
    return round(-float(digits) if negative else float(digits), 2)


SUMMARY_LINE = re.compile(r"^\W*(?:zwi\w*\.?\s*summe|zwischensumme|summe|gesamt|total|zu zahlen|bar|bargeld|gegeben|"
                          r"zur[üu]ck|r[üu]ckgeld|karte|ec[- ]?cash|mwst|netto|brutto)\b", re.I)


def pages(path):
    """A receipt as PNG bytes, however it arrived: the app's own step reads iPhone photos and the first page of a PDF."""
    image = Image.open(io.BytesIO(prepare(path.read_bytes(), path.name)))
    image = ImageOps.exif_transpose(image).convert("RGB")  # iPhone photos store their rotation separately
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    data = io.BytesIO()
    image.save(data, "PNG")
    return data.getvalue()


def read(client, model, image):
    r = client.post("http://127.0.0.1:11434/api/chat", json={
        "model": model, "stream": False, "think": False, "format": SCHEMA, "keep_alive": "10m",
        "options": {"temperature": 0, "num_ctx": 4096},
        "messages": [{"role": "user", "content": PROMPT, "images": [base64.b64encode(image).decode()]}]})
    r.raise_for_status()
    found = json.loads(r.json()["message"]["content"])
    found["total"] = euros(found.get("total"))
    found["items"] = [i | {"price": euros(i.get("price"))} for i in found.get("items", [])
                      if euros(i.get("price")) is not None and not SUMMARY_LINE.match(i.get("name", ""))]
    return found


def iso_date(text):
    t = str(text or "")
    if m := re.search(r"(\d{4})[-./](\d{2})[-./](\d{2})", t):
        return f"{m[1]}-{m[2]}-{m[3]}"
    if m := re.search(r"(\d{2})\.(\d{2})\.(\d{2,4})", t):
        return f"{m[3] if len(m[3]) == 4 else '20' + m[3]}-{m[2]}-{m[1]}"
    return None


def score(found, answer):
    """Lines right out of the lines on the receipt: the price matches and so does the key word in the name."""
    missing = list(answer["items"])
    right = 0
    for line in found.get("items", []):
        for want in missing:
            if abs(line["price"] - want["price"]) < 0.005 and want["name"].split()[0].casefold() in line["name"].casefold():
                missing.remove(want)
                right += 1
                break
    return right, len(answer["items"]), len(found.get("items", [])) - right


def main(models):
    files = sorted(p for p in FOLDER.glob("*") if p.suffix.casefold() in (".jpg", ".jpeg", ".png", ".heic", ".pdf"))
    if not files:
        print(f"Put receipts in {FOLDER}")
        return
    OUT.mkdir(exist_ok=True)
    client = httpx.Client(timeout=300)
    for model in models:
        print(f"\n=== {model}")
        rows = []
        tally = {"receipts": 0, "perfect": 0, "lines": 0, "right": 0, "extra": 0, "totals": 0, "dates": 0, "dated": 0,
                 "flagged": 0, "missed": 0, "seconds": []}
        for path in files:
            start = time.time()
            try:
                found = read(client, model, pages(path))
            except ValueError:
                found = {"items": []}
            seconds = time.time() - start
            lines = round(sum(i["price"] for i in found["items"]), 2)
            total = found.get("total")
            adds_up = total is not None and abs(lines - total) < 0.005
            note = "adds up" if adds_up else f"DOES NOT ADD UP: lines {lines}, total {total}"
            answers = path.with_suffix(".json")
            if answers.exists():
                answer = json.loads(answers.read_text("utf-8"))
                right, want, extra = score(found, answer)
                total_ok = total is not None and abs(total - answer["total"]) < 0.005
                date_ok = answer["date"] is None or iso_date(found.get("date")) == answer["date"]
                store_ok = answer["store"].casefold() in str(found.get("store")).casefold()
                perfect = right == want and not extra and total_ok
                note += f" | lines {right}/{want}, extra {extra}, total {'ok' if total_ok else 'WRONG'}, date {'ok' if date_ok else 'WRONG'}, store {'ok' if store_ok else 'WRONG'}"
                tally["receipts"] += 1
                tally["perfect"] += perfect
                tally["lines"] += want
                tally["right"] += right
                tally["extra"] += extra
                tally["totals"] += total_ok
                tally["dates"] += date_ok and answer["date"] is not None
                tally["dated"] += answer["date"] is not None
                tally["flagged"] += not perfect and not adds_up  # the check caught it
                tally["missed"] += not perfect and adds_up  # wrong, yet it added up
                tally["seconds"].append(seconds)
            print(f"{path.name}: {seconds:.0f}s, {len(found['items'])} lines, {note}", flush=True)
            rows.append({"file": path.name, "seconds": round(seconds, 1), "found": found})
        times = sorted(tally.pop("seconds"))
        print(f"SUMMARY {tally}, median {times[len(times) // 2]:.0f}s, slowest {times[-1]:.0f}s", flush=True)
        # Not committed: receipts are private (see .gitignore).
        (OUT / f"receipts-{model.replace(':', '-')}.private.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), "utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
