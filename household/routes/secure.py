# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""HTTPS as a choice (P2): which way the family chose, and the root certificate for the phones. Registered by
create_app in household/server.py; see household/routes/__init__.py. The choice takes effect at the next start, when
start.sh or start.bat starts Caddy or Tailscale Serve beside plain HTTP (household/secure.py)."""

import os

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .. import db, online, secure
from ..server import own_address


class HttpsIn(BaseModel):
    by: int
    mode: str


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db

    def https_state(c) -> dict:
        tailscale = online.is_on(c, "tailscale")
        name = c.execute("SELECT value FROM settings WHERE key = 'tailnet_name'").fetchone()
        root_ready = secure.root_certificate(ctx.data_dir) is not None
        # In Docker, Caddy runs in its own container and Tailscale on the computer: a made certificate, or a given
        # Tailscale name, says they're there although this container can't see the programs.
        return {"mode": secure.mode(c), "port": secure.PORT, "address": own_address(), "http_port": int(os.environ.get("HOUSEHOLD_PORT", "8080")),
                "caddy_found": secure.found("caddy") or root_ready, "root_ready": root_ready,
                "tailscale_on": tailscale, "tailscale_found": secure.found("tailscale") or bool(secure.given_tailnet_name()),
                "tailnet_name": name[0] if name and tailscale else None, "in_docker": secure.in_docker()}

    @router.get("/api/https")
    def get_https(c: Db):
        """Whether HTTPS is on, and the addresses phones can open."""
        return https_state(c)

    @router.put("/api/https")
    def set_https(body: HttpsIn, c: Db):
        """An admin switches Secure at home on or off: Caddy, local, no internet. Anywhere follows Remote access."""
        with db.tx(c):
            ctx.admin_or_403(c, body.by)
            if body.mode not in secure.MODES:
                raise HTTPException(422, "bad_mode")
            secure.set_mode(c, body.mode, db.now())
            return https_state(c)

    @router.get("/api/https/root.crt")
    def root_certificate():
        """Caddy's root certificate, for a phone to trust once. Public by nature: it proves nothing and opens nothing."""
        path = secure.root_certificate(ctx.data_dir)
        if not path:
            raise HTTPException(404, "no_certificate")
        return FileResponse(path, media_type="application/x-x509-ca-cert", filename="yusri-root.crt")

    app.include_router(router)
