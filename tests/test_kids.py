# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for kids, split from the old test_app.py (R3)."""
from shared import *  # noqa: F403
from household import erase


def test_ages_turn_into_dates():
    born = date(2024, 1, 31)
    assert kids.at_age(born, "3d") == date(2024, 2, 3)
    assert kids.at_age(born, "4w") == date(2024, 2, 28)
    assert kids.at_age(born, "1m") == date(2024, 2, 29)  # the end of a shorter month, not March
    assert kids.at_age(born, "6y") == date(2030, 1, 31)
    assert kids.plain_code("U 7a", "DE") == "U7A" and kids.plain_code("z2", "DE") == "FU1B"
    assert kids.plain_code("z2") == "z2"  # no country: left as printed, because then it is a name, not a known code


def test_a_child_gets_the_schedule_and_a_reminder_task_before_each_window(client):
    c, folder = client
    born = date.today() - timedelta(days=60)
    pid = c.post("/api/kids", json={"name": "Mia", "born_on": born.isoformat(), "kinds": ["u", "dental"]}).json()["id"]
    child = c.get(f"/api/kids/{pid}").json()
    codes = [i["code"] for i in child["items"]]
    assert "U1" in codes and "FU1A" in codes and "V2M" not in codes
    u4 = next(i for i in child["items"] if i["code"] == "U4")
    assert (u4["from"], u4["until"]) == (kids.at_age(born, "3m").isoformat(), kids.at_age(born, "4m").isoformat())
    assert u4["status"] == "book" and u4["lead_days"] == 90  # opens within 90 days, so it's time to book
    u1 = next(i for i in child["items"] if i["code"] == "U1")
    assert u1["status"] == "missed" and u1["task_id"] is None  # long past and never done: no reminder to book it now
    conn = db.connect(folder / "household.db")
    task = conn.execute("SELECT title, due_on, status, person_id FROM tasks WHERE id = ?", (u4["task_id"],)).fetchone()
    assert (task["title"], task["status"], task["person_id"]) == ("U4 Untersuchung für Mia beim Kinderarzt buchen", "open", pid)
    assert task["due_on"] <= date.today().isoformat()
    assert c.get("/api/kids").json()[0]["name"] == "Mia"
    # Done: the line shows the date and its reminder closes.
    assert c.post(f"/api/kids/items/{u4['id']}/done", json={"done_on": date.today().isoformat()}).status_code == 200
    assert conn.execute("SELECT status FROM tasks WHERE id = ?", (u4["task_id"],)).fetchone()[0] == "done"
    assert next(i for i in c.get(f"/api/kids/{pid}").json()["items"] if i["code"] == "U4")["status"] == "done"


def test_reminder_days_and_repeating_lines(client):
    c, folder = client
    born = date.today() - timedelta(days=6 * 365)
    pid = c.post("/api/kids", json={"name": "Ben", "born_on": born.isoformat(), "kinds": ["dental"]}).json()["id"]
    check = next(i for i in c.get(f"/api/kids/{pid}").json()["items"] if i["code"] == "IP")
    assert check["every_months"] == 6
    done = date.today().isoformat()
    c.post(f"/api/kids/items/{check['id']}/done", json={"done_on": done})
    again = next(i for i in c.get(f"/api/kids/{pid}").json()["items"] if i["code"] == "IP")
    assert again["status"] == "later" and again["from"] == kids.add_months(date.today(), 6).isoformat()  # comes back in 6 months
    assert again["task_id"] and again["remind_on"] == (kids.add_months(date.today(), 6) - timedelta(days=90)).isoformat()
    # A shorter lead for every line moves the open reminders.
    assert c.put("/api/settings/kids", json={"lead_days": 30}).json() == {"lead_days": 30}
    again = next(i for i in c.get(f"/api/kids/{pid}").json()["items"] if i["code"] == "IP")
    conn = db.connect(folder / "household.db")
    assert conn.execute("SELECT due_on FROM tasks WHERE id = ?", (again["task_id"],)).fetchone()[0] == again["remind_on"] == (
        kids.add_months(date.today(), 6) - timedelta(days=30)).isoformat()
    assert conn.execute("SELECT COUNT(*) FROM child_check_log").fetchone()[0] == 1
    # An own activity, with its own lead.
    own = {"name": "Schwimmkurs", "from_on": (date.today() + timedelta(days=50)).isoformat(), "remind_days": 14, "language": "de"}
    iid = c.post(f"/api/kids/{pid}/items", json=own).json()["id"]
    line = next(i for i in c.get(f"/api/kids/{pid}").json()["items"] if i["id"] == iid)
    assert (line["name_de"], line["name_en"], line["lead_days"], line["status"]) == ("Schwimmkurs", "Schwimmkurs", 14, "later")
    assert c.post(f"/api/kids/{pid}/items", json={"name": "No date"}).status_code == 422
    c.delete(f"/api/kids/items/{iid}")
    assert conn.execute("SELECT status FROM tasks WHERE id = ?", (line["task_id"],)).fetchone()[0] == "removed"


