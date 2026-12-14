# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Calendar links for the phones (F4): making, showing as a QR code and taking back a person's link, and the feed the
phone's calendar app reads. Registered by create_app in household/server.py; see household/routes/__init__.py.
Making and showing links needs a signed-in grown-up once anyone has a PIN (P1, pin.CHILD_NEVER); the feed itself can't ask, so its
unguessable token is the key, and taking the link back ends it."""

import json

import zxingcpp
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from .. import db, feeds, pin
from ..server import own_address


class FeedIn(BaseModel):
    person_id: int
    by: int
    bins: bool = True
    plans: bool = True
    alerts: bool = True


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db

    def base(request: Request) -> str:
        """The address phones reach this computer at: the one the page was opened with, unless that was localhost."""
        host = request.headers.get("host", "")
        name = host.rsplit(":", 1)[0].strip("[]")
        if name in ("localhost", "127.0.0.1", "::1", ""):
            port = request.url.port or 80
            host = f"{own_address()}:{port}" if port != 80 else own_address()
        return f"http://{host}"

    def may_change(c, by: int, person_id: int) -> None:
        """An admin makes links for anyone; everyone else, a child too, only their own."""
        me = pin.signed_in.get()
        if me and me["id"] != by:
            raise HTTPException(403, "not_you")
        if by != person_id:
            ctx.admin_or_403(c, by)

    def mine_only() -> int | None:
        """Whose links a device may see: an admin's or a device with no sign-in sees all, anyone else only their own."""
        me = pin.signed_in.get()
        return me["id"] if me and me["role"] != "admin" else None

    def view(row, request: Request) -> dict:
        return {k: row[k] for k in ("id", "person_id", "created_at", "last_used_at")} | {
            "bins": bool(row["bins"]), "plans": bool(row["plans"]), "alerts": bool(row["alerts"]),
            "url": f"{base(request)}/cal/{row['token']}.ics"}

    @router.get("/api/feeds")
    def list_feeds(request: Request, c: Db):
        """The calendar links made for the phones."""
        rows = c.execute("SELECT * FROM calendar_feeds WHERE revoked_at IS NULL ORDER BY person_id, id")
        only = mine_only()
        return [view(r, request) for r in rows if only is None or r["person_id"] == only]

    @router.post("/api/feeds", status_code=201)
    def make_feed(body: FeedIn, request: Request, c: Db):
        """Makes a calendar link for one person's phone."""
        with db.tx(c):
            body.by = pin.actor(body.by)  # one rule everywhere: the signed-in caller, never a claim
            may_change(c, body.by, body.person_id)
            if not c.execute("SELECT 1 FROM people WHERE id = ? AND removed_at IS NULL", (body.person_id,)).fetchone():
                raise HTTPException(404, "not_found")
            fid = c.execute("INSERT INTO calendar_feeds (person_id, token, bins, plans, alerts, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (body.person_id, feeds.new_token(), int(body.bins), int(body.plans), int(body.alerts), body.by, db.now())).lastrowid
            return view(c.execute("SELECT * FROM calendar_feeds WHERE id = ?", (fid,)).fetchone(), request)

    @router.delete("/api/feeds/{fid}")
    def revoke_feed(fid: int, by: int, c: Db):
        """Stops a calendar link at once."""
        with db.tx(c):
            row = c.execute("SELECT * FROM calendar_feeds WHERE id = ? AND revoked_at IS NULL", (fid,)).fetchone()
            if not row:
                raise HTTPException(404, "not_found")
            may_change(c, by, row["person_id"])
            c.execute("UPDATE calendar_feeds SET revoked_at = ? WHERE id = ?", (db.now(), fid))
        return {"ok": True}

    @router.get("/api/feeds/{fid}/qr.svg")
    def feed_qr(fid: int, request: Request, c: Db):
        """A calendar link as a QR code to scan with the phone."""
        row = c.execute("SELECT * FROM calendar_feeds WHERE id = ? AND revoked_at IS NULL", (fid,)).fetchone()
        if not row or mine_only() not in (None, row["person_id"]):
            raise HTTPException(404, "not_found")
        svg = zxingcpp.create_barcode(view(row, request)["url"], zxingcpp.BarcodeFormat.QRCode).to_svg()
        return Response(svg, media_type="image/svg+xml")

    @router.get("/cal/{token}.ics")
    def feed(token: str, request: Request, c: Db):
        """What the phone's calendar app reads, every hour or so. A link taken back answers 404."""
        row = c.execute("SELECT f.*, p.nickname AS name, p.language, p.born_on, p.role, p.may FROM calendar_feeds f JOIN people p ON p.id = f.person_id "
                        "WHERE f.token = ? AND f.revoked_at IS NULL AND p.removed_at IS NULL", (token,)).fetchone()
        if not row:
            raise HTTPException(404, "not_found")
        c.execute("UPDATE calendar_feeds SET last_used_at = ? WHERE id = ?", (db.now(), row["id"]))
        c.commit()
        # A child's link holds only the pages a parent lets them see, as in Yusri.
        is_child = bool(row["born_on"]) and row["role"] != "admin"
        may = pin.levels(json.loads(row["may"]) if row["may"] else None, child=is_child) if row["role"] != "admin" else None
        text = feeds.build(c, row["person_id"], language=row["language"], plans=bool(row["plans"]), alerts=bool(row["alerts"]),
                           bins=bool(row["bins"]) and (may is None or pin.reaches(may, "bins", "see")),
                           entries=may is None or pin.reaches(may, "calendar", "see"), name=row["name"],
                           base=str(request.base_url).rstrip("/"), contracts=not is_child)
        return Response(text, media_type="text/calendar; charset=utf-8", headers={"content-disposition": 'inline; filename="yusri.ics"'})

    app.include_router(router)
