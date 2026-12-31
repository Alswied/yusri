# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""F4: the family calendar on the phones. Each person's feed holds only what they may see, a link taken back is gone,
and the feed keeps the rules of RFC 5545 that phone calendars rely on."""
import pathlib
import re
from datetime import date, timedelta

import pytest
from shared import *  # noqa: F403

from household import calendar, db, feeds, pin


def rfc5545_problems(text: str) -> list[str]:
    """The parts of RFC 5545 a subscribed phone calendar depends on, checked by code (no validator package is installed
    here): CRLF lines of at most 75 octets, nested BEGIN/END, the calendar's VERSION and PRODID, each event's single UID,
    DTSTAMP and DTSTART, an end after the start, UNTIL of the same kind as DTSTART, alarms with ACTION and TRIGGER, and
    unique UIDs."""
    problems = []
    if not text.endswith("\r\n") or "\n" in text.replace("\r\n", ""):
        problems.append("lines must end in CRLF")
    raw = text.split("\r\n")[:-1]
    problems += [f"line over 75 octets: {line[:30]}" for line in raw if len(line.encode()) > 75]
    lines = []
    for line in raw:  # unfold
        if line.startswith(" ") and lines:
            lines[-1] += line[1:]
        else:
            lines.append(line)
    stack, events, current = [], [], None
    for line in lines:
        if line.startswith("BEGIN:"):
            stack.append(line[6:])
            if line == "BEGIN:VEVENT":
                current = {}
            elif line == "BEGIN:VALARM":
                current.setdefault("_alarms", []).append({})
        elif line.startswith("END:"):
            if not stack or stack.pop() != line[4:]:
                problems.append(f"unbalanced {line}")
            if line == "END:VEVENT":
                events.append(current)
        elif current is not None and stack and stack[-1] in ("VEVENT", "VALARM"):
            name, _, value = line.partition(":")
            target = current["_alarms"][-1] if stack[-1] == "VALARM" else current
            target.setdefault(name.split(";")[0], []).append((name, value))
    if stack:
        problems.append("not closed: " + ",".join(stack))
    if lines[:1] != ["BEGIN:VCALENDAR"] or "VERSION:2.0" not in lines or not any(x.startswith("PRODID:") for x in lines):
        problems.append("calendar needs VERSION and PRODID")
    uids = []
    for e in events:
        for prop in ("UID", "DTSTAMP", "DTSTART"):
            if len(e.get(prop, [])) != 1:
                problems.append(f"event needs one {prop}")
        if not e.get("DTSTART") or not e.get("UID"):
            continue
        uids.append(e["UID"][0][1])
        start_key, start = e["DTSTART"][0]
        all_day = "VALUE=DATE" in start_key
        if e.get("DTEND"):
            end_key, end = e["DTEND"][0]
            if ("VALUE=DATE" in end_key) != all_day or end <= start:
                problems.append(f"bad DTEND for {start}")
        if (rule := e.get("RRULE")) and (m := re.search(r"UNTIL=(\w+)", rule[0][1])) and (("T" in m[1]) == all_day):
            problems.append("UNTIL must have the same kind as DTSTART")
        for alarm in e.get("_alarms", []):
            if not alarm.get("ACTION") or not alarm.get("TRIGGER") or not alarm.get("DESCRIPTION"):
                problems.append("alarm needs ACTION, TRIGGER and DESCRIPTION")
    if len(uids) != len(set(uids)):
        problems.append("UIDs must be unique")
    return problems


@pytest.fixture
def family(tmp_path):
    """Hanna, Lena and Omar are grown-ups (Hanna the admin), Mia a child; each has an entry. Every grown-up sees the children's."""
    c = TestClient(create_app(tmp_path, FakeReader()), base_url="http://192.168.1.20:8080")
    ids = {n: c.post("/api/people", json={"name": n, "language": "de"}).json()["id"] for n in ("Hanna", "Lena", "Mia", "Omar")}
    c.post("/api/kids", json={"person_id": ids["Mia"], "born_on": "2022-04-15", "kinds": []})
    soon = (date.today() + timedelta(days=3)).isoformat()
    for title, who in (("Zahnarzt Hanna", "Hanna"), ("Yoga Lena", "Lena"), ("Turnen Mia", "Mia"), ("Omars Termin", "Omar"), ("Familienfest", None)):
        c.post("/api/events", json={"title": title, "starts_on": soon, "start_time": "16:00", "end_time": "17:00", "person_id": ids.get(who)})
    c.post("/api/tasks", json={"title": "Geschenk kaufen", "due_on": soon, "person_id": ids["Hanna"]})
    c.post("/api/events", json={"title": "Schwimmen", "starts_on": soon, "repeat": "weekly", "until": (date.today() + timedelta(days=60)).isoformat(),
                                "person_id": ids["Mia"]})
    return c, ids, tmp_path


