# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for calendar, split from the old test_app.py (R3)."""
from shared import *  # noqa: F403


@pytest.mark.parametrize("start, repeat, n, expected", [
    (date(2026, 1, 31), "monthly", 1, date(2026, 2, 28)), (date(2026, 1, 31), "monthly", 2, date(2026, 3, 31)),
    (date(2024, 2, 29), "yearly", 1, date(2025, 2, 28)), (date(2026, 12, 15), "monthly", 1, date(2027, 1, 15)),
    (date(2026, 1, 1), "weekly", 2, date(2026, 1, 15)), (date(2026, 1, 1), "daily", 40, date(2026, 2, 10))])
def test_repeating_dates(start, repeat, n, expected):
    assert calendar.step(start, repeat, n) == expected


def test_occurrences_stay_inside_the_range_and_stop_at_until():
    got = calendar.occurrences(date(2026, 1, 5), "weekly", date(2026, 1, 26), date(2026, 1, 10), date(2026, 3, 1))
    assert got == [date(2026, 1, 12), date(2026, 1, 19), date(2026, 1, 26)]
    assert calendar.occurrences(date(2026, 3, 1), "daily", None, date(2026, 1, 1), date(2026, 2, 1)) == []
    assert calendar.occurrences(date(2020, 1, 31), "monthly", None, date(2026, 2, 1), date(2026, 2, 28)) == [date(2026, 2, 28)]


@pytest.mark.parametrize("change", [{"title": " "}, {"title": None}, {"starts_on": ""}, {"starts_on": None}, {"starts_on": "soon"},
                                    {"start_time": "25:00"}, {"start_time": "10:00", "end_time": "09:00"}, {"end_time": "09:00"},
                                    {"repeat": "fortnightly"}, {"until": "2026-01-01"}])
def test_an_event_needs_a_title_and_a_real_date(client, change):
    c, _ = client
    good = {"title": "Dentist", "starts_on": "2026-11-10"}
    assert c.post("/api/events", json=good | change).status_code == 422


def test_each_person_sees_their_own_and_the_family_plans(client):
    c, _ = client
    her, me = mia(c), c.post("/api/people", json={"name": "Leo"}).json()["id"]
    c.post("/api/events", json={"title": "Dentist", "starts_on": "2026-11-10", "start_time": "15:00", "person_id": her})
    c.post("/api/events", json={"title": "Meeting", "starts_on": "2026-11-10", "start_time": "09:00", "person_id": me})
    c.post("/api/events", json={"title": "Holiday", "starts_on": "2026-11-10"})
    day = on(c, "2026-11-10")["days"][0]
    assert [e["title"] for e in day["events"]] == ["Holiday", "Meeting", "Dentist"]  # all-day first, then by time
    assert [e["title"] for e in on(c, "2026-11-10", person_id=her)["days"][0]["events"]] == ["Holiday", "Dentist"]


def test_day_week_and_month_are_the_same_data(client):
    c, _ = client
    c.post("/api/events", json={"title": "Swimming", "starts_on": "2026-11-02", "repeat": "weekly"})
    assert len(on(c, "2026-11-02")["days"][0]["events"]) == 1
    assert sum(len(d["events"]) for d in on(c, "2026-11-02", "2026-11-08")["days"]) == 1
    assert sum(len(d["events"]) for d in on(c, "2026-11-01", "2026-11-30")["days"]) == 5


def test_tasks_accept_optional_time_and_calendar_orders_timed_items_first(client):
    c, _ = client
    day = days_from_now(3)
    base = {"title":"Timed task", "due_on":day}
    assert c.post("/api/tasks", json=base | {"start_time":"25:00"}).status_code == 422
    assert c.post("/api/tasks", json=base | {"start_time":"09:15"}).status_code == 201
    assert c.post("/api/tasks", json=base | {"title":"Later task", "start_time":"15:30"}).status_code == 201
    assert c.post("/api/tasks", json=base | {"title":"Untimed task"}).status_code == 201
    rows = on(c, day)["days"][0]["tasks"]
    assert [(row["title"], row["start_time"]) for row in rows] == [
        ("Timed task", "09:15"), ("Later task", "15:30"), ("Untimed task", None)]
    task_id = rows[0]["id"]
    assert c.put(f"/api/tasks/{task_id}", json=base | {"start_time":"10:45"}).status_code == 200
    assert next(row for row in on(c, day)["days"][0]["tasks"] if row["id"] == task_id)["start_time"] == "10:45"


