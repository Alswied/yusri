# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for routines, split from the old test_app.py (R3)."""
import os

from shared import *  # noqa: F403
from household import routine_icons
from household.schemas import RoutineIn


def test_new_routines_default_to_no_stars():
    assert RoutineIn.model_fields["stars"].default == 0


def test_routine_api_default_is_no_stars(client):
    c, _ = client
    routine_id = gym(c)
    saved = next(routine for routine in c.get("/api/routines?month=2026-01").json() if routine["id"] == routine_id)
    assert saved["stars"] == 0


def test_custom_routine_png_is_validated_private_and_kept_in_the_routines_file(client):
    c, folder = client
    routine_id = gym(c, name="Water the plants")
    image = Image.new("RGBA", (24, 24), (150, 90, 60, 180))
    output = io.BytesIO()
    image.save(output, format="PNG")
    uploaded = c.post(f"/api/routines/{routine_id}/icon", files={"file": ("plant.png", output.getvalue(), "image/png")})
    assert uploaded.status_code == 200
    saved = next(routine for routine in c.get("/api/routines").json() if routine["id"] == routine_id)
    assert saved["has_custom_icon"] is True
    media = c.get(f"/api/routines/{routine_id}/icon")
    assert media.status_code == 200 and media.headers["content-type"] == "image/png"
    assert Image.open(io.BytesIO(media.content)).mode == "RGBA"
    exported = c.get("/api/export/routines.json").json()
    exported_icon=next(item for item in exported["routines"] if item["name"] == "Water the plants")["custom_icon_png"]
    assert exported_icon
    target=folder/"restore"/"household.db"
    db.create(target)
    restored=db.connect(target)
    routines.import_all(restored,exported,db.now())
    assert restored.execute("SELECT length(image) FROM routine_custom_icons").fetchone()[0] > 0
    restored.close()

    removed = c.delete(f"/api/routines/{routine_id}/icon")
    assert removed.status_code == 200 and c.get(f"/api/routines/{routine_id}/icon").status_code == 404
    saved = next(routine for routine in c.get("/api/routines").json() if routine["id"] == routine_id)
    assert saved["has_custom_icon"] is False


def test_custom_routine_png_rejects_packaged_activities_bad_images_oversize_and_dimensions(client):
    c, _ = client
    packaged = gym(c, name="routine_preset_brush_teeth")
    custom = gym(c, name="Water the plants")
    def valid_request(name, data):
        return c.post(f"/api/routines/{name}/icon", files={"file": ("icon.png", data, "image/png")})
    assert valid_request(packaged, b"ignored").status_code == 409
    assert valid_request(custom, b"not png").status_code == 422
    assert valid_request(custom, b"x" * (10 * 1024 * 1024 + 1)).status_code == 413
    jpeg = io.BytesIO()
    Image.new("RGB", (40, 40), (255, 0, 0)).save(jpeg, format="JPEG")
    assert valid_request(custom, jpeg.getvalue()).status_code == 422  # PNG only


def test_a_big_routine_png_is_scaled_down_to_312_px_and_always_fits(client):
    c, _ = client
    custom = gym(c, name="Water the plants")
    wide = io.BytesIO()
    Image.new("RGBA", (1000, 600), (20, 160, 90, 255)).save(wide, format="PNG")
    assert c.post(f"/api/routines/{custom}/icon", files={"file": ("big.png", wide.getvalue(), "image/png")}).status_code == 200
    kept = Image.open(io.BytesIO(c.get(f"/api/routines/{custom}/icon").content))
    assert kept.size == (312, 187)  # its shape stays
    # A busy picture, heavier than 312 KB even at 312 px, is kept with 256 colours instead of refused.
    noisy = Image.frombytes("RGBA", (1200, 1200), os.urandom(1200 * 1200 * 4))
    heavy = io.BytesIO()
    noisy.save(heavy, format="PNG")
    assert len(heavy.getvalue()) > 312 * 1024
    assert c.post(f"/api/routines/{custom}/icon", files={"file": ("noisy.png", heavy.getvalue(), "image/png")}).status_code == 200
    stored = c.get(f"/api/routines/{custom}/icon").content
    assert len(stored) <= 312 * 1024 and max(Image.open(io.BytesIO(stored)).size) == 312


