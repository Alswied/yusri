# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Online extras (P4): every feature that needs the internet, in one list. Yusri is offline first: everything else works
with no internet at all, and talks only to addresses on the home network.

Each extra is off on a new home, switched on only by an admin on More → Online extras, and can't be switched on
anywhere else. Each one says what leaves the home, who sees it, what they can and can't read, and how to switch it off
(the texts are in the page's word tables, `online_<key>_*`). A new extra is added here,
with the modules that reach the internet for it: tests/test_online.py fails when a module reaches outside the home
without being listed here or in HOME_ONLY.
"""

import json
import socket
import time

# key → the Python modules that talk to the internet for it. Tailscale is run by the start scripts, not by Yusri's code.
EXTRAS = {
    "tailscale": {"modules": [], "scripts": ["start.sh", "start.bat"]},
    "webpush": {"modules": ["household/push.py"], "scripts": []},
}

# Modules that make network calls, but only to addresses on the home network, and why that holds.
HOME_ONLY = {
    "household/receipts.py": "Ollama on this computer or the AI server, which hosts.home_url only accepts at home addresses",
    "household/models.py": "the same Ollama: installing a model asks Ollama, which does the download itself",
    "household/place.py": "the AI server on the home network, checked by hosts.home_url",
    "household/server.py": "the same Ollama, through models.py and receipts.py",
    "household/routes/models.py": "the same Ollama",
    "household/selftest.py": "the reader, which is the same Ollama",
    "household/hosts.py": "only looks names up, to check they are home addresses; sends nothing",
}

# Where "Check the internet" knocks once: the push services Web Push would use. Nothing is sent but a TCP handshake.
CHECK_HOSTS = [("fcm.googleapis.com", 443), ("web.push.apple.com", 443)]


def _key(name: str) -> str:
    return f"online_{name}"


def is_on(conn, name: str) -> bool:
    if name not in EXTRAS:
        raise KeyError(name)
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (_key(name),)).fetchone()
    return bool(row and json.loads(row[0]).get("on"))


def state(conn) -> dict:
    """Every extra with whether it's on, who switched it on and when."""
    out = {}
    for name in EXTRAS:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (_key(name),)).fetchone()
        value = json.loads(row[0]) if row else {}
        out[name] = {"on": bool(value.get("on")), "by": value.get("by"), "at": value.get("at")}
    return out


def switch(conn, name: str, on: bool, by: int, at: str) -> None:
    if name not in EXTRAS:
        raise KeyError(name)
    if on:
        conn.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) ON CONFLICT (key) DO UPDATE SET "
                     "value = excluded.value, updated_at = excluded.updated_at", (_key(name), json.dumps({"on": True, "by": by, "at": at}), at))
    else:
        conn.execute("DELETE FROM settings WHERE key = ?", (_key(name),))


def reach(hosts=None, timeout: float = 3.0, connect=None) -> dict:
    """Whether this computer reaches the internet at all: one TCP handshake with a push service, nothing sent.
    Only when an admin taps Check the internet, never by itself."""
    connect, started = connect or socket.create_connection, time.monotonic()
    for host, port in hosts or CHECK_HOSTS:
        try:
            connect((host, port), timeout=timeout).close()
            return {"ok": True, "host": host, "ms": round((time.monotonic() - started) * 1000)}
        except OSError:
            continue
    return {"ok": False, "host": None, "ms": None}