def test_agenda_range_is_checked(client):
    c, _ = client
    assert c.get("/api/agenda", params={"first": "2026-11-05", "last": "2026-11-01"}).status_code == 422
    assert c.get("/api/agenda", params={"first": "2026-01-01", "last": "2027-01-01"}).status_code == 422
    assert c.get("/api/agenda", params={"first": "soon", "last": "2027-01-01"}).status_code == 422


def test_calendar_search_finds_title_person_place_and_note_in_any_case(client):
    c, _ = client
    her = mia(c)
    c.post("/api/events", json={"title": "Zahnarzt", "starts_on": days_from_now(20), "person_id": her, "location": "Praxis Müller"})
    c.post("/api/events", json={"title": "Elternabend", "starts_on": days_from_now(-30), "note": "Bring the forms"})
    c.post("/api/tasks", json={"title": "Call the plumber"})
    titles = lambda r: [x["title"] for part in r.values() for x in part]
    assert titles(find(c, "zahn")) == ["Zahnarzt"]
    assert titles(find(c, "mia")) == ["Zahnarzt", "Elternabend", "Call the plumber"]  # hers, and what is for everyone (Hadi, 23 Dec 2026)
    assert titles(find(c, "MÜLLER")) == ["Zahnarzt"]
    assert titles(find(c, "forms")) == ["Elternabend"]
    assert titles(find(c, "mia praxis")) == ["Zahnarzt"]  # every word must match
    assert titles(find(c, "mia forms")) == ["Elternabend"]  # for everyone, so for Mia too; the other words must still match
    assert titles(find(c, "mia zebra")) == [] and titles(find(c, "mi")) == ["Zahnarzt"]  # the whole name only, not a part of it
    assert titles(find(c, "praxis")) == ["Zahnarzt"]  # any other word finds only what holds it
    assert find(c, "e") == {"upcoming": [], "past": [], "undated": []}  # one letter is too little to search
    assert titles(find(c, "plumber")) == ["Call the plumber"] and find(c, "plumber")["undated"][0]["on"] is None


def test_calendar_search_dates_and_orders_what_it_finds(client):
    c, _ = client
    c.post("/api/events", json={"title": "Swim far", "starts_on": days_from_now(900)})
    c.post("/api/events", json={"title": "Swim soon", "starts_on": days_from_now(2)})
    c.post("/api/events", json={"title": "Swim old", "starts_on": days_from_now(-100)})
    c.post("/api/events", json={"title": "Swim older", "starts_on": days_from_now(-200)})
    c.post("/api/events", json={"title": "Swim weekly", "starts_on": days_from_now(-13), "repeat": "weekly"})
    c.post("/api/events", json={"title": "Swim ended", "starts_on": days_from_now(-60), "repeat": "weekly", "until": days_from_now(-40)})
    c.post("/api/tasks", json={"title": "Swim bag", "due_on": days_from_now(-1)})
    gone = c.post("/api/events", json={"title": "Swim removed", "starts_on": days_from_now(1)}).json()["id"]
    c.delete(f"/api/events/{gone}")
    r = find(c, "swim")
    assert [(x["title"], x["on"]) for x in r["upcoming"]] == [
        ("Swim weekly", days_from_now(1)), ("Swim soon", days_from_now(2)), ("Swim far", days_from_now(900))]
    assert [(x["title"], x["on"]) for x in r["past"]] == [
        ("Swim bag", days_from_now(-1)), ("Swim ended", days_from_now(-46)), ("Swim old", days_from_now(-100)), ("Swim older", days_from_now(-200))]


def test_calendar_search_shows_what_that_person_sees(client):
    c, _ = client
    her, him = mia(c), c.post("/api/people", json={"name": "Omar"}).json()["id"]
    c.post("/api/events", json={"title": "Football", "starts_on": days_from_now(3), "person_id": him})
    c.post("/api/events", json={"title": "Football family day", "starts_on": days_from_now(4)})
    assert [x["title"] for x in find(c, "football", person_id=her)["upcoming"]] == ["Football family day"]
    assert len(find(c, "football")["upcoming"]) == 2