def test_a_routine_is_due_on_its_days():
    r = plan_of()
    assert routines.is_due(r, date(2026, 1, 5)) and routines.is_due(r, date(2026, 1, 7))
    assert not routines.is_due(r, date(2026, 1, 6))
    assert not routines.is_due(r, date(2025, 12, 29))  # before it starts
    assert not routines.is_due(plan_of(ends_on="2026-01-06"), date(2026, 1, 7))


def test_every_second_week_counts_from_the_first_week():
    r = plan_of(weeks="other")
    assert routines.is_due(r, date(2026, 1, 5)) and not routines.is_due(r, date(2026, 1, 12)) and routines.is_due(r, date(2026, 1, 19))


def test_chosen_weeks_of_the_month():
    r = plan_of(weeks="1,3")
    assert routines.is_due(r, date(2026, 2, 2))  # the 2nd is in week 1
    assert not routines.is_due(r, date(2026, 2, 9)) and routines.is_due(r, date(2026, 2, 16))


def test_a_month_counts_only_what_was_ticked(client):
    c, _ = client
    rid = gym(c, duration_minutes=60)
    for day in ("2026-01-05", "2026-01-07"):
        assert c.put(f"/api/routines/{rid}/days/{day}", json={"done": True}).status_code == 200
    c.put(f"/api/routines/{rid}/days/2026-01-10", json={"done": True})  # a Saturday, not planned
    p = c.get("/api/routines?month=2026-01").json()[0]["progress"]
    assert (p["planned"], p["planned_so_far"], p["done"], p["extra"], p["minutes"]) == (8, 8, 2, 1, 180)
    assert p["percent"] == 25
    day = next(d for d in p["days"] if d["date"] == "2026-01-05")
    assert (day["due"], day["done"], day["done_count"], day["total"]) == (True, True, 1, 1)


def test_a_tick_can_be_taken_back(client):
    c, _ = client
    rid = gym(c)
    c.put(f"/api/routines/{rid}/days/2026-01-05", json={"done": True})
    c.put(f"/api/routines/{rid}/days/2026-01-05", json={"done": False})
    assert c.get("/api/routines?month=2026-01").json()[0]["progress"]["done"] == 0


def test_a_future_day_cant_be_ticked(client):
    c, _ = client
    rid = gym(c)
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    r = c.put(f"/api/routines/{rid}/days/{tomorrow}", json={"done": True})
    assert (r.status_code, r.json()["detail"]) == (422, "future_day")
    assert c.put(f"/api/routines/{rid}/days/soon", json={"done": True}).status_code == 422


def test_today_lists_what_is_due_and_whether_it_is_done(client):
    c, _ = client
    today = date.today()
    rid = gym(c, days=[today.weekday()], starts_on=today.isoformat())
    gym(c, name="Other day", days=[(today.weekday() + 1) % 7], starts_on=today.isoformat())
    assert [(r["name"], r["done_count"], r["total"]) for r in c.get("/api/routines/today").json()] == [("Gym", 0, 1)]
    c.put(f"/api/routines/{rid}/days/{today.isoformat()}", json={"done": True})
    assert c.get("/api/routines/today").json()[0]["done_count"] == 1


def test_a_month_in_progress_only_counts_days_so_far(client):
    c, _ = client
    today = date.today()
    gym(c, days=[0, 1, 2, 3, 4, 5, 6], starts_on=today.isoformat())
    p = c.get("/api/routines").json()[0]["progress"]
    assert p["planned_so_far"] == 1 and p["planned"] >= 1 and p["percent"] == 0


def test_the_streak_doesnt_break_on_today():
    done = {"2026-01-05": {""}, "2026-01-07": {""}, "2026-01-12": {""}}
    assert routines.streak(plan_of(), done, date(2026, 1, 14)) == 3
    assert routines.streak(plan_of(), done, date(2026, 1, 15)) == 0  # the 14th was missed


def test_a_routine_is_checked(client):
    c, _ = client
    bad = [{"name": " ", "days": [0]}, {"name": "x", "days": []}, {"name": "x", "days": [7]}, {"name": "x", "days": [0], "weeks": "6"},
           {"name": "x", "days": [0], "start_time": "25:00"}, {"name": "x", "days": [0], "duration_minutes": 0},
           {"name": "x", "days": [0], "starts_on": "2026-02-01", "ends_on": "2026-01-01"}]
    for body in bad:
        assert c.post("/api/routines", json=body).status_code == 422, body