def link(c, person, by, **options):
    r = c.post("/api/feeds", json={"person_id": person, "by": by, **options})
    assert r.status_code == 201, r.text
    return r.json()


def read(c, url):
    r = c.get(url.replace("http://192.168.1.20:8080", ""))
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/calendar")
    return r.text


def titles(text):
    return sorted(e["title"] for e in calendar.from_ics(text))


def test_each_feed_holds_only_what_that_person_may_see(family):
    c, ids, _ = family
    hanna = read(c, link(c, ids["Hanna"], ids["Hanna"])["url"])
    assert titles(hanna) == ["Familienfest", "Schwimmen", "Turnen Mia", "Zahnarzt Hanna", "Zu tun: Geschenk kaufen"]
    mia = read(c, link(c, ids["Mia"], ids["Hanna"])["url"])
    assert titles(mia) == ["Familienfest", "Schwimmen", "Turnen Mia"]
    omar = read(c, link(c, ids["Omar"], ids["Hanna"])["url"])
    assert titles(omar) == ["Familienfest", "Omars Termin", "Schwimmen", "Turnen Mia"]  # not Hanna's or Lena's own
    assert "X-WR-CALNAME:Yusri · Hanna" in hanna


def test_the_feed_keeps_the_rules_phones_rely_on(family):
    c, ids, _ = family
    text = read(c, link(c, ids["Hanna"], ids["Hanna"])["url"])
    assert rfc5545_problems(text) == []
    assert "TRIGGER:-PT1H" in text and "TRIGGER:-PT6H" in text  # an hour before a time, the evening before a whole day
    swim = [e for e in calendar.from_ics(text) if e["title"] == "Schwimmen"][0]
    assert swim["repeat"] == "weekly" and swim["until"] == (date.today() + timedelta(days=60)).isoformat()
    assert rfc5545_problems("BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nDTSTART:20260101T100000\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")  # the check checks


def test_a_link_taken_back_is_gone(family):
    c, ids, _ = family
    made = link(c, ids["Lena"], ids["Lena"])
    assert made["url"].startswith("http://192.168.1.20:8080/cal/") and made["url"].endswith(".ics")
    assert c.delete(f"/api/feeds/{made['id']}?by={ids['Lena']}").json() == {"ok": True}
    assert c.get(made["url"].replace("http://192.168.1.20:8080", "")).status_code == 404
    assert c.get("/cal/made-up-token.ics").status_code == 404
    assert c.get("/api/feeds").json() == []


def test_everyone_makes_their_own_link_and_an_admin_anyones(family):
    c, ids, _ = family
    assert c.post("/api/feeds", json={"person_id": ids["Hanna"], "by": ids["Lena"]}).json()["detail"] == "admin_only"
    assert link(c, ids["Lena"], ids["Lena"]) and link(c, ids["Lena"], ids["Hanna"])
    other = link(c, ids["Hanna"], ids["Hanna"])
    assert c.delete(f"/api/feeds/{other['id']}?by={ids['Lena']}").json()["detail"] == "admin_only"


def test_bins_plans_and_alerts_can_be_left_out(family):
    c, ids, _ = family
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    c.post("/api/waste/pickups", json={"rows": [{"day": tomorrow, "bin": "bio"}]})
    plan = c.post("/api/imports/save", json={"source": "KITA", "rows": [{"title": "KITA zu", "starts_on": tomorrow, "kind": "closed",
                                                                         "choice": "event", "row_hash": "x"}]})
    assert plan.status_code == 201
    full = titles(read(c, link(c, ids["Hanna"], ids["Hanna"])["url"]))
    assert "KITA zu" in full and any(t.startswith("Müllabfuhr:") for t in full)
    bare = read(c, link(c, ids["Hanna"], ids["Hanna"], bins=False, plans=False, alerts=False)["url"])
    assert "KITA zu" not in titles(bare) and not any(t.startswith("Müllabfuhr") for t in titles(bare)) and "BEGIN:VALARM" not in bare
    assert rfc5545_problems(bare) == []


