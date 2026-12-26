# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regression coverage for the private continuation's permission and data-lifecycle fixes."""
import sqlite3
import io
from datetime import date, timedelta

import pytest
from PIL import Image
from shared import FakeReader, TestClient, all_or_nothing, create_app, receipt

from household import db, erase, routines, stars


@pytest.fixture
def family(tmp_path, ollama):
    app = create_app(tmp_path, FakeReader())
    admin, child, sibling = (TestClient(app) for _ in range(3))
    ids = {name: admin.post('/api/people', json={'name': name}).json()['id'] for name in ('Parent', 'Ari', 'Bea')}
    for name in ('Ari', 'Bea'):
        assert admin.post('/api/kids', json={'person_id': ids[name], 'born_on': '2018-01-01'}).status_code == 201
    for client, name in ((admin, 'Parent'), (child, 'Ari'), (sibling, 'Bea')):
        assert client.post('/api/session', json={'person_id': ids[name]}).status_code == 200
    return app, admin, child, sibling, ids, tmp_path


def routine(client, who, **extra):
    body = {'name': 'Read', 'person_id': who, 'days': list(range(7)), 'stars': 1, **extra}
    response = client.post('/api/routines', json=body)
    assert response.status_code == 201, response.text
    return response.json()['id'], body


def tick(client, rid, done=True, slot='', **extra):
    return client.put(f'/api/routines/{rid}/days/{date.today().isoformat()}', json={'done': done, 'slot': slot, **extra})


def test_reward_effect_is_used_once_for_a_confirmed_star_earning_tick(family):
    _, admin, child, _, ids, _ = family
    pid = ids["Ari"]
    rid, _ = routine(admin, pid, stars=3)
    reward_path = f"/api/stars/{pid}/rewards"
    first = admin.post(reward_path, json={"name":"First", "stars":3}).json()["id"]
    admin.post(reward_path, json={"name":"Second", "stars":5, "effect":"hearts"})
    assert child.patch(f"/api/rewards/{first}", json={"effect":"balloons"}).status_code == 403
    assert admin.patch(f"/api/rewards/{first}", json={"effect":"unknown"}).status_code == 422
    assert admin.patch(f"/api/rewards/{first}", json={"effect":"balloons"}).json()["effect"] == "balloons"
    assert child.get(f"/api/stars/{pid}").json()["next"]["effect"] == "balloons"
    assert tick(child,rid).json()["celebration"] == "balloons"
    assert tick(child,rid).json()["celebration"] is None
    assert tick(child,rid,False).json()["celebration"] is None
    assert tick(child,rid).json()["celebration"] == "balloons"
    later, _ = routine(admin, pid, stars=1, name="Later")
    assert tick(child,later).json()["celebration"] == "stars"  # 4 of 5: Second's hearts wait for its fifth star
    last, _ = routine(admin, pid, stars=1, name="Last")
    assert tick(child,last).json()["celebration"] == "hearts"
    no_stars, _ = routine(admin, pid, stars=0, name="Zero")
    assert tick(child,no_stars).json()["celebration"] is None


def test_undone_tick_uses_the_current_star_setting_without_rewriting_completed_awards(family):
    _, admin, child, _, ids, folder = family
    pid = ids["Ari"]
    rid, body = routine(admin, pid, stars=0)
    admin.post(f"/api/stars/{pid}/rewards", json={"name":"New reward", "stars":3, "effect":"fireworks"})

    assert tick(child, rid).json()["celebration"] is None
    assert tick(child, rid, False).status_code == 200
    assert admin.put(f"/api/routines/{rid}", json=body | {"stars":3}).status_code == 200
    completed = tick(child, rid).json()
    assert completed["celebration"] == "fireworks"
    c = db.connect(folder / "household.db")
    assert stars.earned(c, pid) == 3

    # A completed award remains the historical value until it is undone.
    assert admin.put(f"/api/routines/{rid}", json=body | {"stars":0}).status_code == 200
    assert tick(child, rid).json()["celebration"] is None
    assert stars.earned(c, pid) == 3
    assert tick(child, rid, False).status_code == 200
    assert stars.earned(c, pid) == 0
    assert tick(child, rid).json()["celebration"] is None
    assert stars.earned(c, pid) == 0
    c.close()