def test_changing_and_removing_an_event(client):
    c, _ = client
    eid = c.post("/api/events", json={"title": "Dentist", "starts_on": "2026-11-10"}).json()["id"]
    c.put(f"/api/events/{eid}", json={"title": "Dentist moved", "starts_on": "2026-11-12"})
    assert on(c, "2026-11-10")["days"][0]["events"] == []
    assert on(c, "2026-11-12")["days"][0]["events"][0]["title"] == "Dentist moved"
    c.delete(f"/api/events/{eid}")
    assert on(c, "2026-11-12")["days"][0]["events"] == []
    assert c.delete(f"/api/events/{eid}").status_code == 404


def test_a_task_needs_only_a_title(client):
    c, _ = client
    assert c.post("/api/tasks", json={"title": "  "}).status_code == 422
    assert c.post("/api/tasks", json={"title": "Weekly", "repeat": "weekly"}).status_code == 422
    assert c.post("/api/tasks", json={"title": "Book dentist"}).status_code == 201
    assert on(c, "2026-11-05")["undated"][0]["title"] == "Book dentist"


def test_overdue_tasks_stay_in_view(client):
    c, _ = client
    c.post("/api/tasks", json={"title": "Late", "due_on": days_from_now(-3)})
    c.post("/api/tasks", json={"title": "Soon", "due_on": days_from_now(1)})
    today = c.get("/api/today").json()
    assert [t["title"] for t in today["overdue"]] == ["Late"] and [t["title"] for t in today["tomorrow"]["tasks"]] == ["Soon"]


def test_the_first_screen_shows_today_for_that_person(client):
    c, _ = client
    her = mia(c)
    c.post("/api/events", json={"title": "School trip", "starts_on": days_from_now(0), "person_id": her})
    c.post("/api/tasks", json={"title": "Bins", "due_on": days_from_now(0)})
    t = c.get("/api/today", params={"person_id": her}).json()["today"]
    assert [e["title"] for e in t["events"]] == ["School trip"] and [x["title"] for x in t["tasks"]] == ["Bins"]


def test_a_done_task_leaves_and_is_counted(client):
    c, folder = client
    me = c.post("/api/people", json={"name": "Leo"}).json()["id"]
    tid = c.post("/api/tasks", json={"title": "Bins", "due_on": days_from_now(0)}).json()["id"]
    assert c.post(f"/api/tasks/{tid}/done", json={"person_id": me}).status_code == 200
    assert c.get("/api/today").json()["today"]["tasks"] == []
    assert c.post(f"/api/tasks/{tid}/done", json={}).status_code == 404
    assert db.connect(folder / "household.db").execute("SELECT title, person FROM v_task_completions").fetchone()[:2] == ("Bins", "Leo")


def test_a_repeating_task_comes_back_on_its_next_date(client):
    c, _ = client
    tid = c.post("/api/tasks", json={"title": "Bins", "due_on": days_from_now(-15), "repeat": "weekly"}).json()["id"]
    c.post(f"/api/tasks/{tid}/done", json={})
    t = c.get("/api/today").json()
    assert t["overdue"] == []
    found = on(c, days_from_now(0), days_from_now(7))
    assert [x["title"] for d in found["days"] for x in d["tasks"]] == ["Bins"]


def test_a_booked_task_becomes_an_appointment_for_the_same_person(client):
    c, _ = client
    her = mia(c)
    tid = c.post("/api/tasks", json={"title": "Dentist for Mia", "person_id": her, "note": "Check-up"}).json()["id"]
    r = c.post(f"/api/tasks/{tid}/booked", json={"starts_on": "2026-11-20", "start_time": "15:00", "location": "Dr Weber"})
    assert r.status_code == 201
    event = on(c, "2026-11-20")["days"][0]["events"][0]
    assert (event["title"], event["person_id"], event["start_time"], event["location"], event["note"], event["task_id"]) == (
        "Dentist for Mia", her, "15:00", "Dr Weber", "Check-up", tid)
    assert on(c, "2026-11-05")["undated"] == []