def test_a_qr_code_comes_with_the_link_and_only_then(family):
    """The QR code can only be drawn while the link itself is known, so it travels with it (migration 68)."""
    c, ids, _ = family
    made = link(c, ids["Hanna"], ids["Hanna"])
    same = zxingcpp.create_barcode(made["url"], zxingcpp.BarcodeFormat.QRCode).to_svg()
    assert made["qr"].startswith("<?xml") or made["qr"].startswith("<svg")
    assert made["qr"] == same  # the code in the answer is the code for this very link
    assert [f for f in c.get("/api/feeds").json() if "url" in f or "qr" in f] == []  # never again afterwards


def test_with_the_pin_on_links_need_it_but_the_phone_calendar_still_reads(family):
    c, ids, tmp_path = family
    made = link(c, ids["Hanna"], ids["Hanna"])
    c.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    stranger = TestClient(c.app, base_url="http://192.168.1.20:8080")
    assert stranger.get("/api/feeds").status_code == 401 and stranger.post("/api/feeds", json={"person_id": 1, "by": 1}).status_code == 401
    assert "Zahnarzt Hanna" in read(stranger, made["url"])


def test_a_localhost_page_gives_the_address_phones_use(tmp_path, monkeypatch):
    monkeypatch.setenv("HOUSEHOLD_ADDRESS", "192.168.1.30")
    c = TestClient(create_app(tmp_path, FakeReader()), base_url="http://localhost:8080")
    pid = c.post("/api/people", json={"name": "Hanna", "language": "de"}).json()["id"]
    assert link(c, pid, pid)["url"].startswith("http://192.168.1.30:8080/cal/")


def test_feed_words_in_both_languages():
    assert set(feeds.WORDS["en"]) == set(feeds.WORDS["de"])


def rings(text):
    """Each entry's title and when its alarm rings, for the entries that have one."""
    found = {}
    for block in text.split("BEGIN:VEVENT")[1:]:
        title, when = re.search(r"SUMMARY:(.+?)\r\n", block), re.search(r"TRIGGER:(\S+)\r\n", block)
        if when:
            found[title[1]] = when[1]
    return found


def test_an_entry_can_have_its_own_phone_alert(family):
    c, ids, _ = family
    soon = (date.today() + timedelta(days=4)).isoformat()
    for title, alert, time in (("Arzt", "15", "09:00"), ("Elternabend", "1440", "19:00"), ("Ausflug", "-480", None), ("Still", "none", "10:00")):
        assert c.post("/api/events", json={"title": title, "starts_on": soon, "start_time": time, "alert": alert}).status_code == 201
    task = c.post("/api/tasks", json={"title": "Formular abgeben", "due_on": soon, "alert": "360"}).json()["id"]
    assert c.post("/api/events", json={"title": "x", "starts_on": soon, "alert": "soon"}).status_code == 422
    text = read(c, link(c, ids["Hanna"], ids["Hanna"], alerts=False)["url"])  # the link's own alerts off: only the entries' own ring
    assert rfc5545_problems(text) == []
    assert rings(text) == {"Arzt": "-PT15M", "Elternabend": "-PT1440M", "Ausflug": "PT480M", "Zu tun: Formular abgeben": "-PT360M"}
    c.put(f"/api/tasks/{task}", json={"title": "Formular abgeben", "due_on": soon, "alert": None})
    assert "Zu tun: Formular abgeben" not in rings(read(c, link(c, ids["Hanna"], ids["Hanna"], alerts=False)["url"]))
    assert feeds.trigger(None, True, True) == "-PT1H" and feeds.trigger(None, False, True) == "-PT6H" and feeds.trigger("0", True, False) == "PT0M"