def test_custom_routine_icon_obeys_the_routines_page_permission(family):
    _, admin, child, _, ids, _ = family
    rid, _ = routine(admin, ids["Ari"], name="Water the plants")
    image = Image.new("RGBA", (8, 8), (120, 80, 40, 255))
    output = io.BytesIO()
    image.save(output, format="PNG")
    files = {"file": ("plant.png", output.getvalue(), "image/png")}
    path = f"/api/routines/{rid}/icon"
    assert child.post(path, files=files).status_code == 403
    assert admin.put(f"/api/people/{ids['Ari']}/may", json={"by": ids["Parent"], "may": {"routines": "all"}}).status_code == 200
    assert child.post(path, files=files).status_code == 200
    assert child.get(path).status_code == 200


def test_child_cannot_tick_or_edit_somebody_elses_routine(family):
    _, admin, child, _, ids, _ = family
    rid, body = routine(admin, ids['Bea'])
    assert tick(child, rid).status_code == 404
    admin.put(f"/api/people/{ids['Ari']}/may", json={'by': ids['Parent'], 'may': {'routines': 'all'}})
    assert child.put(f'/api/routines/{rid}', json=body).status_code == 404
    assert child.delete(f'/api/routines/{rid}').status_code == 404
    shared, _ = routine(admin, None)
    assert tick(child, shared).status_code == 200


def test_child_routine_editor_cannot_configure_stars_or_assign_other_people(family):
    _, admin, child, _, ids, folder = family
    admin.put(f"/api/people/{ids['Ari']}/may", json={'by': ids['Parent'], 'may': {'routines': 'all'}})
    rid, body = routine(admin, ids['Ari'], stars=3)
    assert child.put(f'/api/routines/{rid}', json=body | {'stars': 10}).status_code == 403
    assert child.put(f'/api/routines/{rid}', json=body | {'person_id': ids['Bea']}).status_code == 403
    assert child.post('/api/routines', json=body | {'stars': 10}).status_code == 403
    # Omitted star configuration preserves the adult's choice, and attribution is session-derived.
    assert child.put(f'/api/routines/{rid}', json={k: v for k, v in body.items() if k != 'stars'}).status_code == 200
    assert tick(child, rid, person_id=ids['Parent']).status_code == 200
    c = db.connect(folder / 'household.db')
    assert c.execute('SELECT stars FROM routines WHERE id=?', (rid,)).fetchone()[0] == 3
    assert c.execute('SELECT person_id FROM routine_ticks WHERE routine_id=?', (rid,)).fetchone()[0] == ids['Ari']
    c.close()


@pytest.mark.parametrize('field,value', [('name', 'Renamed'), ('note', 'Changed'), ('unit', 'kg'), ('quantity', 2), ('market', 'Other')])
def test_child_tick_permission_rejects_every_edit_field_atomically(family, field, value):
    _, admin, child, _, ids, _ = family
    sid = admin.post('/api/shopping', json={'name': 'Milk'}).json()['id']
    assert child.patch(f'/api/shopping/{sid}', json={'ticked': True, field: value}).status_code == 403
    item = next(i for i in admin.get('/api/shopping').json()['items'] if i['id'] == sid)
    assert item['name'] == 'Milk' and item['status'] == 'open'
    assert child.patch(f'/api/shopping/{sid}', json={'ticked': True, 'op': 'allowed-tick'}).status_code == 200


def test_task_and_event_ids_do_not_bypass_child_visibility(family):
    _, admin, child, _, ids, _ = family
    admin.put(f"/api/people/{ids['Ari']}/may", json={'by': ids['Parent'], 'may': {'calendar': 'all'}})
    day = date.today().isoformat()
    task = {'title': 'Private', 'due_on': day, 'person_ids': [ids['Parent'], ids['Bea']]}
    tid = admin.post('/api/tasks', json=task).json()['id']
    event = {'title': 'Private', 'starts_on': day, 'person_id': ids['Bea']}
    eid = admin.post('/api/events', json=event).json()['id']
    for method, path, body in [('GET', f'/api/tasks/{tid}', None), ('POST', f'/api/tasks/{tid}/done', {}),
                               ('POST', f'/api/tasks/{tid}/undo', {}), ('POST', f'/api/tasks/{tid}/booked', {'starts_on': day}),
                               ('PUT', f'/api/tasks/{tid}', task), ('DELETE', f'/api/tasks/{tid}', None),
                               ('PUT', f'/api/events/{eid}', event), ('DELETE', f'/api/events/{eid}', None)]:
        assert child.request(method, path, json=body).status_code == 404, path
    assert child.post('/api/events', json=event).status_code == 403
    assert child.post('/api/tasks', json=task).status_code == 403
    # Booking a shared task must retain all its people instead of becoming a family-wide event.
    booked = admin.post(f'/api/tasks/{tid}/booked', json={'starts_on': day}).json()['id']
    assert child.get(f'/api/agenda?first={day}&last={day}').json()['days'][0]['events'] == []
    assert booked


