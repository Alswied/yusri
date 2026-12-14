# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Only synthetic appointments; dates and DST are resolved in code, never by a model."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from shared import TestClient

from household import db, schedule


@pytest.fixture
def plans(client):
    c, folder = client
    ids = [c.post('/api/people', json={'name': name}).json()['id'] for name in ('Alex', 'Robin', 'Selim')]
    c.post('/api/kids', json={'person_id': ids[2], 'born_on': '2019-01-01', 'language': 'en'})
    c.post('/api/session', json={'person_id': ids[0]})
    return c, db.connect(folder / 'household.db'), ids


def add(c, title='Appointment', **fields):
    response = c.post('/api/events', json={'title': title, 'starts_on': '2026-11-30', 'start_time': '14:00'} | fields)
    assert response.status_code == 201, response.text
    return response.json()['id']


def at(conn, day='2026-11-30T13:00', person=None):
    return schedule.next_up(conn, person, datetime.fromisoformat(day).replace(tzinfo=ZoneInfo('Europe/Berlin')))


def test_next_real_time_excludes_all_day_past_removed_and_ended(plans):
    c, conn, _ = plans
    add(c, 'All day', start_time=None)
    add(c, 'Past', start_time='12:59')
    gone = add(c, 'Removed', start_time='13:01')
    c.delete(f'/api/events/{gone}')
    add(c, 'Ended repeat', starts_on='2025-01-01', repeat='daily', until='2026-11-29')
    selected = add(c, 'Next', start_time='13:05', location='Park')
    result = at(conn)
    assert result['today'] == '2026-11-30'
    assert result['event']['id'] == selected
    assert result['event']['at'] == '2026-11-30T13:05:00+01:00'
    assert result['event']['everyone'] is True
    assert result['event']['location'] == 'Park'
    assert 'created_by' not in result['event']
    conn.close()


def test_equal_now_and_far_future_are_not_lost(plans):
    c, conn, _ = plans
    equal = add(c, start_time='13:00')
    assert at(conn)['event']['id'] == equal
    c.delete(f'/api/events/{equal}')
    far = add(c, starts_on='2036-01-01')
    assert at(conn)['event']['id'] == far
    conn.close()


@pytest.mark.parametrize('start,repeat,now,on', [
    ('2020-01-31','monthly','2026-02-27T15:00','2026-02-28'),
    ('2024-02-29','yearly','2027-02-27T15:00','2027-02-28'),
    ('2026-11-23','weekly','2026-11-30T15:00','2026-12-07'),
    ('2020-01-01','daily','2026-11-30T15:00','2026-12-01')])
def test_repeating_date_clamps_match_calendar(plans, start, repeat, now, on):
    c, conn, _ = plans
    add(c, starts_on=start, repeat=repeat)
    assert at(conn, now)['event']['on'] == on
    conn.close()


def test_dst_gap_skips_nonexistent_time_and_fold_keeps_real_second_occurrence(plans):
    c, conn, _ = plans
    gap = add(c, starts_on='2026-03-29', start_time='02:30', repeat='daily')
    assert at(conn, '2026-03-29T00:00')['event']['on'] == '2026-03-30'
    c.delete(f'/api/events/{gap}')
    add(c, starts_on='2026-10-25', start_time='02:30')
    result = at(conn, '2026-10-25T02:45')['event']
    assert result['at'] == '2026-10-25T02:30:00+01:00'
    assert at(conn, '2026-10-25T04:00')['event'] is None
    conn.close()


def test_permissions_and_multi_owner_names_are_the_existing_calendar_rules(plans):
    c, conn, (alex, robin, selim) = plans
    add(c, 'Parents', start_time='13:05', person_ids=[alex,robin])
    child = add(c, 'Child', start_time='13:10', person_ids=[selim,robin])
    assert [p['name'] for p in at(conn, person=alex)['event']['owners']] == ['Alex','Robin']
    assert at(conn, person=selim)['event']['id'] == child
    assert at(conn, person=robin)['event']['title'] == 'Parents'
    conn.close()


def test_api_requires_session_and_child_cannot_query_another_person(plans):
    c, conn, (alex, robin, selim) = plans
    add(c, 'Private parents', starts_on='2036-01-01', person_ids=[alex,robin])
    public = add(c, 'Family', starts_on='2036-01-02')
    outsider = TestClient(c.app)
    assert outsider.get('/api/next-up').status_code == 401
    child = TestClient(c.app)
    child.post('/api/session', json={'person_id': selim})
    response = child.get('/api/next-up', params={'person_id': alex})
    assert response.status_code == 200
    assert response.headers['cache-control'] == 'no-store'
    assert response.json()['event']['id'] == public
    hidden = c.put(f'/api/people/{selim}/may', json={'by': alex, 'may': {'calendar': 'hidden'}})
    assert hidden.status_code == 200, hidden.text
    assert child.get('/api/next-up').status_code == 403
    conn.close()