def test_bin_days_go_to_the_people_who_put_them_out_with_one_alert_for_all(family):
    c, ids, folder = family
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    c.post("/api/waste/pickups", json={"rows": [{"day": tomorrow, "bin": "bio"}, {"day": tomorrow, "bin": "paper"}]})
    s = c.get("/api/waste").json()["settings"]
    s["person_ids"], s["alert"] = [ids["Lena"], ids["Hanna"]], "240"  # 20:00 the evening before
    saved = c.put("/api/settings/waste?language=de", json=s).json()
    assert saved["person_ids"] == sorted([ids["Hanna"], ids["Lena"]]) and saved["person_id"] is None
    hanna = rings(read(c, link(c, ids["Hanna"], ids["Hanna"])["url"]))
    assert [w for t, w in hanna.items() if t.startswith("Müllabfuhr")] == ["-PT240M"]  # one entry for the day, both bins
    assert not any(t.startswith("Müllabfuhr") for t in titles(read(c, link(c, ids["Omar"], ids["Hanna"])["url"])))
    # The reminder task is for both of them, as the calendar keeps several people.
    conn = db.connect(folder / "household.db")
    assert conn.execute("SELECT person_id, for_ids FROM tasks WHERE title LIKE '% raus (Abholung%'").fetchone()[:] == (None, f",{min(ids['Hanna'], ids['Lena'])},{max(ids['Hanna'], ids['Lena'])},")
    # Nobody chosen: every feed has the bin days again, ringing as the link says.
    s["person_ids"], s["alert"] = [], None
    c.put("/api/settings/waste?language=de", json=s)
    assert [w for t, w in rings(read(c, link(c, ids["Omar"], ids["Hanna"])["url"])).items() if t.startswith("Müllabfuhr")] == ["-PT6H"]
    # An older page's single person still works; someone unknown doesn't.
    assert c.put("/api/settings/waste", json=s | {"person_id": ids["Omar"]}).json()["person_ids"] == [ids["Omar"]]
    assert c.put("/api/settings/waste", json=s | {"person_ids": [999]}).status_code == 404
    assert c.put("/api/settings/waste", json=s | {"alert": "soon"}).status_code == 422


def test_a_child_makes_their_own_link_holding_only_what_they_may_see(family):
    c, ids, _ = family
    hanna, mia = TestClient(c.app, base_url="http://192.168.1.20:8080"), TestClient(c.app, base_url="http://192.168.1.20:8080")
    hanna.post("/api/session", json={"person_id": ids["Hanna"]})
    link(hanna, ids["Hanna"], ids["Hanna"])
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    hanna.post("/api/device/trust", json={"by": ids["Hanna"]})
    mia.cookies.update({k: v for k, v in hanna.cookies.items() if k == "yusri_device"})  # the same trusted tablet
    assert mia.post("/api/session", json={"person_id": ids["Mia"]}).status_code == 200
    own = link(mia, ids["Mia"], ids["Mia"])
    assert [f["person_id"] for f in mia.get("/api/feeds").json()] == [ids["Mia"]]  # never another person's link
    assert mia.post("/api/feeds", json={"person_id": ids["Hanna"], "by": ids["Hanna"]}).status_code == 403
    assert titles(read(mia, own["url"])) == ["Familienfest", "Schwimmen", "Turnen Mia"]
    hanna.put(f"/api/people/{ids['Mia']}/may", json={"by": ids["Hanna"], "may": {"calendar": "hidden"}})
    assert titles(read(mia, own["url"])) == []  # a hidden Calendar empties the link too
    assert mia.get("/api/feeds").status_code == 403


# Migration 68: the link is kept as its hash, like sessions, PIN devices and trusted devices. A backup is a plain copy
# of the whole database, so a stored plaintext link was a working, never-expiring calendar for every person in the
# house. These five prove what the change rests on.


def feed_rows(path):
    with sqlite3.connect(path) as raw:
        raw.row_factory = sqlite3.Row
        return [dict(r) for r in raw.execute("SELECT * FROM calendar_feeds")]


