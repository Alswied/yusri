# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""P3: the installable app. A manifest and icons, a service worker for the shop with no connection, ticks that count
once, live barcodes, Share → Yusri, Open in Yusri links in the phone calendar, and Web Push as an online extra."""
import hashlib
import json
from urllib.parse import quote
from datetime import datetime

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from shared import *  # noqa: F403

from household import feeds, online, push


@pytest.fixture
def home(tmp_path):
    app = create_app(tmp_path, FakeReader())
    c = TestClient(app)
    admin = c.post("/api/people", json={"name": "Hanna", "language": "de"}).json()["id"]
    lena = c.post("/api/people", json={"name": "Lena", "language": "en"}).json()["id"]
    return c, admin, lena, tmp_path


def test_the_app_can_be_added_to_the_home_screen(home):
    c, *_ = home
    page = c.get("/").text
    assert '<link rel="manifest" href="manifest/burgundy.webmanifest">' in page and 'rel="apple-touch-icon" href="icons/burgundy/180.png"' in page
    r = c.get("/manifest.webmanifest")
    assert r.headers["content-type"].startswith("application/manifest+json")
    manifest = r.json()
    assert manifest["display"] == "standalone" and manifest["start_url"] == "/"
    assert manifest["share_target"]["action"] == "/share" and manifest["share_target"]["method"] == "POST"
    for icon in manifest["icons"]:
        assert c.get(icon["src"]).status_code == 200, icon
    for size in (180, 192, 512):
        picture = Image.open(io.BytesIO(c.get(f"/icons/{size}.png").content))
        assert picture.size == (size, size) and picture.getpixel((size // 2, size // 8))[:3] == (0x7b, 0x1e, 0x3a)  # burgundy, the default
    assert c.get("/icons/64.png").status_code == 404


def test_the_icon_takes_the_colour_picked_on_the_phone(home):
    """Green picked on a phone: its tab logo, its home-screen icon and the install file are green too."""
    c, *_ = home
    m = c.get("/manifest/green.webmanifest").json()
    assert m["theme_color"] == "#1f6f5c" and m["share_target"]["action"] == "/share"
    for icon in m["icons"]:
        picture = Image.open(io.BytesIO(c.get(icon["src"]).content))
        assert picture.getpixel((picture.size[0] // 2, picture.size[0] // 8))[:3] == (0x1f, 0x6f, 0x5c), icon
    assert c.get("/icons/green/180.png").status_code == 200
    # 7a: only the known colours and sizes, nothing typed into the address is drawn or echoed.
    for bad in ("/icons/pink/192.png", "/icons/green/64.png", "/manifest/x%3Cscript%3E.webmanifest", "/icons/..%2Fsecret/192.png"):
        assert c.get(bad).status_code == 404, bad
    # The same colours as the picker on the page and the people's saved colour.
    import re
    from household.routes import install, pin
    page = dict(re.findall(r'(\w+): "(#[0-9a-f]{6})"', re.search(r"const THEMES = \{([^}]*)\}", (__import__("pathlib").Path(__file__).parent.parent / "household/web/core.js").read_text()).group(1)))
    assert page == install.THEMES and list(install.THEMES) == list(pin.THEMES)
    assert 'const DEFAULT_THEME = "burgundy"' in (__import__("pathlib").Path(__file__).parent.parent / "household/web/core.js").read_text()


def test_the_service_worker_keeps_only_what_the_shop_needs():
    sw = (WEB / "sw.js").read_text()
    keep = json.loads(re.search(r"const KEEP = (\[[^\]]*\]);", sw)[1])
    assert "/api/shopping" in keep and "/api/people" in keep and not any("kids" in k or "backup" in k for k in keep)
    assert 'e.request.method !== "GET"' in sw  # writes always go to Yusri, never answered from a copy
    assert "x-yusri-offline" in sw and 'url.pathname === "/share"' in sw and 'addEventListener("push"' in sw
    # Away from home with mobile data, the home address neither answers nor fails: the kept copy after a second, a tick
    # that waits too long is kept on the phone, and starting doesn't wait for the sign-in. The times and what counts as
    # away are run for real in tests/web/slow-line.test.cjs (Hadi, 26 Dec 2026: no blind 30 seconds any more).
    assert re.search(r"const WAIT = \d{4}, AGAIN = \d{4}, KNOCK = \d{4}, PAUSE = \d{4};", sw) and "awayUntil" not in sw
    core = (WEB / "core.js").read_text()
    assert "new AbortController()" in core and "stop.abort()" in core and "if (offlineSince) { keepTicks(" in core
    assert 'if (!offlineSince) { try { session = await api("/api/session")' in (WEB / "start.js").read_text()
    # While home isn't answering, the rest fails at once with "away" (never hanging), a waiting tick is kept, not
    # dropped, and the other tabs say only the shopping list works.
    # 0.1.181: the reason to keep a waiting tick widened from "cannot be reached" to anything that passes, so this
    # names `passing` now. What it guards is the same: a tick that could not be sent yet is kept, never dropped.
    # tests/web/offline-ticks.test.cjs runs the queue itself over every case.
    assert '{"detail":"away"}' in sw and 'e.message === "away"' in core and "if (passing(e)) break;" in core
    chrome = (WEB / "chrome.js").read_text()
    assert 'if (offlineSince && name !== "shop") { toast(t("away_only_shop")); return; }' in chrome
    shop = (WEB / "pages" / "shop.js").read_text()
    assert '(a.status === "ticked") - (b.status === "ticked")' in shop
    start = (WEB / "start.js").read_text()
    assert "window.isSecureContext" in start and 'register("/sw.js")' in start  # plain HTTP: the page works as before
    assert "sw.js" not in page_scripts()


def test_a_tick_from_the_shop_counts_once(home):
    c, *_ = home
    sid = c.post("/api/shopping", json={"name": "Milch", "quantity": 1}).json()["id"]
    assert c.patch(f"/api/shopping/{sid}", json={"ticked": True, "op": "op-12345678"}).json() == {"ok": True}
    c.patch(f"/api/shopping/{sid}", json={"ticked": False})  # someone unticks it at home
    # The phone comes back from the shop and sends its tick again: it changes nothing now.
    assert c.patch(f"/api/shopping/{sid}", json={"ticked": True, "op": "op-12345678"}).json() == {"ok": True, "again": True}
    assert next(i for i in c.get("/api/shopping").json()["items"] if i["id"] == sid)["status"] == "open"
    assert c.patch("/api/shopping/999", json={"ticked": True, "op": "op-87654321"}).status_code == 404
    assert c.patch(f"/api/shopping/{sid}", json={"ticked": True, "op": "op-87654321"}).json() == {"ok": True}  # not kept from the 404
    assert c.patch(f"/api/shopping/{sid}", json={"ticked": True, "op": "bad id!"}).status_code == 422


def test_the_page_queues_ticks_and_shows_the_kept_list():
    js = page_js()
    # The thing's name joined this call in 0.1.189, so that a tick Yusri later refuses can be named rather than
    # counted. What is checked here has not changed: ticking goes through the queue, carrying its own id.
    assert 'change(() => sendTick(i.id, e.target.checked, i.name))' in js and "op: q.op" in js
    assert 'if (!unreachable(e)) throw e;' in js  # only a missing connection waits; a refusal is said at once
    assert 'window.addEventListener("online", () => sendWaiting())' in js
    assert 'offline: r.headers.get("x-yusri-offline")' in js and 'setAway(res.offline)' in js and 't("shop_offline"' in js
    assert 'if (person && offlineSince) { go("shop"); homeLater(); }' in js


def test_live_barcodes_on_the_phone_and_the_photo_button_stays():
    js = page_js()
    assert 'new BarcodeDetector({ formats: ["ean_13", "ean_8", "upc_a", "upc_e"] })' in js
    assert 'capture: camera ? "environment" : null' in js  # plain HTTP keeps the real file input


def test_shared_files_are_never_kept_by_yusri(home):
    c, *_ = home
    r = c.post("/share", files={"file": ("plan.pdf", b"%PDF-1.4 made up", "application/pdf")}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/?shared=no"
    js = page_js()
    assert "viewImports({ shared: files })" in js and "scan(files[0])" in js and "await box.delete(key)" in js


def test_calendar_entries_open_in_yusri(home):
    c, admin, *_ = home
    today = date.today().isoformat()
    tid = c.post("/api/tasks", json={"title": "Call school", "due_on": today, "person_id": admin}).json()["id"]
    conn = db.connect(home[3] / "household.db")
    text = feeds.build(conn, admin, language="de", base="http://192.168.1.20:8080")
    conn.close()
    assert f"URL:http://192.168.1.20:8080/?open=task-{tid}" in text
    assert f"DESCRIPTION:In Yusri öffnen: http://192.168.1.20:8080/?open=task-{tid}" in text.replace("\r\n ", "")
    one = c.get(f"/api/tasks/{tid}").json()
    assert one["title"] == "Call school" and one["status"] == "open"
    assert c.get("/api/tasks/999").status_code == 404
    js = page_js()
    assert "/^task-(\\d+)$/.exec(what)" in js and "post(`/api/tasks/${row.id}/done`" in js


# --- Web Push -------------------------------------------------------------------------------------------------------

def _hkdf(salt, info, length, ikm):
    return HKDF(algorithm=hashes.SHA256(), length=length, salt=salt, info=info).derive(ikm)


class Phone:
    """A browser's push subscription, with its own keys, so a test can read what it was sent like a phone would."""

    def __init__(self, endpoint="https://fcm.googleapis.com/fcm/send/abc123"):
        self.key, self.auth, self.endpoint = ec.generate_private_key(ec.SECP256R1()), b"0123456789abcdef", endpoint
        public = self.key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        self.sub = {"endpoint": endpoint, "p256dh": push.b64u(public), "auth": push.b64u(self.auth)}

    def read(self, body: bytes) -> dict:
        salt, size, keylen = body[:16], int.from_bytes(body[16:20], "big"), body[20]
        server = body[21:21 + keylen]
        assert size == 4096 and keylen == 65
        shared = self.key.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), server))
        ikm = _hkdf(self.auth, b"WebPush: info\x00" + push.unb64u(self.sub["p256dh"]) + server, 32, shared)
        plain = AESGCM(_hkdf(salt, b"Content-Encoding: aes128gcm\x00", 16, ikm)).decrypt(
            _hkdf(salt, b"Content-Encoding: nonce\x00", 12, ikm), body[21 + keylen:], None)
        assert plain.endswith(b"\x02")
        return json.loads(plain[:-1])


