# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for waste, split from the old test_app.py (R3)."""
from shared import *  # noqa: F403

from household import worded


def test_code_reads_every_bin_of_a_calendar_pdf_on_its_day():
    found = waste.read_pdf(calendar_pdf(NEXT, [1, 5], CALENDAR), waste.defaults()["bins"])
    assert found["year"] == NEXT and found["method"] == "pdf"
    assert [(r["day"], r["bin"]) for r in found["rows"]] == [
        (f"{NEXT}-01-07", "rest"), (f"{NEXT}-01-07", "yellow"), (f"{NEXT}-01-14", "bio"), (f"{NEXT}-01-20", None),
        (f"{NEXT}-05-04", "bio"), (f"{NEXT}-05-04", "yellow"), (f"{NEXT}-05-31", "paper")]
    unknown = next(r for r in found["rows"] if r["bin"] is None)
    assert unknown["flag"] == "unknown_colour" and unknown["color"] == "#c81ec8"  # a person names it
    # A family whose company draws Bio brown changes the colour, and the same picture is read as theirs.
    bins = waste.defaults()["bins"]
    next(b for b in bins if b["key"] == "rest")["color"] = "#c81ec8"
    assert [r["bin"] for r in waste.read_pdf(calendar_pdf(NEXT, [1], CALENDAR), bins)["rows"] if r["day"].endswith("-01-20")] == ["rest"]
    with pytest.raises(waste.WasteError):
        waste.read_pdf(calendar_pdf(NEXT, [1], {}), bins)


def test_a_calendar_becomes_reminders_the_evening_before_for_the_chosen_bins(client):
    c, folder = client
    dad = c.post("/api/people", json={"name": "Dad"}).json()["id"]
    read = c.post("/api/waste/read", files={"file": ("k.pdf", calendar_pdf(NEXT, [1, 5], CALENDAR), "application/pdf")}).json()
    assert read["method"] == "pdf" and len(read["rows"]) == 7
    settings = c.get("/api/waste").json()["settings"]
    for b in settings["bins"]:
        b["on"] = b["key"] in ("bio", "yellow")
    settings["person_id"] = dad
    assert c.put("/api/settings/waste?language=de", json=settings).status_code == 200
    rows = [{"day": r["day"], "bin": r["bin"]} for r in read["rows"] if r["bin"]]
    assert c.post("/api/waste/pickups", json={"rows": rows, "source": "pdf", "language": "de"}).json() == {"added": 6}
    conn = db.connect(folder / "household.db")
    tasks = lambda: {r["due_on"]: (r["title"], r["person_id"]) for r in conn.execute("SELECT * FROM tasks WHERE status = 'open'")}  # noqa: E731
    assert sorted(tasks()) == [f"{NEXT}-01-06", f"{NEXT}-01-13", f"{NEXT}-05-03"]  # the day before each, chosen bins only
    assert all(person == dad for _, person in tasks().values())
    assert tasks()[f"{NEXT}-01-06"][0] == f"Gelbe Tonne rausstellen (Abholung {waste.WEEKDAY_NAMES['de'][date(NEXT, 1, 7).weekday()]} 7.1.)"
    assert tasks()[f"{NEXT}-05-03"][0].startswith("Gelbe Tonne und Biotonne rausstellen")  # one task for the evening
    assert f"{NEXT}-05-30" not in tasks()  # paper isn't chosen
    # Everyone sees them on the calendar, the chosen person on Home.
    assert any(t["title"].startswith("Gelbe Tonne und Biotonne") for t in c.get(f"/api/agenda?first={NEXT}-05-03&last={NEXT}-05-03").json()["days"][0]["tasks"])
    # Paper switched on brings its reminder; off again takes it away, and on again brings it back.
    for on in (True, False, True):
        next(b for b in settings["bins"] if b["key"] == "paper")["on"] = on
        c.put("/api/settings/waste?language=de", json=settings)
        assert (f"{NEXT}-05-30" in tasks()) is on
    # A moved day moves its reminder; a removed one takes it away.
    pickups = {(p["day"], p["bin"]): p["id"] for p in c.get("/api/waste").json()["pickups"]}
    c.put(f"/api/waste/pickups/{pickups[(f'{NEXT}-01-14', 'bio')]}?language=de", json={"day": f"{NEXT}-01-15", "bin": "bio"})
    assert f"{NEXT}-01-13" not in tasks() and f"{NEXT}-01-14" in tasks()
    c.delete(f"/api/waste/pickups/{pickups[(f'{NEXT}-01-07', 'yellow')]}?language=de")
    assert f"{NEXT}-01-06" not in tasks()  # Restmüll is still there, but not chosen
    # A reminder a person ticked stays done, even when settings change.
    tid = conn.execute("SELECT id FROM tasks WHERE due_on = ? AND status = 'open'", (f"{NEXT}-05-03",)).fetchone()[0]
    c.post(f"/api/tasks/{tid}/done", json={"person_id": dad})
    c.put("/api/settings/waste?language=en", json=settings)
    assert f"{NEXT}-05-03" not in tasks()
    # Reading the same calendar again with replace doesn't double anything.
    again = c.post("/api/waste/pickups", json={"rows": rows, "source": "pdf", "replace": True, "language": "de"}).json()
    assert len(c.get("/api/waste").json()["pickups"]) == 6 and again["added"] == 6