def test_a_link_made_before_the_migration_still_works_after_it(tmp_path):
    """The claim the whole fix rests on: hashing changes only how the token is stored, so a link already sitting in
    somebody's phone keeps working and nothing is reissued."""
    path = tmp_path / "household.db"
    db.create(path)  # the newest structure, then wound back to the day before 68 with the old table
    old = sqlite3.connect(path)
    old.executescript("""
      DROP TABLE calendar_feeds;
      CREATE TABLE calendar_feeds (
        id INTEGER PRIMARY KEY, person_id INTEGER NOT NULL REFERENCES people(id), token TEXT NOT NULL UNIQUE,
        bins INTEGER NOT NULL DEFAULT 1, plans INTEGER NOT NULL DEFAULT 1, alerts INTEGER NOT NULL DEFAULT 1,
        created_by INTEGER REFERENCES people(id), created_at TEXT NOT NULL, last_used_at TEXT, revoked_at TEXT);
      PRAGMA user_version = 67;""")
    old.execute("INSERT INTO people (name, nickname, language, role, created_at) VALUES ('Hanna', 'Hanna', 'de', 'admin', '2026-01-01T00:00:00+00:00')")
    phone_token = "a-link-already-on-a-phone"
    old.execute("INSERT INTO calendar_feeds (person_id, token, created_at) VALUES (1, ?, '2026-01-01T00:00:00+00:00')", (phone_token,))
    old.commit()
    old.close()

    db.create(path)  # migration 68 runs here
    rows = feed_rows(path)
    assert len(rows) == 1 and "token" not in rows[0]
    assert rows[0]["token_hash"] == pin._token_hash(phone_token)
    live = b"".join(f.read_bytes() for f in tmp_path.glob("household.db*"))  # the write-ahead log counts too
    assert phone_token.encode() not in live  # gone from the files themselves, not only from the table

    c = TestClient(create_app(tmp_path, FakeReader()), base_url="http://192.168.1.20:8080")
    r = c.get(f"/cal/{phone_token}.ics")
    assert r.status_code == 200, r.text  # the phone's own link, untouched, still reads
    assert r.headers["content-type"].startswith("text/calendar")
    assert c.get("/cal/a-link-already-on-a-phone-but-wrong.ics").status_code == 404


def test_no_plaintext_link_survives_in_the_database_or_a_backup(family):
    """The point of the change, proved on the raw bytes: not in the table, not in an index, not in a backup file."""
    c, ids, tmp_path = family
    made = link(c, ids["Hanna"], ids["Hanna"])
    token = made["url"].rsplit("/cal/", 1)[1].removesuffix(".ics")
    assert read(c, made["url"])  # it works, so this is a live link and not a dead string

    path = tmp_path / "household.db"
    with sqlite3.connect(path) as raw:
        assert [r[0] for r in raw.execute("SELECT name FROM pragma_table_info('calendar_feeds')") if r[0] == "token"] == []
        assert raw.execute("SELECT count(*) FROM pragma_index_list('calendar_feeds') i "
                           "JOIN pragma_index_info(i.name) c WHERE c.name = 'token'").fetchone()[0] == 0
    target = tmp_path / "copy.db"
    db.backup(path, target)
    assert token.encode() not in target.read_bytes()
    assert pin._token_hash(token).encode() in target.read_bytes()  # the check can see the token when it is there
    for extra in (path, path.with_name(path.name + "-wal")):
        if extra.exists():
            assert token.encode() not in extra.read_bytes(), extra.name


def test_a_backup_made_after_the_migration_restores_a_working_calendar(family, tmp_path):
    """Hashing's advantage over simply stripping the tokens out of backups: the restored home still has the calendars."""
    c, ids, source = family
    made = link(c, ids["Hanna"], ids["Hanna"])
    token = made["url"].rsplit("/cal/", 1)[1].removesuffix(".ics")
    before = read(c, made["url"])

    home = tmp_path / "restored"
    home.mkdir()
    db.backup(source / "household.db", home / "household.db")
    restored = TestClient(create_app(home, FakeReader()), base_url="http://192.168.1.20:8080")
    r = restored.get(f"/cal/{token}.ics")
    assert r.status_code == 200, r.text
    assert titles(r.text) == titles(before)


def test_a_childs_feed_still_shows_only_what_a_parent_allowed(family):
    """pin.reaches is what keeps a child's link narrow; the hashed look-up must not lose it."""
    c, ids, _ = family
    made = link(c, ids["Mia"], ids["Hanna"])
    assert "Turnen Mia" in read(c, made["url"])
    assert c.put(f"/api/people/{ids['Mia']}/may", json={"by": ids["Hanna"], "may": {"calendar": "hidden"}}).status_code == 200
    assert "Turnen Mia" not in read(c, made["url"])  # the parent closed her Calendar, so the link holds nothing of it


