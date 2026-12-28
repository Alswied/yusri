# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""P1: who uses a device. Choosing a person signs the device in; a grown-up may have a personal PIN; admin pages need an
admin; a child changes only what a parent allowed. Without any PIN everything works as before."""
import json
import re
import sqlite3

import pytest
from shared import *  # noqa: F403

from household import db, pin
from household.__main__ import reset_pin

ADMIN_PAGES = [("PUT", "/api/people/2"), ("DELETE", "/api/people/2"), ("GET", "/api/backup"), ("POST", "/api/backup"),
               ("GET", "/api/backup/info"), ("PUT", "/api/backup/copy-folder"), ("POST", "/api/move/out"),
               ("GET", "/api/export/purchases.csv"), ("GET", "/api/calendar.ics"), ("GET", "/api/analytics.csv"),
               ("POST", "/api/market/imports/1/undo"), ("PUT", "/api/market/entry"), ("GET", "/api/models"), ("POST", "/api/models/install"),
               ("DELETE", "/api/models/qwen3.5:4b"), ("GET", "/api/reading"), ("PUT", "/api/ai-place"),
               ("POST", "/api/ai-server/find"), ("GET", "/api/online"), ("PUT", "/api/online/webpush"), ("GET", "/api/https"),
               ("PUT", "/api/https"), ("GET", "/api/extras"), ("PUT", "/api/settings/currency"), ("PUT", "/api/settings/country"), ("PUT", "/api/people/3/may")]
DAILY = [("GET", "/api/today"), ("GET", "/api/shopping"), ("GET", "/api/stock"), ("GET", "/api/routines"), ("GET", "/api/home")]


@pytest.fixture
def home(tmp_path, ollama):
    """Hanna (admin), Lena (grown-up) and Selim (child), and three phones. Ollama is the fake one."""
    app = create_app(tmp_path, FakeReader())
    hanna, lena, selim = TestClient(app), TestClient(app), TestClient(app)
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "de"}).json()["id"] for n in ("Hanna", "Lena", "Selim")}
    hanna.post("/api/kids", json={"person_id": ids["Selim"], "born_on": "2018-04-15", "language": "de"})
    return app, hanna, lena, selim, ids, tmp_path


def sign_in(client, pid, code=None):
    return client.post("/api/session", json={"person_id": pid, **({"pin": code} if code else {})})


def test_without_pins_everything_works_as_before(home):
    _, hanna, lena, _, ids, _ = home
    assert hanna.get("/api/session").json() == {"person": None, "locked": False, "elsewhere": 0, "trusted": False, "ended": False}
    for method, path in DAILY:
        assert lena.request(method, path).status_code == 200, path
    assert lena.get("/api/backup/info").status_code == 200  # nobody signed in and no PIN: as it always was


def test_choosing_a_person_signs_the_device_in(home):
    _, hanna, _, _, ids, _ = home
    r = sign_in(hanna, ids["Hanna"])
    assert r.status_code == 200 and pin.COOKIE in r.headers["set-cookie"] and "HttpOnly" in r.headers["set-cookie"]
    assert hanna.get("/api/session").json()["person"]["name"] == "Hanna"
    hanna.delete("/api/session")
    assert hanna.get("/api/session").json()["person"] is None


def test_a_device_signed_out_from_afar_knows_it_and_shows_no_reminders(home):
    """T19: with and without PINs. The page asks /api/changes every ten seconds and closes; the phone's reminders stop at once."""
    app, phone, laptop, new, ids, folder = home
    pid = ids["Hanna"]
    for code in (None, "2468"):
        sign_in(phone, pid, code)
        sign_in(laptop, pid, code)
        assert phone.get("/api/changes").json()["who"] == pid and phone.get("/api/session").json()["ended"] is False
        c = db.connect(next(folder.glob("*.db")))
        with db.tx(c):
            c.execute("DELETE FROM push_subscriptions")
            for name in ("phone", "laptop"):
                c.execute("INSERT INTO push_subscriptions (person_id, endpoint, p256dh, auth, created_at) VALUES (?, ?, 'x', 'y', ?)", (pid, f"https://push/{name}", db.now()))
        assert laptop.post("/api/session/elsewhere", json={"endpoint": "https://push/laptop"}).json()["ended"] >= 1
        assert [r[0] for r in c.execute("SELECT endpoint FROM push_subscriptions")] == ["https://push/laptop"], "only this device keeps its reminders"
        c.close()
        here = phone.get("/api/session").json()
        assert here["person"] is None and here["ended"] is True
        changes = phone.get("/api/changes")
        assert changes.status_code == 401 if code else changes.json()["who"] is None
        assert laptop.get("/api/changes").json()["who"] == pid
        assert laptop.post("/api/session/elsewhere").json() == {"ended": 0}, "an app that sends nothing along still works"
        assert new.get("/api/session").json()["ended"] is False, "a device that never signed in was never signed out"
        if code is None:
            assert laptop.put(f"/api/people/{pid}/pin", json={"by": pid, "pin": "2468"}).status_code == 200


def test_a_person_with_a_pin_types_it_once_per_device(home):
    app, hanna, lena, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    assert hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"}).status_code == 200
    assert hanna.get("/api/session").json()["person"]["name"] == "Hanna"  # the phone that set it stays signed in
    laptop = TestClient(app)
    assert sign_in(laptop, ids["Hanna"]).json()["detail"] == "pin_needed"
    assert sign_in(laptop, ids["Hanna"], "1111").json()["detail"] == "wrong_pin"
    assert sign_in(laptop, ids["Hanna"], "2468").status_code == 200
    assert laptop.get("/api/backup/info").status_code == 200


def test_with_a_pin_in_the_home_a_device_that_isnt_signed_in_sees_nothing(home):
    app, hanna, _, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    stranger = TestClient(app)
    for method, path in DAILY + ADMIN_PAGES:
        assert stranger.request(method, path).json().get("detail") == "who_needed", path
    assert stranger.get("/api/people").status_code == 200 and stranger.get("/api/session").json()["locked"] is True


def test_typing_an_admins_id_doesnt_make_anyone_an_admin(home):
    app, hanna, lena, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(lena, ids["Lena"])  # signed in before any PIN existed: her phone stays signed in
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    body = {"by": ids["Hanna"], "name": "Lena", "language": "de", "role": "admin"}
    assert lena.put(f"/api/people/{ids['Lena']}", json=body).status_code == 403
    nobody = TestClient(app)  # not signed in: Hanna's id needs Hanna's PIN
    assert nobody.put(f"/api/people/{ids['Lena']}", json=body).status_code == 401


@pytest.mark.parametrize("method,path", ADMIN_PAGES)
def test_only_admins_open_the_admin_pages(home, method, path):
    _, _, lena, _, ids, _ = home
    sign_in(lena, ids["Lena"])
    assert lena.request(method, path).json().get("detail") == "admin_only", path


def test_a_child_gets_one_level_per_page_from_a_parent(home):
    _, hanna, _, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(selim, ids["Selim"])
    assert selim.get("/api/session").json()["person"]["may"] == pin.CHILD_DEFAULT
    assert selim.get("/api/shopping").status_code == 200 and selim.post("/api/shopping", json={"name": "Milk"}).status_code == 201
    item = selim.get("/api/shopping").json()["items"][0]["id"]
    assert selim.patch(f"/api/shopping/{item}", json={"ticked": True}).status_code == 200
    assert selim.patch(f"/api/shopping/{item}", json={"quantity": 5}).status_code == 403  # ticking, not changing amounts
    for method, path in (("GET", "/api/kids"), ("GET", "/api/purchases"), ("GET", "/api/purchases/totals"), ("GET", "/api/stats"), ("GET", "/api/models"),
                         ("DELETE", f"/api/shopping/{item}"), ("POST", "/api/events"), ("PATCH", "/api/stock/1"), ("POST", "/api/backup"),
                         ("GET", "/api/products"), ("PUT", "/api/names/1"), ("GET", "/api/names/links"), ("PUT", "/api/names/printed"), ("POST", "/api/routines"), ("POST", "/api/scan"), ("POST", "/api/scan/translate"),
                         ("POST", "/api/kids/read"), ("GET", "/api/kids/read/result?job=abcdef"), ("POST", "/api/kids/1/restore"), ("POST", "/api/kids/items/1/restore"), ("POST", "/api/kids/items/1/skip"), ("POST", "/api/kids/items/1/erase")):
        assert selim.request(method, path).status_code == 403, path
    url = f"/api/people/{ids['Selim']}/may"
    assert hanna.put(url, json={"by": ids["Hanna"], "may": {"calendar": "made-up"}}).status_code == 422
    may = hanna.put(url, json={"by": ids["Hanna"], "may": {"shopping": "hidden", "calendar": "add", "products": "see"}}).json()["may"]
    assert may["shopping"] == "hidden" and may["calendar"] == "add" and may["routines"] == "tick"  # the rest stays as it was
    assert selim.get("/api/shopping").status_code == 403  # a hidden page can't be read either
    assert selim.get("/api/products").status_code == 200
    assert selim.post("/api/events", json={"title": "Football", "starts_on": "2026-12-01"}).status_code != 403
    assert selim.put(f"/api/people/{ids['Selim']}/pin", json={"by": ids["Selim"], "pin": "1234"}).status_code == 403


def test_with_a_pin_in_the_home_a_child_is_chosen_only_on_a_trusted_device(home):
    app, hanna, _, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    stranger = TestClient(app)
    assert sign_in(stranger, ids["Selim"]).json()["detail"] == "untrusted_device"
    assert stranger.get("/api/session").json()["trusted"] is False
    tablet = TestClient(app)
    sign_in(tablet, ids["Hanna"], "2468")
    assert tablet.post("/api/device/trust", json={"by": ids["Hanna"]}).json() == {"trusted": True}
    tablet.delete("/api/session")
    assert sign_in(tablet, ids["Selim"]).status_code == 200 and tablet.get("/api/session").json()["trusted"] is True
    assert tablet.post("/api/device/trust", json={"by": ids["Selim"]}).status_code == 403  # only a parent trusts a device