def test_a_routine_can_be_changed_and_removed_keeping_its_ticks(client):
    c, folder = client
    rid = gym(c)
    c.put(f"/api/routines/{rid}/days/2026-01-05", json={"done": True})
    assert c.put(f"/api/routines/{rid}", json={"name": "Swim", "days": [5], "weeks": "other", "start_time": "18:00", "duration_minutes": 45}).status_code == 200
    now = c.get("/api/routines").json()[0]
    assert (now["name"], now["days"], now["weeks"], now["start_time"], now["duration_minutes"], now["starts_on"]) == ("Swim", "5", "other", "18:00", 45, "2026-01-05")
    assert c.delete(f"/api/routines/{rid}").status_code == 200
    assert c.get("/api/routines").json() == []
    assert c.delete(f"/api/routines/{rid}").status_code == 404
    conn = sqlite3.connect(folder / "household.db")
    assert conn.execute("SELECT COUNT(*) FROM routine_ticks").fetchone()[0] == 1


def test_routines_follow_the_person(client):
    c, _ = client
    a = c.post("/api/people", json={"name": "Mia"}).json()["id"]
    b = c.post("/api/people", json={"name": "Ben"}).json()["id"]
    gym(c, name="Mia's", person_id=a)
    gym(c, name="Family walk")
    assert [r["name"] for r in c.get(f"/api/routines?person_id={b}").json()] == ["Family walk"]
    assert sorted(r["name"] for r in c.get(f"/api/routines?person_id={a}").json()) == ["Family walk", "Mia's"]
    assert c.get("/api/routines?month=2026-13").status_code == 422


def test_asking_about_a_routine_is_answered_from_the_ticks(asked):
    c, reader, _ = asked
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    last_monday = monday - timedelta(days=7)
    rid = gym(c, days=[0, 2, 4], starts_on=(monday - timedelta(days=21)).isoformat(), duration_minutes=60)
    c.put(f"/api/routines/{rid}/days/{last_monday.isoformat()}", json={"done": True})
    c.put(f"/api/routines/{rid}/days/{(last_monday + timedelta(days=2)).isoformat()}", json={"done": True})
    r = asks(c, reader, "how is my progress last week for the gym?", action="routine_query", product="gym")
    assert r["kind"] == "answer" and r["open"] == "routines"
    assert r["rows"] == [{"text": "Gym", "sub": "2 of 3 planned days done (67 %) · 2 h"}]
    german = asks(c, reader, "wie war letzte Woche das Gym?", "de", action="routine_query", product="Gym")
    assert german["rows"][0]["sub"] == "2 von 3 geplanten Tagen erledigt (67 %) · 2 Std."


def test_a_routine_can_have_several_times_a_day(client):
    c, _ = client
    rid = gym(c, name="Stretching", days=[0, 1, 2, 3, 4, 5, 6], slots=FIVE_TIMES)
    for slot in ("One", "Two", "Three"):
        assert c.put(f"/api/routines/{rid}/days/2026-01-05", json={"done": True, "slot": slot}).status_code == 200
    day = c.get("/api/routines/on/2026-01-05").json()[0]
    assert (day["done_count"], day["total"]) == (3, 5)
    assert [s["done"] for s in day["slots"]] == [True, True, True, False, False]
    p = c.get("/api/routines?month=2026-01").json()[0]["progress"]
    assert (p["planned"], p["done"], p["times_a_day"]) == (135, 3, 5)  # 27 days from the 5th
    assert p["days"][4]["done"] is False and p["days"][4]["done_count"] == 3
    assert c.put(f"/api/routines/{rid}/days/2026-01-05", json={"done": True, "slot": "Lunch"}).status_code == 422
    assert c.put(f"/api/routines/{rid}/days/2026-01-05", json={"done": True}).status_code == 422


def test_a_day_only_counts_towards_the_streak_when_every_time_is_done():
    several = plan_of(slots=json.dumps(FIVE_TIMES), days="0,1,2,3,4,5,6")
    full = {"One", "Two", "Three", "Four", "Five"}
    assert routines.streak(several, {"2026-01-05": full, "2026-01-06": full}, date(2026, 1, 7)) == 2
    assert routines.streak(several, {"2026-01-05": full, "2026-01-06": {"One"}}, date(2026, 1, 7)) == 0


def test_a_chosen_date_shows_what_is_planned(client):
    c, _ = client
    gym(c, days=[0])  # Mondays
    assert [r["name"] for r in c.get("/api/routines/on/2026-01-05").json()] == ["Gym"]
    assert c.get("/api/routines/on/2026-01-06").json() == []
    assert c.get("/api/routines/on/soon").status_code == 422


