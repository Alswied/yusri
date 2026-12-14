# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""F2: calendar files as phones and calendar programs write them. Time zones, all-day ends, alarms, repeat rules the app
keeps or turns into dates, several files and .zip exports, and past entries left out."""
import io
import zipfile
from datetime import date, timedelta

from shared import *  # noqa: F403

from household import calendar, imports

TODAY = date(2026, 11, 14)


def ics(*events: list[str]) -> str:
    body = "".join("BEGIN:VEVENT\r\n" + "\r\n".join(lines) + "\r\nEND:VEVENT\r\n" for lines in events)
    return f"BEGIN:VCALENDAR\r\nVERSION:2.0\r\n{body}END:VCALENDAR\r\n"


def one(*lines: str) -> list[dict]:
    return calendar.from_ics(ics(list(lines)), TODAY)


def test_times_in_other_zones_become_local_time(berlin):
    assert one("UID:a", "SUMMARY:Call", "DTSTART;TZID=America/New_York:20261118T100000")[0]["start_time"] == "16:00"
    assert one("UID:a", "SUMMARY:Outlook", "DTSTART;TZID=W. Europe Standard Time:20261118T100000")[0]["start_time"] == "10:00"
    assert one("UID:a", "SUMMARY:UTC", "DTSTART:20260718T100000Z")[0]["start_time"] == "12:00"  # summer time
    assert one("UID:a", "SUMMARY:Late", "DTSTART:20261118T233000Z")[0]["starts_on"] == "2026-11-19"  # the day moves too
    assert one("UID:a", "SUMMARY:Unknown zone", "DTSTART;TZID=Somewhere/Else:20261118T100000")[0]["start_time"] == "10:00"


def test_an_all_day_event_ends_the_day_before_its_end():
    assert one("UID:a", "SUMMARY:Day", "DTSTART;VALUE=DATE:20261221", "DTEND;VALUE=DATE:20261222")[0]["ends_on"] is None
    holiday = one("UID:a", "SUMMARY:Ferien", "DTSTART;VALUE=DATE:20261221", "DTEND;VALUE=DATE:20270102")[0]
    assert (holiday["starts_on"], holiday["ends_on"]) == ("2026-12-21", "2027-01-01")
    timed = one("UID:a", "SUMMARY:Arzt", "DTSTART:20261201T090000", "DURATION:PT1H30M")[0]
    assert (timed["start_time"], timed["end_time"]) == ("09:00", "10:30")


def test_an_alarm_inside_an_event_is_not_the_event():
    e = one("UID:a", "SUMMARY:Elternabend", "DESCRIPTION:Raum 4", "DTSTART;VALUE=DATE:20261221",
            "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:Reminder", "SUMMARY:Alarm", "TRIGGER:-PT15M", "END:VALARM")[0]
    assert (e["title"], e["note"]) == ("Elternabend", "Raum 4")


def test_cancelled_and_dateless_events_are_left_out():
    assert one("UID:a", "SUMMARY:Off", "STATUS:CANCELLED", "DTSTART;VALUE=DATE:20261201") == []
    assert one("UID:a", "SUMMARY:No date") == []


def test_repeats_the_app_has_stay_one_repeating_event():
    swim = one("UID:s", "SUMMARY:Swim", "DTSTART:20261116T170000", "RRULE:FREQ=WEEKLY;COUNT=10")
    assert [(e["starts_on"], e["repeat"], e["until"]) for e in swim] == [("2026-11-16", "weekly", "2027-01-18")]
    birthday = one("UID:b", "SUMMARY:Mia", "DTSTART;VALUE=DATE:20150302", "RRULE:FREQ=YEARLY;BYMONTH=3;BYMONTHDAY=2")
    assert [(e["starts_on"], e["repeat"], e["until"]) for e in birthday] == [("2015-03-02", "yearly", None)]


def test_two_weekdays_become_one_weekly_event_each():
    found = one("UID:t", "SUMMARY:Training", "DTSTART:20261116T170000", "RRULE:FREQ=WEEKLY;BYDAY=MO,WE;COUNT=5")
    assert [(e["uid"], e["starts_on"], e["repeat"], e["until"]) for e in found] == [
        ("t", "2026-11-16", "weekly", "2026-11-30"), ("t#WE", "2026-11-18", "weekly", "2026-11-30")]


def test_repeats_the_app_cant_keep_become_their_dates():
    every_other = one("UID:e", "SUMMARY:Bi", "DTSTART;VALUE=DATE:20261101", "RRULE:FREQ=WEEKLY;INTERVAL=2;COUNT=3")
    assert [(e["uid"], e["starts_on"], e["repeat"]) for e in every_other] == [
        ("e#2026-11-01", "2026-11-01", "none"), ("e#2026-11-15", "2026-11-15", "none"), ("e#2026-11-29", "2026-11-29", "none")]
    assert all(e["flags"] == ["repeat_dates"] for e in every_other)  # the page says why a repeat came as dates
    second_tuesday = one("UID:p", "SUMMARY:Elternrat", "DTSTART:20261110T190000", "RRULE:FREQ=MONTHLY;BYDAY=2TU;COUNT=3")
    assert [e["starts_on"] for e in second_tuesday] == ["2026-11-10", "2026-12-08", "2027-01-12"]
    last_friday = one("UID:f", "SUMMARY:Payday", "DTSTART;VALUE=DATE:20261127", "RRULE:FREQ=MONTHLY;BYDAY=-1FR;COUNT=2")
    assert [e["starts_on"] for e in last_friday] == ["2026-11-27", "2026-12-25"]
    on_the_31st = one("UID:m", "SUMMARY:M", "DTSTART;VALUE=DATE:20261231", "RRULE:FREQ=MONTHLY;COUNT=3")
    assert [e["starts_on"] for e in on_the_31st] == ["2026-12-31", "2027-01-31", "2027-03-31"]  # as phones do: no 28 February


def test_left_out_and_moved_dates_are_kept():
    course = one("UID:k", "SUMMARY:Kurs", "DTSTART:20261116T170000", "RRULE:FREQ=WEEKLY;COUNT=4", "EXDATE:20261123T170000")
    assert [e["starts_on"] for e in course] == ["2026-11-16", "2026-11-30", "2026-12-07"]
    moved = calendar.from_ics(ics(["UID:s", "SUMMARY:Kurs", "DTSTART:20261116T170000", "RRULE:FREQ=WEEKLY;COUNT=3"],
                                  ["UID:s", "RECURRENCE-ID:20261123T170000", "SUMMARY:Kurs, anderer Raum", "DTSTART:20261124T180000"]), TODAY)
    assert sorted((e["starts_on"], e["start_time"], e["title"]) for e in moved) == [
        ("2026-11-16", "17:00", "Kurs"), ("2026-11-24", "18:00", "Kurs, anderer Raum"), ("2026-11-30", "17:00", "Kurs")]


def test_dates_of_an_endless_rule_run_a_year_ahead_and_start_a_month_back():
    found = one("UID:d", "SUMMARY:Every other day", "DTSTART:20200101T090000", "RRULE:FREQ=DAILY;INTERVAL=2")
    days = [date.fromisoformat(e["starts_on"]) for e in found]
    assert min(days) >= TODAY - timedelta(days=calendar.BEHIND) and max(days) <= TODAY + timedelta(days=calendar.AHEAD)
    assert len(found) <= calendar.MOST


def test_a_rule_it_doesnt_know_keeps_its_first_date_and_says_so():
    found = one("UID:x", "SUMMARY:Week 20", "DTSTART;VALUE=DATE:20270517", "RRULE:FREQ=YEARLY;BYWEEKNO=20")
    assert [(e["starts_on"], e["repeat"], e["flags"]) for e in found] == [("2027-05-17", "none", ["repeat_unread"])]
    row = imports.read_ics(ics(["UID:x", "SUMMARY:Week 20", "DTSTART;VALUE=DATE:20270517", "RRULE:FREQ=YEARLY;BYWEEKNO=20"]).encode(), TODAY)[0][0]
    assert row["flags"] == ["repeat_unread"]


def test_past_entries_are_left_out_and_counted():
    text = ics(["UID:old", "SUMMARY:Last year", "DTSTART;VALUE=DATE:20251201"],
               ["UID:recent", "SUMMARY:Two weeks ago", "DTSTART;VALUE=DATE:20261031"],
               ["UID:ended", "SUMMARY:Old course", "DTSTART;VALUE=DATE:20250101", "RRULE:FREQ=WEEKLY;UNTIL=20250601"],
               ["UID:running", "SUMMARY:Gym", "DTSTART;VALUE=DATE:20200106", "RRULE:FREQ=WEEKLY"])
    rows, past = imports.read_ics(text.encode(), TODAY)
    assert [r["title"] for r in rows] == ["Two weeks ago", "Gym"] and past == 2


def zipped(files: dict) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return out.getvalue()


FAMILY = ics(["UID:f1", "SUMMARY:Oma Geburtstag", "DTSTART;VALUE=DATE:20270302", "RRULE:FREQ=YEARLY"])
WORK = ics(["UID:w1", "SUMMARY:Team day", "DTSTART:20270115T090000"], ["UID:f1", "SUMMARY:Oma Geburtstag", "DTSTART;VALUE=DATE:20270302"])


def test_a_google_export_zip_brings_every_calendar_with_its_count(client):
    c, _ = client
    school = "BEGIN:VCALENDAR\r\nX-WR-CALNAME:Schule Mia\r\n" + ics(["UID:s1", "SUMMARY:Elternabend", "DTSTART:20270120T190000"],
                                                                     ["UID:s2", "SUMMARY:Zeugnisse", "DTSTART;VALUE=DATE:20270129"]).split("\r\n", 1)[1]
    data = zipped({"Takeout/Kalender/family@group.ics": FAMILY, "Takeout/Kalender/work.ics": ics(["UID:w1", "SUMMARY:Team day", "DTSTART:20270115T090000"]),
                   "Takeout/Kalender/schule.ics": school, "__MACOSX/._family.ics": b"\x00\x05junk", "notes.txt": "not a calendar",
                   "broken.csv": "no;dates\nhere;there\n"})
    r = c.post("/api/imports/read", files={"file": ("export.zip", data, "application/zip")}, data={"source": "Google"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert sorted(x["title"] for x in body["rows"]) == ["Elternabend", "Oma Geburtstag", "Team day", "Zeugnisse"]
    assert {k: body["info"][k] for k in ("past", "files", "unread", "twice")} == {"past": 0, "files": 3, "unread": 1, "twice": 0}
    assert body["info"]["calendars"] == [{"name": "family@group", "rows": 1}, {"name": "work", "rows": 1}, {"name": "Schule Mia", "rows": 2}]
    assert next(x for x in body["rows"] if x["title"] == "Oma Geburtstag")["repeat"] == "yearly"


def test_the_past_year_can_be_included(client):
    c, _ = client
    months_ago = date.today() - timedelta(days=100)
    text = ics(["UID:o", "SUMMARY:Sommerfest", f"DTSTART;VALUE=DATE:{months_ago:%Y%m%d}"],
               ["UID:n", "SUMMARY:Next", f"DTSTART;VALUE=DATE:{date.today() + timedelta(days=5):%Y%m%d}"]).encode()
    read = lambda **extra: c.post("/api/imports/read", files={"file": ("p.ics", text)}, data={"source": "P", **extra}).json()  # noqa: E731
    assert [x["title"] for x in read()["rows"]] == ["Next"] and read()["info"]["past"] == 1
    assert [x["title"] for x in read(past="year")["rows"]] == ["Sommerfest", "Next"]


def test_a_reimport_with_a_moved_event_replaces_it(client):
    c, path = client
    first, later = date.today() + timedelta(days=10), date.today() + timedelta(days=12)
    def read(day):
        text = ics(["UID:arzt@icloud", "SUMMARY:Kinderarzt", f"DTSTART:{day:%Y%m%d}T090000"]).encode()
        return c.post("/api/imports/read", files={"file": ("p.ics", text)}, data={"source": "iCloud"}).json()
    c.post("/api/imports/save", json={"source": "iCloud", "rows": read(first)["rows"]})
    moved = read(later)["rows"]
    assert [(r["status"], r["starts_on"]) for r in moved] == [("changed", later.isoformat())]
    c.post("/api/imports/save", json={"source": "iCloud", "rows": moved})
    con = db.connect(path / "household.db")
    assert [tuple(r) for r in con.execute("SELECT starts_on FROM events WHERE removed_at IS NULL")] == [(later.isoformat(),)]


def test_several_files_at_once_and_an_entry_in_two_of_them_comes_once(client):
    c, _ = client
    r = c.post("/api/imports/read", files=[("file", ("family.ics", FAMILY.encode())), ("file", ("work.ics", WORK.encode()))], data={"source": "Phone"})
    assert r.status_code == 200, r.text
    assert sorted(x["title"] for x in r.json()["rows"]) == ["Oma Geburtstag", "Team day"] and r.json()["info"]["twice"] == 1


def test_a_broken_or_huge_zip_and_too_many_files_are_refused(client, monkeypatch):
    c, _ = client
    assert c.post("/api/imports/read", files={"file": ("x.zip", b"PK\x03\x04 not really")}).json()["detail"] == "bad_zip"
    monkeypatch.setattr(imports, "ZIP_MOST", 1000)
    big = zipped({"a.ics": FAMILY + " " * 2000})
    assert c.post("/api/imports/read", files={"file": ("x.zip", big)}).status_code == 413
    many = [("file", (f"{i}.ics", FAMILY.encode())) for i in range(21)]
    assert c.post("/api/imports/read", files=many).json()["detail"] == "too_many_files"


def test_a_file_of_only_old_entries_says_so(client):
    c, _ = client
    r = c.post("/api/imports/read", files={"file": ("old.ics", ics(["UID:o", "SUMMARY:Old", "DTSTART;VALUE=DATE:20200101"]).encode())})
    assert (r.status_code, r.json()["detail"]) == (422, "no_entries_old")


def test_dates_of_a_rule_save_as_single_events_and_import_again_as_same(client):
    c, path = client
    start = date.today() + timedelta(days=3)
    text = ics(["UID:bi", "SUMMARY:Elternabend", f"DTSTART;VALUE=DATE:{start:%Y%m%d}", "RRULE:FREQ=WEEKLY;INTERVAL=2;COUNT=3"]).encode()
    read = lambda: c.post("/api/imports/read", files={"file": ("p.ics", text)}, data={"source": "Phone"}).json()  # noqa: E731
    rows = read()["rows"]
    assert len(rows) == 3 and {r["uid"] for r in rows} == {f"bi#{start + timedelta(weeks=2 * i)}" for i in range(3)}
    assert c.post("/api/imports/save", json={"source": "Phone", "rows": rows}).status_code == 201
    con = db.connect(path / "household.db")
    assert con.execute("SELECT COUNT(*) FROM events WHERE repeat = 'none' AND removed_at IS NULL").fetchone()[0] == 3
    again = read()
    assert [r["status"] for r in again["rows"]] == ["same"] * 3 and again["gone"] == []


def test_a_past_entry_left_out_of_a_new_reading_is_not_gone(client):
    c, path = client
    soon = date.today() + timedelta(days=2)
    text = ics(["UID:a", "SUMMARY:Soon", f"DTSTART;VALUE=DATE:{soon:%Y%m%d}"]).encode()
    rows = c.post("/api/imports/read", files={"file": ("p.ics", text)}, data={"source": "Phone"}).json()["rows"]
    c.post("/api/imports/save", json={"source": "Phone", "rows": rows})
    con = db.connect(path / "household.db")
    long_ago = (date.today() - timedelta(days=90)).isoformat()
    con.execute("UPDATE imported_rows SET starts_on = ?", (long_ago,))  # as if it had passed long ago
    con.commit()
    later = ics(["UID:b", "SUMMARY:Next", f"DTSTART;VALUE=DATE:{soon:%Y%m%d}"]).encode()
    assert c.post("/api/imports/read", files={"file": ("p.ics", later)}, data={"source": "Phone"}).json()["gone"] == []


def test_the_old_one_step_import_still_works_for_a_page_opened_before_the_update(client):
    c, _ = client
    send = lambda: c.post("/api/calendar/import", files={"file": ("c.ics", FAMILY.encode())}).json()  # noqa: E731
    assert send() == {"added": 1, "skipped": 0} and send() == {"added": 0, "skipped": 1}


def test_a_yearly_or_monthly_repeat_is_an_event_not_a_routine(client):
    c, _ = client
    text = ics(["UID:b", "SUMMARY:Oma", "DTSTART;VALUE=DATE:20270302", "RRULE:FREQ=YEARLY"],
               ["UID:s", "SUMMARY:Schwimmen", "DTSTART:20270104T170000", "RRULE:FREQ=WEEKLY"],
               ["UID:d", "SUMMARY:Zähne putzen", "DTSTART:20270104T200000", "RRULE:FREQ=DAILY"]).encode()
    rows = c.post("/api/imports/read", files={"file": ("p.ics", text)}, data={"source": "Phone"}).json()["rows"]
    assert [(r["kind"], r["choice"]) for r in rows] == [("event", "event"), ("repeat", "routine"), ("repeat", "routine")]
    r = c.post("/api/imports/save", json={"source": "Phone", "rows": [rows[0] | {"choice": "routine"}]})
    assert (r.status_code, r.json()["detail"]) == (422, "row_0_routine_weekly")
    assert c.post("/api/imports/save", json={"source": "Phone", "rows": rows}).status_code == 201
    routines = {x["name"]: x["days"] for x in c.get("/api/routines").json()}
    assert routines == {"Schwimmen": "0", "Zähne putzen": "0,1,2,3,4,5,6"}