def test_a_message_is_readable_only_by_the_phone():
    phone = Phone()
    body = push.encrypt(json.dumps({"title": "Yusri", "body": "Zahnarzt 14:00"}).encode(), phone.sub["p256dh"], phone.sub["auth"])
    assert b"Zahnarzt" not in body and phone.read(body) == {"title": "Yusri", "body": "Zahnarzt 14:00"}
    assert Phone().key is not phone.key
    with pytest.raises(Exception):
        Phone().read(body)  # another phone's keys can't open it


def test_each_message_is_signed_with_this_homes_key():
    keys = push.new_keys()
    header = push.vapid("https://fcm.googleapis.com/fcm/send/abc", keys, now=1_000_000)
    token, k = re.fullmatch(r"vapid t=(\S+), k=(\S+)", header).groups()
    assert k == keys["public"]
    head, claims, signature = token.split(".")
    assert json.loads(push.unb64u(claims)) == {"aud": "https://fcm.googleapis.com", "exp": 1_000_000 + push.TTL, "sub": push.SUBJECT}
    raw = push.unb64u(signature)
    public = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), push.unb64u(keys["public"]))
    public.verify(encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big")),
                  f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256()))
    assert "@" not in push.SUBJECT.split("@", 1)[1] and push.SUBJECT.endswith("example.com")  # no family address