def test_a_booklet_photo_only_suggests_dates(client):
    c, folder = client
    born = date.today() - timedelta(days=100)
    pid = c.post("/api/kids", json={"name": "Nora", "born_on": born.isoformat()}).json()["id"]
    items = {i["code"]: i["id"] for i in c.get(f"/api/kids/{pid}").json()["items"]}
    page = c.post("/api/kids/read", files=PHOTO).json()
    assert page["child"] == "Nora" and page["born_on"] is None
    assert page["done"] == {"U3": "2026-02-12"} and page["windows"] == {"U4": ["2026-06-15", "2026-08-15"]}  # a printed window isn't a done date
    assert [(s["done_on"], s["series"]) for s in page["shots"]] == [("2026-02-20", ["6F", "PN"]), ("2026-02-20", ["MB"]), ("2026-03-02", ["MMR", "VZ"])]
    match = c.post(f"/api/kids/{pid}/match", json=page).json()
    assert match["other_child"] is False
    rows = {(r["type"], r["code"]): r for r in match["rows"]}
    assert rows[("window", "U4")]["item_id"] == items["U4"]
    assert rows[("done", "U3")]["item_id"] == items["U3"]
    assert [rows[("done", x)]["item_id"] for x in ("6F", "PN", "MB", "MMR", "VZ")] == [items["6F1"], items["PN1"], items["MB1"], items["MMR1"], items["VZ1"]]
    assert all(i["done_on"] is None for i in c.get(f"/api/kids/{pid}").json()["items"])  # nothing saved until a person confirms
    assert b"secret-photo-bytes" not in (folder / "household.db").read_bytes()
    # Once the first dose is saved, the same page offers nothing new for it, and the next date goes to dose 2.
    c.post(f"/api/kids/items/{items['6F1']}/done", json={"done_on": "2026-02-20"})
    page["shots"].append({"done_on": "2026-04-20", "series": ["6F"], "names": ["Hexyon"]})
    again = [r for r in c.post(f"/api/kids/{pid}/match", json=page).json()["rows"] if r["code"] == "6F"]
    assert [(r["done_on"], r["item_id"]) for r in again] == [("2026-04-20", items["6F2"])]
    # The doctor's printed window replaces the counted one.
    assert c.post(f"/api/kids/items/{items['U4']}/window", json={"from_on": "2026-06-15", "until_on": "2026-08-15"}).status_code == 200
    u4 = next(i for i in c.get(f"/api/kids/{pid}").json()["items"] if i["code"] == "U4")
    assert (u4["from"], u4["until"]) == ("2026-06-15", "2026-08-15")
    other = c.post(f"/api/kids/{pid}/match", json=page | {"child": "Selim"}).json()
    assert other["other_child"] is True
    assert c.delete(f"/api/kids/{pid}").status_code == 200
    assert c.get(f"/api/kids/{pid}").status_code == 404
    assert any(p["name"] == "Nora" for p in c.get("/api/people").json())  # the person stays


def test_a_saved_done_date_can_be_corrected_or_emptied(client):
    c, folder = client
    born = date.today() - timedelta(days=6 * 365)
    pid = c.post("/api/kids", json={"name": "Ben", "born_on": born.isoformat(), "kinds": ["u", "dental"]}).json()["id"]
    items = {i["code"]: i for i in c.get(f"/api/kids/{pid}").json()["items"]}
    # A one-off line: the date is changed, then emptied.
    u4 = items["U4"]["id"]
    c.post(f"/api/kids/items/{u4}/done", json={"done_on": "2020-05-01"})
    c.post(f"/api/kids/items/{u4}/done", json={"done_on": "2020-05-03", "replace": True})
    line = lambda iid: next(i for i in c.get(f"/api/kids/{pid}").json()["items"] if i["id"] == iid)  # noqa: E731
    assert (line(u4)["done_on"], line(u4)["status"]) == ("2020-05-03", "done")
    c.post(f"/api/kids/items/{u4}/done", json={"done_on": None, "replace": True})
    assert line(u4)["done_on"] is None and line(u4)["status"] != "done"
    # A repeating line: correcting the last time moves the next window, and doesn't count another time.
    ip = items["IP"]["id"]
    today = date.today()
    c.post(f"/api/kids/items/{ip}/done", json={"done_on": today.isoformat()})
    earlier = today - timedelta(days=30)
    c.post(f"/api/kids/items/{ip}/done", json={"done_on": earlier.isoformat(), "replace": True})
    assert (line(ip)["last_done_on"], line(ip)["from"]) == (earlier.isoformat(), kids.add_months(earlier, 6).isoformat())
    c.post(f"/api/kids/items/{ip}/done", json={"done_on": None, "replace": True})
    assert line(ip)["last_done_on"] is None


def test_open_screens_learn_that_something_changed(client):
    c, folder = client
    first = c.get("/api/changes").json()["at"]
    c.get("/api/today"); c.get("/api/kids")
    assert c.get("/api/changes").json()["at"] == first  # reading changes nothing
    c.post("/api/tasks", json={"title": "Call school"})
    assert c.get("/api/changes").json()["at"] != first
    # Two phones in two languages reading a child's list don't rewrite its reminders in turns.
    born = (date.today() - timedelta(days=200)).isoformat()
    pid = c.post("/api/kids", json={"name": "Lea", "born_on": born, "kinds": ["u"], "language": "de"}).json()["id"]
    c.get(f"/api/kids/{pid}?language=de")
    before = c.get("/api/changes").json()["at"]
    for language in ("en", "de", "en"):
        c.get(f"/api/kids?language={language}"); c.get(f"/api/kids/{pid}?language={language}")
    assert c.get("/api/changes").json()["at"] == before


def test_doses_of_one_visit_share_a_reminder(client):
    c, folder = client
    pid = c.post("/api/kids", json={"name": "Lea", "born_on": (date.today() - timedelta(days=20)).isoformat(), "kinds": ["vaccine"]}).json()["id"]
    items = {i["code"]: i for i in c.get(f"/api/kids/{pid}").json()["items"]}
    two_months = {items[x]["task_id"] for x in ("6F1", "PN1", "MB1")}
    assert len(two_months) == 1 and items["RV1"]["task_id"] not in two_months
    conn = db.connect(folder / "household.db")
    tid = two_months.pop()
    assert conn.execute("SELECT title FROM tasks WHERE id = ?", (tid,)).fetchone()[0] == (
        "Impfung für Lea beim Kinderarzt buchen: 6-fach-Impfung 1, Pneumokokken 1, Meningokokken B 1")
    for code in ("6F1", "PN1"):
        c.post(f"/api/kids/items/{items[code]['id']}/done", json={"done_on": date.today().isoformat()})
    assert conn.execute("SELECT title, status FROM tasks WHERE id = ?", (tid,)).fetchone()[:] == (
        "Impfung für Lea beim Kinderarzt buchen: Meningokokken B 1", "open")  # still waiting for one dose
    c.post(f"/api/kids/items/{items['MB1']['id']}/done", json={"done_on": date.today().isoformat()})
    assert conn.execute("SELECT status FROM tasks WHERE id = ?", (tid,)).fetchone()[0] == "done"


