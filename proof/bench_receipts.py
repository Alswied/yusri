# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Measures whole receipt reads through the real /api/scan code, with the same model, for several configurations.

    .venv/bin/python proof/bench_receipts.py run LABEL --configs baseline,other --rounds 3 [--receipts a,b] [--cold] [--language en]
        [--ollama http://127.0.0.1:11434] [--model qwen3.5:4b]
    .venv/bin/python proof/bench_receipts.py run synth-LABEL --set synth [--synth-count 50]   # the made-up receipts (ML0)
    .venv/bin/python proof/bench_receipts.py report LABEL

Every run uses an empty temporary database, so the family's records are never touched. Configurations take turns in
every round to even out order effects. Timings and scores go to proof/results/bench-LABEL.private.json, which is never
committed because it holds receipt text. No image is written anywhere. Each state records the machine (chip, memory,
Ollama version) and each run the least memory left free on this computer while the receipt was read.
"""

import argparse
import base64
import copy
import json
import pathlib
import re
import statistics
import sys
import tempfile
import time

import httpx
import psutil

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))  # the app itself, not a copy of it
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from fastapi.testclient import TestClient  # noqa: E402
from scoring import score_receipt  # noqa: E402

from household import receipts  # noqa: E402
from machine import Watch, describe  # noqa: E402
from machine import label as machine_label  # noqa: E402
from household.server import create_app  # noqa: E402

FOLDER = pathlib.Path(__file__).parent / "receipts"
OUT = pathlib.Path(__file__).parent / "results"
OLLAMA, MODEL = receipts.OLLAMA, receipts.MODEL  # changed by --ollama and --model
TIMED = ("total_duration", "load_duration", "prompt_eval_count", "prompt_eval_duration", "eval_count", "eval_duration", "done_reason")
SCHEMAS = {id(receipts.SCHEMA): "main", id(receipts.SORT_SCHEMA): "sort", id(receipts.SAVINGS_SCHEMA): "savings",
           id(receipts.DETAILS_SCHEMA): "details", id(receipts.TRANSLATE_SCHEMA): "translate"}
real_prepare, real_coupons = receipts.prepare, receipts.apply_coupons

# One change from the baseline each. `options` and `keep_alive` go to the model. The rest are read by BenchReader.
CONFIGS = {
    "shipped": {},  # the app as it stands
    "baseline": {"separate": True},  # before: separate looks for barcodes and counts, with no check for stray barcodes
    "no_presence_penalty": {"options": {"presence_penalty": 0}},
    "side_1280": {"max_side": 1280},
    "side_1024": {"max_side": 1024},
    "ctx_3072": {"options": {"num_ctx": 3072}},
    "barcodes_if_seen": {"barcodes": "if_seen"},
    "merged_pass": {"merged": True},
    "chain": {"reuse": "chain"},
    "anchor": {"reuse": "anchor"},
    "anchor_merged": {"reuse": "anchor", "merged": True},
    "anchor_merged_no_barcode_field": {"reuse": "anchor", "merged": True, "main": "no_barcode"},
    "resume": {"reuse": "resume"},
    "resume_merged": {"reuse": "resume", "merged": True},
    "no_barcode_field": {"main": "no_barcode"},
    "price_pattern": {"main": "pattern"},
    # ML5: preparing the photo, one step at a time, and reading a receipt that doesn't add up twice
    "prep_crop": {"prep": ["crop"]},
    "prep_deskew": {"prep": ["deskew"]},
    "prep_contrast": {"prep": ["contrast"]},
    "prep_strips": {"prep": ["strips"]},
    "prep_all": {"prep": ["crop", "deskew", "contrast", "strips"]},
    "reread": {"reread": True},
    "cascade": {"bigger": "qwen3.5:9b"},  # ML6: the bigger model a receipt that doesn't add up goes to
    "cascade_4b": {"bigger": "qwen3.5:4b"},  # ML6 measured with --model qwen3.5:2b: the small model rescued by the 4b
}
ANCHOR = "Here is a receipt."
# The two follow-ups the baseline used, kept so it can still be measured.
COUNTS_PROMPT = """Each article line on this receipt ends with a price and then one more digit, for example 4,00 1. For each numbered
article, copy the digit after its price.\n"""
COUNTS_SCHEMA = {"type": "object", "properties": {"lines": {"type": "array", "items": {"type": "object", "properties": {
    "number": {"type": "integer"}, "digit": {"type": "string"}}, "required": ["number", "digit"]}}}, "required": ["lines"]}
BARCODES_PROMPT = "For each numbered article below, copy the long number printed next to it on this receipt, or null if there is none.\n"
BARCODES_SCHEMA = {"type": "object", "properties": {"lines": {"type": "array", "items": {"type": "object", "properties": {
    "number": {"type": "integer"}, "barcode": {"type": ["string", "null"]}}, "required": ["number", "barcode"]}}}, "required": ["lines"]}
SCHEMAS[id(BARCODES_SCHEMA)], SCHEMAS[id(COUNTS_SCHEMA)] = "barcodes", "counts"
MERGED_PROMPT = """For each numbered article below, copy the long number printed next to it on this receipt, or null if there is none,
and the digit printed right after its price, or null if there is none.\n"""
MERGED_SCHEMA = {"type": "object", "properties": {"lines": {"type": "array", "items": {"type": "object", "properties": {
    "number": {"type": "integer"}, "barcode": {"type": ["string", "null"]}, "digit": {"type": ["string", "null"]}},
    "required": ["number", "barcode", "digit"]}}}, "required": ["lines"]}
SCHEMAS[id(MERGED_SCHEMA)] = "merged"


def main_schema(kind: str) -> dict:
    if kind == "base":
        return receipts.SCHEMA
    schema = copy.deepcopy(receipts.SCHEMA)
    lines = schema["properties"]["items"]["items"]["properties"]
    if kind == "no_barcode":
        del lines["barcode"]
    else:
        lines["price"]["pattern"] = "^-?[0-9]{1,4}[,.][0-9]{2}( ?[A-Z*€-]{0,3})$"
        schema["properties"]["total"]["type"] = "string"
        schema["properties"]["total"]["pattern"] = "^[0-9]{1,5}[,.][0-9]{2}( ?[€A-Z]{0,3})$"
    SCHEMAS[id(schema)] = "main"
    return schema


class BenchReader(receipts.Reader):
    """The app's own reader, with each call timed. A config can skip a later pass, and nothing else changes."""

    def __init__(self, config: dict):
        super().__init__(OLLAMA, MODEL)
        self.config, self.calls, self.prepare_seconds, self.before = config, [], 0.0, []
        self.prep_steps, self.reread = config.get("prep", []), config.get("reread", False)
        self.bigger = config.get("bigger")

    def send(self, body: dict) -> dict:
        body = body | {"options": body["options"] | self.config.get("options", {})}
        if "keep_alive" in self.config:
            body["keep_alive"] = self.config["keep_alive"]
        start = time.monotonic()
        answer = super().send(body)
        seconds = time.monotonic() - start
        # `model` is the name the request carried, so a cascade run can be proved rather than argued from a load time:
        # the ML6 configs swap the reader's model for one receipt, and without this the record looked the same either way.
        self.calls.append({"step": SCHEMAS.get(id(body.get("format")), "other"), "model": body.get("model"),
                           "image": any("images" in m for m in body["messages"]),
                           "seconds": round(seconds, 2), "content": answer["message"]["content"], "thinking": bool(answer["message"].get("thinking")),
                           **{k: answer.get(k) for k in TIMED}})
        return answer

    def on_image(self, schema: dict, text: str, image: str, longest: int = -1) -> dict:
        """One question about the photo. `chain` and `anchor` keep what went before, so the model needn't read the photo again."""
        reuse = self.config.get("reuse")
        if reuse == "chain":
            messages = self.history + [{"role": "user", "content": text} | ({} if self.history else {"images": [image]})]
        elif reuse == "anchor":
            messages = [{"role": "user", "content": ANCHOR, "images": [image]}, {"role": "assistant", "content": "OK"}, {"role": "user", "content": text}]
        elif reuse == "resume" and text != receipts.PROMPT:  # the first question stays word for word, and later ones start after it
            messages = [{"role": "user", "content": receipts.PROMPT, "images": [image]}, {"role": "assistant", "content": "OK"}, {"role": "user", "content": text}]
        else:
            messages = [{"role": "user", "content": text, "images": [image]}]
        answer = self.ask(schema, messages, longest)
        if reuse == "chain":
            self.history = messages + [{"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)}]
        return answer

    def read(self, data: bytes, filename: str = "", country: dict | None = None) -> dict:
        c = self.config
        if not ({"separate", "barcodes", "merged", "reuse", "main"} & set(c)):
            return super().read(data, filename, country)
        image = base64.b64encode(receipts.prepare(data, filename)).decode()
        self.history = []
        with self.lock:
            if c.get("reuse") == "anchor":
                self.send({"model": self.model, "stream": False, "think": False, "keep_alive": "10m", "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 1},
                           "messages": [{"role": "user", "content": ANCHOR, "images": [image]}]})
            try:
                draft = receipts.draft_from(self.on_image(main_schema(c.get("main", "base")), receipts.PROMPT, image))
            except (httpx.HTTPError, ValueError, KeyError) as exc:
                raise receipts.ReaderError("model_unavailable") from exc
            if not c.get("reuse"):
                self.sort(draft)
            if not receipts.adds_up(draft):
                self.attempt(self.savings, draft, image)
            ones = all(line["quantity"] == 1 for line in draft["lines"])
            lines = [x for x in draft["lines"] if x["price_cents"] > 0 and x["price_terms"] != "coupon"]
            listing = "\n".join(f"{i}. {x['name']}" for i, x in enumerate(lines))
            if c.get("merged"):
                found = self.attempt(self.on_image, MERGED_SCHEMA, MERGED_PROMPT + listing, image, 60 * len(lines) + 40) or {}
                self.barcodes_from(found.get("lines", []), lines)
                if ones:
                    self.counts_from(found.get("lines", []), lines)
            else:
                if c.get("barcodes") != "if_seen" or any(x.get("barcode") for x in draft["raw"].get("items", [])):
                    self.barcodes_from((self.attempt(self.on_image, BARCODES_SCHEMA, BARCODES_PROMPT + listing, image, 50 * len(lines) + 40) or {}).get("lines", []), lines)
                if ones:
                    self.counts_from((self.attempt(self.on_image, COUNTS_SCHEMA, COUNTS_PROMPT + listing, image, 25 * len(lines) + 40) or {}).get("lines", []), lines)
            if c.get("reuse"):
                self.sort(draft)
            receipts.apply_coupons(draft)
        return draft

    def attempt(self, step, *args):
        """As in the app: a later pass that fails costs nothing."""
        try:
            return step(*args)
        except (httpx.HTTPError, ValueError, KeyError):
            return None

    def savings(self, draft: dict, image: str) -> None:
        found = self.on_image(receipts.SAVINGS_SCHEMA, receipts.SAVINGS_PROMPT, image, 400).get("savings", [])
        extra = receipts.draft_from({"items": [{"name": s.get("name"), "price": s.get("amount")} for s in found]})["lines"]
        for line in extra:
            line["price_cents"], line["price_terms"] = -abs(line["price_cents"]), "coupon"
        if sum(x["price_cents"] for x in draft["lines"] + extra) == draft["total_cents"]:
            draft["lines"] += extra

    def barcodes_from(self, found: list[dict], lines: list[dict]) -> None:
        for row in found:
            if 0 <= row.get("number", -1) < len(lines) and receipts.real_barcode(row.get("barcode")):
                lines[row["number"]]["barcode"] = row["barcode"]

    def counts_from(self, found: list[dict], lines: list[dict]) -> None:
        counts = {r["number"]: int(r["digit"]) for r in found if re.fullmatch(r"\d{1,2}", str(r.get("digit"))) and 0 <= r.get("number", -1) < len(lines)}
        if len(counts) < len(lines) or sum(n == 1 for n in counts.values()) * 2 < len(lines):
            return
        for number, count in counts.items():
            if count > 1:
                lines[number]["quantity"] = count


def expected_shares(truth: dict) -> list[int]:
    """What the app's own coupon code does with the right answers."""
    lines = [{"name": t.get("printed", t["name"]), "price_cents": round(t["price"] * 100), "quantity": t.get("quantity", 1),
              "price_terms": "coupon" if t.get("coupon") else "normal"} for t in truth["items"]]
    draft = {"lines": lines}
    real_coupons(draft)
    return [x["discount_cents"] for x in draft["lines"] if x.get("discount_cents")]


def raw_lines(calls: list[dict]) -> list[dict]:
    """What the first look copied, before any code but the reading of the price."""
    main = next((c for c in calls if c["step"] == "main"), None)
    if not main:
        return []
    found = json.loads(main["content"])
    return [{"name": str(x.get("name") or ""), "cents": receipts.cents(x.get("price")) or 0, "quantity": x.get("quantity"), "barcode": x.get("barcode")}
            for x in found.get("items") or []]


def scan(config: dict, photo: pathlib.Path, truth: dict, language: str) -> dict:
    reader = BenchReader(config)

    def timed_prepare(data, filename="", largest=None):
        start = time.monotonic()
        out = real_prepare(data, filename, largest or config.get("max_side", receipts.MAX_SIDE))
        reader.prepare_seconds += time.monotonic() - start
        return out

    def snapshot(draft):
        reader.before = copy.deepcopy(draft["lines"])
        real_coupons(draft)

    receipts.prepare, receipts.apply_coupons = timed_prepare, snapshot
    with tempfile.TemporaryDirectory() as folder:
        client = TestClient(create_app(pathlib.Path(folder), reader), base_url="http://localhost")  # only home names are answered
        reader.url, reader.model, reader.guard = OLLAMA, MODEL, None  # measure the asked model, even when memory is low
        # create_app reads the `reading` setting from its empty database and sets these to the shipped values, which
        # wiped the config: every prep/reread/cascade config measured the shipped path and scored the same (found on
        # 11 December 2026, which is why the 10 December ML5 run in the proof test measured nothing). Set them back here,
        # after the app has had its say. tests/test_bench_receipts.py keeps this from switching itself off again.
        reader.prep_steps, reader.reread = config.get("prep", []), config.get("reread", False)
        reader.bigger = config.get("bigger")
        start = time.monotonic()
        with Watch() as memory:
            r = client.post("/api/scan", files={"file": (photo.name, photo.read_bytes())}, data={"language": language})
        seconds = time.monotonic() - start
    receipts.prepare, receipts.apply_coupons = real_prepare, real_coupons
    run = {"seconds": round(seconds, 2), "lowest_free_gb": memory.lowest_gb, "prepare_seconds": round(reader.prepare_seconds, 2), "status": r.status_code, "calls": reader.calls}
    if r.status_code != 200:
        return run | {"score": None}
    final = r.json()
    before = [{"name": x["raw_name"], "cents": x["price_cents"], "quantity": x["quantity"], "barcode": x["barcode"]} for x in reader.before or final["lines"]]
    run["score"] = score_receipt(raw_lines(reader.calls), before, final, truth, expected_shares(truth))
    run["quantities"] = [x["quantity"] for x in final["lines"]]
    run["before"], run["final"] = before, {k: final[k] for k in ("lines", "total_cents", "date", "store", "branch", "adds_up")}
    return run


def state() -> dict:
    tags = httpx.get(f"{OLLAMA}/api/tags").json()["models"]
    digest = next(m["digest"] for m in tags if m["name"] == MODEL)
    swap = f"{psutil.swap_memory().used / 1024 ** 3:.2f} GB used"  # the same on macOS and Linux (sysctl is macOS only)
    held = [{"name": m["name"], "gb": round(m["size"] / 1e9, 2), "vram_gb": round(m.get("size_vram", 0) / 1e9, 2)} for m in httpx.get(f"{OLLAMA}/api/ps").json()["models"]]
    return {"machine": describe(OLLAMA), "model": MODEL, "digest": digest, "ollama": httpx.get(f"{OLLAMA}/api/version").json()["version"], "swap": swap, "held": held, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}


def unload() -> None:
    httpx.post(f"{OLLAMA}/api/generate", json={"model": MODEL, "keep_alive": 0}, timeout=30).raise_for_status()
    time.sleep(2)


def fresh_memory() -> None:
    """The model keeps saved states of recent prompts, so a repeat of the same photo would look unfairly fast.
    A real receipt is new each time, so each run starts warm but with nothing saved."""
    unload()
    httpx.post(f"{OLLAMA}/api/chat", timeout=120, json={"model": MODEL, "stream": False, "think": False, "keep_alive": "10m",
                                                        "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 1}, "messages": [{"role": "user", "content": "Hello"}]}).raise_for_status()


def run(args) -> None:
    names = args.configs.split(",")
    folder = FOLDER
    if args.set == "synth":  # made-up receipts (ML0): built from their seeds when missing, the same on every computer
        import synth_receipts
        folder = synth_receipts.OUT
        if len(list(folder.glob("*.json"))) < args.synth_count:
            synth_receipts.build(1, args.synth_count, folder)
    photos = sorted(p for p in folder.glob("*") if p.suffix.casefold() != ".json")
    if args.set == "synth":
        # Seeds 1..synth-count, and no more. The folder keeps every receipt ever built, so without this a smaller
        # run still read all of them: asked for 2 on 9 December 2026 and it read 50, half an hour instead of a
        # minute. Seeds are in order, so this is the first N of the published set, not a different set.
        photos = photos[: args.synth_count]
    if args.receipts:
        photos = [p for p in photos if p.stem in args.receipts.split(",")]
    unread = [p.name for p in photos if not p.with_suffix(".json").exists()]  # new receipts no person has written answers for yet
    if unread:
        print(f"skipped, no answers yet: {len(unread)} ({', '.join(unread[:3])}…)")
    photos = [p for p in photos if p.with_suffix(".json").exists()]
    if not photos:
        # It used to end here without a word, writing a result file with an empty `runs` list: on 12 December 2026 a
        # cascade run looked like it had finished in a minute, and the folder of receipts had been deleted meanwhile.
        sys.exit(f"Nothing to read in {folder}: no photo there has answers beside it, so there is nothing to measure.")
    path = OUT / f"bench-{args.label}.private.json"
    result = json.loads(path.read_text("utf-8")) if path.exists() else {"runs": [], "states": []}
    result.setdefault("configs", {}).update({n: CONFIGS[n] for n in names})
    budget = time.monotonic() + args.hours * 3600
    for number in range(args.rounds):
        result["states"].append(state())
        for i, photo in enumerate(photos):
            for n in names[(number + i) % len(names):] + names[:(number + i) % len(names)]:
                if time.monotonic() > budget:
                    print("Out of time")
                    path.write_text(json.dumps(result, ensure_ascii=False), "utf-8")
                    return
                unload() if args.cold else fresh_memory()
                truth = json.loads(photo.with_suffix(".json").read_text("utf-8"))
                row = scan(CONFIGS[n], photo, truth, args.language)
                result["runs"].append({"config": n, "receipt": photo.stem, "round": number, "cold": args.cold, "language": args.language} | row)
                s = row["score"]
                print(f"{number} {n} {photo.stem}: {row['seconds']:.1f}s " + (f"lines {s['B']['right']}/{s['B']['truth']} perfect {s['perfect']}" if s else f"status {row['status']}"), flush=True)
                path.write_text(json.dumps(result, ensure_ascii=False), "utf-8")
    result["states"].append(state())
    path.write_text(json.dumps(result, ensure_ascii=False), "utf-8")


def add(tally: dict, part: dict) -> None:
    for k, v in part.items():
        if isinstance(v, (int, bool)) and not isinstance(v, type(None)):
            tally[k] = tally.get(k, 0) + int(v)


def report(label: str) -> None:
    result = json.loads((OUT / f"bench-{label}.private.json").read_text("utf-8"))
    print("machines", {machine_label(s["machine"]) for s in result["states"] if "machine" in s}, "models", {s.get("model") for s in result["states"]})
    print("digests", {s["digest"][:12] for s in result["states"]}, "ollama", {s["ollama"] for s in result["states"]})
    print("swap", result["states"][0]["swap"], "->", result["states"][-1]["swap"], "held", result["states"][-1]["held"])
    configs = list(dict.fromkeys(r["config"] for r in result["runs"]))
    for n in configs:
        rows = [r for r in result["runs"] if r["config"] == n]
        good = [r for r in rows if r["score"]]
        a, b, top = {}, {}, {}
        for r in good:
            add(a, r["score"]["A"])
            add(b, r["score"]["B"])
            add(top, {k: bool(r["score"][k]) for k in ("total", "date", "store", "adds_up", "perfect")})
        times = sorted(r["seconds"] for r in rows)
        branch = [r["score"]["branch"] for r in good if r["score"]["branch"] is not None]
        coupons = [r["score"]["coupons"] for r in good if r["score"]["coupons"] is not None]
        print(f"\n== {n}: {len(rows)} runs of {len({r['receipt'] for r in rows})} receipts, {len(rows) - len(good)} failed")
        print(f" time median {statistics.median(times):.1f}s, worst {times[-1]:.1f}s, sum {sum(times):.0f}s")
        free = [r["lowest_free_gb"] for r in rows if r.get("lowest_free_gb") is not None]
        if free:
            print(f" memory left free while reading: lowest {min(free):.1f} GB, median {statistics.median(free):.1f} GB")
        print(f" raw   right {a.get('right', 0)}/{a.get('truth', 0)} omitted {a.get('omitted', 0)} misread {a.get('misread_name', 0)} price {a.get('wrong_price', 0)} dup {a.get('duplicates', 0)} extra {a.get('extra', 0)} qty {a.get('quantity_right', 0)}/{a.get('quantity_checked', 0)} barcode {a.get('barcode_right', 0)}/{a.get('barcode_checked', 0)}")
        print(f" final right {b.get('right', 0)}/{b.get('truth', 0)} omitted {b.get('omitted', 0)} misread {b.get('misread_name', 0)} price {b.get('wrong_price', 0)} dup {b.get('duplicates', 0)} extra {b.get('extra', 0)} qty {b.get('quantity_right', 0)}/{b.get('quantity_checked', 0)} barcode {b.get('barcode_right', 0)}/{b.get('barcode_checked', 0)} wrong {b.get('barcode_wrong', 0)} missing {b.get('barcode_missing', 0)} invented {b.get('barcode_invented', 0)}")
        print(f" totals {top.get('total', 0)} dates {top.get('date', 0)} stores {top.get('store', 0)} adds_up {top.get('adds_up', 0)} perfect {top.get('perfect', 0)} of {len(good)}; branch {sum(branch)}/{len(branch)} coupons {sum(coupons)}/{len(coupons)}")
        steps = {}
        for r in rows:
            for c in r["calls"]:
                steps.setdefault(c["step"], []).append(c)
        for step, calls in steps.items():
            print(f"   {step}: {len(calls)} calls, median {statistics.median(c['seconds'] for c in calls):.1f}s, sum {sum(c['seconds'] for c in calls):.0f}s, "
                  f"prompt {statistics.median(c.get('prompt_eval_count') or 0 for c in calls):.0f} tok in {statistics.median((c.get('prompt_eval_duration') or 0) / 1e9 for c in calls):.1f}s, "
                  f"output {statistics.median(c.get('eval_count') or 0 for c in calls):.0f} tok in {statistics.median((c.get('eval_duration') or 0) / 1e9 for c in calls):.1f}s, load {max((c.get('load_duration') or 0) / 1e9 for c in calls):.1f}s, "
                  f"cut off {sum(c.get('done_reason') == 'length' for c in calls)}, thinking {sum(c['thinking'] for c in calls)}")
    print("\nPer receipt, median seconds and fully right runs:")
    for receipt in sorted({r["receipt"] for r in result["runs"]}):
        cells = []
        for n in configs:
            rows = [r for r in result["runs"] if r["config"] == n and r["receipt"] == receipt]
            if rows:
                cells.append(f"{n} {statistics.median(r['seconds'] for r in rows):.0f}s {sum(bool(r['score'] and r['score']['perfect']) for r in rows)}/{len(rows)} right {min((r['score']['B']['right'] if r['score'] else 0) for r in rows)}/{rows[0]['score']['B']['truth'] if rows[0]['score'] else '?'}")
        print(f" {receipt}: " + " | ".join(cells))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="what", required=True)
    go = sub.add_parser("run")
    go.add_argument("label")
    go.add_argument("--configs", default="baseline")
    go.add_argument("--rounds", type=int, default=1)
    go.add_argument("--receipts", default="")
    go.add_argument("--language", default="de")
    go.add_argument("--cold", action="store_true")
    go.add_argument("--hours", type=float, default=3)
    go.add_argument("--ollama", default=OLLAMA, help="where Ollama runs, for a model on another computer")
    go.add_argument("--model", default=MODEL)
    go.add_argument("--set", choices=("real", "synth"), default="real", help="the family's receipts, or the made-up ones (synth_receipts.py)")
    go.add_argument("--synth-count", type=int, default=50)
    show = sub.add_parser("report")
    show.add_argument("label")
    args = parser.parse_args()
    if args.what == "run":
        OLLAMA, MODEL = args.ollama, args.model
    run(args) if args.what == "run" else report(args.label)