def test_only_push_services_are_accepted_as_a_phones_address():
    for ok in ("https://fcm.googleapis.com/fcm/send/x", "https://web.push.apple.com/QL", "https://api.push.apple.com/x",
               "https://updates.push.services.mozilla.com/wpush/v2/x", "https://wns2-db5p.notify.windows.com/w/?token=x"):
        assert push.service_ok(ok), ok
    for bad in ("http://fcm.googleapis.com/x", "https://192.168.1.20/x", "https://evil.example/fcm.googleapis.com",
                "https://fcm.googleapis.com.evil.example/x", "https://fcm.googleapis.com:8443/x", "https://u@fcm.googleapis.com/x",
                "https://localhost/x", "file:///etc/passwd"):
        assert not push.service_ok(bad), bad


def switch_on(folder, admin, name="webpush"):
    conn = db.connect(folder / "household.db")
    with db.tx(conn):
        online.switch(conn, name, True, admin, db.now())
    conn.close()


def test_nothing_is_subscribed_or_sent_while_the_extra_is_off(home, tmp_path):
    c, admin, lena, folder = home
    phone = Phone()
    assert c.get(f"/api/push?person_id={lena}").json() == {"on": False, "since": None, "mode": "plain", "key": None, "phones": 0, "this_phone": False, "kinds": []}
    assert c.post("/api/push/subscribe", json={"person_id": lena, **phone.sub}).json()["detail"] == "online_extra_off"
    sent = []
    app_ctx(c).push_sender["post"] = lambda url, headers, body: sent.append(url) or 201
    assert app_ctx(c).push_tick(datetime.now().replace(hour=8)) == 0 and sent == []