def test_earned_awards_survive_edit_reassignment_undo_and_replay(family):
    _, admin, _, _, ids, folder = family
    slots = [{'name': 'morning'}, {'name': 'evening'}]
    rid, body = routine(admin, ids['Ari'], stars=3, slots=slots)
    assert tick(admin, rid, slot='morning').status_code == 200
    assert admin.put(f'/api/routines/{rid}', json=body | {'name': 'Changed', 'stars': 10, 'person_id': ids['Bea']}).status_code == 200
    c = db.connect(folder / 'household.db')
    assert (stars.earned(c, ids['Ari']), stars.earned(c, ids['Bea'])) == (3, 0)
    assert stars.history(c, ids['Ari'])[0]['name'] == 'Read'
    assert tick(admin, rid, slot='morning').status_code == 200  # repeated save does not reprice
    assert stars.earned(c, ids['Ari']) == 3  # the completed award remains frozen until it is undone
    assert tick(admin, rid, done=False, slot='morning').status_code == 200
    assert stars.earned(c, ids['Ari']) == 0
    assert tick(admin, rid, slot='morning').status_code == 200
    assert stars.earned(c, ids['Ari']) == 10  # after undo, the next completion uses the edited award
    assert tick(admin, rid, slot='evening').status_code == 200
    assert stars.earned(c, ids['Bea']) == 10
    exported = routines.export_all(c, db.now())
    c.close()
    # A new database restores original ownership/amount, even though the routine belongs to Bea now.
    target = folder / 'restore' / 'household.db'
    db.create(target)
    c = db.connect(target)
    routines.import_all(c, exported, db.now())
    owners = {r['name']: r['id'] for r in c.execute('SELECT * FROM people')}
    assert stars.earned(c, owners['Ari']) == 10 and stars.earned(c, owners['Bea']) == 10
    c.close()


def test_migration_preserves_existing_awards_and_makes_a_backup(tmp_path):
    path = tmp_path / 'household.db'
    c = db.connect(path)
    for n, script in enumerate(db.MIGRATIONS[:48], 1):
        c.executescript(f'BEGIN; {script}; PRAGMA user_version={n}; COMMIT;')
    now, today = db.now(), date.today().isoformat()
    pid = c.execute("INSERT INTO people(name,born_on,created_at) VALUES('Ari','2018-01-01',?)", (now,)).lastrowid
    rid = c.execute("INSERT INTO routines(name,person_id,days,starts_on,created_at,stars) VALUES('Read',?,'0',?,?,3)", (pid, today, now)).lastrowid
    c.execute("INSERT INTO routine_ticks(routine_id,on_date,slot,done,at) VALUES(?,?,'',1,?)", (rid, today, now))
    c.close()
    backup = db.create(path)
    assert backup and backup.exists()
    c = db.connect(path)
    assert stars.earned(c, pid) == 3
    c.execute('UPDATE routines SET stars=9 WHERE id=?', (rid,))
    assert stars.earned(c, pid) == 3
    assert c.execute('PRAGMA foreign_key_check').fetchall() == []
    c.close()