def test_waste_settings_are_checked(client):
    c, _ = client
    s = c.get("/api/waste").json()["settings"]
    assert s["provider"] == "alba" and [b["key"] for b in s["bins"]] == ["rest", "yellow", "bio", "paper"]
    assert c.put("/api/settings/waste", json=s | {"bins": s["bins"] + [s["bins"][0]]}).status_code == 422
    assert c.put("/api/settings/waste", json=s | {"person_id": 999}).status_code == 404
    assert c.put("/api/settings/waste", json=s | {"bins": [s["bins"][0] | {"color": "red"}]}).status_code == 422
    assert c.post("/api/waste/pickups", json={"rows": [{"day": f"{NEXT}-01-01", "bin": "glass"}]}).status_code == 422


def test_a_photo_is_read_by_the_ai_and_the_ai_can_look_over_a_pdf(client):
    c, _ = client
    reading = {"rows": [{"date": f"14.01.{NEXT}", "bins": ["Biotonne", "Wertstoffe"]}, {"date": f"20.01.{NEXT}", "bins": ["Glas"]},
                        {"date": "kein Datum", "bins": ["grey"]}]}
    rows = waste.parse_reading(reading, waste.defaults()["bins"], NEXT)
    assert [(r["day"], r["bin"], r["flag"]) for r in rows] == [(f"{NEXT}-01-14", "bio", None), (f"{NEXT}-01-14", "yellow", None), (f"{NEXT}-01-20", None, "unknown_bin")]
    assert waste.bin_for("blue", waste.defaults()["bins"]) == "paper" and waste.bin_for("Papier", waste.defaults()["bins"]) == "paper"
    photo = io.BytesIO()
    Image.new("RGB", (300, 200), "white").save(photo, "JPEG")
    FakeReader.waste_seen = {"rows": [{"date": f"7.1.{NEXT}", "bins": ["grau"]}]}
    got = c.post("/api/waste/read", files={"file": ("k.jpg", photo.getvalue(), "image/jpeg")}).json()
    assert got["method"] == "photo" and [(r["day"], r["bin"]) for r in got["rows"]] == [(f"{NEXT}-01-07", "rest")]
    # The check: one month at a time; it agrees on 7 January grey, misses the rest, and sees a 7 May that isn't there.
    FakeReader.waste_seen = {"rows": [{"date": "7", "bins": ["grey"]}]}
    check = c.post("/api/waste/check", files={"file": ("k.pdf", calendar_pdf(NEXT, [1, 5], CALENDAR), "application/pdf")}).json()
    assert check["agree"] == [f"{NEXT}-01-07|rest"] and f"{NEXT}-01-14|bio" in check["missed"]
    assert [(x["day"], x["bin"]) for x in check["extra"]] == [(f"{NEXT}-05-07", "rest")]
    assert c.post("/api/waste/check", files={"file": ("k.jpg", photo.getvalue(), "image/jpeg")}).status_code == 422



