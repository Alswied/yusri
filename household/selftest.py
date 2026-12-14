# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A short self-test of a model on this computer or the AI server (AI3), on made-up receipts only.

A model is judged by reading the same few made-up receipts from `household/synth.py` (never the family's photos) with
the app's own reading steps: how many lines it gets right (the price to the cent and the printed name nearly the
same), how many totals, and the seconds per receipt. Each result is kept per model and computer, with the test's
version, so a later model is compared with the same test. Yusri suggests switching only when a tested model beats the
one in use on the same test, and the person decides. A model that failed the test is never suggested.
"""

import statistics
import threading
import time
from difflib import SequenceMatcher

import httpx

from . import db, receipts, synth

SEEDS = (11, 23, 37, 48, 52)  # five made-up receipts of different chains and photo problems
VERSION = 1  # change with SEEDS or the scoring, so old results aren't compared with new ones
PASS = 0.5  # a model that gets fewer than half the lines right failed the test
_running: dict = {}
_lock = threading.Lock()


def products(answer: dict) -> list[dict]:
    return [x for x in answer["items"] if not x.get("coupon")]


def right_lines(draft: dict, answer: dict) -> int:
    """Lines read right: the price to the cent (before a coupon was shared onto it) and the printed name nearly the
    same, each line counted once. Coupons themselves aren't lines: the app shares them out."""
    left = list(draft.get("lines") or [])
    right = 0
    for item in products(answer):
        cents = round(item["price"] * 100)
        for line in left:
            if line["price_cents"] + line.get("discount_cents", 0) == cents and SequenceMatcher(None, line["name"].casefold(), item["name"].casefold()).ratio() >= 0.6:
                left.remove(line)
                right += 1
                break
    return right


def reader_like(base, model: str, where: str):
    """A reader that reads like the family's, with another model, here or on the AI server. It shares the family's
    lock, so a scan that comes in waits only for the receipt being read, not for the whole test."""
    r = receipts.Reader(base.url, model)
    r.lock = base.lock
    r.keep_alive, r.timeout, r.guard = getattr(base, "keep_alive", "10m"), getattr(base, "timeout", 180), getattr(base, "guard", None)
    r.prep_steps, r.reread, r.bigger = list(getattr(base, "prep_steps", []) or []), getattr(base, "reread", False), None
    if where == "other":
        r.other, r.other_model, r.other_ok = base.other, model, True
    else:
        r.other, r.other_model = None, None
    return r


def run(reader, progress=lambda done: None) -> dict:
    """Reads the made-up receipts and adds up the result. A model that doesn't answer stops the test."""
    lines = right = totals = 0
    seconds = []
    for n, seed in enumerate(SEEDS):
        data, answer = synth.receipt(seed)
        lines += len(products(answer))
        started = time.monotonic()
        try:
            draft = reader.read(data, f"made-up-{seed}.jpg")
        except receipts.ReaderError as exc:
            return {"ok": False, "error": str(exc) or "model_unavailable", "receipts": n, "lines": lines, "lines_right": right}
        except (httpx.HTTPError, ValueError, KeyError):
            return {"ok": False, "error": "model_unavailable", "receipts": n, "lines": lines, "lines_right": right}
        seconds.append(time.monotonic() - started)
        right += right_lines(draft, answer)
        totals += draft.get("total_cents") == round(answer["total"] * 100)
        progress(n + 1)
    ok = right >= PASS * lines
    return {"ok": ok, "error": None if ok else "too_few_right", "receipts": len(SEEDS), "lines": lines, "lines_right": right,
            "totals_right": totals, "seconds": round(statistics.median(seconds), 1)}


def save(conn, model: str, place: str, result: dict) -> dict:
    row = {"model": model, "place": place, "version": VERSION, "at": db.now(), **result}
    with db.tx(conn):
        conn.execute("INSERT INTO model_tests (model, place, version, receipts, lines, lines_right, totals_right, seconds, ok, error, at) "
                     "VALUES (:model, :place, :version, :receipts, :lines, :lines_right, :totals_right, :seconds, :ok, :error, :at)",
                     {"totals_right": None, "seconds": None} | row)
    return row


def latest(conn, place: str) -> dict[str, dict]:
    """Each model's newest result on this computer (or AI server) with the current test."""
    rows = conn.execute("SELECT * FROM model_tests WHERE place = ? AND version = ? ORDER BY id", (place, VERSION)).fetchall()
    return {r["model"]: {k: r[k] for k in r.keys() if k not in ("id", "place")} | {"ok": bool(r["ok"])} for r in rows}


def suggestion(results: dict[str, dict], active: str | None) -> dict | None:
    """A tested model to switch to, only when it beats the one in use on the same test: more lines right and not much
    slower, or as many right and clearly faster. With the one in use untested, or nothing better, nothing."""
    now = results.get(active)
    if not now:
        return None
    best = None
    for model, r in results.items():
        if model == active or not r["ok"]:
            continue
        more = r["lines_right"] - now["lines_right"] if now["ok"] else r["lines_right"]
        faster = round((now["seconds"] or 0) - (r["seconds"] or 0)) if now["ok"] and now["seconds"] and r["seconds"] else 0
        better = (more > 0 and (not now["ok"] or r["seconds"] <= now["seconds"] * 1.5)) or \
                 (more == 0 and now["ok"] and faster >= max(5, 0.2 * now["seconds"]))
        if better and (best is None or (more, faster) > (best["more_right"], best["faster_s"])):
            best = {"model": model, "more_right": more, "faster_s": faster}
    return best


def start(key: str, job) -> dict:
    """One test at a time; it runs in the background and the page asks how far it is."""
    with _lock:
        current = _running.get("state")
        if current and not current["done"]:
            return {}
        state = {"key": key, "done": False, "of": len(SEEDS), "read": 0, "result": None}
        _running["state"] = state

    def go():
        try:
            state["result"] = job(lambda n: state.__setitem__("read", n))
        except Exception as exc:  # the page must never wait on a test that died
            state["result"] = {"ok": False, "error": type(exc).__name__}
        finally:
            state["done"] = True

    threading.Thread(target=go, daemon=True).start()
    return state


def status() -> dict | None:
    return _running.get("state")