def test_erasure_covers_rewards_redemptions_and_reassigned_awards(family):
    _, admin, _, _, ids, folder = family
    rid, body = routine(admin, ids['Ari'], stars=3)
    tick(admin, rid)
    wid = admin.post(f"/api/stars/{ids['Ari']}/rewards", json={'name': 'Cinema', 'stars': 1}).json()['id']
    assert admin.post(f'/api/rewards/{wid}/redeem').status_code == 201
    admin.put(f'/api/routines/{rid}', json=body | {'person_id': ids['Bea']})
    c = db.connect(folder / 'household.db')
    other = c.execute("INSERT INTO rewards(person_id,name,stars,created_by,created_at) VALUES(?,'Park',1,?,?)", (ids['Bea'], ids['Ari'], db.now())).lastrowid
    c.execute('INSERT INTO reward_redemptions(reward_id,person_id,stars,by_person,at) VALUES(?,?,?,?,?)', (other, ids['Bea'], 1, ids['Ari'], db.now()))
    before = erase.preview(c, ids['Ari'])
    assert before['rewards'] == before['redemptions'] == 1
    c.close()
    assert admin.post(f"/api/kids/{ids['Ari']}/erase", json={'by': ids['Parent'], 'name': 'Ari'}).status_code == 200
    c = db.connect(folder / 'household.db')
    assert c.execute('PRAGMA foreign_key_check').fetchall() == []
    assert stars.earned(c, ids['Bea']) == 0  # Ari's old tick never transfers
    assert c.execute('SELECT by_person FROM reward_redemptions WHERE reward_id=?', (other,)).fetchone()[0] is None
    assert c.execute('SELECT created_by FROM rewards WHERE id=?', (other,)).fetchone()[0] is None
    assert c.execute('SELECT earned_person_id,earned_name FROM routine_ticks WHERE routine_id=?', (rid,)).fetchone()[:] == (None, None)
    c.close()


def test_erasure_failure_rolls_back_awards_and_rewards(family, monkeypatch):
    _, admin, _, _, ids, folder = family
    rid, _ = routine(admin, ids['Ari'])
    tick(admin, rid)
    wid = admin.post(f"/api/stars/{ids['Ari']}/rewards", json={'name': 'Cinema', 'stars': 1}).json()['id']
    def fail(conn, pid):
        raise sqlite3.OperationalError('test rollback')
    monkeypatch.setattr(erase, '_drop_from_settings', fail)
    with pytest.raises(sqlite3.OperationalError):
        admin.post(f"/api/kids/{ids['Ari']}/erase", json={'by': ids['Parent'], 'name': 'Ari'})
    c = db.connect(folder / 'household.db')
    assert stars.earned(c, ids['Ari']) == 1
    assert c.execute('SELECT 1 FROM rewards WHERE id=?', (wid,)).fetchone()
    assert c.execute('PRAGMA foreign_key_check').fetchall() == []
    c.close()


def test_ask_retry_is_scoped_to_session_and_original_content(family):
    app, admin, child, _, ids, _ = family
    payload = {'text': 'How do I use stock?', 'topic': 'stock', 'person_id': ids['Parent'], 'ask_id': 'same-test-operation'}
    first = admin.post('/api/ask', json=payload)
    assert first.status_code == 200
    assert admin.post('/api/ask', json=payload).json()['request_id'] == first.json()['request_id']
    assert admin.post('/api/ask', json=payload | {'text': 'Different content'}).status_code == 409
    response = child.post('/api/ask', json=payload | {'person_id': ids['Ari']})
    assert response.status_code == 200 and response.json()['request_id'] != first.json()['request_id']
    assert child.post('/api/ask', json=payload).status_code == 403
    second_device = TestClient(app)
    second_device.post('/api/session', json={'person_id': ids['Parent']})
    assert second_device.post('/api/ask', json=payload).json()['request_id'] != first.json()['request_id']


def test_country_and_currency_change_roll_back_together(client):
    c, folder = client
    all_or_nothing(folder, 'INSERT ON settings', "NEW.key = 'currency'", lambda: c.put('/api/settings/country', json={'code': 'GB'}))


