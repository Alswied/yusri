# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The security review before going live (#10): what a child's phone may not read, how fast a PIN can be guessed,
the cookie over HTTPS, and uploads refused before they are received."""
import json

import pytest
from shared import *  # noqa: F403

from household import db, pin


@pytest.fixture
def home(tmp_path, ollama):
    """Hanna (admin) and Selim (child), both signed in on their own phones. Ollama is the fake one."""
    app = create_app(tmp_path, FakeReader())
    hanna, selim = TestClient(app), TestClient(app)
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "de"}).json()["id"] for n in ("Hanna", "Selim")}
    hanna.post("/api/kids", json={"person_id": ids["Selim"], "born_on": "2018-04-15", "language": "de"})
    hanna.post("/api/session", json={"person_id": ids["Hanna"]})
    selim.post("/api/session", json={"person_id": ids["Selim"]})
    return app, hanna, selim, ids, tmp_path


def test_a_child_never_reads_the_sunday_digest(home):
    _, hanna, selim, ids, _ = home
    assert hanna.put("/api/extras/digest", json={"by": ids["Hanna"], "on": True}).status_code == 200
    assert "spent_cents" in hanna.get("/api/digest").json()
    assert selim.get("/api/digest").json()["detail"] == "child_not_allowed"  # spending and every child's check-up


def test_a_child_sees_unconfirmed_receipts_only_when_they_may_scan(home):
    _, hanna, selim, ids, tmp_path = home
    c = db.connect(tmp_path / "household.db")
    with db.tx(c):
        c.execute("INSERT INTO drafts (person_id, data, created_at) VALUES (?, ?, ?)",
                  (ids["Hanna"], json.dumps({"store": "Rewe", "total_cents": 4210, "lines": []}), db.now()))
    c.close()
    assert len(hanna.get("/api/drafts").json()) == 1
    assert selim.get("/api/drafts").json() == []  # scan is off by default: no prices from a parent's receipt
    hanna.put(f"/api/people/{ids['Selim']}/may", json={"by": ids["Hanna"], "may": {"scan": "on"}})
    assert len(selim.get("/api/drafts").json()) == 1


def test_a_childs_home_counts_nothing_from_money(home):
    _, _, selim, _, _ = home
    assert selim.get("/api/home").json()["standing_out"] == 0


def test_each_round_of_wrong_pins_doubles_the_wait_up_to_an_hour():
    now = [0.0]
    tries = pin.Tries(clock=lambda: now[0])
    waits = []
    for _ in range(9):
        for _ in range(pin.TRIES):
            tries.failed()
        waits.append(tries.wait())
        now[0] += tries.wait()
    assert waits == [60, 120, 240, 480, 960, 1920, 3600, 3600, 3600]
    tries.passed()
    for _ in range(pin.TRIES):
        tries.failed()
    assert tries.wait() == 60  # a right PIN starts again at a minute


def test_the_sign_in_cookie_is_secure_over_https_only(home):
    app, _, _, ids, _ = home
    plain = TestClient(app)
    assert "secure" not in plain.post("/api/session", json={"person_id": ids["Hanna"]}).headers["set-cookie"].lower()
    caddy = TestClient(app, headers={"x-forwarded-proto": "https"})
    cookie = caddy.post("/api/session", json={"person_id": ids["Hanna"]}).headers["set-cookie"].lower()
    assert "secure" in cookie and "httponly" in cookie and "samesite=strict" in cookie


def test_an_upload_bigger_than_any_yusri_takes_is_refused_unread(home):
    app, hanna, _, _, _ = home
    from household.server import MAX_BODY
    r = hanna.post("/api/scan", content=b"x", headers={"content-length": str(MAX_BODY + 1), "content-type": "multipart/form-data; boundary=x"})
    assert r.status_code == 413 and r.json()["detail"] == "too_large"


def test_a_restore_into_a_home_with_data_is_refused_before_the_file_arrives(home):
    app, _, _, _, _ = home
    stranger = TestClient(app)
    r = stranger.post("/api/restore", content=b"x", headers={"content-length": "1", "content-type": "multipart/form-data; boundary=x"})
    assert r.status_code == 409 and r.json()["detail"] == "home_not_empty"


def test_the_page_says_a_long_pin_wait_in_minutes():
    core = (WEB / "core.js").read_text()
    assert '+wait[1] >= 120 ? counted("pin_wait_min", Math.ceil(wait[1] / 60)) : counted("pin_wait", +wait[1])' in core
    for lang in ("en", "de", "fr", "es", "ar"):
        words = (WEB / "i18n" / f"{lang}.js").read_text()
        assert 'pin_wait_min:"' in words and 'pin_wait:"' in words, lang


def test_birth_dates_reach_only_an_admin(home):
    """Trade-off 3: the sign-in list is open to any phone on the Wi-Fi. Once a PIN exists it says only who is a child."""
    app, hanna, selim, ids, _ = home
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    guest = TestClient(app)
    for phone in (guest, selim):
        people = {p["name"]: p for p in phone.get("/api/people").json()}
        assert people["Selim"]["child"] is True and people["Hanna"]["child"] is False
        assert all("born_on" not in p for p in people.values())
    assert {p["name"]: p["born_on"] for p in hanna.get("/api/people").json()} == {"Hanna": None, "Selim": "2018-04-15"}


def test_the_moving_counts_are_for_admins(home):
    """Trade-off 4: how much a home holds is an admin's tool for moving computers."""
    app, hanna, _, ids, _ = home
    lena = TestClient(app)
    lena_id = hanna.post("/api/people", json={"name": "Lena", "language": "de"}).json()["id"]
    lena.post("/api/session", json={"person_id": lena_id})
    assert "receipts" in hanna.get("/api/data/counts").json()
    assert lena.get("/api/data/counts").json()["detail"] == "admin_only"