def test_two_times_cant_share_a_name(client):
    c, _ = client
    assert c.post("/api/routines", json={"name": "x", "days": [0], "slots": [{"name": "A"}, {"name": "a"}]}).status_code == 422
    assert c.post("/api/routines", json={"name": "x", "days": [0], "slots": [{"name": " "}]}).status_code == 422


def test_asking_about_several_times_a_day_counts_times(asked):
    c, reader, _ = asked
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    rid = gym(c, name="Stretching", days=[0, 1, 2, 3, 4, 5, 6], slots=FIVE_TIMES, starts_on=(monday - timedelta(days=21)).isoformat())
    c.put(f"/api/routines/{rid}/days/{(monday - timedelta(days=7)).isoformat()}", json={"done": True, "slot": "One"})
    r = asks(c, reader, "how was my stretching last week?", action="routine_query", product="stretching")
    assert r["rows"][0]["sub"] == "1 of 35 planned times done (3 %)"


def test_the_file_holds_everything_about_every_routine(client):
    c, _ = client
    filled_routines(c)
    data = c.get("/api/export/routines.json").json()
    assert data["file"] == "yusri-routines" and [r["name"] for r in data["routines"]] == ["Stretching", "Old one"]
    r = data["routines"][0]
    assert (r["person"], r["days"], r["duration_minutes"], r["note"]) == ("Mia", "0,2", 10, "slowly")
    assert r["times"][0] == {"name": "Morning", "time": "07:00"}
    assert r["ticks"][0]["date"] == "2026-01-05" and r["ticks"][0]["time"] == "Morning" and r["ticks"][0]["person"] == "Mia" and r["ticks"][0]["done"] is True
    assert data["routines"][1]["removed_at"]


def test_the_file_is_kept_up_to_date_on_disk(client):
    c, folder = client
    rid = gym(c)
    c.put(f"/api/routines/{rid}/days/2026-01-05", json={"done": True})
    saved = json.loads((folder / "exports" / "routines.json").read_text("utf-8"))
    assert saved["routines"][0]["ticks"][0]["date"] == "2026-01-05"
    assert not (folder / "exports" / "routines.json.new").exists()


def test_a_new_computer_gets_everything_back(tmp_path):
    (tmp_path / "a").mkdir(); (tmp_path / "b").mkdir()
    old = TestClient(create_app(tmp_path / "a", FakeReader()))
    filled_routines(old)
    file = old.get("/api/export/routines.json").content
    new = TestClient(create_app(tmp_path / "b", FakeReader()))
    r = new.post("/api/import/routines", files={"file": ("yusri-routines.json", file)}).json()
    assert (r["added"], r["ticks"]) == (2, 2)
    assert new.get("/api/export/routines.json").json()["routines"] == [x for x in json.loads(file)["routines"]]
    assert [p["name"] for p in new.get("/api/people").json()] == ["Mia"]
    p = new.get("/api/routines?month=2026-01").json()[0]
    assert p["name"] == "Stretching" and p["progress"]["done"] == 1


def test_restoring_twice_changes_nothing_and_a_newer_tick_stays(client):
    c, _ = client
    rid = filled_routines(c)
    file = c.get("/api/export/routines.json").content
    c.put(f"/api/routines/{rid}/days/2026-01-05", json={"done": False, "slot": "Morning"})
    r = c.post("/api/import/routines", files={"file": ("x.json", file)}).json()
    assert (r["added"], r["merged"]) == (0, 2)
    assert c.get("/api/routines?month=2026-01").json()[0]["progress"]["done"] == 0  # the newer untick stands


def test_a_wrong_file_is_refused_and_changes_nothing(client):
    c, _ = client
    filled_routines(c)
    before = c.get("/api/export/routines.json").json()["routines"]
    for bad in (b"hello", b"{}", json.dumps({"file": "other", "version": 1, "routines": []}).encode(),
                json.dumps({"file": "yusri-routines", "version": 1, "routines": [{"name": "x"}]}).encode()):
        assert c.post("/api/import/routines", files={"file": ("x.json", bad)}).status_code == 422, bad
    assert c.get("/api/export/routines.json").json()["routines"] == before


