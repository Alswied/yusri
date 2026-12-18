# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""About Yusri: the version, the room it takes, the licence and the credits from NOTICE, and where the docs are. Registered by create_app in household/server.py; see household/routes/__init__.py."""

import re

from fastapi import APIRouter

from .. import __version__, pin, storage
from ..models import CATALOG
from ..server import WEB


ROOT = WEB.parent.parent
DOCS = "https://github.com/Alswied/yusri/tree/main/docs"  # opens in the browser; Yusri fetches nothing
# The source code, offered to everyone who opens Yusri over the home network. Change the address here alone: the
# page and its text never hold it. Today it points at the private repository, so only its owner can open it.
SOURCE = "https://github.com/Alswied/yusri"


# NOTICE spells the licence out in a sentence; About shows the short name. Hadi chose AGPL-3.0-or-later on
# 11 December 2026 (it was Apache-2.0 until then), so both are listed: an old NOTICE still reads correctly.
SHORT = {"Affero General Public License, version 3 or later": "AGPL-3.0-or-later",
         "Apache License, Version 2.0": "Apache-2.0"}


def credits(notice: str) -> dict:
    """The copyright, the licence and the packages Yusri installs, each with its own licence, as NOTICE says (W1)."""
    lines = [x.strip() for x in notice.splitlines()]
    licence = next((x for x in lines if x.startswith("Licensed under")), "")
    block = notice.split("own licence:", 1)[1].strip().split("\n\n", 1)[0] if "own licence:" in notice else ""
    packages = [{"name": n.strip(), "licence": lic} for n, lic in re.findall(r"([\w.-]+)\s*\(((?:[^()]|\([^()]*\))*)\)", block)]
    return {"copyright": next((x for x in lines if x.startswith("Copyright")), ""), "licence": SHORT.get(next((k for k in SHORT if k in licence), ""), licence),
            "packages": packages, "separate": "Ollama" if "Ollama" in notice else None}


def register(app, ctx):
    router = APIRouter()
    Db = ctx.Db
    data_dir = ctx.data_dir
    reader = ctx.reader

    @router.get("/api/about")
    def about(c: Db):
        """What this is, and how much room it takes on this computer, part by part (household/storage.py). The folder
        on the computer and how much the family has saved up are an admin's to see: Ask Yusri has refused them to
        everybody else since it was written (household/ask.py storage_query - "paths on the computer belong to
        whoever looks after it"), and this route, which takes no `by` and asked nobody, was the door that did not.
        The keys are left out rather than emptied, so the page draws no blank row where they would have been."""
        version = __version__  # from the code itself: an installed copy's own record can lag behind
        model_gb = next((m["size_gb"] for m in CATALOG if m["id"] == reader.model), None)
        used = storage.usage(c, data_dir, WEB.parent)
        parts = [{"key": p["key"], "bytes": p["bytes"]} for p in used["parts"]]
        count = lambda table, where="": c.execute(f"SELECT COUNT(*) FROM {table} {where}").fetchone()[0]  # noqa: E731
        notice = ROOT / "NOTICE"
        answer = {"version": version, "model": reader.model, "credits": credits(notice.read_text("utf-8")) if notice.exists() else None, "docs": DOCS, "source": SOURCE, "model_bytes": round(model_gb * 1e9) if model_gb else None,
                "storage": parts, "total": used["total"], "free": used["disk"]["free"] if used["disk"] else 0}
        me = pin.signed_in.get()
        if me is not None and me["role"] != "admin":
            return answer                      # no folder path and no counts: a member's and a child's About stops here
        return answer | {"data_dir": used["folder"],
                         "counts": {"receipts": count("receipts", "WHERE voided_at IS NULL"), "products": count("products"), "people": count("people", "WHERE removed_at IS NULL"),
                                    "market_products": count("market_products"), "market_prices": count("market_prices")}}

    app.include_router(router)