def test_the_page_and_the_server_have_the_same_levels():
    models = (WEB / "pages" / "models.js").read_text()
    listed = re.search(r"const MAY_LEVELS = (\{.*?\});", models, re.S)[1]
    assert json.loads(re.sub(r"(\w+):", r'"\1":', listed)) == pin.LEVELS


def test_pins_are_chosen_by_their_owner_and_an_admin_can_remove_a_forgotten_one(home):
    _, hanna, lena, _, ids, tmp_path = home
    sign_in(hanna, ids["Hanna"])
    sign_in(lena, ids["Lena"])
    assert lena.put(f"/api/people/{ids['Lena']}/pin", json={"by": ids["Lena"], "pin": "12"}).status_code == 422
    assert lena.put(f"/api/people/{ids['Lena']}/pin", json={"by": ids["Lena"], "pin": "1357"}).status_code == 200
    assert hanna.put(f"/api/people/{ids['Lena']}/pin", json={"by": ids["Hanna"], "pin": "0000"}).json()["detail"] == "own_pin_only"
    assert hanna.put(f"/api/people/{ids['Lena']}/pin", json={"by": ids["Hanna"], "pin": None}).status_code == 200
    stored = sqlite3.connect(tmp_path / "household.db").execute("SELECT pin FROM people WHERE id = ?", (ids["Lena"],)).fetchone()[0]
    assert stored is None