def test_the_csv_has_a_row_for_each_planned_time(client):
    c, _ = client
    today = date.today()
    start = today - timedelta(days=1)
    rid = gym(c, days=[0, 1, 2, 3, 4, 5, 6], starts_on=start.isoformat(), slots=[{"name": "A"}, {"name": "B", "time": "09:00"}], duration_minutes=5)
    c.put(f"/api/routines/{rid}/days/{start.isoformat()}", json={"done": True, "slot": "B"})
    rows = list(csv.reader(io.StringIO(c.get("/api/export/routines.csv").text)))
    assert rows[0][:3] == ["date", "routine", "time_name"] and len(rows) == 5
    assert [start.isoformat(), "Gym", "B", "09:00", "planned", "yes", "5", ""] in rows


def test_restoring_routines_is_all_or_nothing(client):
    c, folder = client
    file = {"file": "yusri-routines", "version": routines.FILE_VERSION, "routines": [
        {"name": "Stretching", "days": "0", "starts_on": "2026-01-01", "ticks": []}, {"name": "Broken"}]}
    before = everything(folder)
    assert c.post("/api/import/routines", files={"file": ("x.json", json.dumps(file).encode())}).status_code == 422
    assert everything(folder) == before  # the first routine went back with the broken second one


def _png(color=(40, 120, 200, 255)):
    output = io.BytesIO()
    Image.new("RGBA", (24, 24), color).save(output, format="PNG")
    return output.getvalue()


def test_a_family_routine_keeps_its_picture_once_for_everyone_who_has_it(client):
    c, _ = client
    made = c.post("/api/routines/family", json={"name": "Feed the cat", "stars": 2})
    assert made.status_code == 201
    fid = made.json()["id"]
    assert c.post("/api/routines/family", json={"name": "feed the CAT"}).status_code == 409
    assert c.post(f"/api/routines/family/{fid}/icon", files={"file": ("cat.png", _png(), "image/png")}).status_code == 200
    listed = c.get("/api/routines/family").json()
    assert [(r["name"], r["stars"], r["has_image"]) for r in listed] == [("Feed the cat", 2, True)]

    ids = [c.post("/api/routines", json={"name": "Feed the cat", "days": [0, 1, 2, 3, 4, 5, 6], "stars": 2,
                                          "family_routine_id": fid}).json()["id"] for _ in range(3)]
    conn = db.connect(client[1] / "household.db")
    assert conn.execute("SELECT count(*) FROM routine_custom_icons").fetchone()[0] == 0  # stored once, not three times
    conn.close()
    saved = {r["id"]: r for r in c.get("/api/routines").json()}
    assert all(saved[rid]["has_custom_icon"] for rid in ids)
    family_png = c.get(f"/api/routines/family/{fid}/icon").content
    assert c.get(f"/api/routines/{ids[0]}/icon").content == family_png

    # A routine's own picture wins over the family one; removing it shows the family picture again.
    own = _png((200, 40, 40, 255))
    assert c.post(f"/api/routines/{ids[1]}/icon", files={"file": ("own.png", own, "image/png")}).status_code == 200
    assert c.get(f"/api/routines/{ids[1]}/icon").content != family_png
    c.delete(f"/api/routines/{ids[1]}/icon")
    assert c.get(f"/api/routines/{ids[1]}/icon").content == family_png

    # The routines file keeps the picture for each routine, so a restore elsewhere still has it.
    exported = c.get("/api/export/routines.json").json()
    assert all(item.get("custom_icon_png") for item in exported["routines"] if item["name"] == "Feed the cat")

    # Taking it off the family list keeps it for the routines that already use it.
    assert c.delete(f"/api/routines/family/{fid}").status_code == 200
    assert c.get("/api/routines/family").json() == []
    assert c.get(f"/api/routines/{ids[2]}/icon").content == family_png
    assert c.post("/api/routines", json={"name": "Feed the cat", "days": [1], "family_routine_id": fid}).status_code == 404


def test_family_routine_pictures_follow_the_same_checks_as_a_routine_picture(client):
    c, _ = client
    packaged = c.post("/api/routines/family", json={"name": "routine_preset_brush_teeth"}).json()["id"]
    custom = c.post("/api/routines/family", json={"name": "Water the plants"}).json()["id"]
    send = lambda fid, data: c.post(f"/api/routines/family/{fid}/icon", files={"file": ("i.png", data, "image/png")})  # noqa: E731
    assert send(packaged, _png()).status_code == 409
    assert send(custom, b"not png").status_code == 422
    assert send(custom, b"x" * (10 * 1024 * 1024 + 1)).status_code == 413
    assert send(999, _png()).status_code == 404
    assert c.post("/api/routines/family", json={"name": "  "}).status_code == 422
    assert c.post("/api/routines/family", json={"name": "Too many", "stars": 11}).status_code == 422