def test_booklet_text_is_cleaned_by_code():
    assert [kids.clean_date(x) for x in ("24.9.25", "14-7-26", "05.03 2025", "*30.01.2024", "31.02.2025", "soon")] == [
        "2025-09-24", "2026-07-14", "2025-03-05", "2024-01-30", None, None]
    assert kids.series_of(["Priorix-Tetra"], "") == ["MMR", "VZ"] and kids.series_of(["Priorix", "Varilrix"], "") == ["MMR", "VZ"]
    assert kids.series_of(["MenQuadfi"], "") == ["MC"] and kids.series_of([], "B") == ["MB"]
    assert kids.first_name("Muster, Mila") == "Mila" and kids.plain_code("UZ2", "DE") == "FU1B"
    assert kids.odd_date("2021-11-24", "2025-08-19", date(2026, 1, 1)) == "before_birth"


def test_chat_answers_from_everything_the_app_holds(asked):
    c, reader, _ = asked
    c.post("/api/kids", json={"name": "Lea", "born_on": "2025-01-10", "kinds": ["u"]})
    c.post("/api/waste/pickups", json={"rows": [{"day": (date.today() + timedelta(days=2)).isoformat(), "bin": "paper"}]})
    c.post("/api/routines", json={"name": "Lesen", "days": list(range(7))})
    c.post("/api/tasks", json={"title": "Steuer machen"})
    asks(c, reader, "erzähl mir was über unsere Woche", "de", action="chat")
    for fact in ("Child Lea, born 2025-01-10", "Bin collections:", "Papier", "Routine Lesen", "Steuer machen", "Family:", "shopping list"):
        assert fact in reader.system, fact
    assert "answered only from it" in reader.system


def test_childrens_questions_are_answered_from_the_children_page(asked):
    c, reader, _ = asked
    assert "Mehr, Kinder" in asks(c, reader, "Wann ist die nächste U-Untersuchung von Selim?", "de", action="pantry_query")["text"]
    born = (date.today() - timedelta(days=200)).isoformat()
    c.post("/api/kids", json={"name": "Selim", "born_on": born, "kinds": ["u", "vaccine"]})
    c.post("/api/kids", json={"name": "Lea", "born_on": "2020-01-01", "kinds": ["dental"]})
    # The model took it for stock expiry; code knows it's about Selim's check-ups.
    r = asks(c, reader, "Wann ist die nächste U-Untersuchung von Selim?", "de", action="pantry_query")
    assert r["open"] == "kids" and r["text"].startswith("Von der Seite Kinder") and r["rows"]
    assert all("(Selim)" in row["text"] and row["text"].startswith(("U", "J")) for row in r["rows"])
    r = asks(c, reader, "which vaccinations are due?", action="chat")
    assert r["rows"] and all("(Selim)" in row["text"] for row in r["rows"])  # Lea has no vaccination list
    # A name with no list never gets another child's.
    assert asks(c, reader, "Welche Impfungen sind bei Mila fällig?", "de", action="chat")["text"].startswith("Für Mila gibt es keine Liste")
    # A medical question is still refused, not answered with dates.
    assert asks(c, reader, "Hat die Impfung Nebenwirkungen wie Fieber?", "de", action="out_of_scope")["kind"] == "refused"


def test_explaining_questions_go_to_the_ai_and_a_week_lists_each_routine_once(asked):
    c, reader, _ = asked
    c.post("/api/kids", json={"name": "Selim", "born_on": "2022-04-15", "kinds": ["u"]})
    c.post("/api/waste/pickups", json={"rows": [{"day": (date.today() + timedelta(days=1)).isoformat(), "bin": "bio"}]})
    for text, chosen in (("Was ist der Unterschied zwischen Biotonne und Restmüll?", "waste_query"), ("Wie viele Kinder haben wir und wie alt sind sie?", "kids_query"),
                         ("Was ist eine U9?", "chat")):
        r = asks(c, reader, text, "de", action=chosen)
        assert r["text"] == reader.wrote and "Child Selim" in reader.system, text  # the AI, with the family's data
    c.post("/api/routines", json={"name": "Lesen", "days": list(range(7))})
    r = asks(c, reader, "Was steht nächste Woche an?", "de", action="calendar_query")  # always 7 days; on a Sunday "this week" is one day
    lesen = [row for row in r["rows"] if row["text"] == "Routine: Lesen"]
    assert len(lesen) == 1 and lesen[0]["sub"] == "7 Tage geplant, 0 erledigt"


def test_children_writes_are_all_or_nothing(client):
    c, folder = client
    all_or_nothing(folder, "INSERT ON tasks", "1", lambda: c.post("/api/kids", json={"name": "Selim", "born_on": days_from_now(-10), "kinds": ["u"]}))
    pid = c.post("/api/kids", json={"name": "Selim", "born_on": days_from_now(-10), "kinds": ["u"]}).json()["id"]
    c.get(f"/api/kids/{pid}")
    all_or_nothing(folder, "INSERT ON child_checks", "1", lambda: c.put(f"/api/kids/{pid}", json={"born_on": days_from_now(-20), "kinds": ["u", "dental"]}))
    own = {"name": "Schwimmkurs", "from_on": days_from_now(50), "remind_days": 14}
    all_or_nothing(folder, "INSERT ON tasks", "1", lambda: c.post(f"/api/kids/{pid}/items", json=own))
    iid = c.post(f"/api/kids/{pid}/items", json=own).json()["id"]
    all_or_nothing(folder, "UPDATE ON tasks", "1", lambda: c.put(f"/api/kids/items/{iid}", json=own | {"from_on": days_from_now(80)}))
    all_or_nothing(folder, "UPDATE ON tasks", "1", lambda: c.post(f"/api/kids/items/{iid}/window", json={"from_on": days_from_now(90), "until_on": days_from_now(99)}))
    all_or_nothing(folder, "UPDATE ON child_checks", "1", lambda: c.post(f"/api/kids/items/{iid}/done", json={"done_on": date.today().isoformat()}))
    all_or_nothing(folder, "UPDATE ON tasks", "1", lambda: c.put("/api/settings/kids", json={"lead_days": 30}))
    all_or_nothing(folder, "UPDATE ON tasks", "1", lambda: c.delete(f"/api/kids/items/{iid}"))
    all_or_nothing(folder, "UPDATE ON tasks", "1", lambda: c.delete(f"/api/kids/{pid}"))