def test_an_admin_issues_a_fresh_link_and_the_old_one_stops(family):
    """Because the server cannot show a link again, somebody who needs one for a second phone, or lost theirs, gets a
    new one. The old link must die the moment the new one is made."""
    c, ids, _ = family
    made = link(c, ids["Hanna"], ids["Hanna"])
    again = c.post(f"/api/feeds/{made['id']}/renew?by={ids['Hanna']}")
    assert again.status_code == 200, again.text
    fresh = again.json()
    assert fresh["id"] == made["id"] and fresh["url"] != made["url"] and "<svg" in fresh["qr"] or fresh["qr"].startswith("<?xml")
    assert read(c, fresh["url"])  # the new link reads
    assert c.get(made["url"].replace("http://192.168.1.20:8080", "")).status_code == 404  # the old one is dead
    assert fresh["bins"] == made["bins"] and fresh["plans"] == made["plans"]  # the person's choices are kept
    assert c.post(f"/api/feeds/{made['id']}/renew?by={ids['Lena']}").json()["detail"] == "admin_only"


def test_the_migration_leaves_the_database_clean_whatever_the_safety_copy_holds(tmp_path):
    """What must be true: after the migration no live database file holds a plain link. That is asserted.

    What is only recorded: `db.create` saves a copy of the database before it migrates, and that copy is from before
    68, so today it still holds the plain links; it goes into data/backups and rotation never removes it. That is
    reported below, not required. If the copy is ever deleted or scrubbed - Hadi's call, not the code's - this test
    must keep passing, because fewer plaintext copies is the direction this change goes in. Never turn the report
    back into an assertion that the leak exists."""
    path = tmp_path / "household.db"
    db.create(path)
    old = sqlite3.connect(path)
    old.executescript("""
      DROP TABLE calendar_feeds;
      CREATE TABLE calendar_feeds (
        id INTEGER PRIMARY KEY, person_id INTEGER NOT NULL REFERENCES people(id), token TEXT NOT NULL UNIQUE,
        bins INTEGER NOT NULL DEFAULT 1, plans INTEGER NOT NULL DEFAULT 1, alerts INTEGER NOT NULL DEFAULT 1,
        created_by INTEGER REFERENCES people(id), created_at TEXT NOT NULL, last_used_at TEXT, revoked_at TEXT);
      PRAGMA user_version = 67;""")
    old.execute("INSERT INTO people (name, nickname, language, role, created_at) VALUES ('Hanna', 'Hanna', 'de', 'admin', '2026-01-01T00:00:00+00:00')")
    old.execute("INSERT INTO calendar_feeds (person_id, token, created_at) VALUES (1, 'plain-link-abc', '2026-01-01T00:00:00+00:00')")
    old.commit()
    old.close()
    saved = db.create(path)
    assert b"plain-link-abc" not in b"".join(f.read_bytes() for f in tmp_path.glob("household.db*"))  # the claim

    # The safety copy, reported either way. `still_holds_them` is where this stands today; a False here means the
    # copy no longer carries the old links, which is better and not a failure.
    still_holds_them = saved is not None and saved.exists() and b"plain-link-abc" in saved.read_bytes()
    print(f"pre-migration safety copy: {'still holds the old links' if still_holds_them else 'holds none'}")


def test_a_calendar_link_calls_the_bin_days_what_the_bin_page_calls_them():
    """The link's switch says the word (`feed_bins`), so the entry in the phone's calendar says the same one, in every language."""
    page = pathlib.Path(__file__).parent.parent / "household/web/i18n"
    word = {"en": "Bin", "de": "Müllabfuhr", "fr": "poubelles", "es": "contenedores", "ar": "الحاويات"}
    for lang, one in word.items():
        text = (page / f"{lang}.js").read_text(encoding="utf-8")
        assert one.casefold() in " ".join(re.findall(r'\b(?:feed_bins|waste):\s*"([^"]*)"', text)).casefold(), lang
        assert one in feeds.WORDS[lang]["bins"], lang