def app_ctx(client):
    """The router context of a test app: its push check and sender."""
    return client.app.state.ctx


def test_the_days_reminders_go_out_once_and_without_content_by_default(home):
    c, admin, lena, folder = home
    switch_on(folder, admin)
    phone = Phone()
    assert c.get(f"/api/push?person_id={lena}").json()["key"]
    assert c.post("/api/push/subscribe", json={"person_id": lena, **{**phone.sub, "endpoint": "https://192.168.1.20/x"}}).status_code == 422
    assert c.post("/api/push/subscribe", json={"person_id": lena, **phone.sub}).status_code == 201
    assert c.get(f"/api/push?person_id={lena}").json()["phones"] == 1
    today = date.today().isoformat()
    c.post("/api/tasks", json={"title": "Bring the bins out", "due_on": today, "person_id": lena})
    eid = c.post("/api/events", json={"title": "Zahnarzt", "starts_on": today, "start_time": "14:00", "person_id": lena}).json()["id"]
    sent = []
    ctx = app_ctx(c)
    ctx.push_sender["post"] = lambda url, headers, body: sent.append((url, headers, body)) or 201
    morning = datetime.combine(date.today(), datetime.min.time()).replace(hour=8)
    assert ctx.push_tick(morning) == 1 and ctx.push_tick(morning.replace(minute=5)) == 0  # once a day
    url, headers, body = sent[0]
    assert url == phone.endpoint and body == b"" and "Content-Encoding" not in headers and headers["Authorization"].startswith("vapid t=")
    assert ctx.push_tick(morning.replace(hour=13, minute=10)) == 1  # an hour before 14:00
    assert ctx.push_tick(morning.replace(hour=13, minute=30)) == 0
    assert eid and len(sent) == 2


def test_with_the_text_chosen_the_phone_reads_the_reminder(home):
    c, admin, lena, folder = home
    switch_on(folder, admin)
    assert c.put("/api/push/mode", json={"by": lena, "mode": "text"}).status_code == 403
    assert c.put("/api/push/mode", json={"by": admin, "mode": "loud"}).status_code == 422
    assert c.put("/api/push/mode", json={"by": admin, "mode": "text"}).json()["mode"] == "text"
    phone = Phone()
    c.post("/api/push/subscribe", json={"person_id": admin, **phone.sub})
    c.post("/api/tasks", json={"title": "Kita anrufen", "due_on": date.today().isoformat(), "person_id": admin})
    sent = []
    ctx = app_ctx(c)
    ctx.push_sender["post"] = lambda url, headers, body: sent.append(body) or 201
    ctx.push_tick(datetime.combine(date.today(), datetime.min.time()).replace(hour=9))
    assert phone.read(sent[0]) == {"title": "Yusri", "body": "Heute: Kita anrufen"}  # in Hanna's language
    assert c.post("/api/push/test", json={"endpoint": phone.endpoint}).json() == {"ok": True}
    assert phone.read(sent[1])["body"].startswith("Mitteilungen von Yusri funktionieren")