def test_a_child_reaches_family_routines_only_as_far_as_a_parent_allows():
    from household import pin as rights
    see, tick, everything = ({"routines": level} for level in ("see", "tick", "all"))
    for may in (see, tick, everything):
        assert rights.child_may("GET", "/api/routines/family", may)
        assert rights.child_may("GET", "/api/routines/family/3/icon", may)
    for method, path in (("POST", "/api/routines/family"), ("POST", "/api/routines/family/3/icon"), ("PATCH", "/api/routines/family/3"), ("DELETE", "/api/routines/family/3")):
        assert not rights.child_may(method, path, tick)
        assert rights.child_may(method, path, everything)
    assert not rights.child_may("GET", "/api/routines/family", {"routines": "hidden"})


# Hadi, 4 Dec 2026: changing a family routine must not mean removing it and adding it to everyone again.
def test_editing_a_family_routine_changes_it_for_everyone_who_has_it(client):
    c, _ = client
    fid = c.post("/api/routines/family", json={"name": "Feed the cat", "stars": 2}).json()["id"]
    c.post(f"/api/routines/family/{fid}/icon", files={"file": ("cat.png", _png(), "image/png")})
    other = c.post("/api/routines/family", json={"name": "Water plants"}).json()["id"]
    add = lambda **kw: c.post("/api/routines", json={"name": "Feed the cat", "days": [0, 1, 2, 3, 4, 5, 6], "start_time": "07:30",  # noqa: E731
                                                     "stars": 2, "family_routine_id": fid, **kw}).json()["id"]
    plain, renamed, starred = add(), add(name="Cat breakfast"), add(stars=5)
    before = {r["id"]: r for r in c.get("/api/routines").json()}

    assert c.patch(f"/api/routines/family/{fid}", json={"name": "Feed Minka", "stars": 3}).status_code == 200
    assert [(r["name"], r["stars"]) for r in c.get("/api/routines/family").json() if r["id"] == fid] == [("Feed Minka", 3)]
    after = {r["id"]: r for r in c.get("/api/routines").json()}
    assert (after[plain]["name"], after[plain]["stars"]) == ("Feed Minka", 3)
    assert (after[renamed]["name"], after[renamed]["stars"]) == ("Cat breakfast", 3)  # its own name stays
    assert (after[starred]["name"], after[starred]["stars"]) == ("Feed Minka", 5)  # its own stars stay
    for rid in (plain, renamed, starred):  # days, times and the family's order are untouched
        assert {k: after[rid][k] for k in ("days", "start_time", "position", "person_id")} == \
               {k: before[rid][k] for k in ("days", "start_time", "position", "person_id")}

    # A new picture reaches everyone at once, as it is stored one time.
    new_png = _png((10, 200, 90, 255))
    assert c.post(f"/api/routines/family/{fid}/icon", files={"file": ("new.png", new_png, "image/png")}).status_code == 200
    assert c.get(f"/api/routines/{plain}/icon").content == c.get(f"/api/routines/family/{fid}/icon").content

    assert c.patch(f"/api/routines/family/{fid}", json={"name": "water PLANTS", "stars": 1}).status_code == 409
    assert c.patch(f"/api/routines/family/{fid}", json={"name": "  ", "stars": 1}).status_code == 422
    assert c.patch(f"/api/routines/family/{fid}", json={"name": "routine_preset_brush_teeth", "stars": 1}).json()["detail"] == "routine_icon_locked"
    assert c.patch("/api/routines/family/999", json={"name": "X", "stars": 1}).status_code == 404
    c.delete(f"/api/routines/family/{other}")
    assert c.patch(f"/api/routines/family/{other}", json={"name": "X", "stars": 1}).status_code == 404


