# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Who is using a phone, personal PINs, and what admins and children may do (P1).

Choosing a person on a phone, browser or laptop signs it in as that person: an HttpOnly cookie for 30 days, of which
only the hash is stored. A grown-up may have a personal PIN; then choosing them asks for it once per device. Once any
person has a PIN, nothing but the sign-in itself answers without signing in, and only admins reach the admin pages
(`ADMIN`). Children never reach them either, nor the money and Children pages, and they change only what a parent
allowed (`LEVELS`, `PAGE_ROUTES`), and a profile without a PIN is chosen only on a device a parent trusted. Without any PIN everything works as before, so a family that wants no PINs never sees one.

It keeps curious guests and children out, not a determined attacker: plain HTTP on the home network can be read by
anyone on it (HTTPS, P2, closes that), and whoever has the computer has the data. After 5 wrong PINs anyone waits a
minute, and each further 5 wrong tries doubles the wait, up to an hour, so guessing a 4-digit PIN takes weeks. A forgotten PIN: another admin removes it, or on the computer `python -m household reset-pin`.
"""

import contextvars
import hashlib
import hmac
import json
import re
import secrets
import time
import unicodedata
from datetime import datetime, timedelta, timezone

from . import db

COOKIE = "yusri_who"
DAYS = 30
TRIES, WAIT = 5, 60  # wrong tries before waiting, and the first wait in seconds
LONGEST_WAIT = 3600  # each further 5 wrong tries doubles the wait, up to an hour, until a right PIN
PIN = re.compile(r"[0-9]{4,8}")

# The person signed in on the request being answered, set by the who_guard middleware for the routes to check.
signed_in: contextvars.ContextVar[dict | None] = contextvars.ContextVar("signed_in", default=None)


def _routes(pairs):
    return [(methods, re.compile(path)) for methods, path in pairs]


# Answered without signing in, even with PINs on: choosing who you are, and what other computers and apps fetch.
OPEN = _routes([
    ({"GET", "POST", "DELETE"}, r"/api/session"),
    ({"GET"}, r"/api/people|/api/status|/api/settings/currency|/api/https/root\.crt|/api/ai-server/script\.(sh|ps1)|/api/ha/summary"),
    ({"POST"}, r"/api/restore"),                                     # only into an empty home
    ({"POST"}, r"/api/session/elsewhere"),                           # your own other sign-ins, by this device's cookie: a child too (#12)
])

# Only admins, once anyone has a PIN or when a non-admin is signed in. Without PINs, routes also check `by` as before.
ADMIN = _routes([
    ({"GET", "POST", "PUT", "DELETE"}, r"/api/photo-albums(/.*)?|/api/photos|/api/photos/(selection|order)"),
    ({"POST"}, r"/api/people"),
    ({"PUT", "DELETE"}, r"/api/people/\d+"),                         # roles, renames, removing a person (PATCH: own language)
    ({"PUT"}, r"/api/people/\d+/may"),                               # what a child may do
    ({"PUT"}, r"/api/people/\d+/may-see"),                           # whose data an account may see (the access card)
    ({"GET", "POST"}, r"/api/kids/\d+/erase"),                     # deleting a child completely (household/erase.py)
    ({"POST", "DELETE"}, r"/api/device/trust"),                      # trusting this device for profiles without a PIN
    ({"GET", "POST"}, r"/api/backup"),
    ({"GET"}, r"/api/backup/info|/api/quality|/api/storage"),
    ({"PUT"}, r"/api/settings/backup-keep"),
    ({"POST"}, r"/api/backup/clean"),
    ({"PUT"}, r"/api/backup/copy-folder"),
    ({"POST"}, r"/api/move/(out|stay)"),
    ({"GET"}, r"/api/data/counts"),
    ({"POST"}, r"/api/people/\d+/sign-out"),                         # signing someone out on every device (#12)                                  # what a home holds, to compare computers after a move
    ({"GET"}, r"/api/export/.+|/api/calendar\.ics|/api/analytics\.csv"),  # every export
    ({"POST"}, r"/api/market/import|/api/market/imports/\d+/undo"),
    ({"PUT"}, r"/api/market/entry"),                                 # correcting a market entry by hand (#15)
    ({"GET", "POST", "PUT", "DELETE"}, r"/api/models(/.*)?"),        # the AI model page
    ({"GET", "PUT"}, r"/api/reading|/api/learn"),                    # its advanced settings
    ({"GET", "PUT"}, r"/api/ai-place"),
    ({"POST"}, r"/api/ai-place/check|/api/ai-server/find"),
    ({"GET"}, r"/api/ai-server/steps"),
    ({"GET", "PUT", "POST"}, r"/api/online(/.*)?"),                  # connected features (P4)
    ({"PUT"}, r"/api/push/mode"),
    ({"GET", "PUT"}, r"/api/https"),                                 # Where your data lives (P2)
    ({"GET", "PUT", "POST"}, r"/api/extras(/.*)?"),                  # Home extras (H1–H5)
    ({"PUT"}, r"/api/settings/(country|currency|deposit|shopping|warning-days|week-start)"),
    ({"GET", "PUT"}, r"/api/training"),                              # collecting training data (ML8)
    ({"POST"}, r"/api/training/delete"),  # the family's settings (bins and Children: on their pages)
])

# Never for a child, whatever a parent allows: money, the Children pages, and contracts, papers and warranties (C1–C7).
# The Sunday digest too: it holds the week's spending and every child's next check-up.
CHILD_NEVER = _routes([
    ({"GET", "POST", "PUT", "DELETE"}, r"/api/photos(/.*)?|/api/photo-albums(/.*)?"),
    ({"PUT", "DELETE"}, r"/api/additions/\d+"),                     # historical additions may carry prices; stock changes use /api/stock instead
    ({"GET"}, r"/api/(analytics|stats|purchases|receipts|market|cheapest|stores|insights)(/.*)?|/api/kids(/\d+|/read/result)?|/api/settings/kids|/api/digest"),
    ({"GET", "POST", "PUT", "DELETE"}, r"/api/contracts(/.*)?"),
    ({"POST"}, r"/api/ask/check"),                                   # a child's questions are never collected for training (ML8)
    ({"POST"}, r"/api/calendar/import|/api/imports/(read|pages|page|review|save)"),
    ({"POST"}, r"/api/stars/\d+/rewards|/api/rewards/\d+/redeem"),
    ({"PATCH", "DELETE"}, r"/api/rewards/\d+"),
    ({"PUT"}, r"/api/market/pack/\d+"),                             # a bought product's pack size, on Price check
    ({"POST", "DELETE"}, r"/api/market/matches"),                    # its answers, "the same item" or not
])

# What a child may do, one level per page, chosen by a parent under People. Each level allows its routes and every
# lower level's. A page whose lowest level isn't reached is hidden: its reads are refused too. Reads that belong to no
# page (Home, names for translating, categories) stay open; any other change a child would make is refused.
LEVELS = {
    "calendar": ["hidden", "see", "tick", "add", "all"],
    "routines": ["hidden", "see", "tick", "all"],
    "shopping": ["hidden", "see", "tick", "add", "all"],
    "stock": ["hidden", "see", "change"],
    "bins": ["hidden", "see", "change"],
    "products": ["hidden", "see", "change"],
    "names": ["hidden", "see", "change"],
    "ask": ["off", "on"],
    "scan": ["off", "on"],
    # Grown-up pages (Hadi, 4 Dec 2026): an admin decides whether another grown-up reaches them. A child never does,
    # whatever is set here: CHILD_NEVER refuses their routes first.
    "contracts": ["hidden", "see", "all"],
    "statistics": ["hidden", "see"],
    "pricecheck": ["hidden", "see"],
}
CHILD_DEFAULT = {"calendar": "see", "routines": "tick", "shopping": "add", "stock": "see", "bins": "see",
                 "products": "hidden", "names": "hidden", "ask": "on", "scan": "off",
                 "contracts": "hidden", "statistics": "hidden", "pricecheck": "hidden"}
# A grown-up who is not an admin reaches everything by default, as before, except Price check: that page was an
# admin's alone until now, and stays so until an admin opens it (Hadi, 4 Dec 2026).
ADULT_DEFAULT = {"pricecheck": "hidden"}
PAGE_ROUTES = {  # page: [(level it needs, routes)]
    "calendar": [("see", _routes([({"GET"}, r"/api/next-up|/api/agenda(/search)?|/api/tasks/\d+|/api/feeds|/api/imports/sources"),
                                  ({"POST"}, r"/api/feeds(/\d+/renew)?"), ({"DELETE"}, r"/api/feeds/\d+")])),  # their own calendar link
                 ("tick", _routes([({"POST"}, r"/api/tasks/\d+/(done|booked|undo)")])),
                 ("add", _routes([({"POST"}, r"/api/events|/api/tasks|/api/calendar/import|/api/imports/(read|pages|page|review|save)")])),
                 ("all", _routes([({"PUT", "DELETE"}, r"/api/events/\d+|/api/tasks/\d+")]))],
    "routines": [("see", _routes([({"GET"}, r"/api/routines|/api/routines/\d+/icon|/api/routines/on/[\d-]+|/api/stars(/\d+)?|/api/routines/family(/\d+/icon)?")])),
                 ("tick", _routes([({"PUT"}, r"/api/routines/\d+/days/[\d-]+")])),
                 ("all", _routes([({"POST"}, r"/api/routines|/api/routines/order|/api/routines/\d+/icon|/api/stars/\d+/rewards|/api/rewards/\d+/redeem|/api/routines/family(/\d+/icon)?"),
                                  ({"PATCH", "DELETE"}, r"/api/routines/family/\d+"),
                                  ({"PUT", "DELETE"}, r"/api/routines/\d+"), ({"DELETE"}, r"/api/routines/\d+/icon"), ({"PATCH", "DELETE"}, r"/api/rewards/\d+")]))],
    "shopping": [("see", _routes([({"GET"}, r"/api/shopping|/api/settings/shopping")])),
                 ("tick", _routes([({"PATCH"}, r"/api/shopping/\d+")])),  # only ticking: the route refuses a new amount below "all"
                 ("add", _routes([({"POST"}, r"/api/shopping")])),
                 ("all", _routes([({"DELETE"}, r"/api/shopping/\d+"), ({"POST"}, r"/api/shopping/(\d+/(never|restore)|to-stock|generate)")]))],
    "stock": [("see", _routes([({"GET"}, r"/api/stock|/api/lookup|/api/use-first")])),
              ("change", _routes([({"POST", "PATCH"}, r"/api/stock/\d+"), ({"POST"}, r"/api/additions|/api/barcode/read"),
                                  ({"PUT", "DELETE"}, r"/api/additions/\d+")]))],
    "bins": [("see", _routes([({"GET"}, r"/api/waste")])),
             ("change", _routes([({"POST"}, r"/api/waste/(read|check|pickups)"), ({"PUT", "DELETE"}, r"/api/waste/pickups/\d+"),
                                 ({"PUT"}, r"/api/settings/waste")]))],
    "products": [("see", _routes([({"GET"}, r"/api/products(/similar)?")])),
                 ("change", _routes([({"POST"}, r"/api/products/\d+/buying")]))],
    "names": [("see", _routes([({"GET"}, r"/api/names/(never-matches|links)")])),  # the names list itself translates every page
              # Correcting a name, or a family-made category's two sides, needs the Stock translation page (Hadi, 4 Dec
              # 2026). Reading /api/categories stays open like /api/names: every list needs it to show its words.
              ("change", _routes([({"PUT", "DELETE"}, r"/api/names/(\d+|printed)"), ({"POST"}, r"/api/names/(fill|\d+/suggest)"),
                                  ({"PUT"}, r"/api/categories"), ({"POST"}, r"/api/categories/(fill|suggest)")]))],
    # Confirming what Ask filled in belongs to Ask; the route itself asks for the level of the page the entry goes to.
    "ask": [("on", _routes([({"POST"}, r"/api/ask(/line|/confirm)?")]))],
    "scan": [("on", _routes([({"POST"}, r"/api/scan|/api/drafts/\d+/confirm|/api/receipts"), ({"DELETE"}, r"/api/drafts/\d+"),
                             ({"GET"}, r"/api/scan/(status|result)"), ({"POST"}, r"/api/scan/translate")]))],
    "contracts": [("see", _routes([({"GET"}, r"/api/contracts(/.*)?")])),
                  ("all", _routes([({"POST", "PUT", "PATCH", "DELETE"}, r"/api/contracts(/.*)?")]))],
    "statistics": [("see", _routes([({"GET"}, r"/api/(analytics|stats|insights)(/.*)?")]))],
    "pricecheck": [("see", _routes([({"GET"}, r"/api/(market|cheapest|stores)(/.*)?"),
                                    ({"POST", "DELETE"}, r"/api/market/matches")]))],  # whoever sees its questions answers them
}
# A child may always do these: sign in or out, get reminders on their phone, choose their own icon and colour, their language, and keep their own settings.
# `/api/sync` is here because a child's phone must sync like anyone's. It is not a hole: household/sync.py holds
# every account to the same boundary the routes keep — db.may_see for whose rows, pin.LEVELS for which tables and
# whether it may write them, and never money or the Children pages for a child (tests/test_sync.py).
CHILD_ALWAYS = _routes([({"POST", "DELETE"}, r"/api/session"), ({"POST"}, r"/api/push/(un)?subscribe"), ({"PUT"}, r"/api/people/\d+/(?:look|prefs)"),
                       ({"PATCH"}, r"/api/people/\d+"), ({"POST"}, r"/api/sync"), ({"GET"}, r"/api/sync/tables")])

# The only reads a child reaches that belong to no page: the app shell, the two word tables every list needs, and
# Home's own pieces. Everything else is refused (Hadi, 14 Dec 2026). Until now the last line of `member_may` let a
# child read ANY route that no table named, so each of the 21 iPhone screens still to be built would have added
# child-readable routes silently. A forgotten route is now a visible 403 instead. Every line here is a decision, not
# a list: a new read goes in only when a child's own screen needs it, with the reason beside it.
CHILD_READS = _routes([
    ({"GET"}, r"/|/index\.html|/icons/[^/]+\.png|/icons/[^/]+/[^/]+\.png|/manifest/[^/]+\.webmanifest"),  # the app shell: the page itself can't need a sign-in to load
    ({"GET"}, r"/cal/[^/]+\.ics"),                    # a calendar link carries its own token and checks pin.reaches itself (routes/feeds.py)
    ({"GET"}, r"/api/version|/api/changes"),           # the file list a phone keeps, and the counter that tells a page to refresh. No data.
    ({"GET"}, r"/api/names|/api/categories"),          # the two word tables: every list on every page shows its words from these
    ({"GET"}, r"/api/about"),                          # More → Settings → About is in everybody's menu, a child's too
    ({"GET"}, r"/api/people/\d+/prefs"),                # their own view choices, read on every sign-in. This check sees only the
    #                                                      path, so `own_prefs` in routes/pin.py is what holds it to their own person.
    ({"GET"}, r"/api/home-start"),                     # Home's one answer; it runs each piece through this same check (routes/home.py)
    ({"GET"}, r"/api/home|/api/today|/api/routines/today|/api/reminders|/api/drafts|/api/kids-view"),  # Home's pieces, each refusing on its own: child_sees("calendar"), child_may_scan(), pin.own()
])


def own(person_id: int | None) -> int | None:
    """Whose plans a request may show: a child always sees their own, whatever person the page asked for, and a
    signed-in grown-up who picked nobody sees their own view, not the whole database. Asking for nobody used to mean
    no filter at all (`db.for_person(None)` adds no clause), so Home and the calendar showed one grown-up every other
    grown-up's private entries while the access card promised otherwise (Hadi, 5 Dec 2026). With nobody signed in
    (a home with no PINs) it stays unfiltered, as it always was."""
    me = signed_in.get()
    if not me:
        return person_id
    return me["id"] if me["child"] or person_id is None else person_id


def viewing(person_id: int | None) -> tuple[int | None, int | None]:
    """Who is looking, and whose entries the page asked to narrow to. These are two different things: naming somebody
    on a page must never hand the viewer that person's eyes, which is how one grown-up could read another's private
    entries by picking them in a filter (Hadi, 5 Dec 2026). A child is always their own viewer. With nobody signed in
    (a home with no PINs) both are empty and nothing is filtered, as it always was."""
    me = signed_in.get()
    if not me:
        return person_id, None
    if me["child"]:
        return me["id"], None
    if me["role"] == "admin" and person_id != me["id"]:
        # An admin is never limited (Hadi, 10 Dec 2026): with no list stored, an admin was held to a grown-up's starting
        # rule, their own and the children's, so another grown-up's routines and plans were out of reach. Nobody picked
        # is now the whole home, and picking someone narrows to that person. Picking themself keeps their own view.
        return None, person_id or None
    return me["id"], (person_id if person_id and person_id != me["id"] else None)


def plan_visible(conn, row) -> bool:
    """Whether the person signed in may open or change one plan found by its number: a task, an event or a routine.
    The same boundary the lists keep (db.scope): what the whole family shares with nobody named, their own, anything
    naming them, and the people an admin let this account see (db.may_see). An admin reaches the whole home.

    Until 0.1.170 this only held a child back, from the days when every grown-up saw the whole home. Once an admin
    could set whose data an account reaches (0.1.167), that left a hole: one grown-up could still read, change or
    delete another's task or event by its number, done ones included (Hadi, 5 Dec 2026)."""
    me = signed_in.get()
    if not me or me["role"] == "admin":
        return True
    if row["person_id"] is None and not row["for_ids"]:
        return True  # shared by nature: it belongs to the whole home
    allowed = db.may_see(conn, me["id"])
    named = {int(p) for p in (row["for_ids"] or "").strip(",").split(",") if p.strip().isdigit()}
    return row["person_id"] in allowed or bool(named & allowed)