def test_a_removed_task_leaves_no_completion(client):
    c, folder = client
    tid = c.post("/api/tasks", json={"title": "Maybe"}).json()["id"]
    c.delete(f"/api/tasks/{tid}")
    assert on(c, "2026-11-05")["undated"] == []
    assert db.connect(folder / "household.db").execute("SELECT COUNT(*) FROM task_completions").fetchone()[0] == 0


def test_calendar_files_round_trip(client, tmp_path):
    c, folder = client
    c.post("/api/events", json={"title": "Zahnarzt, Mia; Kontrolle", "starts_on": "2026-11-10", "start_time": "15:00", "end_time": "15:30",
                                "location": "Dr. Müller, Hauptstraße 1", "note": "Line one\nLine two", "repeat": "monthly"})
    c.post("/api/events", json={"title": "Feiertag", "starts_on": "2026-12-25"})
    text = c.get("/api/calendar.ics").text
    assert text.startswith("BEGIN:VCALENDAR\r\n") and "DTSTART;VALUE=DATE:20261225" in text and "RRULE:FREQ=MONTHLY" in text
    other = TestClient(create_app(tmp_path / "other", FakeReader()))
    read = lambda: other.post("/api/imports/read", files={"file": ("c.ics", text.encode())}, data={"source": "Old Yusri"}).json()  # noqa: E731
    rows = read()["rows"]
    assert other.post("/api/imports/save", json={"source": "Old Yusri", "rows": [r | {"choice": "event"} for r in rows]}).status_code == 201
    event = on(other, "2026-12-10")["days"][0]["events"][0]
    assert (event["title"], event["start_time"], event["end_time"], event["location"], event["note"], event["repeat"]) == (
        "Zahnarzt, Mia; Kontrolle", "15:00", "15:30", "Dr. Müller, Hauptstraße 1", "Line one\nLine two", "monthly")
    assert [r["status"] for r in read()["rows"]] == ["same", "same"]  # importing the same file twice adds nothing


def test_long_lines_fold_without_breaking_letters():
    title = "ü" * 80
    text = calendar.to_ics([{"uid": "a", "title": title, "starts_on": "2026-01-01", "start_time": None, "end_time": None,
                             "location": None, "note": None, "repeat": "none", "until": None}])
    assert all(len(line.encode()) <= 75 for line in text.split("\r\n"))
    assert calendar.from_ics(text)[0]["title"] == title


def test_calendar_import_handles_outside_files_and_skips_what_it_cant_read(berlin):
    text = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:one