def test_a_child_cannot_edit_a_family_routine_even_with_full_routines(tmp_path, ollama):
    app = create_app(tmp_path, FakeReader())
    hanna, selim = TestClient(app), TestClient(app)
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "en"}).json()["id"] for n in ("Hanna", "Selim")}
    hanna.post("/api/kids", json={"person_id": ids["Selim"], "born_on": "2018-04-15", "language": "en"})
    hanna.post("/api/session", json={"person_id": ids["Hanna"]})
    selim.post("/api/session", json={"person_id": ids["Selim"]})
    fid = hanna.post("/api/routines/family", json={"name": "Feed the cat", "stars": 2}).json()["id"]
    assert selim.patch(f"/api/routines/family/{fid}", json={"name": "Mine", "stars": 9}).status_code == 403
    assert hanna.put(f"/api/people/{ids['Selim']}/may", json={"by": ids["Hanna"], "may": {"routines": "all"}}).status_code == 200
    assert selim.patch(f"/api/routines/family/{fid}", json={"name": "Mine", "stars": 9}).json()["detail"] == "child_not_allowed"
    assert hanna.get("/api/routines/family").json()[0]["name"] == "Feed the cat"


def test_a_custom_icon_loses_its_plain_white_background_but_keeps_white_in_the_drawing():
    """Icons drawn for a white page showed as a white tile on Yusri's cards (Hadi, 4 Dec 2026)."""
    import io

    from PIL import Image, ImageDraw

    from household import routine_icons

    drawn = Image.new("RGBA", (120, 120), (255, 255, 255, 255))
    pen = ImageDraw.Draw(drawn)
    pen.ellipse((20, 20, 100, 100), fill=(30, 120, 60, 255))
    pen.ellipse((50, 50, 70, 70), fill=(255, 255, 255, 255))  # white inside the drawing
    source = io.BytesIO()
    drawn.save(source, format="PNG")
    kept = Image.open(io.BytesIO(routine_icons.prepare(source.getvalue()))).convert("RGBA").load()
    assert kept[0, 0][3] == 0 and kept[119, 0][3] == 0      # the background is gone
    assert kept[60, 60] == (255, 255, 255, 255)             # white inside the drawing stays
    assert kept[30, 60][3] == 255                           # so does the drawing

    see_through = Image.new("RGBA", (60, 60), (0, 0, 0, 0))
    ImageDraw.Draw(see_through).rectangle((10, 10, 50, 50), fill=(200, 30, 30, 255))
    already = io.BytesIO()
    see_through.save(already, format="PNG")
    same = Image.open(io.BytesIO(routine_icons.prepare(already.getvalue()))).convert("RGBA").load()
    assert same[0, 0] == (0, 0, 0, 0) and same[30, 30] == (200, 30, 30, 255)


def test_a_pale_tile_inside_clear_corners_is_taken_away_too():
    """Several of the family's pictures carry a pale rounded tile inside see-through corners, so no corner can show
    it. Only visible on a theme whose cards aren't near-white, which is why Hadi saw it in Sticker Club alone
    (Hadi, 5 Dec 2026)."""
    import io

    from PIL import Image, ImageDraw

    from household import routine_icons

    drawn = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
    pen = ImageDraw.Draw(drawn)
    pen.rounded_rectangle((8, 8, 111, 111), radius=18, fill=(253, 252, 250, 255))  # the pale tile
    pen.ellipse((30, 30, 90, 90), fill=(30, 120, 60, 255))
    pen.ellipse((52, 52, 68, 68), fill=(255, 255, 255, 255))  # white inside the drawing
    source = io.BytesIO()
    drawn.save(source, format="PNG")
    kept = Image.open(io.BytesIO(routine_icons.prepare(source.getvalue()))).convert("RGBA").load()
    assert kept[0, 0][3] == 0                      # the clear corner stays clear
    assert kept[60, 10][3] == 0                    # the pale tile is gone
    assert kept[60, 60] == (255, 255, 255, 255)    # white inside the drawing stays
    assert kept[60, 35][3] == 255                  # so does the drawing


