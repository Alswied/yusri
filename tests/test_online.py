# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""P4: online extras in one place. Yusri is offline first; every feature that needs the internet is listed, off on a
new home, switched on only by an admin, and fails safe with no internet."""
import pytest
from shared import *  # noqa: F403

from household import online

ROOT = pathlib.Path(__file__).parent.parent
# What reaches the network from Python: a module using any of these must be listed in online.py.
NETWORK = re.compile(r"\bhttpx\.|\burlopen\(|\bcreate_connection\b|\bhttp\.client\b|^\s*import requests|\bgetaddrinfo\(|"
                     r"\bsocket\.socket\(|\bsmtplib\b|\bftplib\b|\bwebsocket", re.M)


@pytest.fixture
def home(tmp_path):
    c = TestClient(create_app(tmp_path, FakeReader()))
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    member = c.post("/api/people", json={"name": "Lena"}).json()["id"]
    return c, admin, member


def test_every_extra_is_off_on_a_new_home(home):
    c, *_ = home
    extras = c.get("/api/online").json()["extras"]
    assert [x["key"] for x in extras] == list(online.EXTRAS) == ["tailscale", "webpush"]
    assert all(not x["on"] and x["needs_internet"] for x in extras)
    assert c.get("/api/online").json()["internet"] is None  # never checked by itself


def test_only_an_admin_switches_an_extra_and_only_here(home):
    c, admin, member = home
    assert c.put("/api/online/webpush", json={"by": member, "on": True}).status_code == 403
    assert c.put("/api/online/radio", json={"by": admin, "on": True}).status_code == 404
    on = c.put("/api/online/webpush", json={"by": admin, "on": True}).json()["extras"]
    assert next(x for x in on if x["key"] == "webpush")["on"] and next(x for x in on if x["key"] == "webpush")["by"] == admin
    # No other route switches an extra on: the HTTPS page has no Tailscale choice, it follows Remote access here.
    assert c.put("/api/https", json={"by": admin, "mode": "tailscale"}).status_code == 422
    assert not c.get("/api/https").json()["tailscale_on"]
    routes = "\n".join(p.read_text() for p in (ROOT / "household" / "routes").glob("*.py"))
    assert routes.count("online.switch(") == 1


def test_with_no_internet_the_check_says_so_and_the_rest_works(home, monkeypatch):
    c, admin, member = home

    def no_route(address, timeout):
        raise OSError("Network is unreachable")
    monkeypatch.setattr(online.socket, "create_connection", no_route)
    assert c.post("/api/online/check", json={"by": member}).status_code == 403
    r = c.post("/api/online/check", json={"by": admin}).json()
    assert r["ok"] is False and r["at"]
    assert c.get("/api/online").json()["internet"]["ok"] is False
    for path in ("/api/today", "/api/shopping", "/api/stock", "/api/home"):
        assert c.get(path).status_code == 200, path


def test_the_check_knocks_once_and_sends_nothing():
    knocked = []

    class Socket:
        def close(self):
            knocked.append("closed")

    def connect(address, timeout):
        knocked.append(address)
        return Socket()
    assert online.reach(connect=connect)["ok"] and knocked == [online.CHECK_HOSTS[0], "closed"]


def test_no_module_reaches_the_network_without_being_listed():
    """A new feature that calls the internet must be an online extra (or shown to talk only to home addresses)."""
    listed = set(online.HOME_ONLY) | {m for x in online.EXTRAS.values() for m in x["modules"]} | {"household/online.py"}
    reaching = {str(p.relative_to(ROOT)) for p in (ROOT / "household").rglob("*.py") if NETWORK.search(p.read_text())}
    assert reaching <= listed, f"reaches the network but isn't listed in household/online.py: {sorted(reaching - listed)}"
    assert all((ROOT / m).exists() for m in listed), "online.py lists a module that no longer exists"
    for x in online.EXTRAS.values():
        for script in x["scripts"]:
            assert (ROOT / script).exists()
    # The start scripts reach the internet only to install (uv, Ollama's model) and for Tailscale when it's chosen.
    for script in ("start.sh", "start.bat"):
        text = (ROOT / script).read_text()
        assert text.count("tailscale serve --bg") == 1, script


def test_the_page_lists_each_extra_with_its_security_note():
    js = page_js()
    english, german = text_tables(js)
    for key in online.EXTRAS:
        for part in ("", "_what", "_sends", "_sees", "_reads", "_off"):
            for strings in (english, german):
                assert f"online_{key}{part}:" in strings, (key, part)
    assert 'menuRow("globe", "online_title", "menu_online", via(viewAddons, "addons_title", viewOnline))' in js and "needsNet()" in js
    assert 'needs_internet:"Needs internet"' in english and 'needs_internet:"Braucht Internet"' in german


def test_the_guides_and_readme_have_the_connected_features():
    for path, words in (("docs/user/README.md", ["### Connected features", "Remote access (Tailscale)", "Push notifications (Web Push)"]),
                        ("docs/user/README.de.md", ["### Online-Funktionen", "Fernzugriff (Tailscale)", "Push-Benachrichtigungen (Web Push)"]),
                        ("README.md", ["Connected features"]), ("README.md", ["Connected features"])):
        text = (ROOT / path).read_text()
        for w in words:
            assert w in text, (path, w)