SUMMARY:Elternabend
DTSTART;TZID=Europe/Berlin:20261118T190000
END:VEVENT
BEGIN:VEVENT
UID:two
SUMMARY:Every second week
DTSTART;VALUE=DATE:20261101
RRULE:FREQ=WEEKLY;INTERVAL=2
END:VEVENT
BEGIN:VEVENT
UID:three
DTSTART;VALUE=DATE:20261101
END:VEVENT
BEGIN:VEVENT
UID:four
SUMMARY:No date
END:VEVENT
END:VCALENDAR
"""
    found = calendar.from_ics(text, date(2026, 11, 14))
    assert [e["title"] for e in found[:3]] == ["Elternabend", "Every second week", "Every second week"]
    assert (found[0]["starts_on"], found[0]["start_time"]) == ("2026-11-18", "19:00")
    # every second week isn't a repeat the app has, so it comes as its dates rather than wrongly every week
    assert [(e["starts_on"], e["repeat"]) for e in found[1:3]] == [("2026-11-01", "none"), ("2026-11-15", "none")]


def test_tasks_done_per_person(client):
    c, _ = client
    me = c.post("/api/people", json={"name": "Leo"}).json()["id"]
    for n in range(2):
        c.post(f"/api/tasks/{c.post('/api/tasks', json={'title': str(n)}).json()['id']}/done", json={"person_id": me})
    assert c.get("/api/stats").json()["tasks"] == [{"label": "Leo", "count": 2}]


def test_a_task_keeps_its_priority(client):
    c, _ = client
    tid = c.post("/api/tasks", json={"title": "Dentist", "priority": "high"}).json()["id"]
    assert c.get("/api/agenda?first=2026-11-01&last=2026-11-02").json()["undated"][0]["priority"] == "high"
    c.put(f"/api/tasks/{tid}", json={"title": "Dentist", "priority": "low"})
    assert c.get("/api/agenda?first=2026-11-01&last=2026-11-02").json()["undated"][0]["priority"] == "low"
    assert c.post("/api/tasks", json={"title": "x", "priority": "urgent"}).status_code == 422
    other = c.post("/api/tasks", json={"title": "No priority given"}).json()["id"]
    assert next(t for t in c.get("/api/agenda?first=2026-11-01&last=2026-11-02").json()["undated"] if t["id"] == other)["priority"] == "normal"


def test_an_event_keeps_its_priority(client):
    c, _ = client
    eid = c.post("/api/events", json={"title": "School", "starts_on": "2026-11-02", "priority": "high"}).json()["id"]
    day = c.get("/api/agenda?first=2026-11-02&last=2026-11-02").json()["days"][0]
    assert day["events"][0]["priority"] == "high"
    c.put(f"/api/events/{eid}", json={"title": "School", "starts_on": "2026-11-02", "priority": "low"})
    assert c.get("/api/agenda?first=2026-11-02&last=2026-11-02").json()["days"][0]["events"][0]["priority"] == "low"


def test_an_overdue_task_shows_its_priority(client):
    c, _ = client
    c.post("/api/tasks", json={"title": "Late", "due_on": "2026-01-01", "priority": "high"})
    assert c.get("/api/today").json()["overdue"][0]["priority"] == "high"


def test_a_booked_task_passes_its_priority_on(client):
    c, _ = client
    tid = c.post("/api/tasks", json={"title": "Dentist", "priority": "high"}).json()["id"]
    assert c.post(f"/api/tasks/{tid}/booked", json={"starts_on": "2026-12-01"}).status_code == 201
    assert c.get("/api/agenda?first=2026-12-01&last=2026-12-01").json()["days"][0]["events"][0]["priority"] == "high"


def test_both_parents_see_everything_for_the_children(client):
    c, folder = client
    mum = c.post("/api/people", json={"name": "Mum"}).json()["id"]
    dad = c.post("/api/people", json={"name": "Dad"}).json()["id"]
    lea = c.post("/api/kids", json={"name": "Lea", "born_on": "2020-03-01", "kinds": []}).json()["id"]
    ben = c.post("/api/kids", json={"name": "Ben", "born_on": "2022-03-01", "kinds": []}).json()["id"]
    today = date.today().isoformat()
    c.post("/api/tasks", json={"title": "Lea's shoes", "person_id": lea, "due_on": today})
    c.post("/api/events", json={"title": "Lea swimming", "person_id": lea, "starts_on": today})
    c.post("/api/tasks", json={"title": "Dad's car", "person_id": dad, "due_on": today})
    every_day = list(range(7))
    c.post("/api/routines", json={"name": "Lea reads", "person_id": lea, "days": every_day})
    for parent in (mum, dad):
        home = c.get(f"/api/today?person_id={parent}").json()["today"]
        assert "Lea's shoes" in [t["title"] for t in home["tasks"]] and "Lea swimming" in [e["title"] for e in home["events"]]
        assert "Lea reads" in [r["name"] for r in c.get(f"/api/routines/today?person_id={parent}").json()]
    assert "Dad's car" not in [t["title"] for t in c.get(f"/api/today?person_id={mum}").json()["today"]["tasks"]]
    # A child sees their own and the family's, not a brother's or sister's.
    assert "Lea's shoes" not in [t["title"] for t in c.get(f"/api/today?person_id={ben}").json()["today"]["tasks"]]
    assert c.get(f"/api/routines/today?person_id={ben}").json() == []


def test_home_cards_count_the_next_bins_and_what_runs_out(client):
    """Home's cards: the next chosen bins after today (tonight when they go tomorrow), and counts from the shopping plan."""
    c, _ = client
    assert c.get("/api/home").json() == {"bins": None, "running_out": 0, "on_list": 0, "standing_out": 0}
    today = date.today()
    day = lambda n: (today + timedelta(days=n)).isoformat()  # noqa: E731
    settings = c.get("/api/waste").json()["settings"]
    for b in settings["bins"]:
        b["on"] = b["key"] != "paper"
    c.put("/api/settings/waste", json=settings)
    rows = [{"day": day(0), "bin": "rest"}, {"day": day(1), "bin": "paper"}, {"day": day(3), "bin": "bio"}, {"day": day(3), "bin": "yellow"}]
    c.post("/api/waste/pickups", json={"rows": rows, "source": "hand", "language": "de"})
    bins = c.get("/api/home").json()["bins"]
    assert bins["day"] == day(3) and not bins["tonight"] and [b["name_de"] for b in bins["bins"]] == ["Biotonne", "Gelbe Tonne"]
    c.post("/api/waste/pickups", json={"rows": [{"day": day(1), "bin": "rest"}], "source": "hand", "language": "de"})
    bins = c.get("/api/home").json()["bins"]
    assert bins["tonight"] and [b["name_en"] for b in bins["bins"]] == ["General waste"]
    c.post("/api/additions", json={"name": "Brot", "quantity": 1, "category": "food", "price_cents": 100})
    item = c.get("/api/stock").json()[0]
    c.patch(f"/api/stock/{item['id']}", json={"buying": "regular", "reorder_at": 2})
    c.post("/api/shopping", json={"name": "Tee", "quantity": 1})
    assert c.get("/api/home").json() | {"bins": None} == {"bins": None, "running_out": 1, "on_list": 1, "standing_out": 0}