def test_child_stock_shopping_and_lookup_never_return_prices(family):
    _, admin, child, _, ids, _ = family
    receipt(admin, 'Demo Market', date.today().isoformat(), [('Milk', 1, 125, 'food', {})])
    addition = admin.post('/api/additions', json={'name': 'Milk', 'category': 'food', 'quantity': 1, 'price_cents': 125}).json()
    sid = admin.post('/api/shopping', json={'name': 'Milk'}).json()['id']
    assert admin.get('/api/shopping').json()['items'][0]['estimate_cents'] == 125
    stock = child.get('/api/stock').json()[0]
    assert not any('cents' in key or 'price' in key for key in stock)
    shopping = next(i for i in child.get('/api/shopping').json()['items'] if i['id'] == sid)
    assert 'estimate_cents' not in shopping
    lookup = child.get('/api/lookup', params={'name': 'Milk'}).json()
    assert lookup['estimate'] == {'cents': None, 'basis': None, 'count': 0}
    assert lookup['market_prices'] == []
    admin.put(f"/api/people/{ids['Ari']}/may", json={'by': ids['Parent'], 'may': {'stock': 'change'}})
    assert child.post('/api/additions', json={'name': 'Milk', 'category': 'food', 'quantity': 1, 'price_cents': 1}).status_code == 403
    added = child.post('/api/additions', json={'name': 'Milk', 'category': 'food', 'quantity': 1}).json()
    assert added['estimated_cents'] is None and added['estimate_basis'] is None
    assert child.put(f"/api/additions/{addition['id']}", json={'name': 'Milk', 'category': 'food', 'quantity': 1}).status_code == 403
    assert child.delete(f"/api/additions/{addition['id']}").status_code == 403


def test_scan_recovery_ticket_is_bound_to_the_signed_in_device(family):
    app, admin, child, _, ids, _ = family
    ticket = 'shared-looking-ticket'
    response = admin.post('/api/scan', files={'file': ('receipt.jpg', b'invented photo', 'image/jpeg')}, headers={'x-yusri-job': ticket})
    assert response.status_code == 200, response.text
    assert admin.get('/api/scan/result', params={'job': ticket}).json()['state'] == 'done'
    admin.put(f"/api/people/{ids['Ari']}/may", json={'by': ids['Parent'], 'may': {'scan': 'on'}})
    assert child.get('/api/scan/result', params={'job': ticket}).json() == {'state': 'gone'}
    other_device = TestClient(app)
    other_device.post('/api/session', json={'person_id': ids['Parent']})
    assert other_device.get('/api/scan/result', params={'job': ticket}).json() == {'state': 'gone'}


def test_undo_after_redemption_keeps_history_and_refuses_more_spending(family):
    _, admin, _, _, ids, _ = family
    rid, body = routine(admin, ids['Ari'], stars=3)
    tick(admin, rid)
    wid = admin.post(f"/api/stars/{ids['Ari']}/rewards", json={'name': 'Cinema', 'stars': 3}).json()['id']
    assert admin.post(f'/api/rewards/{wid}/redeem').status_code == 201
    tick(admin, rid, done=False)
    page = admin.get(f"/api/stars/{ids['Ari']}").json()
    assert page['stars'] == 0 and page['history'][0]['kind'] == 'redeemed'
    assert admin.post(f'/api/rewards/{wid}/redeem').status_code == 409
    admin.put(f'/api/routines/{rid}', json=body | {'stars': 10})
    tick(admin, rid)
    assert admin.get(f"/api/stars/{ids['Ari']}").json()['stars'] == 7
    assert admin.post(f'/api/rewards/{wid}/redeem').status_code == 201
    assert admin.get(f"/api/stars/{ids['Ari']}").json()['stars'] == 4


@pytest.mark.parametrize('first_day', range(7))
def test_missed_this_week_never_includes_prior_weeks_on_week_start(client, first_day):
    from household import ask
    from types import SimpleNamespace
    c, folder = client
    today = date(2026, 11, 30) + timedelta(days=(first_day - 1) % 7)
    conn = db.connect(folder / 'household.db')
    conn.execute("INSERT INTO settings(key,value,updated_at) VALUES('week_start',?,'x')", (str(first_day),))
    old = {'title': 'Old task', 'due_on': (today - timedelta(days=40)).isoformat()}
    tools = SimpleNamespace(agenda=lambda *args: {'overdue': [old]})
    result = ask.answer(conn, {'action': 'calendar_query', 'missed': True}, 'did I miss a task this week', 'en', None, today, tools)
    assert all(row['text'] != 'Old task' for row in result['rows'])
    conn.close()