def actor(person_id: int | None) -> int | None:
    """Attribute an action to its signed-in caller, never an ID supplied for somebody else."""
    me = signed_in.get()
    return me["id"] if me else person_id


def child_sees(page: str) -> bool:
    """Whether the signed-in person may see a page's data: anyone but a child whose parent hid it."""
    me = signed_in.get()
    return not (me and me["role"] != "admin") or reaches(me["may"], page, "see")


def child_may_scan() -> bool:
    """Whether the signed-in person may see receipts read but not confirmed: anyone but a child who may not scan."""
    me = signed_in.get()
    return not (me and me["role"] != "admin") or reaches(me["may"], "scan", "on")


def signed_in_reaches(page: str, level: str) -> bool:
    me = signed_in.get()
    return not me or me["role"] == "admin" or reaches(me["may"], page, level)


def child_sees_money() -> bool:
    """Whether the signed-in person may see anything worked out from money, such as Home's What stands out count."""
    me = signed_in.get()
    return not (me and me["child"])


def levels(saved, child=True) -> dict:
    """Configured levels with child defaults or full access for existing adult members."""
    chosen = saved if isinstance(saved, dict) else {}
    return {page: chosen[page] if chosen.get(page) in steps else (CHILD_DEFAULT[page] if child else ADULT_DEFAULT.get(page, steps[-1]))
            for page, steps in LEVELS.items()}


