# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Ask Yusri, and the reminders on Home. Registered by create_app in household/server.py; see household/routes/__init__.py."""

import hashlib
import json
import logging
import re
import sqlite3
import threading
import time
from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError
from types import SimpleNamespace

from .. import ask, db, emergency, hosts, names, pin, place, routines, training
from ..receipts import ReaderError, UNAVAILABLE
from ..schemas import AdditionIn, AskConfirmIn, AskIn, ChangeIn, EventIn, ReminderIn, ShoppingIn, TaskIn
from ..server import agenda, due_reminders, find_product, home_country, home_currency, lots_left, own_address, price_history, shopping_settings
from ..shopping import plan


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    ai_host = ctx.ai_host
    ai_used = ctx.ai_used
    reader = ctx.reader
    add_event = lambda *a, **k: ctx.add_event(*a, **k)  # noqa: E731
    add_stock = lambda *a, **k: ctx.add_stock(*a, **k)  # noqa: E731
    add_task = lambda *a, **k: ctx.add_task(*a, **k)  # noqa: E731
    add_to_list = lambda *a, **k: ctx.add_to_list(*a, **k)  # noqa: E731
    change_stock = lambda *a, **k: ctx.change_stock(*a, **k)  # noqa: E731
    routines_for = lambda *a, **k: ctx.routines_for(*a, **k)  # noqa: E731
    shopping_view = lambda *a, **k: ctx.shopping_view(*a, **k)  # noqa: E731
    stock = lambda *a, **k: ctx.stock(*a, **k)  # noqa: E731

    def ai_info() -> dict:
        """The model Ask uses and where it runs, as the AI model page shows it."""
        if (ctx.setting("ai_where") or "here") == "other" and ctx.setting("ai_other"):
            return {"where": "other", "model": ctx.setting("model_other") or reader.model, "address": place.where_name(ctx.setting("ai_other"))}
        return {"where": "here", "model": reader.model, "address": None}

    def server_info(request: Request) -> dict:
        """What this server knows about itself, for a question such as "is the server connected?" (yusri_questions): the
        address this device uses, the one for other devices, since when it runs, and an AI server's last check."""
        port, lan = hosts.public_port(), own_address()
        url = f"http://{lan}" + ("" if port == 80 else f":{port}")
        here = hosts.split_host(request.headers.get("host", "")) in ("", "localhost", "127.0.0.1", "::1")
        check = ctx.ai_place["check"]
        other = ctx.setting("ai_other") if (ctx.setting("ai_where") or "here") == "other" else None
        return {"host": url.removeprefix("http://") if here else request.headers["host"], "url": url, "since": ctx.started,
                "ai": {"address": place.where_name(other), "ok": bool(check["ok"]) if check else None} if other else None}

    def ask_tools(c, request: Request, client: str | None = None) -> SimpleNamespace:
        settings = shopping_settings(c)
        return SimpleNamespace(
            client=client, stock=lambda: stock(c), lots_left=lambda pid: lots_left(c, pid), agenda=lambda *a: agenda(c, *a),
            price_history=lambda pid: price_history(c, pid), shopping=lambda: shopping_view(c),
            plan=lambda: plan(c, date.today(), settings["days"], settings["buffer_days"], lots_left, settings["method"]),
            find_product=lambda name: find_product(c, None, name), currency=lambda: home_currency(c), country=lambda: home_country(c),
            shown=lambda name, lang: names.shown(c, name, lang), spellings=lambda name: names.spellings(c, name),
            write=reader.write, ai_info=ai_info, server_info=lambda: server_info(request), data_dir=ctx.data_dir, routines=lambda person_id: routines_for(c, person_id), routine_between=lambda r, first, last: routines.between(c, r, first, last, date.today()))

    # A question with an id is answered once. A phone that left Yusri while waiting (iOS pauses the page and drops the
    # connection) asks again with the same id when it comes back: it gets the answer that was being made, or the one
    # already made, without asking the AI twice. Answers are kept 15 minutes.
    asked: dict[tuple, dict] = {}
    lock = threading.Lock()

    # Q4: each question answered with an id is kept for ask.FOLLOW_MINUTES, with who asked it on which device, so a short
    # follow-up ("and tomorrow?") can lean on it. Only the same person on the same device gets it back, never anyone else.
    recent: dict[tuple, dict] = {}

    def device(request: Request) -> str:
        token = request.cookies.get(pin.COOKIE) or ""
        return hashlib.sha256(token.encode()).hexdigest()

    def tidy() -> None:
        """What was asked goes once its time is over: with the next question to Ask, whoever asks it, or at signing out. Under the lock."""
        for old in [k for k, p in recent.items() if time.time() - p["at"] > ask.FOLLOW_MINUTES * 60]:
            del recent[old]
        for old in [k for k, j in asked.items() if time.time() - j["at"] > 900]:
            del asked[old]

    def forget_asked(token: str | None = None, person_id: int | None = None, but: str | None = None) -> None:
        """Signing out: nothing that was asked there stays, on this device (`token`) or on a person's devices except one (`but`)."""
        key = lambda t: hashlib.sha256((t or "").encode()).hexdigest()  # noqa: E731
        with lock:
            tidy()
            for kept in (recent, asked):
                for k in [k for k in kept if token and k[0] == key(token) or person_id is not None and k[1] == person_id and not (but and k[0] == key(but))]:
                    del kept[k]
    ctx.forget_asked = forget_asked
    app.state.asked_in_memory = (recent, asked)  # for the tests: it stays in this process

    def previous(body: AskIn, request: Request) -> dict | None:
        if not body.follows or body.topic:
            return None
        me = pin.signed_in.get()
        with lock:
            tidy()
            p = recent.get((device(request), me["id"] if me else None, body.person_id, body.follows))
        if not p or p["person_id"] != body.person_id or p["device"] != device(request) or p["me"] != (me["id"] if me else None):
            return None
        if p["call"] and time.time() - p["call"]["at"] > ask.FOLLOW_MINUTES * 60:  # other questions since then: the call is over
            return p | {"danger": None, "call": None} if p["answer"] else None
        return p | {"called": p["call"] and p["call"]["text"]}

    @router.post("/api/ask")
    def ask_once(body: AskIn, c: Db, request: Request):
        """Ask Yusri: a typed request is answered from the family's data, or turned into a form to confirm. The AI only reads and classifies."""
        me = pin.signed_in.get()
        if me and body.person_id not in (None, me["id"]):
            raise HTTPException(403, "not_you")
        body.person_id = pin.actor(body.person_id)
        before = previous(body, request)
        if not body.ask_id:
            result = ask_request(body, c, request, before)
            result.pop("_form", None)
            return result
        keep = lambda form, r: remember(body, request, form, r, before)  # noqa: E731
        key = (device(request), me["id"] if me else None, body.person_id, body.ask_id)
        fingerprint = body.model_dump(exclude={"ask_id"})
        with lock:
            tidy()
            job, mine = asked.get(key), False
            if job is None:
                job = asked[key] = {"at": time.time(), "done": threading.Event(), "result": None, "error": None, "request": fingerprint}
                mine = True
            elif job["request"] != fingerprint:
                raise HTTPException(409, "request_changed")
        if not mine:
            job["done"].wait(timeout=600)
            if job["error"] is not None:
                raise job["error"]
            if job["result"] is None:
                raise HTTPException(503, "other")
            return job["result"]
        try:
            result = ask_request(body, c, request, before)
            if before and before.get("danger") == "call" and not result.get("call"):
                result["after_call"] = True  # the call counts on: should the next question not get through, the page goes back to this one
            keep(result.pop("_form", None), result)
            job["result"] = result
            return result
        except HTTPException as exc:
            job["error"] = exc
            raise
        finally:
            job["done"].set()

    @router.post("/api/ask/line")
    def ask_line(body: AskIn, c: Db, request: Request):
        """Whether the line to call the emergency number belongs to a question, at once and without the AI: the page shows it when the answer
        takes long. The sentence comes in the body, never in an address, and is neither kept nor logged."""
        me = pin.signed_in.get()
        if me and body.person_id not in (None, me["id"]):
            raise HTTPException(403, "not_you")
        before = previous(body, request)
        if before and ask.call_stays(body.text, before, ask.family_names(c)):  # a call for help stood there: no waiting, the line takes its place at once
            return {"line": emergency.LINE[ask.ask_language(body.language)], "stays": True}
        return {"line": None if body.topic else ask.line_for(c, ask.with_before(body.text, before), body.language)}

    def remember(body: AskIn, request: Request, form: dict | None, result: dict, before: dict | None = None) -> None:
        """An answered question is kept for its follow-ups; a refused one, or several items at once, isn't, unless it told of somebody in
        danger: then "What should I do?" may come next. A call for help counts for its 10 minutes, also behind an answer about something else."""
        call = before.get("call") if before else None
        if result.get("call"):
            call = {"at": time.time(), "text": call["text"] if call and (form or {}).get("follows") or call and (form or {}).get("stays") else (form or {}).get("asked") or body.text}
        danger = "call" if call else ask.danger_in(result.get("text"), body.language)
        if result.get("kind") in ("refused", "several") and not danger or not form:
            return
        me = pin.signed_in.get()
        with lock:
            tidy()
            recent[(device(request), me["id"] if me else None, body.person_id, body.ask_id)] = {"at": time.time(), "person_id": body.person_id, "device": device(request), "me": me["id"] if me else None,
                                   "text": form.get("asked") or body.text, "form": {k: v for k, v in form.items() if k not in ("asked", "stays", "follows", "follow_up", "reply_to", "earlier")},
                                   "danger": danger, "call": call, "answer": None if result.get("kind") == "refused" else answer_text(form, result)}

    def answer_text(form: dict, result: dict) -> str | None:
        """What was answered, for the AI to build on: the AI's own words, or code's heading with its list. At most
        1,200 characters, so a long list can't crowd out the family's data."""
        if result.get("kind") != "answer":
            return None
        if form.get("action") in ask.CONVERSATION:
            return result.get("text")
        lines = [result.get("text") or ""] + [f"- {r['text']}" + (f" ({r['sub']})" if r.get("sub") else "") for r in result.get("rows") or []]
        return "\n".join(line for line in lines if line.strip())[:1200] or None

    def ask_request(body: AskIn, c, request: Request, before: dict | None = None):
        """The AI fills in a form, and code does the rest. Nothing changes until a person confirms."""
        start, at, today = time.time(), db.now(), date.today()
        family = [r["name"] for r in c.execute("SELECT nickname AS name FROM people WHERE removed_at IS NULL")]
        if hasattr(reader, "forget"):
            reader.forget()

        stays = ask.call_stays(body.text, before, family)

        def record(form: dict, outcome: str, proposed: str | None = None) -> int | None:
            """Keeps the question and what came of it. On a full disk there is no line and no id, and the answer goes out all the same:
            a call for help must never fail because its log line cannot be written. Any other error stays an error."""
            try:
                return c.execute(
                    "INSERT INTO requests (at, person_id, text, model, prompt_version, action, form, proposed, seconds, outcome, ai_host) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (at, body.person_id, body.text, (ai_used() or {}).get("model", reader.model), ask.PROMPT_VERSION,
                                                                 form.get("action"), json.dumps(form, ensure_ascii=False), proposed, round(time.time() - start, 2),
                                                                 outcome, ai_host(ai_used()))).lastrowid
            except (sqlite3.Error, OSError) as exc:
                if not db.is_disk_full(exc, ctx.data_dir):
                    raise
                logging.getLogger("yusri").error("the disk is full: an answer was given and not logged")
                return None

        try:
            routine_names = [r["name"] for r in c.execute("SELECT name FROM routines WHERE removed_at IS NULL")]
            forms = [{"action": "app_help", "topic": body.topic, "whole": True}] if body.topic else \
                [ask.understand(reader.fill, body.text, family, today, routine_names, before, ask.home_goods(c), ask.paid_for(c, date.today()))]
            if not body.topic and not forms[0].get("follows"):  # a follow-up is one question
                forms = ask.each_item(reader.fill, forms[0], body.text)
            if before and before.get("answer") and len(forms) == 1 and forms[0].get("action") in ask.CONVERSATION and not forms[0].get("reply_to"):
                forms[0] = forms[0] | {"earlier": {"question": before["text"], "answer": before["answer"]}}  # the AI may build on it
        except ReaderError as exc:
            rid = record({}, "failed")
            if line := ask.away(c, ask.with_before(body.text, before), body.language, stays):
                return line | {"request_id": rid, "ai": ai_used(), "_form": {"action": "out_of_scope"}}
            raise HTTPException(503 if str(exc) in UNAVAILABLE else 422, str(exc)) from exc
        parts = []
        me = pin.signed_in.get()
        check = training.may_check(c, body.person_id) and not (me and (me["child"] or me["id"] != body.person_id))  # ML8: ✓ / ✗ under the answer
        for form in forms:  # several items are separate requests, each with its own outcome
            try:
                if stays and len(forms) == 1:
                    form["stays"] = True
                answer = ask.answer(c, form, form.get("asked") or body.text, body.language, body.person_id, today, ask_tools(c, request, body.client))
            except ReaderError as exc:
                rid = record(form, "failed")
                if len(forms) == 1 and (line := ask.away(c, form.get("asked") or body.text, body.language, stays)):
                    return line | {"request_id": rid, "ai": ai_used(), "_form": form}
                raise HTTPException(503, str(exc)) from exc
            proposed = json.dumps(answer["proposals"], ensure_ascii=False) if answer["proposals"] else None
            outcome = "refused" if answer["kind"] == "refused" else "proposed" if proposed else "answered"
            medical = answer["kind"] == "refused" and answer["text"].startswith(ask.TEXT[ask.ask_language(body.language)]["out"])  # nobody is asked whether that was right
            rid = record(form, outcome, proposed)
            parts.append(answer | {"request_id": rid} | ({"check": True} if rid and check and form.get("action") and not form.get("urgent") and not medical else {}))
        if len(parts) == 1:
            follows = {"follows": forms[0]["follows"]} if forms[0].get("follows") else {}
            return parts[0] | follows | {"ai": ai_used(), "_form": forms[0]}
        parts = [p | {"text": ""} if len(p["proposals"]) == 1 else p for p in parts]  # the heading already says it
        lang = ask.ask_language(body.language)
        still = {"call": True, "_form": forms[0] | {"stays": True}} if stays else {"_form": forms[0]} if before and before.get("danger") == "call" else {}
        return still | {"kind": "several", "text": (f"{emergency.LINE[lang]}\n\n" if stays else "") + ask.TEXT[lang]["check_each"], "rows": [], "proposals": [], "open": None, "parts": parts, "ai": ai_used()}

    @router.post("/api/ask/confirm", status_code=201)
    def ask_confirm(body: AskConfirmIn, c: Db):
        """Goes through the same checks as the screens, so a request can't do what a screen can't."""
        me = pin.signed_in.get()
        if me and body.person_id not in (None, me["id"]):
            raise HTTPException(403, "not_you")
        page, level = {"add_stock": ("stock", "change"), "use_stock": ("stock", "change"),
                       "add_shopping": ("shopping", "add"), "add_task": ("calendar", "add"),
                       "add_event": ("calendar", "add")}.get(body.action, ("products", "change"))
        if not pin.signed_in_reaches("ask", "on") or not pin.signed_in_reaches(page, level):
            raise HTTPException(403, "member_not_allowed")
        body.person_id = pin.actor(body.person_id)
        with db.tx(c):
            d = {k: None if v == "" else v for k, v in body.data.items()}
            who = body.person_id
            try:
                if body.action in ("use_stock", "set_note"):  # plain numbers, or nothing is touched
                    d["product_id"] = int(d.get("product_id") or 0)
                    if not 0 <= d["product_id"] < 2 ** 53 or not isinstance(d.get("note") or "", str):
                        raise ValueError
                if body.action == "add_stock":
                    add_stock(AdditionIn(**d | {"person_id": who}), c)
                elif body.action == "use_stock":
                    left = c.execute("SELECT COALESCE(SUM(change), 0) FROM stock_events WHERE product_id = ?", (d.get("product_id"),)).fetchone()[0]
                    amount = min(float(d.get("quantity") or 0), left)
                    if amount <= 0:
                        raise HTTPException(422, "nothing_left")
                    change_stock(int(d["product_id"]), ChangeIn(person_id=who, change=-amount, reason=d.get("reason")), c)
                elif body.action == "add_shopping":
                    add_to_list(ShoppingIn(**d | {"person_id": who}), c)
                elif body.action == "add_task":
                    add_task(TaskIn(**d | {"created_by": who}), c)
                elif body.action == "add_event":
                    add_event(EventIn(**d | {"created_by": who}), c)
                elif not c.execute("UPDATE products SET note = ? WHERE id = ?", (d.get("note"), d.get("product_id"))).rowcount:
                    raise HTTPException(404, "not_found")
            except ValidationError as exc:
                message = exc.errors()[0]["msg"].removeprefix("Value error, ")
                raise HTTPException(422, message if re.fullmatch(r"[a-z_]+", message) else "missing_field") from exc
            except (ValueError, TypeError, OverflowError) as exc:
                raise HTTPException(422, "missing_field") from exc
            row = c.execute("SELECT proposed, person_id FROM requests WHERE id = ?", (body.request_id,)).fetchone()
            if row and (not me or row["person_id"] == me["id"]):  # a changed form shows where the AI misunderstood
                same = any(p["action"] == body.action and p["data"] == body.data for p in json.loads(row["proposed"] or "[]"))
                c.execute("UPDATE requests SET outcome = ? WHERE id = ?", ("confirmed" if same else "changed", body.request_id))
            return {"ok": True}

    @router.get("/api/reminders")
    def reminders(c: Db):
        """The reminders under Needs attention on Home: expiring products and others."""
        return due_reminders(c, date.today())

    @router.post("/api/reminders", status_code=201)
    def act_on_reminder(body: ReminderIn, c: Db):
        """Acts on a reminder: used, thrown away, later or dismissed."""
        today = date.today()
        expired = date.fromisoformat(body.expires_on) < today
        until = (today + timedelta(days=body.days)).isoformat() if body.action == "snooze" else ("expired" if expired else None)
        c.execute("INSERT INTO reminder_actions (product_id, expires_on, action, until, person_id, at) VALUES (?, ?, ?, ?, ?, ?)",
                  (body.product_id, body.expires_on, "snoozed" if body.action == "snooze" else "dismissed", until,
                   body.person_id, db.now()))
        return {"ok": True}

    app.include_router(router)