def test_family_board_colors_are_unique_and_follow_the_profile(family):
    _, parent, child, sibling, ids, _ = family
    ari, bea = ids["Ari"], ids["Bea"]
    before = {p["id"]: p["board_color"] for p in parent.get("/api/people").json()}
    assert len(set(before.values())) == len(before)
    assert child.put(f"/api/people/{ari}/look", json={"by": ari, "board_color": before[bea]}).status_code == 409
    assert child.put(f"/api/people/{bea}/look", json={"by": ari, "board_color": "plum"}).status_code == 403
    assert child.put(f"/api/people/{ari}/look", json={"by": ari, "board_color": "invalid"}).status_code == 422
    assert child.put(f"/api/people/{ari}/look", json={"by": ari, "icon": "🐱"}).status_code == 200
    changed = child.put(f"/api/people/{ari}/look", json={"by": ari, "board_color": "plum"})
    assert changed.status_code == 200
    assert changed.json()["icon"] == "🐱"
    assert sibling.put(f"/api/people/{bea}/look", json={"by": bea, "board_color": "plum"}).status_code == 409
    assert next(p for p in parent.get("/api/people").json() if p["id"] == ari)["board_color"] == "plum"
    assert parent.put(f"/api/people/{bea}/look", json={"by": ids["Parent"], "board_color": "teal"}).json()["board_color"] == "teal"
    assert next(p for p in sibling.get("/api/people").json() if p["id"] == bea)["board_color"] == "teal"


def test_routine_icon_sets_are_not_gender_and_adults_can_set_each_profile(family):
    _, parent, child, _, ids, _ = family
    parent_id, ari = ids["Parent"], ids["Ari"]
    saved = parent.put(f"/api/people/{ari}/look", json={"by":parent_id,"routine_icon_set":"pink"})
    assert saved.status_code == 200 and saved.json()["routine_icon_set"] == "pink"
    assert child.put(f"/api/people/{ids['Bea']}/look", json={"by":ari,"routine_icon_set":"blue"}).status_code == 403
    assert child.put(f"/api/people/{ari}/look", json={"by":ari,"routine_icon_set":"blue"}).json()["routine_icon_set"] == "blue"
    assert parent.put(f"/api/people/{ari}/look", json={"by":parent_id,"routine_icon_set":"girls"}).status_code == 422
    profiles={p["id"]:p for p in parent.get("/api/people").json()}
    assert profiles[ari]["routine_icon_set"] == "blue"
    assert "gender" not in profiles[ari]


def test_everyone_board_color_is_admin_only_and_distinct_from_profile_colors(family):
    _, parent, child, _, ids, _ = family
    profiles = parent.get("/api/people").json()
    before = {p["id"]: p["board_color"] for p in profiles}
    available = next(color for color in ("rose", "sage", "apricot", "honey", "cranberry", "plum", "pearl", "bronze", "moss", "coral", "pink", "sand", "mint", "teal", "sky", "denim", "lavender") if color not in before.values())
    assert child.put("/api/settings/board-color", json={"by":ids["Ari"], "board_color":available}).status_code == 403
    assert parent.put("/api/settings/board-color", json={"by":ids["Parent"], "board_color":before[ids["Ari"]]}).status_code == 409
    saved = parent.put("/api/settings/board-color", json={"by":ids["Parent"], "board_color":available})
    assert saved.status_code == 200
    after = parent.get("/api/people").json()
    assert {p["id"]: p["board_color"] for p in after} == before
    assert {p["everyone_board_color"] for p in after} == {available}


def test_standard_adult_calendar_levels_apply_to_family_views(family):
    app, admin, child, _, ids, _ = family
    member = admin.post("/api/people", json={"name": "Adult"}).json()["id"]
    client = TestClient(app)
    assert client.post("/api/session", json={"person_id": member}).status_code == 200
    task = {"title": "Family plan", "due_on": date.today().isoformat()}
    assert client.post("/api/tasks", json=task).status_code == 201
    assert child.post("/api/tasks", json=task).status_code == 403
    settings = f"/api/people/{member}/may"
    change = {"by": ids["Parent"], "may": {"calendar": "see"}}
    assert admin.put(settings, json=change).json()["may"]["calendar"] == "see"
    assert client.post("/api/tasks", json=task).status_code == 403
    assert client.get("/api/today").json()["today"]["tasks"]
    change["may"]["calendar"] = "hidden"
    assert admin.put(settings, json=change).status_code == 200
    assert client.get("/api/agenda", params={"first": task["due_on"], "last": task["due_on"]}).status_code == 403
    assert not client.get("/api/today").json()["today"]["tasks"]
    assert admin.get("/api/today").json()["today"]["tasks"]