def test_bin_questions_are_answered_from_the_saved_calendar(asked):
    c, reader, _ = asked
    # Nothing saved yet: it says where to read the calendar, never a guess.
    r = asks(c, reader, "Wann wird die Biotonne abgeholt?", "de", action="chat")
    assert r["kind"] == "answer" and r["open"] == "waste" and "Mehr, Müllabfuhr" in r["text"]
    today = date.today()
    soon = [today + timedelta(days=n) for n in (1, 3, 8, 15)]
    rows = [{"day": soon[0].isoformat(), "bin": "rest"}, {"day": soon[1].isoformat(), "bin": "bio"}, {"day": soon[1].isoformat(), "bin": "yellow"},
            {"day": soon[2].isoformat(), "bin": "paper"}, {"day": soon[3].isoformat(), "bin": "bio"}]
    c.post("/api/waste/pickups", json={"rows": rows, "language": "de"})
    day = lambda d: f"{waste.WEEKDAY_NAMES['de'][d.weekday()]} {d.strftime('%d.%m.%Y')}"  # noqa: E731
    # The model took it for small talk, as it did; code knows it's about the bins.
    r = asks(c, reader, "Wann wird die Biotonne abgeholt?", "de", action="chat")
    assert r["text"] == f"Biotonne wird als Nächstes am {day(soon[1])} abgeholt. Danach:" and r["rows"][0]["sub"] == day(soon[3])
    r = asks(c, reader, "Wann kommt die gelbe Tonne?", "de", action="calendar_query")
    assert r["text"] == f"Gelbe Tonne wird als Nächstes am {day(soon[1])} abgeholt."
    # Two bins asked about: each its own next day, never the first bin's day for both.
    r = asks(c, reader, "when is the next paper and organic waste bin?", action="waste_query")
    en = lambda d: f"{waste.WEEKDAY_NAMES['en'][d.weekday()]} {d.strftime('%d/%m/%Y')}"  # noqa: E731
    assert r["text"] == "Next collections:" and [(x["text"], x["sub"]) for x in r["rows"]] == [("Organic waste", en(soon[1])), ("Paper", en(soon[2]))]
    r = asks(c, reader, "Welche Tonne muss morgen raus?", "de", action="waste_query")
    assert r["text"] == f"Abholung am {day(soon[0])} (morgen):" and r["rows"][0]["text"] == "Restmüll"
    assert asks(c, reader, "Wer muss die Tonnen rausstellen?", "de", action="chat")["text"].startswith("Die ganze Familie stellt die Tonnen raus")
    ws = c.get("/api/waste").json()["settings"]
    ws["person_ids"] = [c.post("/api/people", json={"name": n}).json()["id"] for n in ("Ali", "Bea")]
    c.put("/api/settings/waste", json=ws)
    assert asks(c, reader, "Wer muss die Tonnen rausstellen?", "de", action="chat")["text"].startswith("Ali und Bea stellen die Tonnen raus.")
    c.put("/api/settings/waste", json=ws | {"person_ids": []})
    r = asks(c, reader, "when is the rubbish collected?", action="chat")
    assert r["text"].startswith("Next collection:") and "General waste" in r["text"]
    # A how-to question stays help, and doing something with a bin word stays what it was.
    assert asks(c, reader, "Wie lese ich den Entsorgungskalender ein?", "de", action="app_help", topic="calendar")["open"] == "waste"
    assert asks(c, reader, "Wie lese ich den Entsorgungskalender ein?", "de", action="app_help", topic="calendar")["guide"] == "waste"
    assert asks(c, reader, "Müllbeutel kaufen", "de", action="shopping_add", product="Müllbeutel")["kind"] == "confirm"