def test_pictures_saved_earlier_are_cleaned_once_and_only_where_it_helps(tmp_path):
    """Pictures uploaded before 0.1.162 never went through prepare, so they kept their white tile (Hadi, 5 Dec 2026)."""
    import io

    from PIL import Image, ImageDraw

    from household import db, routine_icons

    def png(background, colour=(30, 120, 60, 255)):
        drawn = Image.new("RGBA", (80, 80), background)
        ImageDraw.Draw(drawn).ellipse((20, 20, 60, 60), fill=colour)
        out = io.BytesIO()
        drawn.save(out, format="PNG")
        return out.getvalue()

    path = tmp_path / "household.db"
    db.create(path)
    c = db.connect(path)
    for number, title in ((1, "White one"), (2, "Clean one")):
        c.execute("INSERT INTO routines (id, name, days, starts_on, created_at) VALUES (?, ?, 'all', '2026-12-05', ?)",
                  (number, title, db.now()))
    c.execute("INSERT INTO routine_custom_icons (routine_id, image, created_at) VALUES (1, ?, ?)", (png((255, 255, 255, 255)), db.now()))
    already = png((0, 0, 0, 0))
    c.execute("INSERT INTO routine_custom_icons (routine_id, image, created_at) VALUES (2, ?, ?)", (already, db.now()))
    c.commit()

    looked, cleaned = routine_icons.clean_stored(c)
    assert (looked, cleaned) == (2, 1)
    c.commit()
    white = Image.open(io.BytesIO(c.execute("SELECT image FROM routine_custom_icons WHERE routine_id = 1").fetchone()["image"])).convert("RGBA").load()
    assert white[0, 0][3] == 0 and white[40, 40][3] == 255
    # one that needed nothing is left byte for byte as it was, so nothing is rewritten for the sake of it
    assert c.execute("SELECT image FROM routine_custom_icons WHERE routine_id = 2").fetchone()["image"] == already
    assert routine_icons.clean_stored(c) == (2, 0)  # running again changes nothing
    c.close()


def test_a_picture_that_cannot_be_read_is_left_alone():
    from household import routine_icons
    assert routine_icons.without_background(b"not a picture at all") is None


def _preset_names():
    web = pathlib.Path(routine_icons.__file__).parent / "web" / "i18n"  # noqa: F405
    return {lang: dict(re.findall(r'\b(routine_preset_[a-z_]+):"((?:[^"\\]|\\.)*)"', (web / f"{lang}.js").read_text()))  # noqa: F405
            for lang in ("en", "de", "fr", "es", "ar")}


def test_the_server_knows_every_preset_name_in_every_language():
    """The page shows the packaged picture for these, so the server must lock the same names."""
    all_names = _preset_names()
    for lang, names in all_names.items():
        assert len(names) >= 24 and set(names) == set(all_names["en"]), lang
        # each name is locked exactly where the English one is
        assert [n for key, n in names.items() if routine_icons.is_everyday(n) != routine_icons.is_everyday(all_names["en"][key])] == [], lang
    assert sum(routine_icons.is_everyday(n) for n in all_names["en"].values()) >= len(all_names["en"]) - 1
    for form in ("تَنْظِيفُ الأَسْنَانِ", "تنظيف الاسنان", "تنظـيف الأسنان", "S’habiller"):
        assert routine_icons.is_everyday(form), form
    assert not routine_icons.is_everyday("سقي النباتات") and not routine_icons.is_everyday("Arroser les plantes")


def test_a_picture_saved_under_a_newly_known_name_is_never_lost(client, monkeypatch):
    """Until 14 Dec 2026 a routine called "Se brosser les dents" could have its own picture. Editing it, or restoring
    a backup of it, must keep that picture."""
    c, _ = client
    name = "Se brosser les dents"
    with monkeypatch.context() as before:
        before.setattr(routine_icons, "is_everyday", lambda _: False)
        fid = c.post("/api/routines/family", json={"name": name, "stars": 1}).json()["id"]
        assert c.post(f"/api/routines/family/{fid}/icon", files={"file": ("i.png", _png(), "image/png")}).status_code == 200
        rid = c.post("/api/routines", json={"name": name, "days": [0], "family_routine_id": fid}).json()["id"]
    picture = c.get(f"/api/routines/{rid}/icon").content
    assert c.patch(f"/api/routines/family/{fid}", json={"name": name, "stars": 3}).status_code == 200
    assert c.put(f"/api/routines/{rid}", json={"name": name, "days": [1], "stars": 2}).status_code == 200
    assert c.get(f"/api/routines/{rid}/icon").content == picture
    exported = c.get("/api/export/routines.json")
    new = TestClient(create_app(client[1] / "again", FakeReader()))
    r = new.post("/api/import/routines", files={"file": ("yusri-routines.json", exported.content)})
    assert r.status_code == 200, r.text
    assert new.get(f"/api/routines/{new.get('/api/routines').json()[0]['id']}/icon").content == picture
    assert not routine_icons.blocks_own_picture(name) and routine_icons.blocks_own_picture("Brush teeth")