def test_task_and_calendar_writes_are_all_or_nothing(client):
    c, folder = client
    tid = c.post("/api/tasks", json={"title": "Water plants", "due_on": date.today().isoformat(), "repeat": "weekly"}).json()["id"]
    all_or_nothing(folder, "UPDATE ON tasks", "1", lambda: c.post(f"/api/tasks/{tid}/done", json={}))
    all_or_nothing(folder, "INSERT ON events", "1", lambda: c.post(f"/api/tasks/{tid}/booked", json={"starts_on": days_from_now(3)}))
    # importing calendar files is all or nothing too: see test_imports.py


def test_a_ticked_task_stays_on_its_day_and_a_mistake_can_be_undone(client):
    c, folder = client
    me = c.post("/api/people", json={"name": "Leo"}).json()["id"]
    tid = c.post("/api/tasks", json={"title": "Bins", "due_on": days_from_now(0)}).json()["id"]
    c.post(f"/api/tasks/{tid}/done", json={"person_id": me})
    done = c.get("/api/today").json()["today"]["done"]
    assert [(x["title"], x["done_by"], x["can_undo"]) for x in done] == [("Bins", me, True)]
    assert c.post(f"/api/tasks/{tid}/undo", json={"person_id": me}).json() == {"ok": True}
    today = c.get("/api/today").json()["today"]
    assert [x["title"] for x in today["tasks"]] == ["Bins"] and today["done"] == []
    assert db.connect(folder / "household.db").execute("SELECT COUNT(*) FROM v_task_completions").fetchone()[0] == 0  # not counted
    assert c.post(f"/api/tasks/{tid}/undo", json={}).status_code == 404  # nothing left to take back
    weekly = c.post("/api/tasks", json={"title": "Plants", "due_on": days_from_now(0), "repeat": "weekly"}).json()["id"]
    c.post(f"/api/tasks/{weekly}/done", json={})
    assert c.get(f"/api/tasks/{weekly}").json()["due_on"] == days_from_now(7)
    c.post(f"/api/tasks/{weekly}/undo", json={})
    assert c.get(f"/api/tasks/{weekly}").json()["due_on"] == days_from_now(0)  # back on the day it was due


