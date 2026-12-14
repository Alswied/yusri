# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""F1: importing a plan from a file. Rows, presets, choices, saving, and a revised file showing new, changed and gone."""
from datetime import date, timedelta

from shared import *  # noqa: F403

from household import imports

CLUB = """Datum;Uhrzeit;Termin;Ort
14.03.2027;10:00;Spiel gegen FC Nord;Sportplatz Süd
21.03.2027;;Trikots mitbringen;
28.03.2027;09:30;Training fällt aus;
01.04.2027;;Anmeldung Sommercamp bis heute;
""".encode()

ICS = b"""BEGIN:VCALENDAR
BEGIN:VEVENT
UID:kita-1@example
SUMMARY:KITA geschlossen
DTSTART;VALUE=DATE:20271223
DTEND;VALUE=DATE:20271224
END:VEVENT
BEGIN:VEVENT
UID:kita-2@example
SUMMARY:Elterngespraech
DTSTART:20270310T160000
END:VEVENT
END:VCALENDAR
"""


def read(c, data, name="plan.csv", source=""):
    r = c.post("/api/imports/read", files={"file": (name, data)}, data={"source": source})
    assert r.status_code == 200, r.text
    return r.json()


def save(c, source, rows, **extra):
    r = c.post("/api/imports/save", json={"source": source, "rows": rows, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def test_a_csv_plan_becomes_rows_with_kinds_and_presets(client):
    c, _ = client
    rows = read(c, CLUB)["rows"]
    assert [r["title"] for r in rows] == ["Spiel gegen FC Nord", "Trikots mitbringen", "Training fällt aus", "Anmeldung Sommercamp bis heute"]
    assert rows[0]["starts_on"] == "2027-03-14" and rows[0]["start_time"] == "10:00" and rows[0]["place"] == "Sportplatz Süd"
    assert [r["kind"] for r in rows] == ["event", "bring", "event", "deadline"]
    assert [r["choice"] for r in rows] == ["event", "reminder", "event", "task"]
    assert all(r["status"] == "new" for r in rows) and "14.03.2027" in rows[0]["source_text"]


def test_each_kind_has_its_preset():
    assert imports.guess_kind("KITA geschlossen") == "closed" and imports.DEFAULT_PRESETS["closed"] == {"choice": "both", "lead": 14}
    assert imports.guess_kind("Bitte Hausschuhe mitbringen") == "bring" and imports.DEFAULT_PRESETS["bring"]["choice"] == "reminder"
    assert imports.guess_kind("Anmeldung bis 1. April") == "deadline" and imports.DEFAULT_PRESETS["deadline"]["choice"] == "task"
    assert imports.guess_kind("Zahnarzt-Termin") == "appointment" and imports.guess_kind("Every Tuesday swimming") == "repeat"
    assert imports.guess_kind("Sommerfest") == "event"


def test_dates_as_families_write_them():
    today = date(2026, 11, 14)
    assert imports.read_date("2027-03-14") == imports.read_date("14.03.2027") == imports.read_date("14.3.27") == "2027-03-14"
    assert imports.read_date("14/03/2027") == "2027-03-14" and imports.read_date("31.02.2027") is None
    assert imports.read_date("23.12.", today) == "2026-12-23" and imports.read_date("10.01.", today) == "2027-01-10"
    assert imports.read_time("9:30") == "09:30" and imports.read_time("18.00 Uhr") == "18:00" and imports.read_time("25:00") is None


def test_nothing_is_saved_until_save(client):
    c, path = client
    read(c, CLUB)
    con = db.connect(path / "household.db")
    assert con.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM import_sources").fetchone()[0] == 0


def test_saving_makes_what_was_chosen_for_the_right_person(client):
    c, path = client
    kid = c.post("/api/people", json={"name": "Mia"}).json()["id"]
    rows = read(c, CLUB)["rows"]
    rows[2]["choice"] = "skip"
    made = save(c, "Football club", rows, person_id=kid, language="de")
    assert made == {"source_id": made["source_id"], "events": 1, "tasks": 2, "routines": 0, "removed": 0}
    con = db.connect(path / "household.db")
    event = con.execute("SELECT * FROM events").fetchone()
    assert (event["title"], event["starts_on"], event["start_time"], event["location"], event["person_id"]) == \
        ("Spiel gegen FC Nord", "2027-03-14", "10:00", "Sportplatz Süd", kid)
    tasks = {r["title"]: r["due_on"] for r in con.execute("SELECT * FROM tasks")}
    assert tasks == {"Mitbringen: Trikots mitbringen": "2027-03-20", "Anmeldung Sommercamp bis heute": "2027-04-01"}


def test_a_closure_becomes_an_event_and_a_reminder_to_arrange_care(client):
    c, path = client
    rows = read(c, ICS, "kita.ics")["rows"]
    closed = next(r for r in rows if r["kind"] == "closed")
    assert closed["choice"] == "both" and closed["lead"] == 14 and closed["uid"] == "kita-1@example"
    assert next(r for r in rows if r["uid"] == "kita-2@example")["kind"] == "appointment"
    save(c, "KITA Sonnenschein", rows, language="en")
    con = db.connect(path / "household.db")
    assert {r["title"] for r in con.execute("SELECT title FROM events")} == {"KITA geschlossen", "Elterngespraech"}
    assert con.execute("SELECT title, due_on FROM tasks").fetchone()[:] == ("Arrange care: KITA geschlossen", "2027-12-09")


def test_several_days_become_one_entry_each_day(client):
    c, path = client
    rows = read(c, "Von;Bis;Was\n23.12.2027;02.01.2028;Weihnachtsferien\n".encode())["rows"]
    assert rows[0]["ends_on"] == "2028-01-02" and rows[0]["kind"] == "closed"
    rows[0]["choice"] = "event"
    save(c, "School", rows)
    event = db.connect(path / "household.db").execute("SELECT repeat, until FROM events").fetchone()
    assert (event["repeat"], event["until"]) == ("daily", "2028-01-02")


def test_a_repeat_can_become_a_routine(client):
    c, path = client
    rows = read(c, "Datum;Uhrzeit;Termin\n02.03.2027;15:00;Schwimmen jeden Dienstag\n".encode())["rows"]
    assert rows[0]["kind"] == "repeat" and rows[0]["choice"] == "routine"
    assert save(c, "Swimming", rows)["routines"] == 1
    routine = db.connect(path / "household.db").execute("SELECT name, days, start_time FROM routines").fetchone()
    assert routine[:] == ("Schwimmen jeden Dienstag", "1", "15:00")  # Tuesday


def test_a_revised_file_shows_new_changed_and_gone(client):
    c, path = client
    save(c, "Football club", read(c, CLUB)["rows"])
    revised = CLUB.replace(b"14.03.2027;10:00", b"15.03.2027;11:00").replace(b"01.04.2027;;Anmeldung Sommercamp bis heute;\n", b"") \
        + "05.04.2027;12:00;Saisonabschluss;Vereinsheim\n".encode()
    seen = read(c, revised, source="Football club")
    status = {r["title"]: r["status"] for r in seen["rows"]}
    assert status == {"Spiel gegen FC Nord": "changed", "Trikots mitbringen": "same", "Training fällt aus": "same", "Saisonabschluss": "new"}
    assert [g["title"] for g in seen["gone"]] == ["Anmeldung Sommercamp bis heute"]
    assert all(r["choice"] == "skip" for r in seen["rows"] if r["status"] == "same")
    made = save(c, "Football club", [r for r in seen["rows"] if r["status"] != "same"], remove=[g["id"] for g in seen["gone"]])
    assert made["removed"] == 1 and made["events"] == 2
    con = db.connect(path / "household.db")
    live = {r["title"]: r["starts_on"] for r in con.execute("SELECT title, starts_on FROM events WHERE removed_at IS NULL")}
    assert live == {"Spiel gegen FC Nord": "2027-03-15", "Training fällt aus": "2027-03-28", "Saisonabschluss": "2027-04-05"}
    assert con.execute("SELECT COUNT(*) FROM tasks WHERE status = 'open' AND title LIKE 'Anmeldung%'").fetchone()[0] == 0
    again = read(c, revised, source="Football club")
    assert all(r["status"] == "same" for r in again["rows"]) and not again["gone"]


def test_a_source_keeps_its_person_and_choices(client):
    c, _ = client
    kid = c.post("/api/people", json={"name": "Mia"}).json()["id"]
    save(c, "KITA Sonnenschein", read(c, ICS, "kita.ics")["rows"], person_id=kid, presets={"closed": {"choice": "event", "lead": 7}})
    seen = read(c, ICS.replace(b"kita-2", b"kita-3").replace(b"20270310", b"20270311"), "kita.ics", source="kita sonnenschein")
    assert seen["source"]["person_id"] == kid and seen["source"]["name"] == "KITA Sonnenschein"
    assert seen["presets"]["closed"] == {"choice": "event", "lead": 7}
    assert [s["name"] for s in c.get("/api/imports/sources").json()] == ["KITA Sonnenschein"]


def test_saving_is_all_or_nothing(client):
    c, path = client
    rows = read(c, CLUB)["rows"]
    rows[3]["starts_on"] = None  # a row that can't be saved, after good ones
    rows[3]["choice"] = "task"
    r = c.post("/api/imports/save", json={"source": "Football club", "rows": rows})
    assert r.status_code == 422
    con = db.connect(path / "household.db")
    assert con.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM import_sources").fetchone()[0] == 0


def test_the_calendar_can_show_only_one_source(client):
    c, _ = client
    sid = save(c, "Football club", read(c, CLUB)["rows"])["source_id"]
    c.post("/api/events", json={"title": "Oma Geburtstag", "starts_on": "2027-03-14"})
    week = c.get("/api/agenda?first=2027-03-14&last=2027-03-20&source_id=" + str(sid)).json()
    assert [e["title"] for d in week["days"] for e in d["events"]] == ["Spiel gegen FC Nord"]
    everything = c.get("/api/agenda?first=2027-03-14&last=2027-03-20").json()
    assert len([e for d in everything["days"] for e in d["events"]]) == 2


def test_a_file_without_a_date_column_or_of_an_unknown_kind_is_refused(client):
    c, _ = client
    r = c.post("/api/imports/read", files={"file": ("x.csv", b"Name;Ort\nA;B\n")})
    assert r.status_code == 422 and r.json()["detail"] == "no_date_column"
    r = c.post("/api/imports/read", files={"file": ("x.docx", b"PK...")})
    assert r.status_code == 422 and r.json()["detail"] == "unknown_file"


def test_a_row_without_a_date_is_kept_but_skipped():
    rows = imports.read_csv("Datum;Termin\nirgendwann;Sommerfest\n".encode())
    assert rows[0]["flags"] == ["no_date"] and rows[0]["starts_on"] is None


def test_yusri_knows_the_imported_plans(asked):
    c, reader, _ = asked
    soon = date.today() + timedelta(days=20)
    rows = read(c, f"Datum;Termin\n{soon:%d.%m.%Y};KITA geschlossen\n".encode())["rows"]
    save(c, "KITA Sonnenschein", rows)
    asks(c, reader, "wann ist die KITA zu?", "de", action="chat")
    assert f"From the imported plan KITA Sonnenschein: {soon.isoformat()} KITA geschlossen (closed)" in reader.system


def test_how_to_import_goes_to_its_help():
    from household import ask
    assert ask.settle_help({"action": "app_help", "topic": "general"}, "Wie importiere ich den Vereinsplan?")["topic"] == "imports"
    assert ask.settle_help({"action": "app_help", "topic": "calendar"}, "how do I import a club plan?")["topic"] == "imports"


def test_a_reminder_lead_chosen_for_a_kind_comes_back_next_time(client):
    c, _ = client
    rows = read(c, CLUB, source="Club")["rows"]
    save(c, "Club", rows, presets={"bring": {"choice": "reminder", "lead": 3}})
    again = read(c, CLUB.replace(b"Trikots", b"Schienbeinschoner"), source="Club")
    assert again["presets"]["bring"] == {"choice": "reminder", "lead": 3}
    assert next(r for r in again["rows"] if r["kind"] == "bring")["lead"] == 3


def test_a_plan_for_several_people_is_theirs_and_remembered(client):
    c, path = client
    mum = c.post("/api/people", json={"name": "Sara"}).json()["id"]
    dad = c.post("/api/people", json={"name": "Omar"}).json()["id"]
    kid = c.post("/api/people", json={"name": "Mia"}).json()["id"]
    rows = read(c, CLUB)["rows"]
    rows[1]["person_ids"] = [kid]  # one date for the child alone
    rows[2]["person_ids"] = []  # one for everyone
    save(c, "Football club", rows, person_ids=[dad, mum])
    con = db.connect(path / "household.db")
    event = con.execute("SELECT * FROM events WHERE title = 'Spiel gegen FC Nord'").fetchone()
    assert (event["person_id"], event["for_ids"]) == (None, f",{min(mum, dad)},{max(mum, dad)},")
    bring = con.execute("SELECT * FROM tasks WHERE title LIKE '%Trikots%'").fetchone()
    assert (bring["person_id"], bring["for_ids"]) == (kid, None)
    off = con.execute("SELECT * FROM events WHERE title = 'Training fällt aus'").fetchone()
    assert (off["person_id"], off["for_ids"]) == (None, None)
    source = c.get("/api/imports/sources").json()[0]
    assert source["person_ids"] == sorted([mum, dad])
    assert read(c, CLUB, source="Football club")["source"]["person_ids"] == sorted([mum, dad])


def test_a_routine_for_several_people_is_refused_and_nothing_saved(client):
    c, path = client
    a = c.post("/api/people", json={"name": "Sara"}).json()["id"]
    b = c.post("/api/people", json={"name": "Omar"}).json()["id"]
    rows = read(c, CLUB)["rows"]
    rows[0]["choice"] = "routine"
    r = c.post("/api/imports/save", json={"source": "Football club", "rows": rows, "person_ids": [a, b]})
    assert r.status_code == 422 and r.json()["detail"] == "row_0_routine_people"
    assert db.connect(path / "household.db").execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
