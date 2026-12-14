# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""HH-UI-10c: Home asks for everything it draws in one request. Each piece must carry exactly what its own route
carries, and no piece may reach past what the person signed in may see."""
import pytest
from shared import *  # noqa: F403

from household.routes.home import PIECES


@pytest.fixture
def home(tmp_path, ollama):
    """Hanna (admin), Lena (grown-up) and Selim (child), and three phones. Ollama is the fake one."""
    app = create_app(tmp_path, FakeReader())
    hanna, lena, selim = TestClient(app), TestClient(app), TestClient(app)
    ids = {n: hanna.post("/api/people", json={"name": n, "language": "de"}).json()["id"] for n in ("Hanna", "Lena", "Selim")}
    hanna.post("/api/kids", json={"person_id": ids["Selim"], "born_on": "2018-04-15", "language": "de"})
    return app, hanna, lena, selim, ids


def sign_in(client, pid):
    return client.post("/api/session", json={"person_id": pid})


def test_one_answer_holds_every_piece_home_draws(home):
    _, hanna, _, _, ids = home
    sign_in(hanna, ids["Hanna"])
    all_ = hanna.get("/api/home-start?language=en").json()
    assert set(all_) == {key for key, _, _ in PIECES}
    # The same as asking each route on its own, which is what Home used to do.
    assert all_["status"] == hanna.get("/api/status").json()
    assert all_["today"] == hanna.get("/api/today").json()
    assert all_["people"] == hanna.get("/api/people").json()
    assert all_["home"] == hanna.get("/api/home").json()
    assert all_["stars"] == hanna.get("/api/stars").json()
    assert all_["reminders"] == hanna.get("/api/reminders").json()
    assert all_["award_routines"] == hanna.get("/api/routines").json()


def test_an_extra_that_is_off_comes_back_empty_not_as_an_error(home):
    _, hanna, _, _, ids = home
    sign_in(hanna, ids["Hanna"])
    all_ = hanna.get("/api/home-start").json()
    assert hanna.get("/api/digest").status_code == 404 and all_["digest"] is None  # H4 is off until switched on
    assert hanna.get("/api/use-first").status_code == 404 and all_["use_first"] is None


def test_a_child_gets_no_piece_their_own_routes_would_refuse(home):
    _, hanna, _, selim, ids = home
    hanna.put(f"/api/people/{ids['Selim']}/pin", json={"by": ids["Hanna"], "pin": "1234"})
    sign_in(hanna, ids["Hanna"])
    hanna.put(f"/api/people/{ids['Selim']}/may", json={"by": ids["Hanna"], "may": {"calendar": "hidden", "routines": "hidden"}})
    selim.post("/api/session", json={"person_id": ids["Selim"], "pin": "1234"})
    all_ = selim.get(f"/api/home-start?person_id={ids['Selim']}&child=true").json()
    assert selim.get("/api/contracts/coming").status_code == 403 and all_["contracts_coming"] is None  # money is never a child's
    assert selim.get("/api/digest").status_code == 403 and all_["digest"] is None
    assert selim.get("/api/next-up").status_code == 403 and all_["next_up"] is None  # the calendar is hidden for Selim
    assert selim.get("/api/routines").status_code == 403 and all_["award_routines"] is None
    assert all_["people"] == selim.get("/api/people").json()  # what every phone may read stays readable


def test_a_grown_up_cannot_borrow_another_grown_ups_eyes_through_it(home):
    _, hanna, lena, _, ids = home
    hanna.put(f"/api/people/{ids['Lena']}/pin", json={"by": ids["Hanna"], "pin": "5678"})
    sign_in(hanna, ids["Hanna"])
    hanna.post("/api/tasks", json={"title": "Nadias own", "person_id": ids["Hanna"], "due": date.today().isoformat()})
    lena.post("/api/session", json={"person_id": ids["Lena"], "pin": "5678"})
    # Lena naming Hanna may only narrow her own view, never widen it: his private task stays his.
    asked = lena.get(f"/api/home-start?person_id={ids['Hanna']}").json()
    titles = [t["title"] for t in asked["today"]["today"]["tasks"] + asked["today"]["overdue"]]
    assert "Nadias own" not in titles
    assert asked["today"] == lena.get(f"/api/today?person_id={ids['Hanna']}").json()


def test_a_signed_out_phone_gets_nothing_once_the_home_has_pins(home):
    app, hanna, _, _, ids = home
    hanna.put(f"/api/people/{ids['Hanna']}/pin", json={"by": ids["Hanna"], "pin": "2468"})
    assert TestClient(app).get("/api/home-start").status_code == 401


def test_every_piece_names_a_route_that_exists(home):
    """A misspelt path would make its piece null for ever and Home would quietly lose a card."""
    _, hanna, _, _, ids = home
    sign_in(hanna, ids["Hanna"])
    all_ = hanna.get("/api/home-start").json()
    off = {"digest", "use_first", "kids_view"}  # extras that are off, and the child-only one
    assert [key for key, _, _ in PIECES if all_[key] is None and key not in off] == []
