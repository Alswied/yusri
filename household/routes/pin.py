# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Signing in on a device, personal PINs and what a child may do (P1). Registered by create_app in household/server.py;
see household/routes/__init__.py. The guard itself is the `who_guard` middleware in server.py, with the lists of admin
and child routes in household/pin.py."""

import json
import re
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .. import board_colors, db, pin, push_devices
from ..schemas import ByIn, PrefsIn

# Settings that follow a person to every device (Q8). Who is signed in, the photo screensaver, the side menu, unsent
# ticks and half-done scans stay with the device.
PREF_NAMES = re.compile(r"appearance|homeHidden|homeOrder|homeRoutineColumnsV2|tabs|order|stockSort|shopMarket|routine-order:\d{4}-\d{2}-\d{2}")
PREF_MOST, PREFS_MOST, ROUTINE_DAYS_KEPT = 8_000, 64_000, 60


class SessionIn(BaseModel):
    person_id: int
    pin: str | None = Field(None, max_length=8)
    stay: bool = True  # Stay signed in: 30 days; without it until the browser closes, at most 12 hours
    endpoint: str | None = Field(None, max_length=1000)  # where this device gets reminders: the last person's stop here


class PinSetIn(BaseModel):
    by: int
    pin: str | None = Field(None, max_length=8)  # None removes it
    current: str | None = Field(None, max_length=8)  # changing or removing your own PIN asks for the one you have
    endpoint: str | None = Field(None, max_length=1000)  # where this device gets reminders: only your own PIN keeps them here


# The icons a person may show on the sign-in page instead of their first letter, and the Look colours.
ICONS = ["👶", "🧒", "👧", "👦", "😊", "😎", "🤓", "🥳", "😺", "🤠", "🤖", "👻", "🦸", "🦁", "🐱", "🐶", "🦊", "🐼", "🐸", "🐵", "🦄", "🐢", "🐰", "🐻", "🐨", "🐯", "🐮", "🐷", "🐴", "🦒", "🐘", "🦔", "🐿️", "🐭", "🐹", "🐺", "🐑", "🐐", "🦓", "🦘", "🦥", "🦦", "🦖", "🦕", "🐊", "🦭", "🐙", "🐬", "🐳", "🦈", "🐠", "🦀", "🐌", "🐝", "🦋", "🐞", "🐤", "🐥", "🐣", "🐦", "🦜", "🦆", "🦢", "🦩", "🐓", "🐧", "🦉", "🚗", "🚕", "🚙", "🚌", "🚓", "🚑", "🚒", "🏎️", "🚜", "🚂", "🚁", "✈️", "🚀", "🛸", "⛵", "🚲", "🛵", "🏍️", "🌸", "🌻", "🌵", "🌴", "🍀", "🍄", "🌊", "🔥", "❄️", "☀️", "🌈", "🌙", "⭐", "🌟", "☁️", "🌍", "🪐", "🍎", "🍓", "🍉", "🍌", "🍒", "🍋", "🥑", "🍕", "🍔", "🥨", "🍿", "🍦", "🍩", "🧁", "🍪", "⚽", "🏀", "⚾", "🎾", "🏐", "🏈", "⛸️", "🎨", "🎵", "🎸", "🎹", "🥁", "🎤", "📷", "🎮", "🎲", "🧩", "🎯", "📚", "🏆", "🎈", "❤️", "💙", "💚", "💎", "⚡", "👑", "🏰"]  # the page's PERSON_ICON_GROUPS, in the same order
THEMES = ["green", "blue", "purple", "rose", "orange", "burgundy", "slate", "teal", "navy", "indigo", "magenta", "red", "brown", "olive", "gold", "forest", "graphite"]


class LookIn(BaseModel):
    by: int
    icon: str | None = Field(None, max_length=8)   # None: the first letter
    theme: str | None = Field(None, max_length=12)
    board_color: str | None = Field(None, max_length=12)
    routine_icon_set: Literal["neutral", "pink", "blue"] | None = None


class MayIn(BaseModel):
    by: int
    may: dict[str, str] = Field(max_length=len(pin.LEVELS))  # page: level


class MaySeeIn(BaseModel):
    by: int
    people: list[int] = Field(max_length=64)  # whose data this account may see; their own is always added back


class TrustIn(BaseModel):
    by: int


class SignOutIn(BaseModel):
    endpoint: str | None = Field(None, max_length=1000)  # where this device gets its own reminders, so only the others' stop


class SignOutByIn(ByIn, SignOutIn):
    pass


def only_mine(conn, pid: int, endpoint: str | None) -> None:
    """On a shared device only the person who is in gets reminders: whoever got them here before no longer does. The device
    remembers that they had them on (core.js, pushBack) and brings them back when they sign in again."""
    if endpoint:
        conn.execute("DELETE FROM push_subscriptions WHERE endpoint = ? AND person_id != ?", (endpoint, pid))


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    tries = ctx.pin_tries

    def signed_in_reply(c, pid: int, body: dict, request: Request, stay: bool = True, like: tuple[str, str] | None = None, endpoint: str | None = None) -> JSONResponse:
        """The answer, with this device signed in as the person in an HttpOnly cookie: for 30 days, or without
        staying signed in until the browser closes; `like` keeps the end and the kind of the sign-in it replaces. The session the request came with ends here, whoever it belonged to (T30): a
        device cut off before it kept the new cookie would otherwise come back with the old one, into the last person's pages
        with no PIN. Sessions on other devices, and the trust in this one, stay."""
        pin.sign_out(c, request.cookies.get(pin.COOKIE))
        ctx.forget_asked(token=request.cookies.get(pin.COOKIE))
        token = pin.sign_in(c, pid, stay, like)
        push_devices.tie(c, endpoint, token)
        reply = JSONResponse(body)
        pin.set_cookie(reply, request, token, pin.cookie_age(like) if like else pin.DAYS * 86400 if stay else None)
        return reply

    def pin_or_403(c, pid: int, typed: str | None) -> None:
        """The person's PIN, wherever it is asked for: every try counts, for that person's PIN."""
        if (wait := tries.wait(pid)):
            raise HTTPException(429, f"pin_wait_{wait}")
        if not pin.matches(c, pid, typed or ""):
            tries.failed(pid)
            raise HTTPException(403, "wrong_pin")
        tries.passed(pid)

    def person_row(c, pid: int):
        row = c.execute("SELECT id, nickname AS name, nickname, language, born_on, role FROM people WHERE id = ? AND removed_at IS NULL", (pid,)).fetchone()
        if not row:
            raise HTTPException(404, "not_found")
        return dict(row)

    @router.get("/api/session")
    def session(request: Request, c: Db):
        """Who this device is signed in as, if anyone, and whether choosing a person can need a PIN."""
        me = pin.who(c, request.cookies.get(pin.COOKIE))
        return {"person": me and person_row(c, me["id"]) | {"child": me["child"], "may": me["may"]}, "locked": pin.any_pin(c),
                # signed in once and no more: ended from another device, or run out. The page then never signs the last person in by itself.
                "ended": me is None and bool(request.cookies.get(pin.COOKIE)),
                "elsewhere": pin.devices(c, me["id"]) - 1 if me else 0,
                "trusted": pin.trusted(c, request.cookies.get(pin.DEVICE_COOKIE))}

    @router.post("/api/session")
    def sign_in(body: SessionIn, request: Request, c: Db):
        """Choosing who you are. A person with a PIN types it once per device; choosing yourself again on a device
        already signed in as you never asks. After 5 wrong tries everyone waits a minute; for the PIN that was tried each further 5 doubles the wait, up to an hour."""
        with db.tx(c):
            row = person_row(c, body.person_id)
            me = pin.who(c, request.cookies.get(pin.COOKIE))
            if me and me["id"] == row["id"]:
                only_mine(c, row["id"], body.endpoint)
                push_devices.tie(c, body.endpoint, request.cookies.get(pin.COOKIE))
                return row  # already you on this device
            if pin.has_pin(c, row["id"]):
                if not body.pin:
                    raise HTTPException(401, "pin_needed")
                pin_or_403(c, row["id"], body.pin)
            elif pin.any_pin(c) and not pin.trusted(c, request.cookies.get(pin.DEVICE_COOKIE)):
                raise HTTPException(403, "untrusted_device")  # a child's profile isn't open to any phone on the Wi-Fi
            only_mine(c, row["id"], body.endpoint)
            return signed_in_reply(c, row["id"], row, request, body.stay, endpoint=body.endpoint)

    @router.delete("/api/session")
    def sign_out(request: Request, c: Db):
        """Sign out on this device: the next person chooses themselves again, and nothing more is sent to it."""
        with db.tx(c):
            push_devices.signed_out(c, request.cookies.get(pin.COOKIE))
            pin.sign_out(c, request.cookies.get(pin.COOKIE))
        ctx.forget_asked(token=request.cookies.get(pin.COOKIE))  # nor does what was asked here stay in memory
        reply = JSONResponse({"ok": True})
        reply.delete_cookie(pin.COOKIE, path="/")
        return reply

    @router.post("/api/session/elsewhere")
    def sign_out_elsewhere(request: Request, c: Db, body: SignOutIn | None = None):
        """Signs you out on every other device; this one stays signed in and keeps its reminders."""
        token = request.cookies.get(pin.COOKIE)
        with db.tx(c):
            me = pin.who(c, token)
            if not me:
                raise HTTPException(401, "who_needed")
            pin.quiet(c, me["id"], body.endpoint if body else None)
            ctx.forget_asked(person_id=me["id"], but=token)
            return {"ended": pin.sign_out_elsewhere(c, me["id"], token)}

    @router.post("/api/people/{pid}/sign-out")
    def sign_out_everywhere(pid: int, body: SignOutByIn, request: Request, c: Db):
        """An admin signs a person out on every device (their own sign-in on this device stays)."""
        with db.tx(c):
            person_row(c, pid)
            ctx.admin_or_403(c, body.by)
            token = request.cookies.get(pin.COOKIE)
            me = pin.who(c, token)
            here = bool(me and me["id"] == pid)
            pin.quiet(c, pid, body.endpoint if here else None)
            ctx.forget_asked(person_id=pid, but=token if here else None)
            return {"ended": pin.sign_out_elsewhere(c, pid, token if here else None)}

    @router.put("/api/people/{pid}/pin")
    def set_pin(pid: int, body: PinSetIn, request: Request, c: Db):
        """A grown-up sets or removes their own PIN; an admin may remove anyone's, for a forgotten one. Other devices
        signed in as that person sign in again and stop their reminders; this one stays signed in, for as long as it was."""
        with db.tx(c):
            row = person_row(c, pid)
            if body.by != pid:
                ctx.admin_or_403(c, body.by)
                if body.pin:
                    raise HTTPException(403, "own_pin_only")  # a PIN is chosen by its owner
            else:
                me = pin.signed_in.get()
                if me is not None and me["id"] != pid:
                    raise HTTPException(403, "not_you")
                if me is None and pin.has_pin(c, pid):
                    raise HTTPException(401, "who_needed")
                if pin.has_pin(c, pid):
                    pin_or_403(c, pid, body.current)  # a phone left open can't change or remove it
            if row["born_on"] and row["role"] != "admin" and body.pin:
                raise HTTPException(422, "child_pin")  # children choose themselves; a parent decides what they may do
            here = pin.span(c, request.cookies.get(pin.COOKIE)) if pin.signed_in.get() else None
            try:
                pin.set_pin(c, pid, body.pin or None, body.endpoint if body.by == pid else None)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            if body.by != pid:
                tries.passed(pid)  # an admin took a forgotten PIN away: its wait goes with it
            if body.by == pid and (body.pin or here):
                return signed_in_reply(c, pid, {"has_pin": bool(body.pin)}, request, like=here, endpoint=body.endpoint)
        return {"has_pin": bool(body.pin)}

    @router.put("/api/people/{pid}/may")
    def set_may(pid: int, body: MayIn, c: Db):
        """An admin chooses page access for a child or standard adult profile."""
        with db.tx(c):
            ctx.admin_or_403(c, body.by)
            row = person_row(c, pid)
            if row["role"] == "admin":
                raise HTTPException(422, "member_permission_admin")
            if any(page not in pin.LEVELS or level not in pin.LEVELS[page] for page, level in body.may.items()):
                raise HTTPException(422, "bad_level")
            saved = c.execute("SELECT may FROM people WHERE id = ?", (pid,)).fetchone()[0]
            may = pin.levels(json.loads(saved) if saved else None, child=bool(row["born_on"])) | body.may
            c.execute("UPDATE people SET may = ? WHERE id = ?", (json.dumps(may), pid))
        return {"may": may}

    @router.put("/api/people/{pid}/may-see")
    def set_may_see(pid: int, body: MaySeeIn, c: Db):
        """An admin chooses whose data this account may see, by tapping the people on its access card."""
        with db.tx(c):
            ctx.admin_or_403(c, body.by)
            row = person_row(c, pid)
            if row["role"] == "admin":  # an admin sees the whole home, like the page levels they cannot be given
                raise HTTPException(422, "member_permission_admin")
            here = {r["id"] for r in c.execute("SELECT id FROM people WHERE removed_at IS NULL")}
            if not set(body.people) <= here:
                raise HTTPException(422, "bad_person")
            db.set_may_see(c, pid, body.people)
        return {"people": sorted(db.may_see(c, pid))}

    @router.post("/api/device/trust")
    def trust_device(body: TrustIn, request: Request, c: Db):
        """A parent trusts this device: profiles without a PIN, such as the children's, may be chosen on it."""
        with db.tx(c):
            ctx.admin_or_403(c, body.by)
            reply = JSONResponse({"trusted": True})
            pin.set_cookie(reply, request, pin.trust(c, body.by), pin.DEVICE_DAYS * 86400, pin.DEVICE_COOKIE)
        return reply

    @router.delete("/api/device/trust")
    def forget_device(request: Request, by: int, c: Db):
        """This device is no longer trusted: children can't be chosen on it any more once anyone has a PIN."""
        with db.tx(c):
            ctx.admin_or_403(c, by)
            pin.forget_device(c, request.cookies.get(pin.DEVICE_COOKIE))
        reply = JSONResponse({"trusted": False})
        reply.delete_cookie(pin.DEVICE_COOKIE, path="/")
        return reply

    @router.put("/api/people/{pid}/look")
    def set_look(pid: int, body: LookIn, c: Db):
        """A person's sign-in look or routine art color set, chosen by that person or an adult."""
        with db.tx(c):
            person_row(c, pid)
            me = pin.signed_in.get()
            look_fields = {"icon", "theme", "board_color"} & body.model_fields_set
            if look_fields and (body.by != pid or (me is not None and me["id"] != pid)):
                ctx.admin_or_403(c, body.by)
            elif look_fields and me is None and pin.has_pin(c, pid):
                raise HTTPException(401, "who_needed")
            if body.routine_icon_set is not None:
                if me is not None:
                    if body.by != me["id"] or (me["id"] != pid and (me["child"] or me["role"] != "admin")):
                        raise HTTPException(403, "not_you")
                else:
                    ctx.admin_or_403(c, body.by)
            if body.icon is not None and body.icon not in ICONS:
                raise HTTPException(422, "bad_icon")
            if body.theme is not None and body.theme not in THEMES:
                raise HTTPException(422, "bad_theme")
            if body.board_color is not None:
                if body.board_color not in board_colors.PALETTE:
                    raise HTTPException(422, "bad_theme")
                if not board_colors.choose(c, pid, body.board_color):
                    raise HTTPException(409, "board_color_taken")
            if "icon" in body.model_fields_set or "theme" in body.model_fields_set:
                c.execute("UPDATE people SET icon = ?, theme = COALESCE(?, theme) WHERE id = ?", (body.icon, body.theme, pid))
            if body.routine_icon_set is not None:
                c.execute("UPDATE people SET routine_icon_set = ? WHERE id = ?", (body.routine_icon_set, pid))
            row = c.execute("SELECT icon, theme, routine_icon_set FROM people WHERE id = ?", (pid,)).fetchone()
        reply = {"icon": row["icon"], "theme": row["theme"]}
        if body.routine_icon_set is not None:
            reply["routine_icon_set"] = row["routine_icon_set"]
        if body.board_color is not None:
            reply["board_color"] = body.board_color
        return reply

    def own_prefs(c, pid: int) -> dict:
        """Only the person themselves reads or changes their settings; signed out, only a profile without a PIN."""
        person_row(c, pid)
        me = pin.signed_in.get()
        if me is not None and me["id"] != pid:
            raise HTTPException(403, "not_you")
        if me is None and pin.has_pin(c, pid):
            raise HTTPException(401, "who_needed")
        try:
            saved = json.loads(c.execute("SELECT prefs FROM people WHERE id = ?", (pid,)).fetchone()[0] or "{}")
        except ValueError:
            saved = {}
        return saved if isinstance(saved, dict) else {}

    @router.get("/api/people/{pid}/prefs")
    def get_prefs(pid: int, c: Db):
        """The person's own settings (look, Home cards, tabs, sort orders), the same on every device they sign in on."""
        return own_prefs(c, pid)

    @router.put("/api/people/{pid}/prefs")
    def set_prefs(pid: int, body: PrefsIn, c: Db):
        """Saves some of the person's own settings; a null value removes one."""
        with db.tx(c):
            saved = own_prefs(c, pid)
            for name, value in body.values.items():
                if not PREF_NAMES.fullmatch(name):
                    raise HTTPException(422, "bad_pref")
                if value is None:
                    saved.pop(name, None)
                elif len(value) > PREF_MOST:
                    raise HTTPException(413, "pref_too_large")
                else:
                    saved[name] = value
            days = sorted(k for k in saved if k.startswith("routine-order:"))
            for old in days[:-ROUTINE_DAYS_KEPT]:  # a date's own order matters only around that date
                del saved[old]
            text = json.dumps(saved, ensure_ascii=False, separators=(",", ":"))
            if len(text) > PREFS_MOST:
                raise HTTPException(413, "pref_too_large")
            c.execute("UPDATE people SET prefs = ? WHERE id = ?", (text, pid))
        return saved

    app.include_router(router)