def test_a_late_task_ticked_today_shows_done_on_its_own_day_and_can_be_removed(client):
    c, _ = client
    tid = c.post("/api/tasks", json={"title": "Late", "due_on": days_from_now(-3)}).json()["id"]
    c.post(f"/api/tasks/{tid}/done", json={})
    assert c.get("/api/today").json()["today"]["done"] == []  # not on today: the Undo note right after the tick is enough
    days = c.get("/api/agenda", params={"first": days_from_now(-3), "last": days_from_now(0)}).json()["days"]
    assert [d["date"] for d in days if d["done"]] == [days_from_now(-3)]
    assert c.delete(f"/api/tasks/{tid}").json() == {"ok": True}
    days = c.get("/api/agenda", params={"first": days_from_now(-3), "last": days_from_now(0)}).json()["days"]
    assert not any(d["done"] for d in days)


def test_calendar_search_finds_a_task_ticked_done_on_its_day(client):
    c, folder = client
    long_ago = (date.today() - timedelta(days=40)).isoformat()
    tid = c.post("/api/tasks", json={"title": "Change the water filter", "due_on": long_ago}).json()["id"]
    assert c.post(f"/api/tasks/{tid}/done", json={}).status_code == 200
    gym = c.post("/api/tasks", json={"title": "Water the plants", "due_on": date.today().isoformat(), "repeat": "weekly"}).json()["id"]
    c.post(f"/api/tasks/{gym}/done", json={})
    found = find(c, "water")
    done = [x for x in found["past"] if x.get("done")]
    assert {x["title"] for x in done} == {"Change the water filter", "Water the plants"}
    filt = next(x for x in done if x["title"] == "Change the water filter")
    assert filt["on"] == long_ago and filt["can_undo"]  # dated on the day it was due, and its tick can be taken back
    assert any(x["title"] == "Water the plants" and not x.get("done") for x in found["upcoming"])  # the next time still comes
    c.post(f"/api/tasks/{tid}/undo", json={})
    assert not any(x["title"] == "Change the water filter" and x.get("done") for x in find(c, "filter")["past"])  # taken back: open again


def test_a_repeating_tasks_later_dates_show_but_only_the_current_one_is_ticked(client):
    c, _ = client
    c.post("/api/tasks", json={"title": "Water plants", "due_on": days_from_now(2), "repeat": "weekly", "alert": "none"})
    found = on(c, days_from_now(0), days_from_now(30))
    seen = [(d["date"], x.get("later")) for d in found["days"] for x in d["tasks"] if x["title"] == "Water plants"]
    assert seen == [(days_from_now(2), None)] + [(days_from_now(n), days_from_now(n)) for n in (9, 16, 23, 30)]
    assert all(x["title"] != "Water plants" for x in c.get("/api/today").json()["tomorrow"]["tasks"])


def test_an_overdue_repeating_task_shows_no_later_copy_today_or_before(client):
    c, _ = client
    c.post("/api/tasks", json={"title": "Bins", "due_on": days_from_now(-7), "repeat": "daily"})
    found = on(c, days_from_now(-7), days_from_now(2))
    later = [d["date"] for d in found["days"] for x in d["tasks"] if x.get("later")]
    assert later == [days_from_now(1), days_from_now(2)]
    assert c.get("/api/today").json()["today"]["tasks"] == []


def test_a_repeating_task_without_a_date_says_why(client):
    c, _ = client
    r = c.post("/api/tasks", json={"title": "Water plants", "repeat": "weekly", "alert": "none"})
    assert r.status_code == 422 and r.json()["detail"][0]["msg"] == "Value error, repeat_needs_date"


def test_a_repeating_task_ticked_before_its_day_moves_on(client):
    c, _ = client
    tid = c.post("/api/tasks", json={"title": "Wednesday bins", "due_on": days_from_now(1), "repeat": "weekly"}).json()["id"]
    c.post(f"/api/tasks/{tid}/done", json={})
    found = on(c, days_from_now(0), days_from_now(10))
    open_on = [d["date"] for d in found["days"] for x in d["tasks"] if x["id"] == tid and not x.get("later")]
    done_on = [d["date"] for d in found["days"] for x in d["done"] if x["id"] == tid]
    assert open_on == [days_from_now(8)] and done_on == [days_from_now(1)]
    c.post(f"/api/tasks/{tid}/undo", json={})  # a tick by mistake: back on its own day
    assert c.get(f"/api/tasks/{tid}").json()["due_on"] == days_from_now(1)