def reaches(may: dict, page: str, needed: str) -> bool:
    steps = LEVELS[page]
    return steps.index(levels(may)[page]) >= steps.index(needed)


def _match(rules, method: str, path: str) -> bool:
    return any(method in methods and pattern.fullmatch(path) for methods, pattern in rules)


def open_route(method: str, path: str) -> bool:
    return _match(OPEN, method, path)


def admin_only(method: str, path: str) -> bool:
    return _match(ADMIN, method, path)


def member_may(method: str, path: str, may: dict, child: bool) -> bool:
    """A child never reaches money, the Children pages or admin pages. Within a page, the level a parent chose decides;
    anything that belongs to no page is refused unless `CHILD_READS` names it. A grown-up member is not limited here:
    only `ADMIN` holds them back."""
    if admin_only(method, path) or (child and _match(CHILD_NEVER, method, path)):
        return False
    if _match(CHILD_ALWAYS, method, path):
        return True
    for page, steps in PAGE_ROUTES.items():
        for needed, rules in steps:
            if _match(rules, method, path):
                return reaches(may, page, needed)
    return not child or _match(CHILD_READS, method, path)


def child_may(method: str, path: str, may: dict) -> bool:
    return member_may(method, path, may, child=True)


def latin_digits(text: str) -> str:
    """Every decimal digit of any script as 0-9, so a PIN typed on an Arabic keyboard is the same PIN as on a Latin one."""
    return "".join(str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in text)


