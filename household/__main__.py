# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""python -m household: serve the app to every device on the home network."""

import mimetypes
import os
import pathlib
import sys

import uvicorn

from . import db, firewall, hosts, online, pin, secure
from .server import create_app, own_address

mimetypes.add_type("text/javascript", ".js")  # Windows can take this from its registry, and get it wrong
mimetypes.add_type("application/manifest+json", ".webmanifest")
PORT = int(os.environ.get("HOUSEHOLD_PORT", "8080"))


def default_data(package=None) -> pathlib.Path:
    """Where the family's data goes when HOUSEHOLD_DATA says nothing.

    Run from the folder Yusri was cloned into, that is `data` beside the code, which is where it has always been and
    where Hadi's own home is. Run from an installed copy, the same rule would put the database inside site-packages,
    in the virtual environment: measured on 9 December 2026, a `pip install` of the wheel wrote the family's
    household.db to .../site-packages/data/household.db, where upgrading or removing the package takes the receipts,
    the purchases and the photos with it. An installed copy keeps its data in the person's own folder instead.
    """
    here = package or pathlib.Path(__file__).parent
    if here.parent.name != "site-packages":
        return here.parent / "data"
    share = os.environ.get("XDG_DATA_HOME")
    return (pathlib.Path(share) if share else pathlib.Path.home() / ".local" / "share") / "yusri"


DATA = pathlib.Path(os.environ["HOUSEHOLD_DATA"]) if os.environ.get("HOUSEHOLD_DATA") else default_data()


def reset_pin(data: pathlib.Path) -> str:
    """Forgotten PINs, cleared on the computer itself: whoever can type here has the data anyway. Every personal PIN
    goes, so an admin can choose a new one on the People page."""
    file = data / "household.db"
    if not file.exists():
        return f"No household at {file}."
    db.create(file)  # brings an older database up to date, so the PIN columns exist
    c = db.connect(file)
    try:
        with db.tx(c):
            had = [r[0] for r in c.execute("SELECT id FROM people WHERE pin IS NOT NULL")]
            for pid in had:
                pin.set_pin(c, pid, None)
    finally:
        c.close()
    return (f"Removed {len(had)} PIN(s). Each person can set a new one on the People page." if had else "Nobody had a PIN.")


def https_plan(data: pathlib.Path) -> str:
    """For the start scripts (P2): which HTTPS way to start beside plain HTTP, as KEY=value lines. Off when there is no
    household yet, or the family didn't choose one."""
    file = data / "household.db"
    if not file.exists():
        return "HTTPS_MODE=off"
    db.create(file)
    c = db.connect(file)
    try:
        plan = secure.plan(c, data, own_address(), hosts.own_names(), PORT, online.is_on(c, "tailscale"))
        if plan["TAILSCALE"] == "on":  # answer exactly this computer's Tailscale name, not every *.ts.net
            with db.tx(c):
                secure.save_tailnet_name(c, secure.tailnet_name(), db.now())
    finally:
        c.close()
    return "\n".join(f"{k}={v}" for k, v in plan.items())


if __name__ == "__main__" and sys.argv[1:] == ["reset-pin"]:
    print(reset_pin(DATA))
elif __name__ == "__main__" and sys.argv[1:] == ["https"]:
    print(https_plan(DATA))
elif __name__ == "__main__":
    address = own_address()
    shown = hosts.public_port()
    print(f"\n  Yusri is running.\n  On this computer:      http://localhost:{shown}\n"
          f"  On phones and tablets: http://{address}:{shown}\n", flush=True)
    blocked = firewall.note(address, shown)
    if blocked:
        print(blocked, flush=True)
    app = create_app(DATA)
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning")