def test_a_pin_is_stored_hashed_and_forgotten_ones_are_reset_on_the_computer(home):
    _, hanna, _, _, ids, tmp_path = home
    sign_in(hanna, ids["Hanna"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    stored = sqlite3.connect(tmp_path / "household.db").execute("SELECT pin FROM people WHERE id = ?", (ids["Hanna"],)).fetchone()[0]
    # Checked against the scrypt of the known PIN, not by looking for "2468" in the text. The stored value is hex, and
    # 2, 4, 6 and 8 are all hex digits, so a perfectly correct digest contains the PIN by chance about once in 740
    # runs (measured 15 December 2026 over 20,000 salts; it failed a real run that day on a salt holding d24683).
    # This says the same thing exactly: the column holds the salt and the scrypt of this PIN under it, and nothing
    # else, which leaves no room for the PIN itself.
    kept = json.loads(stored)
    assert set(kept) == {"salt", "hash"}
    assert bytes.fromhex(kept["hash"]) == pin._hash("2468", bytes.fromhex(kept["salt"]))
    assert kept["hash"] != pin._hash("1357", bytes.fromhex(kept["salt"])).hex()   # a different PIN gives a different hash
    assert reset_pin(tmp_path).startswith("Removed 1")
    assert hanna.get("/api/session").json() == {"person": None, "locked": False, "elsewhere": 0, "trusted": False, "ended": True}


def test_after_five_wrong_tries_everyone_waits_a_minute(home):
    app, hanna, _, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    other = TestClient(app)
    for _ in range(pin.TRIES):
        sign_in(other, ids["Hanna"], "1111")
    assert sign_in(other, ids["Hanna"], "2468").json()["detail"].startswith("pin_wait_")


def test_the_old_household_pin_becomes_each_admins_own(tmp_path):
    """A home that had the household PIN keeps it: each admin's PIN is the same, so nothing protected opens up."""
    file = tmp_path / "household.db"
    old = sqlite3.connect(file)
    before = next(i for i, step in enumerate(db.MIGRATIONS) if "DROP TABLE pin_devices" in step)  # the home just before sign-ins
    for number, script in enumerate(db.MIGRATIONS[:before], start=1):
        old.executescript(f"BEGIN; {script}; PRAGMA user_version = {number}; COMMIT;")
    salt = bytes(16)
    saved = json.dumps({"salt": salt.hex(), "hash": pin._hash("2468", salt).hex()})
    old.execute("INSERT INTO people (name, language, role, created_at) VALUES ('Hanna', 'de', 'admin', 'now'), ('Lena', 'de', 'member', 'now')")
    old.execute("INSERT INTO settings (key, value, updated_at) VALUES ('pin', ?, 'now')", (saved,))
    old.commit()
    old.close()
    db.create(file)
    c = db.connect(file)
    assert pin.matches(c, 1, "2468") and not pin.has_pin(c, 2)
    assert c.execute("SELECT 1 FROM settings WHERE key = 'pin'").fetchone() is None
    c.close()


def test_the_page_signs_in_and_shows_pin_boxes_with_an_eye():
    core, people = (WEB / "core.js").read_text(), (WEB / "pages" / "settings.js").read_text()
    assert "function pinBox(" in core and 'icon("eye")' in core and '"/api/session"' in core
    assert "first.field, again.field" in people and 'infoTip(t("pin_yours")' in people
    assert "onclick: signOut" in (WEB / "pages" / "models.js").read_text()  # on My profile
    assert "function mayCard(" in people


def test_changing_or_removing_your_pin_asks_for_the_current_one(home):
    _, hanna, _, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    url = f"/api/people/{ids['Hanna']}/pin"
    assert hanna.put(url, json={"by": ids["Hanna"], "pin": "1357"}).json()["detail"] == "wrong_pin"  # a phone left open
    assert hanna.put(url, json={"by": ids["Hanna"], "pin": None, "current": "0000"}).json()["detail"] == "wrong_pin"
    assert hanna.put(url, json={"by": ids["Hanna"], "pin": "1357", "current": "2468"}).status_code == 200


def test_choosing_yourself_again_never_asks_and_stay_signed_in_can_be_unticked(home):
    app, hanna, _, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    assert sign_in(hanna, ids["Hanna"]).status_code == 200  # the same phone, the same person: no PIN
    guest = TestClient(app)
    r = guest.post("/api/session", json={"person_id": ids["Hanna"], "pin": "2468", "stay": False})
    assert r.status_code == 200 and "Max-Age" not in r.headers["set-cookie"]  # gone when the browser closes
    kept = TestClient(app).post("/api/session", json={"person_id": ids["Hanna"], "pin": "2468"})
    assert "Max-Age=2592000" in kept.headers["set-cookie"]


def test_the_press_effect_never_moves_a_buttons_edges():
    """Shrinking a wide row while pressed pulled its edges from under the finger, so taps near them were lost."""
    css = (WEB / "style.css").read_text()
    assert "transform:scale(.96)" not in css and ".wide:active, .item:active, .menu-row:active" in css


def test_each_person_chooses_their_own_icon_and_colour(home):
    _, hanna, lena, selim, ids, _ = home
    sign_in(lena, ids["Lena"])
    sign_in(selim, ids["Selim"])
    assert lena.put(f"/api/people/{ids['Lena']}/look", json={"by": ids["Lena"], "icon": "🦊", "theme": "rose"}).json() == {"icon": "🦊", "theme": "rose"}
    assert selim.put(f"/api/people/{ids['Selim']}/look", json={"by": ids["Selim"], "icon": "🦄"}).status_code == 200  # a child too
    assert lena.put(f"/api/people/{ids['Selim']}/look", json={"by": ids["Lena"], "icon": "🐱"}).status_code == 403  # not someone else's
    assert lena.put(f"/api/people/{ids['Lena']}/look", json={"by": ids["Lena"], "icon": "<b>"}).status_code == 422
    shown = {p["name"]: (p["icon"], p["theme"]) for p in hanna.get("/api/people").json()}
    assert shown["Lena"] == ("🦊", "rose") and shown["Selim"] == ("🦄", None) and shown["Hanna"] == (None, None)


def test_everyone_changes_their_own_language(home):
    _, _, lena, selim, ids, _ = home
    sign_in(lena, ids["Lena"])
    sign_in(selim, ids["Selim"])
    assert lena.patch(f"/api/people/{ids['Lena']}", json={"name": "Lena", "language": "en"}).status_code == 200
    assert selim.patch(f"/api/people/{ids['Selim']}", json={"name": "Selim", "language": "en"}).status_code == 200
    assert selim.patch(f"/api/people/{ids['Lena']}", json={"name": "Lena", "language": "de"}).status_code == 403


def test_the_page_and_the_server_offer_the_same_icons():
    from household.routes import pin as pin_routes
    core = (WEB / "core.js").read_text()
    groups = json.loads(re.search(r"const PERSON_ICON_GROUPS = (\[.*?\]);\n", core, re.S)[1])
    assert [icon for _, icons in groups for icon in icons] == pin_routes.ICONS and len(pin_routes.ICONS) == len(set(pin_routes.ICONS)) >= 140
    assert "const PERSON_ICONS = PERSON_ICON_GROUPS.flatMap(" in core
    assert 'typeof familyTone === "function" ? familyTone(p.id) : personColour(p)' in (WEB / "chrome.js").read_text()


def test_an_entry_for_both_parents_isnt_the_childs(home):
    """A child's appointment both parents see, but not the child; and a child sees only their own plans."""
    _, hanna, lena, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(selim, ids["Selim"])
    day = "2026-12-02"
    hanna.post("/api/tasks", json={"title": "Book dentist for Selim", "due_on": day, "person_ids": [ids["Hanna"], ids["Lena"]]})
    hanna.post("/api/tasks", json={"title": "Hanna's own", "due_on": day, "person_id": ids["Hanna"]})
    hanna.post("/api/tasks", json={"title": "Family dinner", "due_on": day})
    titles = lambda client, who: [t["title"] for t in client.get(f"/api/agenda?first={day}&last={day}&person_id={who}").json()["days"][0]["tasks"]]  # noqa: E731
    assert "Book dentist for Selim" in titles(hanna, ids["Hanna"]) and "Book dentist for Selim" in titles(hanna, ids["Lena"])
    assert sorted(titles(selim, ids["Selim"])) == ["Family dinner"]
    assert sorted(titles(selim, ids["Hanna"])) == ["Family dinner"]  # asking for a parent's plans still shows only the child's own
    shown = hanna.get(f"/api/agenda?first={day}&last={day}").json()["days"][0]["tasks"]
    assert next(t for t in shown if t["title"].startswith("Book"))["for_ids"] == f",{min(ids['Hanna'], ids['Lena'])},{max(ids['Hanna'], ids['Lena'])},"


def test_a_child_whose_calendar_is_hidden_sees_no_plans_on_home(home):
    _, hanna, _, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(selim, ids["Selim"])
    hanna.post("/api/tasks", json={"title": "Family dinner", "due_on": date.today().isoformat()})
    assert selim.get(f"/api/today?person_id={ids['Selim']}").json()["today"]["tasks"]
    hanna.put(f"/api/people/{ids['Selim']}/may", json={"by": ids["Hanna"], "may": {"calendar": "hidden", "routines": "hidden"}})
    today = selim.get(f"/api/today?person_id={ids['Selim']}").json()
    assert today["today"]["tasks"] == [] and today["overdue"] == [] and selim.get("/api/routines/today").json() == []


# ---- Q8: a person's settings follow them to every device; routine order is the family's, not the phone's.
def test_a_persons_settings_are_the_same_on_every_device(home):
    app, hanna, lena, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    look = '{"style":"family","palette":"olive","textScale":110}'
    assert hanna.put(f"/api/people/{ids['Hanna']}/prefs", json={"values": {"appearance": look, "tabs": '{"order":["stock"]}'}}).status_code == 200
    laptop = TestClient(app)
    sign_in(laptop, ids["Hanna"])
    assert laptop.get(f"/api/people/{ids['Hanna']}/prefs").json() == {"appearance": look, "tabs": '{"order":["stock"]}'}
    assert laptop.put(f"/api/people/{ids['Hanna']}/prefs", json={"values": {"tabs": None}}).json() == {"appearance": look}
    # Only the person themselves: not another grown-up, not a child, and a name that isn't a setting is refused.
    sign_in(lena, ids["Lena"])
    assert lena.get(f"/api/people/{ids['Hanna']}/prefs").status_code == 403
    assert lena.put(f"/api/people/{ids['Hanna']}/prefs", json={"values": {"tabs": "x"}}).status_code == 403
    sign_in(selim, ids["Selim"])
    assert selim.put(f"/api/people/{ids['Selim']}/prefs", json={"values": {"appearance": look}}).status_code == 200  # a child keeps their own
    assert selim.put(f"/api/people/{ids['Hanna']}/prefs", json={"values": {"appearance": look}}).status_code == 403
    assert hanna.put(f"/api/people/{ids['Hanna']}/prefs", json={"values": {"person": "2"}}).json()["detail"] == "bad_pref"
    assert hanna.put(f"/api/people/{ids['Hanna']}/prefs", json={"values": {"appearance": "x" * 9000}}).status_code == 413


def test_a_signed_out_device_reads_settings_only_of_a_profile_without_a_pin(home):
    app, hanna, _, _, ids, _ = home
    stranger = TestClient(app)
    assert stranger.put(f"/api/people/{ids['Lena']}/prefs", json={"values": {"order": "date"}}).status_code == 200  # no PINs: as before
    sign_in(hanna, ids["Hanna"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    assert stranger.get(f"/api/people/{ids['Hanna']}/prefs").json()["detail"] == "who_needed"


def test_a_routine_date_order_is_kept_for_the_last_60_dates_only(home):
    _, hanna, _, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    for n in range(65):
        hanna.put(f"/api/people/{ids['Hanna']}/prefs", json={"values": {f"routine-order:2026-{1 + n // 28:02d}-{1 + n % 28:02d}": "[]"}})
    kept = hanna.get(f"/api/people/{ids['Hanna']}/prefs").json()
    assert len(kept) == 60 and "routine-order:2026-01-01" not in kept and "routine-order:2026-03-09" in kept


def test_routine_order_is_one_for_the_family(home):
    app, hanna, lena, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    a, b, c = (hanna.post("/api/routines", json={"name": n, "days": [0, 1, 2, 3, 4, 5, 6], "person_id": ids["Selim"]}).json()["id"]
               for n in ("Geige", "Malen", "Schwimmen"))
    other = hanna.post("/api/routines", json={"name": "Laufen", "days": [0], "person_id": ids["Lena"]}).json()["id"]
    assert hanna.post("/api/routines/order", json={"person_id": ids["Selim"], "ids": [c, a, b]}).status_code == 200
    phone = TestClient(app)
    sign_in(phone, ids["Lena"])
    order = sorted((r for r in phone.get("/api/routines").json() if r["person_id"] == ids["Selim"]), key=lambda r: r["position"])
    assert [r["id"] for r in order] == [c, a, b]
    assert hanna.post("/api/routines/order", json={"person_id": ids["Selim"], "ids": [a, other]}).json()["detail"] == "not_theirs"
    assert hanna.post("/api/routines/order", json={"person_id": ids["Selim"], "ids": [a, a]}).json()["detail"] == "not_theirs"
    sign_in(selim, ids["Selim"])
    assert selim.post("/api/routines/order", json={"person_id": ids["Lena"], "ids": [other]}).status_code == 403  # not their list


# ---- An admin decides the grown-up pages too (Hadi, 4 Dec 2026): contracts, statistics and price check.
def test_an_admin_decides_which_grown_up_pages_another_grown_up_reaches(home):
    _, hanna, lena, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(lena, ids["Lena"])
    assert lena.get("/api/contracts").status_code == 200       # as before: a grown-up reaches them
    assert lena.get("/api/stats/spending").status_code in (200, 404)
    assert hanna.put(f"/api/people/{ids['Lena']}/may",
                    json={"by": ids["Hanna"], "may": {"contracts": "hidden", "statistics": "hidden"}}).status_code == 200
    assert lena.get("/api/contracts").status_code == 403
    assert lena.get("/api/stats/spending").status_code == 403
    assert hanna.get("/api/contracts").status_code == 200       # an admin keeps everything
    # Seeing is not changing: a grown-up allowed to see contracts may not write them.
    hanna.put(f"/api/people/{ids['Lena']}/may", json={"by": ids["Hanna"], "may": {"contracts": "see"}})
    assert lena.get("/api/contracts").status_code == 200
    assert lena.post("/api/contracts", json={"name": "Phone", "kind": "contract"}).status_code == 403


def test_price_check_stays_an_admins_until_an_admin_opens_it(home):
    _, hanna, lena, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(lena, ids["Lena"])
    assert pin.levels(None, child=False)["pricecheck"] == "hidden"
    assert lena.get("/api/market").status_code == 403
    hanna.put(f"/api/people/{ids['Lena']}/may", json={"by": ids["Hanna"], "may": {"pricecheck": "see"}})
    assert lena.get("/api/market").status_code == 200


def test_only_who_sees_price_check_answers_its_questions(home):
    """Lena could say "the same item", or take an answer back, on a page that is closed to her."""
    _, hanna, lena, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(lena, ids["Lena"])
    sign_in(selim, ids["Selim"])
    say = {"product_id": 1, "key": "b4001234567890", "same": True}
    tries = lambda who: (who.post("/api/market/matches", json=say).status_code, who.delete("/api/market/matches", params={"product_id": 1, "key": say["key"]}).status_code)  # noqa: E731
    assert tries(lena) == (403, 403) and tries(hanna) == (404, 404)  # an admin gets as far as "no such product"
    for name in ("Lena", "Selim"):
        assert hanna.put(f"/api/people/{ids[name]}/may", json={"by": ids["Hanna"], "may": {"pricecheck": "see"}}).status_code == 200
    assert tries(lena) == (404, 404)
    assert tries(selim) == (403, 403), "never a child, whatever is set"


def test_a_child_never_reaches_the_grown_up_pages_whatever_is_set(home):
    _, hanna, _, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(selim, ids["Selim"])
    assert pin.levels(None, child=True)["contracts"] == "hidden"
    hanna.put(f"/api/people/{ids['Selim']}/may",
             json={"by": ids["Hanna"], "may": {"contracts": "all", "statistics": "see", "pricecheck": "see"}})
    for path in ("/api/contracts", "/api/stats/spending", "/api/market"):
        assert selim.get(path).status_code == 403, path


def test_correcting_a_category_needs_the_product_names_page_but_reading_it_stays_open(home):
    """7a: the two sides a person reads are a change, so they need Stock translation at Change. Reading /api/categories is
    open like /api/names, because every list needs it to show its own words (Hadi, 4 Dec 2026)."""
    _, hanna, _, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(selim, ids["Selim"])
    hanna.put(f"/api/people/{ids['Selim']}/may", json={"by": ids["Hanna"], "may": {"names": "see"}})
    assert selim.get("/api/categories").status_code == 200
    assert selim.put("/api/categories", json={"name": "Blumen", "en": "flowers", "de": "Blumen"}).status_code == 403
    assert selim.post("/api/categories/suggest", json={"name": "Blumen"}).status_code == 403
    assert selim.post("/api/categories/fill").status_code == 403
    hanna.put(f"/api/people/{ids['Selim']}/may", json={"by": ids["Hanna"], "may": {"names": "change"}})
    assert selim.post("/api/categories/fill").status_code == 200
    assert selim.put("/api/categories", json={"name": "Nothing", "en": "a", "de": "b"}).status_code == 404  # allowed in, nothing there


def test_an_admin_sets_whose_data_an_account_may_see_and_it_takes_effect_at_once(home):
    """Whose data an account may see is an admin's choice, tapped on the access card (Hadi, 5 Dec 2026). Every query
    reads the saved list, so switching a person off makes their entries disappear from that account straight away."""
    app, hanna, lena, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(lena, ids["Lena"])
    day = "2026-12-09"
    hanna.post("/api/tasks", json={"title": "Selim's reading", "due_on": day, "person_id": ids["Selim"]})
    shown = lambda: [t["title"] for t in  # noqa: E731
                     lena.get(f"/api/agenda?first={day}&last={day}").json()["days"][0]["tasks"]]
    assert "Selim's reading" in shown()  # the starting rule: a grown-up sees the children's
    # the admin turns Selim off for Lena: her calendar loses his entries with the next request, no restart
    assert hanna.put(f"/api/people/{ids['Lena']}/may-see", json={"by": ids["Hanna"], "people": []}).status_code == 200
    assert "Selim's reading" not in shown()
    # her own always stays in the list, whatever an admin sends
    assert hanna.put(f"/api/people/{ids['Lena']}/may-see", json={"by": ids["Hanna"], "people": []}).json()["people"] == [ids["Lena"]]
    # and turning him back on brings them back
    hanna.put(f"/api/people/{ids['Lena']}/may-see", json={"by": ids["Hanna"], "people": [ids["Selim"]]})
    assert "Selim's reading" in shown()


def test_only_an_admin_may_set_whose_data_an_account_sees(home):
    """Rule 7a: the route is admin-only, checks `by`, refuses an admin profile (an admin sees the whole home, like the
    page levels) and refuses a person who is not in this home."""
    app, hanna, lena, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(lena, ids["Lena"])  # signed in before any PIN existed: their phones stay signed in
    sign_in(selim, ids["Selim"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})  # now the guard bites
    body = {"by": ids["Lena"], "people": [ids["Hanna"]]}
    assert lena.put(f"/api/people/{ids['Selim']}/may-see", json=body).status_code == 403  # a grown-up who is no admin
    # a non-admin cannot borrow an admin's id either: the signed-in caller is what counts
    assert lena.put(f"/api/people/{ids['Selim']}/may-see", json={"by": ids["Hanna"], "people": []}).status_code == 403
    assert selim.put(f"/api/people/{ids['Selim']}/may-see", json=body).status_code == 403  # nor the child themselves
    assert hanna.put(f"/api/people/{ids['Hanna']}/may-see", json={"by": ids["Hanna"], "people": []}).status_code == 422
    assert hanna.put(f"/api/people/{ids['Selim']}/may-see", json={"by": ids["Hanna"], "people": [9999]}).status_code == 422
    # the list is told only to an admin, never to a phone that is not signed in (rule 7a, what leaks)
    assert all("may_see" not in p for p in TestClient(app).get("/api/people").json())
    assert all("may_see" not in p for p in lena.get("/api/people").json())
    assert any("may_see" in p for p in hanna.get("/api/people").json())


def test_a_grown_ups_own_entry_stays_theirs_and_shared_and_the_childrens_are_seen_by_all(home):
    """Hanna found Heidi's calendar showing his own tasks, while her access card promised only her, the family's shared
    entries and the children's. The card was right and the server was not: asking for nobody in particular (what Home
    and the calendar do) reached db.for_person(None), which adds no clause at all, so a grown-up got the whole
    database. pin.own now gives a signed-in grown-up their own view. What a grown-up may see is unchanged on purpose:
    the family's shared entries, their own, anything naming them and every child's (Hadi, 5 Dec 2026)."""
    _, hanna, lena, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(lena, ids["Lena"])
    sign_in(selim, ids["Selim"])
    day = "2026-12-09"
    hanna.post("/api/tasks", json={"title": "Hanna's own errand", "due_on": day, "person_id": ids["Hanna"]})
    hanna.post("/api/tasks", json={"title": "Bins out", "due_on": day})  # nobody named: the whole family's
    hanna.post("/api/tasks", json={"title": "Selim's reading", "due_on": day, "person_id": ids["Selim"]})
    shown = lambda client, query="": [t["title"] for t in  # noqa: E731
                                      client.get(f"/api/agenda?first={day}&last={day}{query}").json()["days"][0]["tasks"]]
    # the other grown-up, asking for the whole home as the page does when no person is picked
    assert "Hanna's own errand" not in shown(lena)  # the hole that showed Heidi her husband's entries
    assert "Hanna's own errand" not in shown(lena, f"&person_id={ids['Hanna']}")  # nor by naming him
    assert "Bins out" in shown(lena) and "Selim's reading" in shown(lena)  # shared and the child's still reach her
    assert "Hanna's own errand" in shown(hanna)  # his own stays his
    # and the child, who is forced to their own view whatever the page asks for
    assert "Hanna's own errand" not in shown(selim)
    assert "Hanna's own errand" not in shown(selim, f"&person_id={ids['Hanna']}")
    assert "Selim's reading" in shown(selim) and "Bins out" in shown(selim)


def test_a_plan_found_by_its_number_keeps_the_same_boundary_as_the_lists(home):
    """The hole Hanna found on 5 Dec 2026: the lists kept the access card's boundary, but a task or event opened by its
    number did not, so one grown-up could still read, change or delete another's — a task already ticked done among
    them. `pin.plan_visible` now asks `db.may_see` for everyone, not only for a child."""
    _, hanna, lena, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(lena, ids["Lena"])
    sign_in(selim, ids["Selim"])
    day = date.today().isoformat()
    mine = hanna.post("/api/tasks", json={"title": "Hanna's own", "due_on": day, "person_id": ids["Hanna"]}).json()["id"]
    shared = hanna.post("/api/tasks", json={"title": "Family task", "due_on": day}).json()["id"]
    hers = hanna.post("/api/tasks", json={"title": "Lena's own", "due_on": day, "person_id": ids["Lena"]}).json()["id"]
    hanna.put(f"/api/people/{ids['Lena']}/may-see", json={"by": ids["Hanna"], "people": []})  # Lena: only her own
    assert lena.get(f"/api/tasks/{mine}").status_code == 404        # not even to read
    assert lena.put(f"/api/tasks/{mine}", json={"title": "taken over", "due_on": day}).status_code == 404
    assert lena.delete(f"/api/tasks/{mine}").status_code == 404
    assert lena.get(f"/api/tasks/{hers}").status_code == 200        # her own stays hers
    assert lena.get(f"/api/tasks/{shared}").status_code == 200      # what nobody is named on belongs to everyone
    # Ticking it done never opened it to her either, and it still does not.
    hanna.post(f"/api/tasks/{mine}/done", json={"person_id": ids["Hanna"]})
    assert lena.get(f"/api/tasks/{mine}").status_code == 404
    assert hanna.get(f"/api/tasks/{mine}").status_code == 200        # an admin reaches the whole home
    assert selim.get(f"/api/tasks/{mine}").status_code == 404         # and a child is held back as before
    assert selim.get(f"/api/tasks/{shared}").status_code == 200


# Measured on 9 December 2026 for T-1: 58 of the 265 route-and-method pairs are named by no rule in pin.py, and the
# audit assumed each one was a gap. Most are not, but not for the reason first written here. This comment used to say
# "who_guard holds a child back by default (child_not_allowed), so an unnamed route is shut, not open". That was
# wrong, and it mattered: who_guard calls the same pin.member_may, whose last line read
#     return not child or method in ("GET", "HEAD")
# so an unnamed read was OPEN, not shut, and this test was the only thing guarding it.
#
# Since 15 December 2026 the default really does refuse: member_may ends in `_match(CHILD_READS, method, path)`, and
# pin.CHILD_READS names the reads a child may have, each with the reason beside it. So this list is no longer the
# protection, and the two are not copies of each other: CHILD_READS says what is ALLOWED, this says what actually
# ANSWERS when a page asks the way a page asks. Those come apart - a route can be allowed and still answer 422 for a
# missing parameter, or answer for a reason no list can see - which is why both are worth keeping.
#
# What this test guarantees, whatever the default becomes: the set below is EXACTLY what a child reaches, and it
# fails in BOTH directions. A route newly opened to a child fails it, and so does a line left here for a route the
# server has begun refusing. Read which of the two happened before touching the set: a route a child can reach has to
# be looked at and added here with the reason it is safe, or given a level in pin.py, and a route no longer reached
# has to lose its line rather than keep a reason that has stopped being true.
#
# Five lines went when the default flipped. Four because the server now refuses them - GET /api/push,
# /api/settings/board-color, /api/settings/deposit and /api/settings/warning-days - and none has a child's screen:
# the three settings are reached only from More -> Settings and the phone settings only from More -> Settings, both
# drawn for admins alone. /api/imports/sources went for the opposite reason: it is named by a rule now
# (Calendar >= see), so this probe skips it.
CHILD_MAY_REACH = {
    # Their own day, and what a parent left visible.
    ("GET", "/api/today"), ("GET", "/api/home"), ("GET", "/api/home-start"), ("GET", "/api/routines/today"),
    # Money-shaped, and each one checked inside the route: drafts answer [] unless a parent let the child scan.
    ("GET", "/api/drafts"),
    # Nothing personal: expiring products, the EN/DE product words every page needs, the family's own category words.
    ("GET", "/api/reminders"), ("GET", "/api/names"), ("GET", "/api/categories"),
    # The page itself and its pictures.
    ("GET", "/"), ("GET", "/index.html"), ("GET", "/icons/{size}.png"),
    # Facts about the app, not about the family: version, licences and counts.
    ("GET", "/api/version"), ("GET", "/api/about"), ("GET", "/api/changes"),
    # Which tables this phone syncs and the one sentence that settles a clash: the list is already narrowed to what
    # this child may see (household/sync.py tables_for), and the sentence is about the rule, not about the family.
    ("GET", "/api/sync/tables"),
    # A child's own Home as stickers, when a parent switched the kids' view on. It needs ?person_id, and the route
    # puts that through pin.own, so a child asking for another child's id is handed their own data and never the
    # other child's. Added 15 December 2026: it was reachable all along, but the probe below asked without the
    # parameter, got 422, and counted it as unreachable, so nobody had ever looked at it.
    ("GET", "/api/kids-view"),
}


def test_the_api_map_is_not_served_to_anybody(home):
    """The interactive docs were off (docs_url, redoc_url) but FastAPI still served the machine-readable schema at
    /openapi.json, and that address does not begin with /api/, so who_guard never saw it. Measured 15 December 2026:
    200, 199 KB, all 213 routes and 115 request shapes - in a home with PINs set, to a signed-out phone that every
    /api/ call refused with 401. No family data and nothing secret, and the host guard keeps it to the home network,
    but it is the whole map of what to try, handed over before anybody signs in."""
    app, hanna, _, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    for address in ("/openapi.json", "/docs", "/redoc"):
        assert hanna.get(address).status_code == 404, f"{address} describes every route to anyone on the Wi-Fi"
        assert selim.get(address).status_code == 404, f"{address} is served to a child"
    assert hanna.get("/api/home").status_code == 200          # the app itself is untouched
    assert hanna.get("/").status_code == 200


def test_a_route_no_rule_names_is_shut_for_a_child(home):
    """pin.py names no level for 58 route-and-method pairs. None of them may answer a child except those listed above.

    Since the default refuses (15 December 2026) this is the second of two checks, not the only one: pin.CHILD_READS
    decides, and tests/test_permission_default.py pins that set. This one asks a real signed-in child over HTTP, so it
    catches a route that answers for a reason no list can see."""
    import os
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    from test_routes import api_routes

    app, hanna, _, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(selim, ids["Selim"])                                        # signed in before the PIN, so the phone stays in
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    assert selim.get("/api/session").json()["person"]["name"] == "Selim", "the child is not signed in; the test proves nothing"

    sample = {"day": "2026-12-09", "year": "2026", "token": "abcd1234", "theme": "standard", "size": "192"}
    real = lambda p: re.sub(r"\{(\w+)\}", lambda m: sample.get(m.group(1), "1"), p)
    stated = lambda method, path: (pin._match(pin.OPEN, method, path) or pin._match(pin.ADMIN, method, path)
                                   or pin._match(pin.CHILD_NEVER, method, path)
                                   or any(pin._match(rules, method, path)
                                          for page in pin.PAGE_ROUTES.values() for _level, rules in page))

    # Asked bare, a route that needs a query parameter answers 422, which is not a refusal: it means "ask again
    # properly". Until 15 December 2026 the probe only asked bare and counted that 422 as unreachable, so
    # /api/kids-view sat outside this test for as long as it existed. So ask twice: bare, then with the names routes
    # here actually take, and with ANOTHER person's id, so a route that hands back somebody else's data is seen.
    # The id used is the admin's, and it is passed as `by` too, which is the name routes take for "who is acting":
    # a GET that trusted it from the query would let a child act as an admin, so this also proves none does.
    asking_for_someone_else = (f"?person_id={ids['Hanna']}&pid={ids['Hanna']}&id={ids['Hanna']}"
                               f"&by={ids['Hanna']}&person={ids['Hanna']}&q=a&days=7&name=a")
    reached = set()
    for route in api_routes(app):
        for method in route.methods:
            if method not in {"GET"} or stated(method, real(route.path)):
                continue                                            # only GET: a write needs a body to say anything
            here = real(route.path)
            if any(selim.request(method, here + q).status_code < 400 for q in ("", asking_for_someone_else)):
                reached.add((method, route.path))

    # Measured 15 December 2026: reached and CHILD_MAY_REACH are the same 21 pairs, with nothing listed that is not
    # reached, so this can be an equality and not a subset. It used to be `reached <= CHILD_MAY_REACH`, which catches
    # a route newly OPENED to a child and is blind to one newly CLOSED: an entry here could go stale and the suite
    # would stay green, leaving a reason written beside a route the server already refuses. Both directions now fail,
    # because a wrong reason in this list is the thing that misleads the next person.
    assert reached == CHILD_MAY_REACH, (
        f"a child reaches a route no rule in pin.py names: {sorted(reached - CHILD_MAY_REACH)}. "
        "Give it a level in pin.py, or add it above with the reason it is safe.\n"
        f"listed here but no longer reached: {sorted(CHILD_MAY_REACH - reached)}. "
        "A route the server now refuses needs its line taken out, not left with a reason that no longer applies.")


def test_only_an_admin_is_told_the_data_folder_and_the_counts(home):
    """Hadi, 15 December 2026: "Hide them". About handed every signed-in person the full path of the family's data
    folder on the computer and how many receipts, products, people and market prices they have. Ask Yusri has refused
    exactly that to everybody but an admin since it was written - "paths on the computer belong to whoever looks after
    it" (ask.py storage_query) - so About was the one door with no check: `def about(c: Db)` took no `by` and asked
    nobody. The keys are left out rather than emptied, so the page draws no blank row. The storage figures, total and
    free are deliberately NOT hidden: Hadi named the path and the counts, and widening that is his to do."""
    from household.server import WEB
    app, hanna, lena, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(lena, ids["Lena"])
    sign_in(selim, ids["Selim"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    assert lena.get("/api/session").json()["person"]["role"] == "member", "Lena must be a member, or this proves nothing"
    assert selim.get("/api/session").json()["person"]["child"] is True

    boss = hanna.get("/api/about").json()
    assert boss["data_dir"] and set(boss["counts"]) == {"receipts", "products", "people", "market_products", "market_prices"}
    for who, c in (("a grown-up member", lena), ("a child", selim)):
        got = c.get("/api/about").json()
        assert "data_dir" not in got, f"{who} is told the folder on the computer"
        assert "counts" not in got, f"{who} is told how much the family has saved up"
        assert {"version", "storage", "total", "free"} <= set(got), f"{who} lost the rest of About as well"

    # The page must not draw a row for what it was not given: without these guards the path leaves an empty tag, and
    # a.counts[k] throws, which would take the whole of About down for everybody who is not an admin.
    page = (WEB / "pages" / "settings.js").read_text("utf-8")
    assert "a.data_dir && el(" in page, "About draws the folder row even when it was not given one"
    assert "a.counts && el(" in page, "About reads a.counts[k] even when it was not given counts"


def test_an_admin_reaches_every_account_and_a_grown_up_only_what_was_set(home):
    """Hadi, 10 Dec 2026: an admin had no access to Heidi's routines, because with no list stored an admin was held to a
    grown-up's starting rule (their own and the children's). An admin is never limited: nobody picked is the whole
    home, picking a grown-up shows that grown-up's, picking themself keeps their own view. A grown-up who is no admin
    still sees only what an admin set, and may not change it."""
    app, hanna, lena, selim, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(lena, ids["Lena"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    day, every = "2026-12-09", list(range(7))
    lena.post("/api/routines", json={"name": "Yoga", "person_id": ids["Lena"], "days": every})
    lena.post("/api/tasks", json={"title": "Lena's dentist", "due_on": day, "person_id": ids["Lena"]})
    hanna.post("/api/routines", json={"name": "Gym", "person_id": ids["Hanna"], "days": every})
    names = lambda c, **q: sorted(r["name"] for r in c.get("/api/routines", params=q).json())  # noqa: E731
    assert names(hanna) == ["Gym", "Yoga"]  # the whole home
    assert names(hanna, person_id=ids["Lena"]) == ["Yoga"]  # one grown-up, narrowed
    assert names(hanna, person_id=ids["Hanna"]) == ["Gym"]  # their own view
    assert "Yoga" in [r["name"] for r in hanna.get("/api/routines/today", params={"person_id": ids["Lena"]}).json()]
    tasks = hanna.get(f"/api/agenda?first={day}&last={day}&person_id={ids['Lena']}").json()["days"][0]["tasks"]
    assert [t["title"] for t in tasks] == ["Lena's dentist"]
    rid = next(r["id"] for r in hanna.get("/api/routines").json() if r["name"] == "Yoga")
    assert hanna.put(f"/api/routines/{rid}/days/{day}", json={"slot": "", "done": True}).status_code != 404  # and act on it
    # Lena, no admin: still only her own (and the children's), never the admin's, and she can't widen it
    assert names(lena) == ["Yoga"] and names(lena, person_id=ids["Hanna"]) == []
    assert lena.put(f"/api/people/{ids['Lena']}/may-see", json={"by": ids["Lena"], "people": [ids["Hanna"]]}).status_code == 403
    assert names(lena) == ["Yoga"]


ARABIC = "٢٤٦٨"  # 2468 in Arabic-Indic digits, what an Arabic keyboard types


def test_a_pin_set_with_arabic_digits_signs_in_with_latin_ones_and_the_other_way_round(home):
    app, hanna, lena, _, ids, tmp_path = home
    sign_in(hanna, ids["Hanna"])
    assert hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": ARABIC}).status_code == 200
    assert sign_in(TestClient(app), ids["Hanna"], "2468").status_code == 200  # set as ٢٤٦٨, typed as 2468
    assert sign_in(TestClient(app), ids["Hanna"], ARABIC).status_code == 200
    assert sign_in(TestClient(app), ids["Hanna"], "2469").json()["detail"] == "wrong_pin"
    changed = hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "1357", "current": ARABIC})
    assert changed.status_code == 200
    assert sign_in(TestClient(app), ids["Hanna"], "١٣٥٧").status_code == 200  # set as 1357, typed as ١٣٥٧
    assert sign_in(TestClient(app), ids["Hanna"], "1357").status_code == 200


def test_what_is_not_a_four_to_eight_digit_pin_is_refused_in_any_script(home):
    _, hanna, _, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    for odd in ("²⁴⁶⁸", "٢٤٦", "24 68", "٢٤٦٨٠٠٠٠٠", "٢٤٦٨a"):  # superscripts, too short, a space, too long, a letter
        assert hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": odd}).status_code == 422


def test_a_pin_saved_before_the_fix_in_arabic_digits_still_signs_in(home):
    """A PIN stored as the hash of ٢٤٦٨ itself, the way it was saved until 1.0.8, works typed in Arabic, Persian or Latin digits."""
    app, hanna, _, _, ids, tmp_path = home
    salt = b"s" * 16
    old = json.dumps({"salt": salt.hex(), "hash": pin._hash(ARABIC, salt).hex()})
    conn = sqlite3.connect(tmp_path / "household.db")
    conn.execute("UPDATE people SET pin = ? WHERE id = ?", (old, ids["Hanna"]))
    conn.commit()
    conn.close()
    assert sign_in(TestClient(app), ids["Hanna"], ARABIC).status_code == 200
    assert sign_in(TestClient(app), ids["Hanna"], "2468").status_code == 200
    assert sign_in(TestClient(app), ids["Hanna"], "۲۴۶۸").status_code == 200
    assert sign_in(TestClient(app), ids["Hanna"], "2469").json()["detail"] == "wrong_pin"


def old_phone(app, client):
    """The same device as `client` now, as if it was cut off before it kept the next cookie."""
    back = TestClient(app)
    for cookie in client.cookies.jar:
        back.cookies.set(cookie.name, cookie.value)
    return back


@pytest.mark.parametrize("next_pin", [None, "1357"])
def test_somebody_else_signing_in_ends_the_session_that_was_there(home, next_pin):
    """T30: the old cookie, kept by a device that was cut off, opens nothing of the last person's."""
    app, tablet, lena, _, ids, _ = home
    sign_in(tablet, ids["Hanna"])
    assert tablet.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"}).status_code == 200
    sign_in(lena, ids["Hanna"], "2468")  # her own phone
    if next_pin:
        other = TestClient(app)
        other.post("/api/session", json={"person_id": ids["Hanna"], "pin": "2468"})
        assert other.post("/api/device/trust", json={"by": ids["Hanna"]}).status_code == 200
        assert sign_in(other, ids["Lena"]).status_code == 200
        assert other.put(f"/api/people/{ids['Lena']}/pin", json={"by": ids["Lena"], "pin": next_pin}).status_code == 200
    else:
        assert tablet.post("/api/device/trust", json={"by": ids["Hanna"]}).status_code == 200
    cut_off = old_phone(app, tablet)
    assert cut_off.get("/api/session").json()["person"]["name"] == "Hanna"
    assert sign_in(tablet, ids["Lena"], next_pin).status_code == 200
    here = cut_off.get("/api/session").json()
    assert here["person"] is None and here["ended"] is True
    assert cut_off.get("/api/people/1").status_code in (401, 404, 405) and cut_off.get("/api/changes").status_code == 401 and cut_off.get("/api/kids").status_code == 401
    assert tablet.get("/api/session").json()["person"]["name"] == "Lena", "the new person is in"
    assert lena.get("/api/session").json()["person"]["name"] == "Hanna", "her own phone stays signed in"
    if not next_pin:
        assert tablet.get("/api/session").json()["trusted"] is True, "the device stays trusted"


def test_a_try_that_fails_leaves_the_session_as_it_is(home):
    app, tablet, lena, _, ids, _ = home
    sign_in(tablet, ids["Hanna"])
    tablet.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    trusted = TestClient(app)
    sign_in(trusted, ids["Hanna"], "2468")
    assert sign_in(tablet, ids["Selim"]).json()["detail"] == "untrusted_device"
    trusted.post("/api/device/trust", json={"by": ids["Hanna"]})
    sign_in(trusted, ids["Lena"])
    trusted.put(f"/api/people/{ids['Lena']}/pin", json={"by": ids["Lena"], "pin": "1357"})
    assert sign_in(tablet, ids["Lena"]).json()["detail"] == "pin_needed"
    assert sign_in(tablet, ids["Lena"], "0000").json()["detail"] == "wrong_pin"
    assert sign_in(tablet, 999).status_code == 404
    assert tablet.get("/api/session").json()["person"]["name"] == "Hanna" and tablet.get("/api/kids").status_code == 200


def test_the_same_person_signing_in_anew_leaves_one_session_on_the_device(home):
    """Choosing yourself where you are already in changes nothing; a new PIN gives this device a new session and ends the old one."""
    app, phone, _, _, ids, folder = home
    count = lambda: db.connect(folder / "household.db").execute("SELECT COUNT(*) FROM sessions").fetchone()[0]  # noqa: E731
    sign_in(phone, ids["Hanna"])
    sign_in(phone, ids["Hanna"])
    assert count() == 1
    before = old_phone(app, phone)
    assert phone.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"}).status_code == 200
    assert count() == 1 and phone.get("/api/kids").status_code == 200 and before.get("/api/kids").status_code == 401


PUSH = "https://web.push.apple.com/made-up"


def reminders_on(client, pid, **more):
    return client.post("/api/push/subscribe", json={"person_id": pid, "endpoint": PUSH, "p256dh": "x", "auth": "y"} | more)


def test_on_a_shared_device_only_the_person_who_is_in_gets_reminders(home):
    app, tablet, own_phone, _, ids, folder = home
    sign_in(tablet, ids["Hanna"])
    since = lambda: tablet.get("/api/push").json()["since"]  # noqa: E731
    assert since() is None and tablet.put("/api/online/webpush", json={"by": ids["Hanna"], "on": True}).status_code == 200 and since()
    assert reminders_on(tablet, ids["Hanna"], kinds=["bins", "tasks"]).status_code == 201
    here = lambda pid: tablet.get("/api/push", params={"person_id": pid, "endpoint": PUSH}).json()  # noqa: E731
    assert here(ids["Hanna"])["this_phone"] and here(ids["Hanna"])["kinds"] == ["tasks", "bins"]
    rows = lambda: [tuple(r) for r in db.connect(folder / "household.db").execute("SELECT person_id, endpoint FROM push_subscriptions ORDER BY endpoint")]  # noqa: E731
    sign_in(own_phone, ids["Hanna"])
    assert own_phone.post("/api/push/subscribe", json={"person_id": ids["Hanna"], "endpoint": PUSH + "-phone", "p256dh": "x", "auth": "y"}).status_code == 201
    # a try that fails takes nothing away
    assert tablet.post("/api/session", json={"person_id": 999, "endpoint": PUSH}).status_code == 404 and len(rows()) == 2
    # choosing herself where she is in changes nothing; Lena taking over stops hers on this device only
    tablet.post("/api/session", json={"person_id": ids["Hanna"], "endpoint": PUSH})
    assert len(rows()) == 2
    assert tablet.post("/api/session", json={"person_id": ids["Lena"], "endpoint": PUSH}).status_code == 200
    assert rows() == [(ids["Hanna"], PUSH + "-phone")]
    # what the last person's page still sends late does not bring them back under the new person
    assert reminders_on(tablet, ids["Hanna"]).json()["detail"] == "not_you" and len(rows()) == 1
    assert reminders_on(tablet, ids["Lena"]).status_code == 201 and here(ids["Lena"])["kinds"] == ["day", "tasks", "events"]
    # and back again
    tablet.post("/api/session", json={"person_id": ids["Hanna"], "endpoint": PUSH})
    assert here(ids["Lena"])["this_phone"] is False
    assert reminders_on(tablet, ids["Hanna"], kinds=["bins"]).status_code == 201 and here(ids["Hanna"])["kinds"] == ["bins"]
    assert reminders_on(tablet, ids["Hanna"], kinds=["nonsense"]).status_code == 422


def test_a_wrong_pin_stops_nobodys_reminders(home):
    app, tablet, lena, _, ids, folder = home
    sign_in(tablet, ids["Hanna"])
    tablet.put("/api/online/webpush", json={"by": ids["Hanna"], "on": True})
    sign_in(lena, ids["Lena"])
    lena.put(f"/api/people/{ids['Lena']}/pin", json={"by": ids["Lena"], "pin": "1357"})
    reminders_on(tablet, ids["Hanna"])
    assert tablet.post("/api/session", json={"person_id": ids["Lena"], "pin": "0000", "endpoint": PUSH}).status_code == 403
    assert tablet.get("/api/push", params={"person_id": ids["Hanna"], "endpoint": PUSH}).json()["this_phone"] is True
    assert tablet.post("/api/session", json={"person_id": ids["Lena"], "pin": "1357", "endpoint": PUSH}).status_code == 200
    assert db.connect(folder / "household.db").execute("SELECT COUNT(*) FROM push_subscriptions").fetchone()[0] == 0


def test_switching_the_feature_off_and_on_starts_a_new_spell(home, monkeypatch):
    """A device brings reminders back only if `since` is what it remembers, so nobody's come back after an admin's No."""
    app, tablet, _, _, ids, _ = home
    sign_in(tablet, ids["Hanna"])
    seen = set()
    for n in range(2):
        monkeypatch.setattr(db, "now", lambda n=n: f"2026-12-24T10:0{n}:00+00:00")
        tablet.put("/api/online/webpush", json={"by": ids["Hanna"], "on": True})
        seen.add(tablet.get("/api/push").json()["since"])
        tablet.put("/api/online/webpush", json={"by": ids["Hanna"], "on": False})
        assert tablet.get("/api/push").json()["since"] is None
    assert len(seen) == 2


def aged(folder, days):
    """Every sign-in as if it had been made this many days earlier."""
    conn = db.connect(folder / "household.db")
    conn.execute("UPDATE sessions SET created_at = strftime('%Y-%m-%dT%H:%M:%f+00:00', created_at, ?), expires_at = strftime('%Y-%m-%dT%H:%M:%f+00:00', expires_at, ?)", (f"-{days} days",) * 2)
    conn.commit()
    conn.close()


def days_left(folder, pid):
    ends = db.connect(folder / "household.db").execute("SELECT expires_at FROM sessions WHERE person_id = ?", (pid,)).fetchall()
    return [(datetime.fromisoformat(e[0]) - datetime.now(timezone.utc)).total_seconds() / 86400 for e in ends]


@pytest.mark.parametrize("others_have_one", [False, True])
def test_removing_your_own_pin_leaves_you_signed_in(home, others_have_one):
    """Hanna was thrown out within ten seconds, and where somebody else has a PIN she could not even choose herself again."""
    app, phone, lena, _, ids, _ = home
    pid = ids["Hanna"]
    sign_in(phone, pid)
    phone.put(f"/api/people/{pid}/pin", json={"by": pid, "pin": "2468"})
    if others_have_one:
        phone.post("/api/device/trust", json={"by": pid})
        lena.cookies.set(pin.DEVICE_COOKIE, phone.cookies[pin.DEVICE_COOKIE])
        sign_in(lena, ids["Lena"])
        assert lena.put(f"/api/people/{ids['Lena']}/pin", json={"by": ids["Lena"], "pin": "1357"}).status_code == 200
        phone.request("DELETE", "/api/device/trust", params={"by": pid})
    other = TestClient(app)
    assert sign_in(other, pid, "2468").status_code == 200
    r = phone.put(f"/api/people/{pid}/pin", json={"by": pid, "pin": None, "current": "2468"})
    assert (r.status_code, r.json()) == (200, {"has_pin": False})
    assert phone.get("/api/changes").json()["who"] == pid
    here = phone.get("/api/session").json()
    assert here["person"]["name"] == "Hanna" and here["ended"] is False and here["locked"] is others_have_one
    assert phone.get("/api/today").status_code == 200
    assert other.get("/api/session").json()["person"] is None, "every other device signs in again"
    nobody = TestClient(app)  # a device nobody is signed in on gets no sign-in out of it
    nobody.put(f"/api/people/{pid}/pin", json={"by": pid, "pin": None})
    assert pin.COOKIE not in nobody.cookies


@pytest.mark.parametrize("new", ["1357", None])
def test_a_pin_change_makes_the_sign_in_no_longer_than_it_was(home, new):
    """Without "Stay signed in" it stays the short kind, until the browser closes and at most 12 hours; with it, its old end."""
    app, phone, laptop, _, ids, folder = home
    pid = ids["Hanna"]
    sign_in(phone, pid)
    phone.put(f"/api/people/{pid}/pin", json={"by": pid, "pin": "2468"})
    phone.delete("/api/session")
    phone.post("/api/session", json={"person_id": pid, "pin": "2468", "stay": False})
    r = phone.put(f"/api/people/{pid}/pin", json={"by": pid, "pin": new, "current": "2468"})
    assert r.status_code == 200 and pin.COOKIE in r.headers["set-cookie"] and "max-age" not in r.headers["set-cookie"].lower()
    assert 0.49 < days_left(folder, pid)[0] <= 0.5
    # the long kind, 20 days old: 10 are left, for the session and for the cookie
    phone.delete("/api/session")
    laptop.post("/api/session", json={"person_id": pid, "pin": new})
    aged(folder, 20)
    r = laptop.put(f"/api/people/{pid}/pin", json={"by": pid, "pin": "8642", "current": new})
    age = int(re.search(r"max-age=(\d+)", r.headers["set-cookie"], re.I)[1])
    assert 9.9 < days_left(folder, pid)[0] < 10.1 and 9.9 < age / 86400 < 10.1
    r = laptop.put(f"/api/people/{pid}/pin", json={"by": pid, "pin": "9753", "current": "8642"})  # and again: still the long kind
    assert "max-age" in r.headers["set-cookie"].lower() and 9.9 < days_left(folder, pid)[0] < 10.1


def test_the_tablet_on_the_wall_is_not_thrown_out_after_a_month_in_a_home_without_pins(home):
    """Its page is never closed, and it asks /api/changes every ten seconds."""
    app, tablet, lena, _, ids, folder = home
    pid = ids["Hanna"]
    sign_in(tablet, pid)
    for _ in range(3):  # 60 days in all
        aged(folder, 20)
        r = tablet.get("/api/changes")
        assert r.json()["who"] == pid and f"max-age={30 * 86400}" in r.headers["set-cookie"].lower() and "HttpOnly" in r.headers["set-cookie"]
        assert 29.9 < days_left(folder, pid)[0] <= 30
    assert "set-cookie" not in tablet.get("/api/changes").headers, "once a day, not every ten seconds"
    # the short kind keeps its 12 hours
    lena.post("/api/session", json={"person_id": ids["Lena"], "stay": False})
    aged(folder, 0.4)
    assert "set-cookie" not in lena.get("/api/changes").headers and days_left(folder, ids["Lena"])[0] < 0.2
    # once somebody has a PIN a device asks again after 30 days, however much it is used
    tablet.put(f"/api/people/{pid}/pin", json={"by": pid, "pin": "2468"})
    aged(folder, 20)
    assert "set-cookie" not in tablet.get("/api/changes").headers and days_left(folder, pid)[0] < 10.1
    aged(folder, 11)
    assert tablet.get("/api/changes").status_code == 401


@pytest.mark.parametrize("new", ["1357", None])
def test_a_new_pin_stops_the_lost_phones_reminders_and_keeps_this_devices(home, new):
    app, phone, lost, lena, ids, folder = home
    pid = ids["Hanna"]
    sign_in(phone, pid)
    phone.put("/api/online/webpush", json={"by": pid, "on": True})
    sign_in(lost, pid)
    sign_in(lena, ids["Lena"])
    phone.put(f"/api/people/{pid}/pin", json={"by": pid, "pin": "2468"})
    sign_in(lost, pid, "2468")
    rows = lambda: {tuple(r) for r in db.connect(folder / "household.db").execute("SELECT person_id, endpoint FROM push_subscriptions")}  # noqa: E731
    for client, who, name in ((phone, "Hanna", "-here"), (lost, "Hanna", "-lost"), (lena, "Lena", "-lena")):
        assert client.post("/api/push/subscribe", json={"person_id": ids[who], "endpoint": PUSH + name, "p256dh": "x", "auth": "y"}).status_code == 201
    assert phone.put(f"/api/people/{pid}/pin", json={"by": pid, "pin": new, "current": "0000", "endpoint": PUSH + "-here"}).status_code == 403 and len(rows()) == 3
    assert phone.put(f"/api/people/{pid}/pin", json={"by": pid, "pin": new, "current": "2468", "endpoint": PUSH + "-here"}).status_code == 200
    assert rows() == {(pid, PUSH + "-here"), (ids["Lena"], PUSH + "-lena")}


def test_an_admin_removing_a_forgotten_pin_stops_that_persons_reminders_everywhere(home):
    app, phone, lena, _, ids, folder = home
    sign_in(phone, ids["Hanna"])
    phone.put("/api/online/webpush", json={"by": ids["Hanna"], "on": True})
    sign_in(lena, ids["Lena"])
    lena.put(f"/api/people/{ids['Lena']}/pin", json={"by": ids["Lena"], "pin": "1357"})
    lena.post("/api/push/subscribe", json={"person_id": ids["Lena"], "endpoint": PUSH, "p256dh": "x", "auth": "y"})
    # the admin's own endpoint counts for nothing here, even when it is sent
    assert phone.put(f"/api/people/{ids['Lena']}/pin", json={"by": ids["Hanna"], "pin": None, "endpoint": PUSH}).status_code == 200
    assert db.connect(folder / "household.db").execute("SELECT COUNT(*) FROM push_subscriptions").fetchone()[0] == 0
    assert phone.get("/api/session").json()["person"]["name"] == "Hanna"


def test_a_sign_in_that_ends_while_it_is_renewed_sends_no_dead_cookie(home, monkeypatch):
    app, tablet, _, _, ids, folder = home
    sign_in(tablet, ids["Hanna"])
    aged(folder, 20)
    conn, token = db.connect(folder / "household.db"), tablet.cookies[pin.COOKIE]
    before = pin.span(conn, token)
    conn.execute("DELETE FROM sessions")  # somebody else signed in between the look and the renewal
    monkeypatch.setattr(pin, "span", lambda *a: before)
    assert pin.renew(conn, token) is None


def test_the_page_hears_when_a_sign_in_ends_by_itself_and_never_why_it_is_over(home):
    """So it can ask about something unsaved in time. Where using Yusri renews the sign-in (no PINs) there is no end to tell of."""
    app, hanna, phone, _, ids, folder = home
    sign_in(hanna, ids["Hanna"])
    ends = lambda who: who.get("/api/changes").json().get("ends_in")  # noqa: E731
    assert ends(hanna) is None  # no PIN in the home: renewed by being used
    short = TestClient(app)
    short.post("/api/session", json={"person_id": ids["Hanna"], "stay": False})
    assert 11 * 3600 < ends(short) <= 12 * 3600  # not staying signed in: at most 12 hours, never renewed
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    assert 29 * 86400 < ends(hanna) <= 30 * 86400
    def over(end):  # what a second device of hers hears once its sign-in is gone
        other = TestClient(app)
        assert other.post("/api/session", json={"person_id": ids["Hanna"], "pin": end.get("pin", "2468")}).status_code == 200
        end["do"]()
        changes, session = other.get("/api/changes"), other.get("/api/session").json()
        return changes.status_code, changes.json(), session["person"], session["ended"]
    said = [over({"do": lambda: hanna.post("/api/session/elsewhere", json={})}),
            over({"do": lambda: hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "current": "2468", "pin": "1357"})}),
            over({"pin": "1357", "do": lambda: db.connect(folder / "household.db").execute("UPDATE sessions SET expires_at = '2020-01-01T00:00:00+00:00' WHERE rowid = (SELECT MAX(rowid) FROM sessions)").connection.commit()})]
    assert said[0] == said[1] == said[2] and said[0][2] is None and said[0][3] is True  # signed out everywhere, a PIN changed, run out: all the same


# --- a device whose sign-in has run out (25 Dec 2026): it keeps its push address, so what it shows is decided by the sign-in ---

def pushing(folder, app, phone):
    """What each check of the clock sends to a device, read as the device reads it."""
    sent = []
    app.state.ctx.push_sender["post"] = lambda url, headers, body: sent.append(phone.read(body)["body"] if body else "") or 201

    def tick(day):
        sent.clear()
        db.connect(folder / "household.db").execute("DELETE FROM push_sent").connection.commit()
        app.state.ctx.push_tick(datetime.combine(date.today(), datetime.min.time()).replace(hour=9, minute=day))
        return list(sent)
    return tick


@pytest.fixture
def ringing(home):
    from test_installable import Phone
    app, tablet, *_, ids, folder = home
    sign_in(tablet, ids["Hanna"])
    tablet.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    tablet.put("/api/online/webpush", json={"by": ids["Hanna"], "on": True})
    phone = Phone()
    assert tablet.post("/api/push/subscribe", json={"person_id": ids["Hanna"], **phone.sub}).status_code == 201
    tablet.post("/api/tasks", json={"title": "Secret task", "due_on": date.today().isoformat(), "person_id": ids["Hanna"]})
    return app, tablet, phone, pushing(folder, app, phone), ids["Hanna"], folder


@pytest.mark.parametrize("mode", ["plain", "text"])
def test_a_sign_in_that_ran_out_shows_no_title_and_after_thirty_days_nothing(ringing, mode):
    app, tablet, phone, tick, hanna, folder = ringing
    tablet.put("/api/push/mode", json={"by": hanna, "mode": mode})
    assert tick(1) == (["Heute: Secret task"] if mode == "text" else [""])
    aged(folder, 31)  # the 30 days of the sign-in are over since yesterday
    assert tablet.get("/api/session").json()["person"] is None
    assert tick(2) == ["Yusri hat eine Erinnerung. Melde dich auf diesem Gerät an, um sie zu sehen."]
    again = lambda: sign_in(tablet, hanna, "2468") and tablet.get("/api/push", params={"person_id": hanna, "endpoint": phone.endpoint}).json()  # noqa: E731
    assert again()["this_phone"] and tick(3) == (["Heute: Secret task"] if mode == "text" else [""])  # in again: as chosen
    aged(folder, 61)
    assert tick(4) == [] and again()["this_phone"] is False  # forgotten; the device's own note brings it back when she signs in (pushBack)


def test_the_days_count_on_when_the_old_sign_in_is_swept_away(ringing):
    """Signing in anywhere deletes the sign-ins that ran out. The device must not become an unknown one that counts as in."""
    app, tablet, phone, tick, hanna, folder = ringing
    tablet.put("/api/push/mode", json={"by": hanna, "mode": "text"})
    assert tick(1) == ["Heute: Secret task"]
    aged(folder, 31)
    assert "Melde dich" in tick(2)[0]
    other = TestClient(app)
    sign_in(other, hanna, "2468")  # her phone is in, and the tablet's row is gone
    assert "Melde dich" in tick(3)[0]


def test_a_sign_out_on_purpose_sends_nothing_even_when_the_page_could_not_say_so(ringing):
    app, tablet, phone, tick, hanna, folder = ringing
    assert tablet.delete("/api/session").status_code == 200  # the page's own call to stop the reminders never arrived
    assert tick(1) == []
    assert db.connect(folder / "household.db").execute("SELECT COUNT(*) FROM push_subscriptions").fetchone()[0] == 0


def test_a_new_pin_or_another_sign_in_keeps_this_devices_reminders(ringing):
    app, tablet, phone, tick, hanna, folder = ringing
    tablet.put("/api/push/mode", json={"by": hanna, "mode": "text"})
    assert tablet.put(f"/api/people/{hanna}/pin", json={"by": hanna, "pin": "1357", "current": "2468", "endpoint": phone.endpoint}).status_code == 200
    assert tick(1) == ["Heute: Secret task"]
    other = TestClient(app)
    sign_in(other, hanna, "1357")
    assert other.delete("/api/session").status_code == 200 and tick(2) == ["Heute: Secret task"]  # her other device's sign-out is not this one's


def test_an_address_from_before_counts_as_in_until_yusri_is_opened_there(ringing):
    app, tablet, phone, tick, hanna, folder = ringing
    tablet.put("/api/push/mode", json={"by": hanna, "mode": "text"})
    conn = db.connect(folder / "household.db")
    forget = lambda: conn.execute("DELETE FROM settings WHERE key = 'push_signed_in'").connection.commit()  # noqa: E731
    forget()
    assert tick(1) == ["Heute: Secret task"]
    aged(folder, 31)  # she is in nowhere, in a home with PINs: nothing says this device is hers any more
    assert "Melde dich" in tick(2)[0]
    conn.execute("UPDATE settings SET value = replace(value, ?, ?) WHERE key = 'push_signed_in'", (str(date.today().year) + "-", "2025-"))
    conn.commit()
    assert tick(3) == []


def test_an_address_from_before_shows_titles_for_thirty_days_at_most_while_its_person_is_in_elsewhere(ringing, monkeypatch):
    """The old tablet: its own sign-in ran out long ago, she is signed in on her phone, and it showed her titles for ever."""
    app, tablet, phone, tick, hanna, folder = ringing
    tablet.put("/api/push/mode", json={"by": hanna, "mode": "text"})
    conn = db.connect(folder / "household.db")
    conn.execute("DELETE FROM settings WHERE key = 'push_signed_in'").connection.commit()
    from household import push_devices
    subs, real = conn.execute("SELECT * FROM push_subscriptions").fetchall(), pin._now()
    monkeypatch.setattr(push_devices.pin, "devices", lambda *a: [1])  # she is in on another device all the time
    seen = {}
    for day in (0, 29, 31, 59, 62):
        monkeypatch.setattr(push_devices.pin, "_now", lambda day=day: real + timedelta(days=day))
        seen[day] = set(push_devices.states(conn, subs).values())
    assert seen == {0: {"in"}, 29: {"in"}, 31: {"out"}, 59: {"out"}, 62: {"silent"}}


def test_the_message_for_a_run_out_sign_in_exists_in_every_language():
    from household.routes.push import WORDS
    said = [w["out"] for w in WORDS.values()]
    assert set(WORDS) == {"en", "de", "fr", "es", "ar"} and len(set(said)) == 5
    worker = (pathlib.Path(server.__file__).parent / "web" / "sw.js").read_text()
    without = dict(re.findall(r'(\w\w): "([^"]+)"', re.search(r"const REMINDER = \{([^}]*)\}", worker)[1]))
    assert set(without) == set(WORDS) and len(set(without.values())) == 5


def with_two_pins(home):
    """Hanna (admin) and Lena each with a PIN and signed in, and a third phone."""
    app, hanna, lena, _, ids, _ = home
    sign_in(hanna, ids["Hanna"])
    sign_in(lena, ids["Lena"])
    for who, phone, code in (("Hanna", hanna, "2468"), ("Lena", lena, "1357")):
        assert phone.put(f"/api/people/{ids[who]}/pin", json={"by": ids[who], "pin": code}).status_code == 200
    return hanna, lena, TestClient(app), ids


def test_ones_own_right_pin_wipes_out_no_wrong_tries_at_somebody_elses(home):
    """Four guesses at Hanna, Lena's own right PIN, and again: that got through every PIN without ever waiting."""
    _, lena, other, ids = with_two_pins(home)
    for _ in range(pin.TRIES - 1):
        assert sign_in(other, ids["Hanna"], "1111").json()["detail"] == "wrong_pin"
    assert sign_in(other, ids["Lena"], "1357").status_code == 200  # signing in with her own ...
    phone = TestClient(home[0])
    assert sign_in(phone, ids["Lena"], "1357").status_code == 200
    assert phone.put(f"/api/people/{ids['Lena']}/pin", json={"by": ids["Lena"], "pin": "1357", "current": "1357"}).status_code == 200  # ... or changing it
    assert sign_in(other, ids["Hanna"], "1111").json()["detail"] == "wrong_pin"  # the fifth
    assert sign_in(other, ids["Hanna"], "2468").json()["detail"].startswith("pin_wait_")


def test_ones_own_right_pin_wipes_out_ones_own_wrong_tries(home):
    _, _, other, ids = with_two_pins(home)
    for _ in range(3):
        for _ in range(pin.TRIES - 1):
            assert sign_in(other, ids["Hanna"], "1111").json()["detail"] == "wrong_pin"
        assert sign_in(other, ids["Hanna"], "2468").status_code == 200
        other.delete("/api/session")


def test_names_tried_in_turn_wait_too(home):
    _, _, other, ids = with_two_pins(home)
    for n in range(pin.TRIES):
        assert sign_in(other, ids[("Hanna", "Lena")[n % 2]], "1111").json()["detail"] == "wrong_pin"
    assert [sign_in(other, ids[n], "0000").json()["detail"][:9] for n in ("Hanna", "Lena")] == ["pin_wait_"] * 2


def test_the_long_wait_is_only_for_the_pin_that_is_guessed_and_everybody_else_waits_a_minute():
    now = [0.0]
    tries = pin.Tries(clock=lambda: now[0])
    hers = []
    for _ in range(8):  # somebody guesses at person 1, and types their own (2) right in between
        for _ in range(pin.TRIES - 1):
            tries.failed(1)
        tries.passed(2)
        tries.failed(1)
        assert tries.wait(2) == 60 == tries.wait(3)
        hers.append(tries.wait(1))
        now[0] += tries.wait(1)
    assert hers == [60, 120, 240, 480, 960, 1920, 3600, 3600]
    tries.passed(1)
    for _ in range(pin.TRIES):
        tries.failed(1)
    assert tries.wait(1) == 60  # her own right PIN starts again at a minute


def test_guesses_spread_over_several_names_lengthen_the_wait_for_each():
    now = [0.0]
    tries = pin.Tries(clock=lambda: now[0])
    waits = []
    for _ in range(3):
        for who in (1, 2, 3, 4, 1):
            tries.failed(who)
        waits.append([tries.wait(who) for who in (1, 4, 5)])
        now[0] += max(waits[-1])
    assert waits == [[60, 60, 60], [120, 120, 60], [240, 240, 60]]


def test_a_forgotten_pin_an_admin_removes_takes_its_wait_with_it(home):
    app = home[0]
    hanna, _, other, ids = with_two_pins(home)
    now = [1000.0]
    app.state.ctx.pin_tries.clock = lambda: now[0]
    for _ in range(2):
        for _ in range(pin.TRIES):
            sign_in(other, ids["Lena"], "1111")
        now[0] += 61
    assert sign_in(other, ids["Lena"], "1357").json()["detail"].startswith("pin_wait_")  # two minutes for her PIN ...
    assert sign_in(other, ids["Hanna"], "2468").status_code == 200  # ... and one for everybody else
    assert hanna.put(f"/api/people/{ids['Lena']}/pin", json={"by": ids["Hanna"], "pin": None}).status_code == 200
    assert app.state.ctx.pin_tries.wait(ids["Lena"]) == 0
