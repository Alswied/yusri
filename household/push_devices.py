# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether a device that gets notifications is still signed in as the person they are for.

A push address outlives a sign-in: the browser keeps it, so a shared tablet would show titles long after the sign-in ran out.
Each address is tied to the sign-in it was last seen with. While that lasts, reminders go out as chosen. Once it has run out, a
message only says that there is one and to sign in, and after SILENT_DAYS nothing goes there any more. A sign-out on purpose
takes the address away at once.

The tie is kept in the setting `push_signed_in`, a setting and no new column on purpose (see packs.py): the address as a hash,
the sign-in as the hash that `sessions` holds, and when it ends."""
import hashlib
import json
from datetime import datetime, timedelta

from . import db, pin

KEY = "push_signed_in"
GRACE_DAYS = 30  # for an address from before its sign-in was kept: as long as a sign-in lasts
SILENT_DAYS = 30  # after a sign-in ran out; signing in again brings the reminders back (core.js, pushBack)


def _name(endpoint: str) -> str:
    return hashlib.sha256(endpoint.encode()).hexdigest()


def _ties(conn) -> dict[str, list]:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (KEY,)).fetchone()
    try:
        return {str(k): [str(v[0]), str(v[1])] for k, v in json.loads(row["value"]).items()} if row else {}
    except (ValueError, TypeError, AttributeError, IndexError, KeyError):
        return {}


def _save(conn, ties: dict) -> None:
    conn.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value, "
                 "updated_at = excluded.updated_at", (KEY, json.dumps(ties, sort_keys=True), db.now()))


def tie(conn, endpoint: str | None, token: str | None) -> None:
    """This address is on the device signed in with `token`. Called wherever a device names its address while somebody is in."""
    when = pin.span(conn, token)
    if not endpoint or not when or not conn.execute("SELECT 1 FROM push_subscriptions WHERE endpoint = ?", (endpoint,)).fetchone():
        return
    ties = _ties(conn)
    now = [pin._token_hash(token), when[1]]
    if ties.get(_name(endpoint)) != now:
        _save(conn, ties | {_name(endpoint): now})


def signed_out(conn, token: str | None) -> None:
    """Somebody signed out on this device on purpose: its address goes, also when the page could not say so itself."""
    if not token:
        return
    mine = {name for name, (sign_in, _) in _ties(conn).items() if sign_in == pin._token_hash(token)}
    for row in conn.execute("SELECT id, endpoint FROM push_subscriptions").fetchall() if mine else ():
        if _name(row["endpoint"]) in mine:
            conn.execute("DELETE FROM push_subscriptions WHERE id = ?", (row["id"],))


def states(conn, subs: list) -> dict[int, str]:
    """For each address: `in` (reminders as chosen), `out` (only that there is one, and to sign in) or `silent` (nothing).
    An address from before this was kept has no tie until Yusri is opened on it once. In a home with PINs it counts as in for GRACE_DAYS more,
    as long as its person is signed in somewhere: no sign-in lasts longer unless it is used, and using it ties the address."""
    ties, now = _ties(conn), pin._now()
    kept, out = {}, {}
    locked = pin.any_pin(conn)
    for sub in subs:
        name = _name(sub["endpoint"])
        sign_in, ends = ties.get(name) or (None, None)
        if not sign_in and not locked:
            out[sub["id"]] = "in"
            continue
        if sign_in is None:
            sign_in, ends = "", (now + timedelta(days=GRACE_DAYS)).isoformat()
        grace = not sign_in and datetime.fromisoformat(ends) > now and bool(pin.devices(conn, sub["person_id"]))
        live = conn.execute("SELECT expires_at FROM sessions WHERE token_hash = ? AND person_id = ?", (sign_in, sub["person_id"])).fetchone()
        if live:
            ends = live["expires_at"]  # a sign-in that is used is given its days again (pin.renew)
        elif datetime.fromisoformat(ends) > now and not grace:
            ends = now.isoformat()  # ended before its time, and the address is still here: out from now on
        kept[name] = [sign_in, ends]
        over = now - datetime.fromisoformat(ends)
        out[sub["id"]] = "in" if (live or grace) and over < timedelta(0) else "silent" if over > timedelta(days=SILENT_DAYS) else "out"
    if kept != ties:
        _save(conn, kept)  # also forgets the ties of addresses that are gone
    return out