def test_bin_collection_writes_are_all_or_nothing(client):
    c, folder = client
    settings = c.get("/api/waste").json()["settings"]
    for b in settings["bins"]:
        b["on"] = False
    c.put("/api/settings/waste", json=settings)
    rows = [{"day": f"{NEXT}-01-07", "bin": "bio"}, {"day": f"{NEXT}-01-14", "bin": "bio"}]
    assert c.post("/api/waste/pickups", json={"rows": rows, "source": "pdf"}).json() == {"added": 2}
    for b in settings["bins"]:
        b["on"] = b["key"] == "bio"
    all_or_nothing(folder, "INSERT ON tasks", "1", lambda: c.put("/api/settings/waste", json=settings))
    c.put("/api/settings/waste", json=settings)
    more = [{"day": f"{NEXT}-01-21", "bin": "bio"}]
    all_or_nothing(folder, "INSERT ON tasks", "1", lambda: c.post("/api/waste/pickups", json={"rows": more, "source": "pdf"}))
    first = c.get("/api/waste").json()["pickups"][0]["id"]
    all_or_nothing(folder, "UPDATE ON tasks", "1", lambda: c.put(f"/api/waste/pickups/{first}", json={"day": f"{NEXT}-01-08", "bin": "bio"}))
    all_or_nothing(folder, "UPDATE ON tasks", "1", lambda: c.delete(f"/api/waste/pickups/{first}"))


def test_bin_reminders_speak_the_readers_language(client):
    """Made by a German phone, a bin reminder reads in English for someone who reads English, and back."""
    c, folder = client
    anna = c.post("/api/people", json={"name": "Anna", "language": "en"}).json()["id"]
    settings = c.get("/api/waste").json()["settings"]
    for b in settings["bins"]:
        b["on"] = b["key"] == "bio"
    c.put("/api/settings/waste?language=de", json=settings)
    c.post("/api/waste/pickups", json={"rows": [{"day": f"{NEXT}-01-14", "bin": "bio"}], "source": "pdf", "language": "de"})
    span = f"first={NEXT}-01-13&last={NEXT}-01-13"
    assert c.get(f"/api/agenda?{span}").json()["days"][0]["tasks"][0]["title"].startswith("Biotonne rausstellen")  # nobody signed in: as saved
    c.post("/api/session", json={"person_id": anna})
    assert c.get(f"/api/agenda?{span}").json()["days"][0]["tasks"][0]["title"].startswith("Put out Organic")
    conn = db.connect(folder / "household.db")
    tid = conn.execute("SELECT id FROM tasks WHERE status = 'open'").fetchone()[0]
    assert worded.in_language(conn, [{"id": tid, "title": "x"}], "de")[0]["title"].startswith("Biotonne rausstellen")


def test_check_up_reminders_speak_the_readers_language_too(client):
    c, folder = client
    c.post("/api/people", json={"name": "Hanna", "language": "de"})
    selim = c.post("/api/people", json={"name": "Selim", "language": "de"}).json()["id"]
    c.post("/api/kids", json={"person_id": selim, "born_on": "2025-01-10", "language": "de"})
    conn = db.connect(folder / "household.db")
    rows = [dict(r) for r in conn.execute("SELECT t.id, t.title FROM tasks t JOIN child_checks k ON k.task_id = t.id WHERE t.status = 'open'")]
    assert rows and all("buchen" in r["title"] for r in rows)
    assert all(r["title"].startswith("Book") for r in worded.in_language(conn, rows, "en"))


@pytest.mark.parametrize("text, keys", [
    ("when is next paper and waste bins", ["rest", "paper"]), ("the rubbish bin", ["rest"]), ("wann kommt die Mülltonne", ["rest"]),
    ("when is the organic waste bin", ["bio"]), ("wann kommt die Biomülltonne", ["bio"]), ("when is the next waste collection", [])])
def test_plain_waste_is_the_general_waste_bin(text, keys):
    """Asked by the family on 2026-11-25: "paper and waste bins" answered paper only. Waste with no other kind before it
    is the general waste; "the next waste collection" alone still means every bin."""
    bins = [{"key": k, "name_de": d, "name_en": e} for k, d, e in (("rest", "Restmüll", "General waste"), ("bio", "Biotonne", "Organic waste"),
                                                                     ("paper", "Papier", "Paper"), ("yellow", "Gelbe Tonne", "Yellow bin"))]
    assert sorted(waste.bins_named(text, bins)) == sorted(keys)