def test_no_internet_tries_again_and_a_gone_phone_is_forgotten(home):
    c, admin, lena, folder = home
    switch_on(folder, admin)
    phone = Phone()
    c.post("/api/push/subscribe", json={"person_id": lena, **phone.sub})
    c.post("/api/tasks", json={"title": "Bins", "due_on": date.today().isoformat(), "person_id": lena})
    ctx = app_ctx(c)
    morning = datetime.combine(date.today(), datetime.min.time()).replace(hour=8)

    def offline(url, headers, body):
        raise OSError("no route to host")
    ctx.push_sender["post"] = offline
    assert ctx.push_tick(morning) == 0
    assert c.post("/api/push/test", json={"endpoint": phone.endpoint}).json()["detail"] == "push_no_internet"
    assert c.get("/api/today").status_code == 200  # the rest of Yusri carries on
    ctx.push_sender["post"] = lambda url, headers, body: 201
    assert ctx.push_tick(morning.replace(minute=1)) == 1  # sent once the internet is back
    ctx.push_sender["post"] = lambda url, headers, body: 410
    assert c.post("/api/push/test", json={"endpoint": phone.endpoint}).json()["detail"] == "push_gone"
    assert c.get(f"/api/push?person_id={lena}").json()["phones"] == 0


def test_switching_web_push_off_forgets_every_phone(home):
    c, admin, lena, folder = home
    assert c.put("/api/online/webpush", json={"by": admin, "on": True}).json()["extras"][1]["on"]
    phone = Phone()
    c.post("/api/push/subscribe", json={"person_id": lena, **phone.sub})
    asks = f"/api/push?person_id={lena}&endpoint={quote(phone.endpoint)}"
    assert c.get(asks).json()["this_phone"]
    app_ctx(c).push_sender["post"] = lambda url, headers, body: 500
    assert c.post("/api/push/test", json={"endpoint": phone.endpoint}).json()["detail"] == "push_failed"
    assert c.put("/api/online/webpush", json={"by": admin, "on": False}).status_code == 200
    assert c.get(f"/api/push?person_id={lena}").json()["phones"] == 0
    # Switched on again, the phone still holds its old subscription: the page must hear Yusri forgot it.
    assert c.put("/api/online/webpush", json={"by": admin, "on": True}).status_code == 200
    assert c.get(asks).json()["this_phone"] is False


def test_the_page_trusts_neither_a_forgotten_phone_nor_a_phone_that_said_no():
    page = (WEB / "pages" / "online.js").read_text()
    assert "&endpoint=" in page and "s.this_phone" in page and 'Notification.permission === "granted"' in page
    assert 'Notification.permission === "denied"' in page and "sub.unsubscribe()" in page