def test_a_grown_up_sets_notifications_for_their_own_device_and_only_an_admin_what_the_home_sends():
    """The Notifications page is open to every grown-up: these routes answer them, and the household's stay an admin's."""
    from household import pin
    for method, path in (("GET", "/api/push"), ("POST", "/api/push/subscribe"), ("POST", "/api/push/unsubscribe"), ("POST", "/api/push/test"), ("PUT", "/api/push/kinds")):
        assert not pin.admin_only(method, path), path
    for method, path in (("PUT", "/api/push/mode"), ("PUT", "/api/settings/warning-days"), ("GET", "/api/online"), ("PUT", "/api/online/webpush")):
        assert pin.admin_only(method, path), path


def test_a_child_confirms_in_ask_what_their_own_pages_allow_and_nothing_more(family):
    """T61: Ask offered a child the form for their own task, and Confirm said "not yours to see". The address was not on a child's list,
    while the ordinary form saved the same task."""
    app, admin, child, _, ids, folder = family
    may = lambda **levels: admin.put(f"/api/people/{ids['Ari']}/may", json={"by": ids["Parent"], "may": levels})
    confirm = lambda action, **data: child.post("/api/ask/confirm", json={"action": action, "person_id": ids["Ari"], "data": data})
    due = (date.today() + timedelta(days=2)).isoformat()
    assert confirm("add_shopping", name="Apples", quantity=1).status_code == 201  # a child may add to the list by default
    assert may(ask="on", calendar="see", shopping="see", stock="see").status_code == 200
    for action, data in (("add_task", {"title": "Read", "due_on": due}), ("add_shopping", {"name": "Pears", "quantity": 1}),
                         ("add_stock", {"name": "Rice", "quantity": 1, "category": "food"}), ("use_stock", {"product_id": 1, "quantity": 1}), ("add_event", {"title": "x", "starts_on": due}),
                         ("set_note", {"product_id": 1, "note": "x"})):
        assert confirm(action, **data).status_code == 403, action
    may(ask="on", calendar="add", shopping="see", stock="see")
    assert confirm("add_task", title="Read", due_on=due, person_id=ids["Ari"]).status_code == 201
    assert confirm("add_task", title="Clean up", due_on=due, person_id=ids["Parent"]).status_code == 403  # nobody else's plans
    assert child.post("/api/ask/confirm", json={"action": "add_task", "person_id": ids["Parent"], "data": {"title": "x"}}).status_code == 403
    may(ask="off", calendar="add")
    assert confirm("add_task", title="Read", due_on=due, person_id=ids["Ari"]).status_code == 403
    c = db.connect(folder / "household.db")
    assert [r["title"] for r in c.execute("SELECT title FROM tasks WHERE title IN ('Read', 'Clean up', 'x')")] == ["Read"]
    c.close()


@pytest.mark.parametrize("action, data", [("use_stock", {"product_id": 1, "quantity": [1]}), ("use_stock", {"product_id": [1], "quantity": 1}),
    ("use_stock", {"product_id": 10 ** 40, "quantity": 1}), ("use_stock", {"quantity": 1}), ("set_note", {"product_id": {"a": 1}, "note": "x"}), ("set_note", {"product_id": 1, "note": ["x"]}),
    ("use_stock", {"product_id": float("1e400"), "quantity": 1})])
def test_malformed_data_is_refused_and_not_a_server_fault(family, action, data):
    import json
    answer = family[1].post("/api/ask/confirm", content=json.dumps({"action": action, "data": data}), headers={"content-type": "application/json"})
    assert answer.status_code in (404, 422), answer.text


def test_confirming_never_touches_the_question_of_somebody_else(family):
    _, admin, child, _, ids, folder = family
    asked = admin.post("/api/ask", json={"text": "How do I use stock?", "topic": "stock", "person_id": ids["Parent"]}).json()["request_id"]
    outcome = lambda: db.connect(folder / "household.db").execute("SELECT outcome FROM requests WHERE id = ?", (asked,)).fetchone()[0]
    before = outcome()
    body = {"request_id": asked, "action": "add_shopping", "data": {"name": "Apples", "quantity": 1}}
    assert child.post("/api/ask/confirm", json=body | {"person_id": ids["Ari"]}).status_code == 201
    assert outcome() == before
    assert admin.post("/api/ask/confirm", json=body | {"person_id": ids["Parent"]}).status_code == 201
    assert outcome() == "changed"