def test_calendar_search_by_a_name_finds_entries_for_several_people(client):
    """PLAN-D6: an entry for Mia and Omar was found by neither name, because only its first person was read."""
    c, _ = client
    her, him = mia(c), c.post("/api/people", json={"name": "Omar"}).json()["id"]
    c.post("/api/events", json={"title": "Swimming lesson", "starts_on": days_from_now(5), "person_ids": [her, him]})
    c.post("/api/tasks", json={"title": "Pack the swim bags", "due_on": days_from_now(4), "person_ids": [him, her]})
    c.post("/api/events", json={"title": "Football", "starts_on": days_from_now(6), "person_id": him})
    c.post("/api/events", json={"title": "Family dinner", "starts_on": days_from_now(7)})
    titles = lambda r: sorted(x["title"] for part in r.values() for x in part)  # noqa: E731
    assert titles(find(c, "mia")) == ["Family dinner", "Pack the swim bags", "Swimming lesson"]  # never Omar's football
    assert titles(find(c, "omar")) == ["Family dinner", "Football", "Pack the swim bags", "Swimming lesson"]
    assert titles(find(c, "mia swim")) == ["Pack the swim bags", "Swimming lesson"]  # every word still has to match
    assert titles(find(c, "mia football")) == []


def test_many_family_entries_never_push_out_a_persons_own(client):
    """The answer holds 50 of each kind: the whole family's give way first, in every group, and the dates stay in order."""
    c, _ = client
    her = mia(c)
    for n in range(60):
        c.post("/api/events", json={"title": f"Family {n}", "starts_on": days_from_now(1 + n)})
        c.post("/api/events", json={"title": f"Family old {n}", "starts_on": days_from_now(-1 - n)})
        c.post("/api/tasks", json={"title": f"Family task {n}"})
    c.post("/api/events", json={"title": "Recital", "starts_on": days_from_now(300), "person_id": her})
    c.post("/api/events", json={"title": "First day at school", "starts_on": days_from_now(-300), "person_id": her})
    c.post("/api/tasks", json={"title": "Sew the costume", "person_id": her})
    r = find(c, "mia")
    assert [len(r[k]) for k in ("upcoming", "past", "undated")] == [50, 50, 50]
    assert r["upcoming"][-1]["title"] == "Recital" and r["past"][-1]["title"] == "First day at school"
    assert "Sew the costume" in [x["title"] for x in r["undated"]]
    assert r["upcoming"][0]["title"] == "Family 0" and [x["on"] for x in r["upcoming"]] == sorted(x["on"] for x in r["upcoming"])
    assert "shared" not in r["upcoming"][0]


def test_a_name_search_keeps_a_childs_view_and_a_removed_persons_name_is_only_a_word(client):
    c, _ = client
    c.post("/api/people", json={"name": "Hanna"})
    him, kid = (c.post("/api/people", json={"name": n}).json()["id"] for n in ("Omar", "Selim"))
    c.post("/api/kids", json={"person_id": kid, "born_on": "2018-03-01", "language": "en"})
    c.post("/api/events", json={"title": "Family dinner", "starts_on": days_from_now(7)})
    c.post("/api/events", json={"title": "Omar at the bank", "starts_on": days_from_now(8), "person_id": him})
    own = lambda q: [x["title"] for x in find(c, q)["upcoming"]]  # noqa: E731
    assert own("omar") == ["Family dinner", "Omar at the bank"]
    c.post("/api/session", json={"person_id": kid})
    assert own("omar") == ["Family dinner"]  # what is for everyone, never Omar's own
    c.post("/api/session", json={"person_id": 1})
    assert c.delete(f"/api/people/{him}", params={"by": 1}).status_code == 200
    assert "Family dinner" not in own("omar")


def test_a_done_family_task_is_found_by_a_name_too(client):
    c, _ = client
    mia(c)
    tid = c.post("/api/tasks", json={"title": "Water filter", "due_on": days_from_now(-3)}).json()["id"]
    c.post(f"/api/tasks/{tid}/done", json={})
    assert [(x["title"], x["done"]) for x in find(c, "mia")["past"]] == [("Water filter", True)]