def test_each_phone_chooses_what_sends_it_a_push_at_each_items_own_alert(home):
    c, admin, lena, folder = home
    switch_on(folder, admin)
    phone = Phone()
    c.post("/api/push/subscribe", json={"person_id": lena, **phone.sub})
    asks = f"/api/push?person_id={lena}&endpoint={quote(phone.endpoint)}"
    assert c.get(asks).json()["kinds"] == ["day", "tasks", "events"]  # bins start off: the calendar link may ring them
    assert c.put("/api/push/kinds", json={"endpoint": phone.endpoint, "kinds": []}).status_code == 422  # at least one
    assert c.put("/api/push/kinds", json={"endpoint": phone.endpoint, "kinds": ["loud"]}).status_code == 422
    assert c.put("/api/push/kinds", json={"endpoint": "https://fcm.googleapis.com/x", "kinds": ["day"]}).status_code == 404
    today = date.today().isoformat()
    c.post("/api/tasks", json={"title": "Pills", "due_on": today, "person_id": lena, "alert": "-600"})  # 10:00
    c.post("/api/tasks", json={"title": "No alert", "due_on": today, "person_id": lena})
    zahn = c.post("/api/events", json={"title": "Zahnarzt", "starts_on": today, "start_time": "14:00", "person_id": lena, "alert": "15"}).json()
    c.post("/api/events", json={"title": "Silent", "starts_on": today, "start_time": "16:00", "person_id": lena, "alert": "none"})
    sent = []
    ctx = app_ctx(c)
    ctx.push_sender["post"] = lambda url, headers, body: sent.append(url) or 201
    at = datetime.combine(date.today(), datetime.min.time())
    assert c.put("/api/push/kinds", json={"endpoint": phone.endpoint, "kinds": ["tasks", "events"]}).json()["kinds"] == ["tasks", "events"]
    assert ctx.push_tick(at.replace(hour=8)) == 0  # no day's list: not chosen
    assert ctx.push_tick(at.replace(hour=10, minute=2)) == 1 and ctx.push_tick(at.replace(hour=10, minute=3)) == 0  # Pills, once
    assert ctx.push_tick(at.replace(hour=13, minute=0)) == 0  # not an hour before: its own alert is 15 minutes
    assert ctx.push_tick(at.replace(hour=13, minute=45)) == 1
    assert ctx.push_tick(at.replace(hour=15, minute=0)) == 0  # 'none' never rings
    c.put(f"/api/events/{zahn['id']}", json={"title": "Zahnarzt", "starts_on": today, "start_time": "14:00", "person_id": lena, "alert": "-62"})
    assert ctx.push_tick(at.replace(hour=15, minute=3)) == 1  # its alert moved after it already rang: it rings again
    c.put("/api/push/kinds", json={"endpoint": phone.endpoint, "kinds": ["day"]})
    assert ctx.push_tick(at.replace(hour=15, minute=4)) == 1 and len(sent) == 4  # now only the day's list


def test_a_phone_can_choose_the_bins_at_the_bin_alert():
    from household.routes.push import ring_at
    assert ring_at("2026-11-20", None, None, 360) == datetime(2026, 11, 19, 18, 0)  # the evening before
    assert ring_at("2026-11-20", None, "-420", 360) == datetime(2026, 11, 20, 7, 0)
    assert ring_at("2026-11-20", "14:00", None, 60) == datetime(2026, 11, 20, 13, 0)
    assert ring_at("2026-11-20", None, None, None) is None and ring_at("2026-11-20", "9:00", "none", 60) is None


def test_back_from_an_entry_or_a_routine_the_page_opens_where_it_was():
    cal, core = (WEB / "pages" / "calendar.js").read_text(), (WEB / "core.js").read_text()
    assert cal.count("rememberSpot();") == 3  # an entry opened from Home or the Calendar: back where it was
    assert "backSpot.tab === tab && !back" in core and "returnTo(backSpot.y)" in core
    assert "if (back && fromStart) backSpot = { tab, y: startY };" in core  # anything opened from a tab's page, not only entries
    assert "if (backSpot && backSpot.tab !== name) setBackSpot(null);" in (WEB / "chrome.js").read_text()
    assert "window.scrollTo(0, routineBackY)" in (WEB / "pages" / "routines.js").read_text()


def test_the_phone_opens_from_its_kept_version_and_fetches_a_new_one_whole(client):
    """Opening waits only for the family's data: the app's files come from the phone's copy (P3). /api/version lists
    them with a fingerprint; a new fingerprint means fetching them all again, together, then using them next time."""
    c, folder = client
    v = c.get("/api/version").json()
    assert len(v["version"]) == 16 and v["files"][0] == "/" and "/core.js" in v["files"] and "/sw.js" not in v["files"]
    assert all(c.get(f).status_code == 200 for f in v["files"])
    assert c.get("/api/version").json() == v  # the same version, the same fingerprint
    sw = (WEB / "sw.js").read_text()
    assert "appFile(e.request" in sw and 'fetch("/api/version", { cache: "no-store" })' in sw
    # The program whole or not at all, pictures when they are shown; each file has its own fingerprint, so what did not
    # change is taken over (26 Dec 2026: 642 files at once held a slow line for a minute).
    assert set(v["hashes"]) == set(v["files"]) - {"/"}
    assert v["hashes"]["/core.js"] == hashlib.sha256(c.get("/core.js").content).hexdigest()[:16]
    assert "if (!(await bring(files, hashes, next" in sw and "postMessage({ updated: version })" in sw  # whole or not at all, then told
    start = (WEB / "start.js").read_text()
    assert "newVersion = true" in start and "location.reload()" in start