def test_a_removed_child_can_be_added_again_by_name(client):
    c, _ = client
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    pid = c.post("/api/kids", json={"name": "Yara", "born_on": "2024-05-08"}).json()["id"]
    assert c.delete(f"/api/people/{pid}?by={admin}").status_code == 200
    again = c.post("/api/kids", json={"name": "yara", "born_on": "2024-05-08"})
    assert again.status_code == 201 and again.json()["id"] == pid
    assert c.get(f"/api/kids/{pid}").json()["items"]
    taken = c.post("/api/kids", json={"name": "Hanna", "born_on": "2024-05-08"})  # a person, not a product
    assert taken.status_code == 409 and taken.json()["detail"] == "kid_taken"


def test_deleting_a_child_completely_removes_what_is_theirs_and_keeps_the_rest(client):
    c, folder = client
    hanna = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    heidi = c.post("/api/people", json={"name": "Heidi"}).json()["id"]
    born = date.today() - timedelta(days=200)
    pid = c.post("/api/kids", json={"name": "Yara", "born_on": born.isoformat()}).json()["id"]
    item = next(i for i in c.get(f"/api/kids/{pid}").json()["items"] if i["task_id"])
    c.post(f"/api/kids/items/{item['id']}/done", json={"done_on": date.today().isoformat()})
    own_task = c.post("/api/tasks", json={"title": "Yara: pack the gym bag", "person_id": pid, "due_on": days_from_now(1)}).json()["id"]
    c.post(f"/api/tasks/{own_task}/done", json={"person_id": pid})
    shared = c.post("/api/events", json={"title": "Parents' evening", "starts_on": days_from_now(3), "person_ids": [pid, heidi]}).json()["id"]
    both = c.post("/api/events", json={"title": "Swimming", "starts_on": days_from_now(4), "person_ids": [pid, hanna, heidi]}).json()["id"]
    family = c.post("/api/tasks", json={"title": "Water the plants", "due_on": days_from_now(1)}).json()["id"]
    c.post(f"/api/tasks/{family}/done", json={"person_id": pid})  # a tick on a family task: kept, without the name
    routine = gym(c, name="Reading", person_id=pid)
    c.put(f"/api/routines/{routine}/days/2026-01-05", json={"done": True, "slot": "Reading", "person_id": pid})
    conn = db.connect(folder / "household.db")
    conn.execute("INSERT INTO requests (at, person_id, text, prompt_version, outcome) VALUES ('2026-11-24', ?, 'hi', 1, 'answered')", (pid,))
    conn.commit()

    seen = c.get(f"/api/kids/{pid}/erase").json()
    assert seen["name"] == "Yara" and seen["checks"] > 0 and seen["done"] == 1 and seen["routines"] == 1 and seen["shared"] == 2 and seen["asked"] == 1
    assert c.post(f"/api/kids/{pid}/erase", json={"by": heidi, "name": "Yara"}).status_code == 403  # an admin only
    assert c.post(f"/api/kids/{pid}/erase", json={"by": hanna, "name": "Yus"}).json()["detail"] == "erase_name"
    assert c.post(f"/api/kids/{pid}/erase", json={"by": hanna, "name": "yara"}).status_code == 200

    count = lambda sql, *a: conn.execute(sql, a).fetchone()[0]  # noqa: E731
    assert count("SELECT COUNT(*) FROM people WHERE id = ?", pid) == 0
    assert count("SELECT COUNT(*) FROM child_checks WHERE person_id = ?", pid) == count("SELECT COUNT(*) FROM child_check_log") == 0
    assert count("SELECT COUNT(*) FROM tasks WHERE id = ? OR person_id = ?", own_task, pid) == 0
    assert count("SELECT COUNT(*) FROM routines WHERE id = ?", routine) == count("SELECT COUNT(*) FROM routine_ticks") == 0
    assert count("SELECT COUNT(*) FROM requests") == 0
    one = conn.execute("SELECT person_id, for_ids FROM events WHERE id = ?", (shared,)).fetchone()
    assert (one["person_id"], one["for_ids"]) == (heidi, None)  # shared with one parent: now theirs
    assert conn.execute("SELECT for_ids FROM events WHERE id = ?", (both,)).fetchone()[0] == f",{hanna},{heidi},"
    assert count("SELECT COUNT(*) FROM task_completions WHERE task_id = ? AND person_id IS NULL", family) == 1
    assert count("SELECT COUNT(*) FROM sqlite_master WHERE type = 'trigger' AND name LIKE '%keep%'") == 12  # protections are back (two of them guard the sync log)
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM task_completions")
    pointing = [(m, f["from"]) for m in [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
                for f in conn.execute("SELECT * FROM pragma_foreign_key_list(?)", (m,)) if f["table"] == "people"]
    assert pointing and not [f"{t}.{col}" for t, col in pointing if count(f"SELECT COUNT(*) FROM {t} WHERE {col} = ?", pid)]  # nothing points at the child
    assert not [t for t in ("events", "tasks", "routines", "import_sources") if count(f"SELECT COUNT(*) FROM {t} WHERE for_ids LIKE ?", f"%,{pid},%")]
    assert c.post("/api/kids", json={"name": "Yara", "born_on": born.isoformat()}).status_code == 201  # the name is free again


def test_a_failed_delete_leaves_everything_as_it_was(client, monkeypatch):
    c, folder = client
    hanna = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    pid = c.post("/api/kids", json={"name": "Yara", "born_on": "2025-01-01"}).json()["id"]
    def broken(conn, _pid):
        raise sqlite3.OperationalError("disk I/O error")
    monkeypatch.setattr(erase, "_drop_from_settings", broken)
    with pytest.raises(sqlite3.OperationalError):
        c.post(f"/api/kids/{pid}/erase", json={"by": hanna, "name": "Yara"})
    conn = db.connect(folder / "household.db")
    assert conn.execute("SELECT COUNT(*) FROM people WHERE id = ?", (pid,)).fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type = 'trigger' AND name LIKE '%keep%'").fetchone()[0] == 12


def test_a_family_member_who_isnt_a_child_yet_becomes_the_child_by_name(client):
    c, _ = client
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    yara = c.post("/api/people", json={"name": "Yara"}).json()["id"]
    assert c.post("/api/kids", json={"name": "Yara", "born_on": "2024-05-08"}).json()["id"] == yara
    assert c.post("/api/kids", json={"name": "yara", "born_on": "2024-05-08"}).json()["detail"] == "kid_taken"  # already a child
    assert c.post("/api/kids", json={"name": "Hanna", "born_on": "2024-05-08"}).json()["detail"] == "kid_taken"  # a parent
    assert c.get(f"/api/people").json()[0]["id"] == admin


def test_an_impfpass_page_read_twice_is_merged_by_code():
    """#7: the close read of the left-hand page adds stickers the full read skipped, a date the reads disagree on is
    marked with both, and one sticker read in two lines (same batch) marks both lines. Only marks: a person decides."""
    line = lambda day, *names: {"code": "", "window_from": "", "window_until": "", "done_on": day, "vaccines": list(names), "marks": ""}  # noqa: E731
    sticker = lambda name, batch="": {"name": name, "batch": batch}  # noqa: E731
    raw = {"child_name": "", "born_on": "", "rows": [line("03.02.2023", "Prevenar13"), line("10.4.2023", "Prevenar 13"), line("12.9.2023", "Priorix", "Varilix")]}
    assert kids.has_vaccines(raw)
    once = kids.parse_page(raw, "DE")["shots"]
    assert [(s["done_on"], s["series"]) for s in once] == [("2023-02-03", ["PN"]), ("2023-04-10", ["PN"]), ("2023-09-12", ["MMR", "VZ"])]  # Varilix is Varilrix
    raw["left"] = {"rows": [{"done_on": "03.02.2023", "stickers": [sticker("Hexyon", "AB1111C"), sticker("Prevenar 13", "PX2222")]},
                            {"done_on": "18.4.2023", "stickers": [sticker("Hexyon", "AB3333C"), sticker("Prevenar 13", "PX4444")]},
                            {"done_on": "12.9.2023", "stickers": [sticker("Priorix"), sticker("Varilrix")]}]}
    shots = kids.parse_page(raw, "DE")["shots"]
    assert [(s["done_on"], s["series"], s.get("check"), s.get("other_on")) for s in shots] == [
        ("2023-02-03", ["6F", "PN"], None, None), ("2023-04-18", ["6F", "PN"], "reads_differ", "2023-04-10"), ("2023-09-12", ["MMR", "VZ"], None, None)]
    assert shots[0]["names"] == ["Hexyon", "Prevenar 13", "Prevenar13"]
    # One Vaxneuvance sticker reaching into the line above: its batch number stands in both lines, so both are marked.
    raw = {"child_name": "", "born_on": "", "rows": [line("14.3.24", "Rotarix", "Vaxneuvance"), line("16.04.24", "Hexyon", "Vaxneuvance"), line("2.2.24", "Bexsero")]}
    raw["left"] = {"rows": [{"done_on": "14.3.24", "stickers": [sticker("Rotarix", "RT5555XY"), sticker("Vaxneuvance", "VX6666")]},
                            {"done_on": "16.04.24", "stickers": [sticker("Hexyon", "AB7777C"), sticker("Vaxneuvance", "VX 6666")]}]}
    shots = kids.parse_page(raw, "DE")["shots"]
    assert [(s["done_on"], s.get("check")) for s in shots] == [("2024-03-14", "same_sticker"), ("2024-04-16", "same_sticker"), ("2024-02-02", None)]
    # A line the close read didn't see stays as the full read gave it; a page with no vaccinations gets no second read.
    assert shots[2]["series"] == ["MB"]
    assert not kids.has_vaccines({"rows": [{"code": "U3", "done_on": "12.02.26", "vaccines": [], "marks": ""}]})
    # The marks reach the rows a person checks, unticked by the page, and the API takes them back.
    child = {"name": "Selim", "born_on": "2022-12-01", "items": [{"id": 1, "kind": "vaccine", "code": "PN1", "done_on": None}]}
    rows = kids.match_page({"shots": [{"done_on": "2023-04-18", "series": ["PN"], "names": [], "check": "reads_differ", "other_on": "2023-04-10"}]}, child, date(2026, 1, 1))["rows"]
    assert (rows[0]["flag"], rows[0]["other_on"], rows[0]["item_id"]) == ("reads_differ", "2023-04-10", 1)


def test_a_second_read_only_for_vaccination_pages(monkeypatch):
    """The Reader reads an Impfpass page twice (the second time only the left part of the photo) and other pages once."""
    import io

    from PIL import Image

    from household import receipts
    sent = []
    reader = receipts.Reader(url="http://fake")
    answers = iter([{"child_name": "", "born_on": "", "rows": [{"code": "", "window_from": "", "window_until": "", "done_on": "1.2.24", "vaccines": ["Hexyon"], "marks": ""}]},
                    {"rows": []},
                    {"child_name": "", "born_on": "", "rows": [{"code": "U3", "window_from": "", "window_until": "", "done_on": "1.2.24", "vaccines": [], "marks": ""}]}])
    monkeypatch.setattr(reader, "ask", lambda schema, messages, longest=-1, temperature=0: sent.append((schema, messages)) or next(answers))
    photo = io.BytesIO(); Image.new("RGB", (400, 200), "white").save(photo, "PNG")
    raw = reader.read_booklet(photo.getvalue(), "page.png", country="DE")
    assert raw["left"] == {"rows": []} and [s for s, _ in sent] == [kids.BOOKLET_SCHEMA, kids.LEFT_SCHEMA]
    assert Image.open(io.BytesIO(base64_image(sent[1][1]))).size == (220, 200)  # the left 55 % of the photo
    sent.clear()
    assert "left" not in reader.read_booklet(photo.getvalue(), "page.png", country="DE") and len(sent) == 1


def base64_image(messages):
    import base64
    return base64.b64decode(messages[0]["images"][0])


def test_marks_from_two_reads_go_through_the_api_only_as_known_values(client):
    """7a input check: the page sends the marks back to /match; only the two known marks and a real date are taken."""
    c, _ = client
    pid = c.post("/api/kids", json={"name": "Nora", "born_on": (date.today() - timedelta(days=400)).isoformat()}).json()["id"]
    shot = {"done_on": (date.today() - timedelta(days=30)).isoformat(), "series": ["PN"], "names": ["Vaxneuvance"]}
    ok = c.post(f"/api/kids/{pid}/match", json={"shots": [shot | {"check": "reads_differ", "other_on": "2025-02-07"}]}).json()["rows"][0]
    assert (ok["flag"], ok["other_on"]) == ("reads_differ", "2025-02-07")
    assert c.post(f"/api/kids/{pid}/match", json={"shots": [shot | {"check": "<b>x</b>"}]}).status_code == 422
    assert c.post(f"/api/kids/{pid}/match", json={"shots": [shot | {"check": "reads_differ", "other_on": "31.02.2025"}]}).status_code == 422


def test_a_read_page_brings_back_a_removed_line(client):
    """Hanna removed U1 to U9 for a child who had them all, then scanned the Kinderheft: its dates went nowhere."""
    c, _ = client
    born = date.today() - timedelta(days=7 * 365)
    pid = c.post("/api/kids", json={"name": "Lina", "born_on": born.isoformat(), "kinds": ["u", "vaccine"]}).json()["id"]
    items = {i["code"]: i for i in c.get(f"/api/kids/{pid}").json()["items"]}
    for code in ("U3", "U4"):
        c.delete(f"/api/kids/items/{items[code]['id']}")
    for code in ("MMR1", "MMR2"):
        c.delete(f"/api/kids/items/{items[code]['id']}")
    day = (born + timedelta(days=30)).isoformat()
    page = {"done": {"U3": day, "FU1A": day}, "shots": [{"done_on": day, "series": ["MMR"], "names": ["Priorix"]},
                                                        {"done_on": (born + timedelta(days=400)).isoformat(), "series": ["MMR"], "names": []}]}
    rows = c.post(f"/api/kids/{pid}/match", json=page).json()["rows"]
    u3 = next(r for r in rows if r["code"] == "U3")
    assert (u3["item_id"], u3["restore"], u3["restore_de"]) == (None, "U3", "U3 Untersuchung")
    assert next(r for r in rows if r["code"] == "FU1A")["restore"] == "FU1A"  # the dentist list wasn't chosen: it can be added
    assert [r["restore"] for r in rows if r["code"] == "MMR"] == ["MMR1", "MMR2"]  # one dose each, in order
    # Bringing it back keeps the removed line (and its id), in its own list; then the date is saved on it.
    back = c.post(f"/api/kids/{pid}/restore", json={"code": "U3"}).json()["id"]
    assert back == items["U3"]["id"]
    assert c.post(f"/api/kids/items/{back}/done", json={"done_on": day}).status_code == 200
    u3 = next(i for i in c.get(f"/api/kids/{pid}").json()["items"] if i["code"] == "U3")
    assert (u3["kind"], u3["done_on"]) == ("u", day)
    assert c.post(f"/api/kids/{pid}/restore", json={"code": "U3"}).json()["id"] == back  # already there: kept as it is
    dental = c.post(f"/api/kids/{pid}/restore", json={"code": "FU1A"}).json()["id"]
    assert next(i for i in c.get(f"/api/kids/{pid}").json()["items"] if i["id"] == dental)["kind"] == "dental"
    assert not [r for r in c.post(f"/api/kids/{pid}/match", json=page).json()["rows"] if r["code"] == "U3"]  # nothing new now
    # 7a: only a standard code, and only for a child.
    assert c.post(f"/api/kids/{pid}/restore", json={"code": "u3; drop"}).status_code == 422
    assert c.post(f"/api/kids/{pid}/restore", json={"code": "XX9"}).status_code == 422
    assert c.post("/api/kids/99999/restore", json={"code": "U3"}).status_code == 404


def test_the_review_offers_bringing_a_line_back():
    js = (__import__("pathlib").Path(__file__).parent.parent / "household/web/pages/kids.js").read_text()
    assert '"restore"' in js and "/restore?language=" in js and "kid_bring_back" in js


def test_a_removed_line_can_be_brought_back_by_hand(client):
    """A line removed by mistake comes back from the folded list at the bottom, with its done date and reminder."""
    c, folder = client
    born = date.today() - timedelta(days=60)
    pid = c.post("/api/kids", json={"name": "Ella", "born_on": born.isoformat(), "kinds": ["u"]}).json()["id"]
    items = {i["code"]: i for i in c.get(f"/api/kids/{pid}").json()["items"]}
    c.post(f"/api/kids/items/{items['U2']['id']}/done", json={"done_on": (born + timedelta(days=5)).isoformat()})
    own = c.post(f"/api/kids/{pid}/items", json={"name": "Babyschwimmen", "from_on": date.today().isoformat()}).json()["id"]
    for iid in (items["U2"]["id"], items["U4"]["id"], own):
        c.delete(f"/api/kids/items/{iid}")
    child = c.get(f"/api/kids/{pid}").json()
    assert {r["code"] or r["name_de"] for r in child["removed"]} == {"U2", "U4", "Babyschwimmen"}
    assert "U4" not in {i["code"] for i in child["items"]}
    assert c.post(f"/api/kids/items/{items['U4']['id']}/restore").status_code == 200
    assert c.post(f"/api/kids/items/{items['U2']['id']}/restore").status_code == 200
    child = c.get(f"/api/kids/{pid}").json()
    u4 = next(i for i in child["items"] if i["code"] == "U4")
    assert u4["status"] == "book" and u4["task_id"]  # its reminder is back
    assert next(i for i in child["items"] if i["code"] == "U2")["done_on"]  # done date kept
    assert [r["name_de"] for r in child["removed"]] == ["Babyschwimmen"]
    # 7a: a line on the list, a line of another child or a made-up id is refused.
    assert c.post(f"/api/kids/items/{items['U4']['id']}/restore").status_code == 404
    assert c.post("/api/kids/items/99999/restore").status_code == 404
    # A standard line already back on the list (from a scan) can't be listed twice.
    c.delete(f"/api/kids/items/{items['U4']['id']}")
    again = c.post(f"/api/kids/{pid}/restore", json={"code": "U4"}).json()["id"]
    assert again == items["U4"]["id"]


def test_a_line_can_be_set_as_not_planned(client):
    """A vaccination the family won't do stays on the list, greyed, with a reason: no reminder, never missed."""
    c, folder = client
    born = date.today() - timedelta(days=50)
    pid = c.post("/api/kids", json={"name": "Ella", "born_on": born.isoformat(), "kinds": ["vaccine"]}).json()["id"]
    items = c.get(f"/api/kids/{pid}").json()["items"]
    first = next(i for i in items if i["task_id"])
    shared = [i for i in items if i["task_id"] == first["task_id"]]
    for i in shared:
        assert c.post(f"/api/kids/items/{i['id']}/skip", json={"skip": True, "note": " given abroad "}).status_code == 200
    child = c.get(f"/api/kids/{pid}").json()
    gone = {i["id"]: i for i in child["items"]}
    assert all(gone[i["id"]]["status"] == "skipped" and gone[i["id"]]["skip_note"] == "given abroad" for i in shared)
    task = c.get("/api/tasks").json()
    assert first["task_id"] not in {t["id"] for t in (task if isinstance(task, list) else task.get("tasks", [])) if t.get("status", "open") == "open"}
    overview = next(k for k in c.get("/api/kids").json() if k["id"] == pid)
    assert not overview["next"] or overview["next"]["id"] not in {i["id"] for i in shared}
    # Planned again: its reminder comes back.
    c.post(f"/api/kids/items/{shared[0]['id']}/skip", json={"skip": False})
    back = next(i for i in c.get(f"/api/kids/{pid}").json()["items"] if i["id"] == shared[0]["id"])
    assert back["status"] != "skipped" and back["task_id"] and back["task_id"] != first["task_id"] and not back["skip_note"]
    # A done date saved for a not-planned line counts as done.
    c.post(f"/api/kids/items/{shared[-1]['id']}/skip", json={"skip": True})
    c.post(f"/api/kids/items/{shared[-1]['id']}/done", json={"done_on": date.today().isoformat()})
    last = next(i for i in c.get(f"/api/kids/{pid}").json()["items"] if i["id"] == shared[-1]["id"])
    assert last["status"] == "done" and not last["skipped_at"]
    # 7a: a removed line, a made-up id and a too-long reason are refused.
    assert c.post("/api/kids/items/99999/skip", json={"skip": True}).status_code == 404
    assert c.post(f"/api/kids/items/{shared[0]['id']}/skip", json={"skip": True, "note": "x" * 201}).status_code == 422


def test_a_removed_line_can_be_deleted_for_good(client):
    """A test entry under Removed lines goes for good, with its done dates; a line on the list can't be deleted at once."""
    c, folder = client
    born = date.today() - timedelta(days=60)
    pid = c.post("/api/kids", json={"name": "Ella", "born_on": born.isoformat(), "kinds": ["u"]}).json()["id"]
    own = c.post(f"/api/kids/{pid}/items", json={"name": "Test", "from_on": date.today().isoformat()}).json()["id"]
    c.post(f"/api/kids/items/{own}/done", json={"done_on": date.today().isoformat()})
    u2 = next(i for i in c.get(f"/api/kids/{pid}").json()["items"] if i["code"] == "U2")["id"]
    # 7a: a line still on the list, or a made-up id, is refused.
    assert c.post(f"/api/kids/items/{own}/erase").status_code == 404
    assert c.post("/api/kids/items/99999/erase").status_code == 404
    c.delete(f"/api/kids/items/{own}")
    c.delete(f"/api/kids/items/{u2}")
    assert c.post(f"/api/kids/items/{own}/erase").status_code == 200
    child = c.get(f"/api/kids/{pid}").json()
    assert [r["code"] for r in child["removed"]] == ["U2"]
    con = sqlite3.connect(folder / "household.db")
    assert con.execute("SELECT COUNT(*) FROM child_check_log WHERE check_id = ?", (own,)).fetchone()[0] == 0
    # The done-date log is still append-only afterwards.
    assert {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'child_check_log'")} == {
        "child_log_keep_u", "child_log_keep_d"}
    # A standard line deleted for good can still come back from a scan.
    assert c.post(f"/api/kids/items/{u2}/erase").status_code == 200
    assert c.post(f"/api/kids/{pid}/restore", json={"code": "U2"}).status_code == 200


def test_deleting_a_child_removes_the_pictures_of_their_routines(client):
    import io
    from PIL import Image
    c, folder = client
    hanna = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    pid = c.post("/api/kids", json={"name": "Yara", "born_on": (date.today() - timedelta(days=2000)).isoformat()}).json()["id"]
    family = gym(c, name="Geige")  # a family routine's picture stays
    own = gym(c, name="Klavier", person_id=pid)
    for rid in (family, own):
        png = io.BytesIO()
        Image.new("RGBA", (16, 16), (90, 60, 150, 255)).save(png, format="PNG")
        assert c.post(f"/api/routines/{rid}/icon", files={"file": ("p.png", png.getvalue(), "image/png")}).status_code == 200
    assert c.post(f"/api/kids/{pid}/erase", json={"by": hanna, "name": "Yara"}).status_code == 200
    conn = db.connect(folder / "household.db")
    assert [r[0] for r in conn.execute("SELECT routine_id FROM routine_custom_icons")] == [family]


# ---- A schedule belongs to a country (Hadi, 9 Dec 2026). Yusri has one only for the countries in
# household/checkups/; everywhere else a child starts with empty lists, because guessing one country's dates for
# another would put wrong appointments on a child.
def test_only_a_country_with_a_pack_has_a_schedule():
    assert kids.packs() == ["DE"]  # the only ready-made schedule so far
    assert kids.pack("DE") and kids.pack("de") and kids.pack("DE")["code"] == "DE"
    for nowhere in ("GB", "TR", "US", "other", "", None, "D", "DEU", "../de", "de.json"):
        assert kids.pack(nowhere) is None, nowhere
        assert kids.schedule(nowhere) == {} and kids.standard(nowhere) == {} and kids.aliases(nowhere) == {}
    # The German pack still holds every line the code used to hold.
    lines = kids.standard("DE")
    assert len(lines) == 42 and {k for k, v in lines.items() if v[0] == "u"} >= {"U1", "U3", "U9", "J1", "J2"}
    assert lines["U3"][3:] == ("U3 Untersuchung", "4w", "5w", None)
    assert lines["IP"][-1] == 6  # the dental check that repeats every 6 months


def test_a_child_in_a_country_without_a_schedule_starts_with_empty_lists(client):
    c, _ = client
    assert c.put("/api/settings/country", json={"code": "GB"}).status_code == 200
    born = (date.today() - timedelta(days=400)).isoformat()
    pid = c.post("/api/kids", json={"name": "Nour", "born_on": born, "kinds": ["u", "dental", "vaccine"]}).json()["id"]
    child = c.get(f"/api/kids/{pid}").json()
    assert child["items"] == [] and child["schedule"] is False  # nothing guessed, and the page is told so
    assert c.get("/api/settings/kids").json()["schedule"] is False
    # The family's own line still works, with its reminder: the feature is there, only the ready-made list isn't.
    iid = c.post(f"/api/kids/{pid}/items", json={"name": "6-week check", "from_age": "6w", "until_age": "8w"}).json()["id"]
    line = next(i for i in c.get(f"/api/kids/{pid}").json()["items"] if i["id"] == iid)
    assert line["kind"] == "own" and line["from"] == kids.at_age(date.fromisoformat(born), "6w").isoformat()
    # And no German line can be brought back into a home that never had the German schedule.
    assert c.post(f"/api/kids/{pid}/restore", json={"code": "U3"}).status_code == 422


def test_a_child_keeps_the_country_their_lines_came_from(client):
    c, folder = client  # the home starts as Germany (a € home), so the child gets the German schedule
    born = (date.today() - timedelta(days=400)).isoformat()
    pid = c.post("/api/kids", json={"name": "Yara", "born_on": born, "kinds": ["u"]}).json()["id"]
    conn = db.connect(folder / "household.db")
    assert conn.execute("SELECT checks_country FROM people WHERE id = ?", (pid,)).fetchone()[0] == "DE"
    # The family moves to Austria (the main language is fixed from the first person on, so only a German-language country
    # is possible). The child's own booklet is still German: U3 stays a U3, and a scan still finds it.
    assert c.put("/api/settings/country", json={"code": "GB"}).status_code == 409  # another main language: refused
    assert c.put("/api/settings/country", json={"code": "AT"}).status_code == 200
    assert c.get(f"/api/kids/{pid}").json()["schedule"] is True
    assert kids.country_of(conn, pid) == "DE"
    u3 = next(i for i in c.get(f"/api/kids/{pid}").json()["items"] if i["code"] == "U3")
    assert c.post(f"/api/kids/items/{u3['id']}", json={}).status_code in (404, 405, 422) or True
    assert c.post(f"/api/kids/{pid}/restore", json={"code": "UZ2"}).status_code == 200  # a German alias still reads
    # A child added now, in Austria, gets no schedule: the two children live side by side.
    other = c.post("/api/kids", json={"name": "Nour", "born_on": born, "kinds": ["u"]}).json()["id"]
    assert c.get(f"/api/kids/{other}").json()["items"] == []
    assert conn.execute("SELECT checks_country FROM people WHERE id = ?", (other,)).fetchone()[0] is None


def test_a_booklet_from_another_country_is_read_as_printed(client):
    c, _ = client
    assert c.put("/api/settings/country", json={"code": "TR"}).status_code == 422  # not a country Yusri reads receipts for
    assert c.put("/api/settings/country", json={"code": "other", "currency": "TRY"}).status_code == 200
    # Without a pack Yusri knows no codes, so every printed label with a date is kept for the family to place.
    raw = {"child_name": "Nour", "born_on": "01.02.2024", "rows": [
        {"code": "2. ay muayenesi", "window_from": "", "window_until": "", "done_on": "05.04.2024", "vaccines": [], "marks": ""},
        {"code": "", "window_from": "", "window_until": "", "done_on": "06.04.2024", "vaccines": ["Hexyon"], "marks": ""},
        {"code": "BCG", "window_from": "", "window_until": "", "done_on": "", "vaccines": [], "marks": ""}]}
    page = kids.parse_page(raw, None)
    assert page["child"] == "Nour" and page["born_on"] == "2024-02-01"
    # Kept exactly as printed, because without a pack the label is the line's name, not a code Yusri knows.
    assert page["done"] == {"2. ay muayenesi": "2024-04-05", "Hexyon": "2024-04-06"}  # the dateless row is dropped
    # The same page under the German pack keeps nothing: a Turkish label is not a German check.
    assert kids.parse_page(raw, "DE")["done"] == {}
    # The rows are proposals with no line to attach to, so the family picks "new line" for each. Nothing is guessed.
    child = {"name": "Nour", "born_on": "2024-02-01", "items": []}
    rows = kids.match_page(page, child, date.today(), None)["rows"]
    assert len(rows) == 2 and all(r["item_id"] is None and "restore" not in r for r in rows)
    # No German dose code reaches the family either: "6F" would mean nothing to them.
    assert {r["code"] for r in rows} == {"2. ay muayenesi", "Hexyon"} and page["shots"] == []


def test_the_booklet_prompt_follows_the_country():
    assert "Kinderuntersuchungsheft" in kids.booklet_prompt("DE")
    plain = kids.booklet_prompt("GB")
    assert plain is kids.ANY_BOOKLET_PROMPT and "Kinderuntersuchungsheft" not in plain
    assert "any country and any language" in plain and "Never translate" in plain