_OLD_SCRIPTS = (str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"), str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))  # Arabic-Indic, Persian


def _hash(pin: str, salt: bytes) -> bytes:
    return hashlib.scrypt(pin.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def quiet(conn, pid: int, keep: str | None = None) -> None:
    """A device signed out from afar, such as a lost phone, stops showing the person's reminders as well (T19). `keep` is where
    the device in hand gets them."""
    conn.execute("DELETE FROM push_subscriptions WHERE person_id = ? AND endpoint != ?", (pid, keep or ""))


def set_pin(conn, pid: int, pin: str | None, keep: str | None = None) -> None:
    """A person's new PIN, or None to remove it. Either way every device signed in as them has to sign in again, and their
    reminders stop on every device but `keep`."""
    if pin is not None:
        pin = latin_digits(pin)
        if not PIN.fullmatch(pin):
            raise ValueError("bad_pin")
    salt = secrets.token_bytes(16)
    conn.execute("UPDATE people SET pin = ? WHERE id = ?",
                 (json.dumps({"salt": salt.hex(), "hash": _hash(pin, salt).hex()}) if pin else None, pid))
    conn.execute("DELETE FROM sessions WHERE person_id = ?", (pid,))
    quiet(conn, pid, keep)


def has_pin(conn, pid: int | None) -> bool:
    return pid is not None and conn.execute("SELECT 1 FROM people WHERE id = ? AND pin IS NOT NULL", (pid,)).fetchone() is not None


def any_pin(conn) -> bool:
    return conn.execute("SELECT 1 FROM people WHERE pin IS NOT NULL AND removed_at IS NULL").fetchone() is not None


def matches(conn, pid: int, pin: str) -> bool:
    row = conn.execute("SELECT pin FROM people WHERE id = ?", (pid,)).fetchone()
    if not row or not row[0] or not isinstance(pin, str):
        return False
    latin = latin_digits(pin)
    if not PIN.fullmatch(latin):
        return False
    saved = json.loads(row[0])
    salt = bytes.fromhex(saved["salt"])
    # Until 1.0.8 a PIN typed in Arabic digits was saved as the hash of those very characters. Such a PIN is found
    # whichever digits are typed now, so the same five-wrong-tries wait still covers every candidate.
    return any(hmac.compare_digest(_hash(t, salt).hex(), saved["hash"])
               for t in dict.fromkeys((latin, pin, *(latin.translate(m) for m in _OLD_SCRIPTS))))


SHORT_HOURS = 12  # signed in without "Stay signed in": until the browser closes, and at most this long


def span(conn, token: str | None) -> tuple[str, str] | None:
    """When this device's sign-in began and when it ends, while it lasts."""
    row = token and conn.execute("SELECT created_at, expires_at FROM sessions WHERE token_hash = ? AND expires_at > ?", (_token_hash(token), _now().isoformat())).fetchone()
    return (row[0], row[1]) if row else None


def stays(when: tuple[str, str]) -> bool:
    """Whether a sign-in was made with "Stay signed in": it was given longer than the short one's hours."""
    return datetime.fromisoformat(when[1]) - datetime.fromisoformat(when[0]) > timedelta(hours=SHORT_HOURS)


def cookie_age(when: tuple[str, str]) -> int | None:
    """How long the browser keeps the cookie: as long as the sign-in, or for a short one until the browser closes."""
    return max(1, round((datetime.fromisoformat(when[1]) - _now()).total_seconds())) if stays(when) else None


def set_cookie(reply, request, token: str, age: int | None, name: str = COOKIE) -> None:
    """A sign-in cookie, never readable by a page's script. When the page came over HTTPS (P2), directly or through Caddy or
    Tailscale, it is marked Secure, so the browser never sends it over plain HTTP, where anyone on the Wi-Fi could read it."""
    https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").split(",")[0].strip() == "https"
    reply.set_cookie(name, token, max_age=age, httponly=True, samesite="strict", path="/", secure=https)


def renew(conn, token: str | None) -> int | None:
    """In a home without PINs a sign-in that stays is given its 30 days again while it is used, once a day: the tablet on the
    wall, whose page is never closed, was thrown out after a month although anybody may choose anybody there. Never a short
    one, and never once somebody has a PIN: then a device asks again after 30 days. The cookie's new age, or None."""
    when = span(conn, token)
    if not when or not stays(when) or any_pin(conn):
        return None
    now = _now()
    if datetime.fromisoformat(when[1]) - now > timedelta(days=DAYS - 1):
        return None
    kept = conn.execute("UPDATE sessions SET expires_at = ? WHERE token_hash = ?", ((now + timedelta(days=DAYS)).isoformat(), _token_hash(token))).rowcount
    return DAYS * 86400 if kept else None  # ended this very moment: its dead cookie must not go out again, over a new one


def ends_in(conn, token: str | None) -> int | None:
    """In how many seconds this device's sign-in ends, or None where nobody is in, or where using it gives it its days again (`renew`)."""
    when = span(conn, token)
    if not when or (stays(when) and not any_pin(conn)):
        return None
    return max(0, int((datetime.fromisoformat(when[1]) - _now()).total_seconds()))


def sign_in(conn, pid: int, stay: bool = True, like: tuple[str, str] | None = None) -> str:
    """This device is this person for 30 days, or without staying signed in for at most 12 hours. `like` is the span of the
    sign-in this one replaces, whose end it keeps. Only the token's hash is stored."""
    token, now = secrets.token_urlsafe(32), _now()
    began, ends = like or (now.isoformat(), (now + (timedelta(days=DAYS) if stay else timedelta(hours=SHORT_HOURS))).isoformat())
    conn.execute("DELETE FROM sessions WHERE expires_at < ?", (now.isoformat(),))
    conn.execute("INSERT INTO sessions (token_hash, person_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                 (_token_hash(token), pid, began, ends))
    return token


def who(conn, token: str | None) -> dict | None:
    """The person this device is signed in as, with whether they are a child and what they may do."""
    if not token:
        return None
    row = conn.execute("SELECT p.id, p.nickname AS name, p.role, p.born_on, p.may, p.language FROM sessions s JOIN people p ON p.id = s.person_id "
                       "WHERE s.token_hash = ? AND s.expires_at > ? AND p.removed_at IS NULL",
                       (_token_hash(token), _now().isoformat())).fetchone()
    if not row:
        return None
    child = bool(row["born_on"]) and row["role"] != "admin"
    return {"id": row["id"], "name": row["name"], "role": row["role"], "child": child, "language": row["language"],
            "may": levels(json.loads(row["may"]) if row["may"] else None, child=child) if row["role"] != "admin" else {}}


def sign_out(conn, token: str | None) -> None:
    if token:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))


def devices(conn, pid: int) -> int:
    """On how many devices this person is signed in now."""
    return conn.execute("SELECT COUNT(*) FROM sessions WHERE person_id = ? AND expires_at > ?", (pid, _now().isoformat())).fetchone()[0]


def sign_out_elsewhere(conn, pid: int, keep: str | None = None) -> int:
    """Ends this person's sign-ins on every device but the one holding `keep` (#12): a phone left signed in at a
    friend's asks who is using it again. Trusted devices stay trusted; only an admin forgets those. Returns how many ended."""
    return conn.execute("DELETE FROM sessions WHERE person_id = ? AND token_hash != ?",
                        (pid, _token_hash(keep) if keep else "")).rowcount


DEVICE_COOKIE = "yusri_device"
DEVICE_DAYS = 400  # a trusted device stays trusted until a parent forgets it; browsers keep a cookie at most this long


def trust(conn, by: int) -> str:
    """A parent trusts this device: profiles without a PIN, such as children, may be chosen on it. Only the hash is kept."""
    token, now = secrets.token_urlsafe(32), _now()
    conn.execute("INSERT INTO trusted_devices (token_hash, by_person, created_at) VALUES (?, ?, ?)", (_token_hash(token), by, now.isoformat()))
    return token


def trusted(conn, token: str | None) -> bool:
    return bool(token) and conn.execute("SELECT 1 FROM trusted_devices WHERE token_hash = ?", (_token_hash(token),)).fetchone() is not None


def forget_device(conn, token: str | None) -> None:
    if token:
        conn.execute("DELETE FROM trusted_devices WHERE token_hash = ?", (_token_hash(token),))


class Tries:
    """Wrong tries, counted for the whole home and kept by whose PIN was tried: after 5 anyone waits a minute before trying again, so trying many
    names in turn helps nobody. For the PINs that were tried, each further 5 double the wait (2, 4, 8 … minutes, at most an hour); everybody else
    waits the minute only. A right PIN takes away the wrong tries at that person's PIN and no others: with one's own nobody buys new guesses at
    somebody else's."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.wrong: dict[int | None, int] = {}  # since the last wait
        self.rounds: dict[int | None, int] = {}  # how many waits this PIN had a part in
        self.until: dict[int | None, float] = {}
        self.everyone = 0.0

    def wait(self, pid: int | None = None) -> int:
        return max(0, int(max(self.everyone, self.until.get(pid, 0.0)) - self.clock() + 0.999))

    def failed(self, pid: int | None = None) -> None:
        self.wrong[pid] = self.wrong.get(pid, 0) + 1
        if sum(self.wrong.values()) >= TRIES:
            now = self.clock()
            self.everyone = now + WAIT
            for one in self.wrong:
                self.until[one] = now + min(LONGEST_WAIT, WAIT * 2 ** self.rounds.get(one, 0))
                self.rounds[one] = self.rounds.get(one, 0) + 1
            self.wrong = {}

    def passed(self, pid: int | None = None) -> None:
        for kept in (self.wrong, self.rounds, self.until):
            kept.pop(pid, None)