def test_pages_and_answers_go_compressed(client):
    c, folder = client
    r = c.get("/core.js", headers={"accept-encoding": "gzip"})
    assert r.headers["content-encoding"] == "gzip" and "function" in r.text


def test_the_version_check_is_kept_alive_until_it_finishes():
    """A phone stops a service worker as soon as the page has its answer: without waitUntil the download of a new
    version was cut short, and the phone kept opening the old one (found on an iPhone, 0.1.3)."""
    sw = (WEB / "sw.js").read_text()
    assert "e.waitUntil(checkVersion())" in sw and "await checkVersion();" in sw and "|| Promise.resolve()" in sw


def test_the_page_names_its_scripts_by_version(client):
    """A home-screen app kept open holds loaded scripts in memory by name: with the version in each name, Update now
    never runs an old script under a new version (found on an iPhone, 0.1.7)."""
    from household import __version__
    c, folder = client
    page = c.get("/").text
    assert f'src="main.js?v={__version__}"' in page and f'href="style.css?v={__version__}"' in page
    # main.js is the only script the page names; the rest are named inside it, and the import map gives each one the
    # same stamp, so no file is ever loaded under a version it was not built for (T-7, ES modules).
    assert f'"./core.js": "./core.js?v={__version__}"' in page and '<script type="importmap">' in page
    assert 'href="icon.svg"' in page and page.count(f"?v={__version__}") >= 20  # every file, and style; icons as they are
    assert c.get(f"/core.js?v={__version__}").status_code == 200 and c.get("/index.html").text == page


def test_the_server_says_what_kind_of_home_it_is_and_what_it_can_do(client):
    """FN-08: the iPhone asks for a word instead of guessing from an error text. /api/status answers it before anybody
    signs in (it is open), /api/version to a signed-in phone that keeps the app's files; both say the same."""
    c, _ = client
    status, version = c.get("/api/status").json(), c.get("/api/version").json()
    assert status["home"] == version["home"] == "server"
    assert status["features"] == version["features"] == list(server.FEATURES)
    assert "receipts.save" in status["features"]
    assert len(version["version"]) == 16 and version["files"][0] == "/"  # the service worker's part is unchanged


def test_every_feature_the_server_names_is_really_there(client):
    """A feature named but not served would send the app to a route that answers 404 or 405."""
    c, _ = client
    needs = {"receipts.save": ("POST", "/api/receipts"), "restore.locked": ("POST", "/api/restore")}
    assert set(server.FEATURES) == set(needs), "say which route each feature needs"
    for feature in server.FEATURES:
        method, path = needs[feature]
        assert c.request(method, path, json={}).status_code == 422, feature  # there, and checking what it is sent


def test_the_kind_of_home_gives_a_signed_out_phone_nothing_personal(tmp_path, ollama):
    """/api/status is in pin.OPEN: with PINs set, a phone that has not signed in still learns the kind of home, and
    the two new keys hold nothing about the family."""
    app = create_app(tmp_path, FakeReader())
    admin = TestClient(app)
    pid = admin.post("/api/people", json={"name": "Hanna", "language": "de"}).json()["id"]
    admin.post("/api/session", json={"person_id": pid})
    admin.put(f"/api/people/{pid}/pin", json={"by": pid, "pin": "2468"})
    stranger = TestClient(app).get("/api/status").json()
    assert {k: stranger[k] for k in ("home", "features")} == server.what_home()
    assert "Hanna" not in json.dumps(server.what_home())