def test_caddy_sees_only_its_own_folder():
    """Trade-off 5: in Docker, Caddy gets data/caddy for its certificates, never the database or the backups."""
    compose = (WEB.parent.parent / "compose.yaml").read_text()
    caddy = compose[compose.index("\n  caddy:"):]
    assert "${HOUSEHOLD_DATA:-./data}/caddy:/data/caddy" in caddy and "${HOUSEHOLD_DATA:-./data}:/data\n" not in caddy


def test_you_can_sign_out_everywhere_else(home):
    """#12: a phone left signed in at a friend's. Ending your other sign-ins keeps this one; a child may do it too."""
    app, hanna, selim, ids, _ = home
    friends_phone, finns_tablet = TestClient(app), TestClient(app)
    friends_phone.post("/api/session", json={"person_id": ids["Hanna"]})
    finns_tablet.post("/api/session", json={"person_id": ids["Selim"]})
    assert hanna.get("/api/session").json()["elsewhere"] == 1
    assert hanna.post("/api/session/elsewhere").json() == {"ended": 1}
    assert friends_phone.get("/api/session").json()["person"] is None and hanna.get("/api/session").json()["person"]["id"] == ids["Hanna"]
    assert finns_tablet.get("/api/session").json()["person"]["id"] == ids["Selim"]  # nobody else's sign-ins
    assert selim.post("/api/session/elsewhere").json() == {"ended": 1}
    assert finns_tablet.get("/api/session").json()["person"] is None
    assert TestClient(app).post("/api/session/elsewhere").json()["detail"] == "who_needed"


def test_an_admin_signs_someone_out_everywhere(home):
    """#12: only an admin, for one person at a time; the admin's own phone stays signed in."""
    app, hanna, selim, ids, _ = home
    lena = TestClient(app)
    lena_id = hanna.post("/api/people", json={"name": "Lena", "language": "de"}).json()["id"]
    lena.post("/api/session", json={"person_id": lena_id})
    assert {p["name"]: p["devices"] for p in hanna.get("/api/people").json()} == {"Hanna": 1, "Lena": 1, "Selim": 1}
    assert lena.post(f"/api/people/{ids['Selim']}/sign-out", json={"by": lena_id}).json()["detail"] == "admin_only"
    assert hanna.post(f"/api/people/{ids['Selim']}/sign-out", json={"by": ids["Hanna"]}).json() == {"ended": 1}
    assert selim.get("/api/session").json()["person"] is None and lena.get("/api/session").json()["person"]["id"] == lena_id
    assert hanna.post(f"/api/people/{ids['Hanna']}/sign-out", json={"by": ids["Hanna"]}).json() == {"ended": 0}
    assert hanna.get("/api/session").json()["person"]["id"] == ids["Hanna"]
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    assert all("devices" not in p for p in lena.get("/api/people").json())  # only an admin sees who is signed in where


def test_a_child_saves_a_phone_receipt_only_when_they_may_scan(home):
    """FN-07: POST /api/receipts is the scan right, the same as confirming a draft, and the receipt is the child's own
    whatever person the phone named."""
    _, hanna, selim, ids, _ = home
    body = {"store": "Rewe", "date": "2026-10-14", "person_id": ids["Hanna"], "uuid": "6f1c2b9a-3d4e-4f50-8a61-7b8c9d0e1f23",
            "lines": [{"name": "Milk", "quantity": 1, "category": "food", "price_cents": 129}]}
    assert selim.post("/api/receipts", json=body).status_code == 403  # scan is off by default
    hanna.put(f"/api/people/{ids['Selim']}/may", json={"by": ids["Hanna"], "may": {"scan": "on"}})
    rid = selim.post("/api/receipts", json=body).json()["id"]
    assert hanna.get(f"/api/receipts/{rid}").json()["person_id"] == ids["Selim"]  # not on the parent's name
    assert selim.get(f"/api/receipts/{rid}").status_code == 403  # saving is not reading money back
