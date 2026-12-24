# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Phase 2: ways to install. The start script (I1), Docker (I2) and moving to another computer (I3)."""
import pathlib
import subprocess

from household import firewall

ROOT = pathlib.Path(__file__).parent.parent

UFW_ON = "Status: active\n\nTo                         Action      From\n--                         ------      ----\n22/tcp                     ALLOW       Anywhere\n"
UFW_OPEN = UFW_ON + "8080/tcp                   ALLOW       192.168.1.0/24             # Yusri\n"


def fake(outputs: dict):
    return lambda *cmd: outputs.get(cmd)


# /proc/net/route of a computer on a mesh router's 192.168.8.0/22, with its default route and Docker's bridge.
ROUTES = """Iface\tDestination\tGateway \tFlags\tRefCnt\tUse\tMetric\tMask\t\tMTU\tWindow\tIRTT
wlp115s0f0\t00000000\t0108A8C0\t0003\t0\t0\t600\t00000000\t0\t0\t0
wlp115s0f0\t0008A8C0\t00000000\t0001\t0\t0\t600\t00FCFFFF\t0\t0\t0
docker0\t000011AC\t00000000\t0001\t0\t0\t0\t0000FFFF\t0\t0\t0
"""


def test_the_home_network_is_as_big_as_the_computers_own():
    """A /22 home network gets a /22 rule: a /24 shut out every phone that got a .69, .70 or .71 address."""
    assert firewall.home_network("192.168.8.64", lambda: ROUTES) == "192.168.8.0/22"
    assert firewall.home_network("192.168.1.37", lambda: ROUTES) == "192.168.1.0/24"  # not in the routes: a /24
    wide = "Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\nen0\t0000000A\t00000000\t0001\t0\t0\t0\t000000FF\n"
    assert firewall.home_network("10.1.2.3", lambda: wide) == "10.1.0.0/16"  # never wider than a /16
    assert firewall.network_size("192.168.8.64", "garbage") is None


def test_the_home_network_is_the_24_around_this_computer():
    assert firewall.home_network("192.168.1.37") == "192.168.1.0/24"
    assert firewall.home_network("10.0.5.2") == "10.0.5.0/24"
    assert firewall.home_network("8.8.8.8") is None and firewall.home_network("127.0.0.1") is None


def test_an_active_ufw_without_yusris_port_gets_one_command():
    run = fake({("ufw", "status"): UFW_ON})
    which = lambda name: "/usr/sbin/ufw" if name == "ufw" else None  # noqa: E731
    assert firewall.advice("192.168.1.37", 8080, run, which) == "sudo ufw allow from 192.168.1.0/24 to any port 8080 proto tcp comment 'Yusri'"


def test_ufw_that_needs_root_is_asked_without_a_password():
    run = fake({("ufw", "status"): "ERROR: You need to be root to run this script\n", ("sudo", "-n", "ufw", "status"): UFW_ON})
    assert firewall.advice("192.168.1.37", 8080, run, lambda n: n == "ufw") is not None


def test_no_advice_when_the_port_is_open_or_ufw_is_off():
    assert firewall.advice("192.168.1.37", 8080, fake({("ufw", "status"): UFW_OPEN}), lambda n: n == "ufw") is None
    assert firewall.advice("192.168.1.37", 8080, fake({("ufw", "status"): "Status: inactive\n"}), lambda n: n == "ufw") is None
    assert firewall.advice("192.168.1.37", 8080, fake({}), lambda n: False) is None


def test_firewalld_gets_its_own_command():
    run = fake({("firewall-cmd", "--state"): "running\n", ("firewall-cmd", "--list-ports"): "22/tcp\n"})
    cmd = firewall.advice("10.0.0.4", 8080, run, lambda n: n == "firewall-cmd")
    assert "source address=10.0.0.0/24" in cmd and "port=8080" in cmd
    run = fake({("firewall-cmd", "--state"): "running\n", ("firewall-cmd", "--list-ports"): "8080/tcp\n"})
    assert firewall.advice("10.0.0.4", 8080, run, lambda n: n == "firewall-cmd") is None


def test_the_start_scripts_number_their_steps():
    for script in ("start.sh", "start.bat"):
        text = (ROOT / script).read_text()
        for step in ("1/4", "2/4", "3/4", "4/4"):
            assert step in text, (script, step)
        assert "-q -e ." not in text, "the install shows its progress"
    assert subprocess.run(["sh", "-n", str(ROOT / "start.sh")]).returncode == 0


# --- I3: moving to another computer -----------------------------------------------------------------------------

import sqlite3  # noqa: E402
import sys  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient as _TestClient  # noqa: E402

from household import db, moving  # noqa: E402
from household.server import create_app  # noqa: E402

sys.path.insert(0, str(ROOT / "proof"))
import compare_db  # noqa: E402


def client(folder):
    return _TestClient(create_app(folder, FakeReader()), base_url="http://localhost")


class FakeReader:
    model = "fake"

    def ready(self):
        return True


def old_home(tmp_path):
    """The family's computer: two people, a task and an addition."""
    c = client(tmp_path / "old")
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    c.post("/api/people", json={"name": "Lina"})
    c.post("/api/tasks", json={"title": "Bring the bins out", "created_by": admin})
    c.post("/api/additions", json={"name": "Milk", "quantity": 1, "category": "food"})
    return c, admin


def test_the_moving_backup_marks_the_old_computer(tmp_path):
    c, admin = old_home(tmp_path)
    assert c.post("/api/move/out", json={"by": admin + 1}).status_code == 403  # an admin only
    r = c.post("/api/move/out", json={"by": admin}).json()
    assert r["counts"]["people"] == 2 and r["counts"]["tasks"] == 1
    assert c.get("/api/status").json()["moved_out_at"]
    assert client(tmp_path / "old").get("/api/status").json()["moved_out_at"], "said again on the next start"
    assert c.post("/api/move/stay", json={"by": admin + 1}).status_code == 403  # undoing it is an admin's too (FN-12)
    assert c.post("/api/move/stay", json={"by": admin}).status_code == 200
    assert c.get("/api/status").json()["moved_out_at"] is None


def test_a_moved_home_can_only_be_read(tmp_path):
    """FN-12: whatever is typed on the old computer would never reach the new one, so every change is refused with
    a reason the page shows. Reading, signing in, a backup and an admin's undo still work."""
    c, admin = old_home(tmp_path)
    c.post("/api/move/out", json={"by": admin})
    for method, path, body in (("POST", "/api/tasks", {"title": "New"}),
                               ("POST", "/api/additions", {"name": "Bread", "quantity": 1, "category": "food"}),
                               ("POST", "/api/receipts", {"store": "Rewe", "date": "2026-10-14",
                                                          "lines": [{"name": "Milk", "quantity": 1, "category": "food", "price_cents": 129}]}),
                               ("POST", "/api/people", {"name": "Tobias"}),
                               ("PUT", "/api/settings/currency", {"by": admin, "currency": "CHF"}),
                               ("DELETE", "/api/events/1", None)):
        r = c.request(method, path, json=body)
        assert (r.status_code, r.json()["detail"]) == (409, "moved_away"), (method, path)
    assert c.get("/api/data/counts").json()["people"] == 2 and c.get("/api/stock").status_code == 200  # reading works
    assert c.post("/api/session", json={"person_id": admin}).status_code == 200
    assert c.put(f"/api/people/{admin}/prefs", json={"theme": "dark"}).status_code != 409  # a view choice on this device
    assert c.post("/api/backup", json={"by": admin}).status_code != 409
    assert c.post("/api/move/stay", json={"by": admin}).status_code == 200
    assert c.post("/api/tasks", json={"title": "New"}).status_code == 201  # live again


def test_a_moved_home_still_shuts_a_lost_phone_out(tmp_path):
    """The old computer still shows everything, so whatever ends somebody's way in goes on working; the family's data stays shut."""
    c, admin = old_home(tmp_path)
    lina = admin + 1
    c.post("/api/session", json={"person_id": admin})
    assert c.post("/api/device/trust", json={"by": admin}).status_code == 200
    lost = type(c)(c.app, base_url="http://localhost")
    lost.post("/api/session", json={"person_id": lina})
    c.post("/api/move/out", json={"by": admin})
    assert c.post(f"/api/people/{lina}/sign-out", json={"by": admin}).json() == {"ended": 1}
    assert lost.get("/api/session").json()["person"] is None
    assert c.post("/api/session/elsewhere", json={}).json() == {"ended": 0}
    assert c.post("/api/push/unsubscribe", json={"endpoint": "https://web.push.apple.com/made-up"}).status_code == 200
    assert c.put(f"/api/people/{admin}/pin", json={"by": admin, "pin": "2468"}).json() == {"has_pin": True}
    assert c.get("/api/stock").status_code == 200 and lost.get("/api/stock").status_code == 401
    assert c.request("DELETE", "/api/device/trust", params={"by": admin}).json() == {"trusted": False}
    for method, path, body in (("POST", "/api/tasks", {"title": "New"}), ("POST", "/api/device/trust", {"by": admin}),
                               ("PUT", f"/api/people/{lina}", {"by": admin, "name": "Lina", "nickname": "Lina", "role": "admin"}),
                               ("DELETE", f"/api/people/{lina}", None), ("PUT", f"/api/people/{lina}/may", {"by": admin, "may": {}}),
                               ("POST", "/api/push/subscribe", {"person_id": admin, "endpoint": "https://web.push.apple.com/x", "p256dh": "x", "auth": "y"})):
        r = c.request(method, path, json=body)
        assert (r.status_code, r.json()["detail"]) == (409, "moved_away"), (method, path)


def test_a_member_is_never_offered_to_keep_a_moved_home():
    """The notice offers Keep using this one to an admin only, with the warning that two copies drift apart."""
    start = (ROOT / "household" / "web" / "start.js").read_text()
    assert 'admin ? el("button", { class: "primary grow", onclick: () => finish(true) }, t("moved_stay")) : null' in start
    assert 'admin ? el("p", { class: "small" }, t("moved_stay_warn")) : null' in start
    assert 'post("/api/move/stay", { by: person.id })' in start


def test_a_new_computer_starts_from_the_backup(tmp_path):
    c, admin = old_home(tmp_path)
    name = c.post("/api/move/out", json={"by": admin}).json()["name"]
    backup = (tmp_path / "old" / "backups" / name).read_bytes()
    new = client(tmp_path / "new")
    r = new.post("/api/restore", files={"file": ("household.db", backup)})
    assert r.status_code == 200, r.text
    assert r.json()["counts"] == c.get("/api/data/counts").json()
    assert sorted(p["name"] for p in new.get("/api/people").json()) == ["Hanna", "Lina"]
    assert new.get("/api/status").json()["moved_out_at"] is None, "the new computer is the live copy"
    assert compare_db.main([str(tmp_path / "old" / "backups" / name), str(tmp_path / "new" / "household.db")]) == 0


def test_a_backup_never_replaces_a_home_in_use(tmp_path):
    c, admin = old_home(tmp_path)
    name = c.post("/api/move/out", json={"by": admin}).json()["name"]
    r = c.post("/api/restore", files={"file": ("x.db", (tmp_path / "old" / "backups" / name).read_bytes())})
    assert r.status_code == 409 and r.json()["detail"] == "home_not_empty"


@pytest.mark.parametrize("content", [b"not a database at all", b"SQLite format 3\x00" + b"\x00" * 100])
def test_only_a_yusri_backup_is_taken(tmp_path, content):
    r = client(tmp_path / "new").post("/api/restore", files={"file": ("x.db", content)})
    assert r.status_code == 422 and r.json()["detail"] == "not_a_backup"
    assert not (tmp_path / "new" / ".restore.db").exists()


def test_a_backup_from_a_newer_yusri_is_refused(tmp_path):
    path = tmp_path / "newer.db"
    db.create(path)
    con = sqlite3.connect(path)
    con.execute(f"PRAGMA user_version = {len(db.MIGRATIONS) + 1}")
    con.commit()
    con.close()
    with pytest.raises(moving.NotABackup, match="backup_newer"):
        moving.check_backup(path)


def test_an_older_backup_is_brought_up_to_date(tmp_path):
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    for number, script in enumerate(db.MIGRATIONS[:24], start=1):
        con.executescript(f"BEGIN; {script}; PRAGMA user_version = {number}; COMMIT;")
    con.execute("INSERT INTO people (name, language, created_at) VALUES ('Hanna', 'de', '2026-01-01')")
    con.commit()
    con.close()
    new = client(tmp_path / "new")
    assert new.post("/api/restore", files={"file": ("old.db", path.read_bytes())}).status_code == 200
    con = sqlite3.connect(tmp_path / "new" / "household.db")
    assert con.execute("PRAGMA user_version").fetchone()[0] == len(db.MIGRATIONS)
    assert con.execute("SELECT name FROM people").fetchone()[0] == "Hanna"


def test_compare_says_when_counts_differ(tmp_path, capsys):
    c, admin = old_home(tmp_path)
    name = c.post("/api/move/out", json={"by": admin}).json()["name"]
    c.post("/api/move/stay", json={"by": admin})  # a moved home is read only (FN-12): it is live again before the change
    assert c.post("/api/people", json={"name": "Selim"}).status_code == 201
    assert compare_db.main([str(tmp_path / "old" / "backups" / name), str(tmp_path / "old" / "household.db")]) == 1
    out = capsys.readouterr().out
    assert "people" in out and "DIFFERENT" in out


# --- I2: Docker -------------------------------------------------------------------------------------------------

def test_the_image_keeps_private_data_out_and_runs_as_its_own_user():
    ignore = (ROOT / ".dockerignore").read_text().split()
    for private in ("data", "*.db", "*.private.json", "proof/receipts", "proof/booklets", "proof/waste", "proof/imports"):
        assert private in ignore, private
    dockerfile = (ROOT / "Dockerfile").read_text()
    assert "USER yusri" in dockerfile and "VOLUME /data" in dockerfile and "HEALTHCHECK" in dockerfile and "/api/status" in dockerfile


def test_compose_runs_yusri_alone_with_limits_and_ollama_only_by_profile():
    text = (ROOT / "compose.yaml").read_text()
    assert 'profiles: ["ai"]' in text and text.count("mem_limit") == 3 and 'profiles: ["https"]' in text and "OLLAMA_URL" in text
    assert "8091:8080" in (ROOT / "compose.staging.yaml").read_text()


def test_ollama_and_the_shown_address_come_from_the_environment(monkeypatch):
    import os

    from household import server
    env = {**os.environ, "OLLAMA_URL": "http://ollama:11434/"}
    out = subprocess.run([sys.executable, "-c", "from household import receipts; print(receipts.OLLAMA)"],
                         capture_output=True, text=True, env=env, cwd=ROOT, timeout=60).stdout.strip()
    assert out == "http://ollama:11434"  # in its own process: reloading the module here would swap its classes
    monkeypatch.setenv("HOUSEHOLD_ADDRESS", "192.168.1.20")
    assert server.own_address() == "192.168.1.20"


def test_a_firewall_whose_state_needs_a_password_still_gets_a_hint():
    """ufw shows its state only to root; without a password the start script can't tell, so it says what to run if
    phones can't open Yusri (found live: port 8092 was blocked and nothing was said)."""
    def run(*cmd):
        return "ERROR: You need to be root to run this script\n" if "ufw" in cmd else None
    note = firewall.note("192.168.8.64", 8092, run, lambda n: n == "ufw", lambda: "Linux")
    assert "If phones can't open Yusri" in note and "sudo ufw allow from 192.168.8.0/24 to any port 8092 proto tcp" in note
    readable_open = lambda *cmd: "Status: active\n8092/tcp ALLOW 192.168.8.0/24\n" if "ufw" in cmd else None  # noqa: E731
    assert firewall.note("192.168.8.64", 8092, readable_open, lambda n: n == "ufw", lambda: "Linux") is None
    assert firewall.note("192.168.8.64", 8092, run, lambda n: False, lambda: "Linux") is None
    assert firewall.note("192.168.8.64", 8092, run, lambda n: n == "ufw", lambda: "Darwin") is None


def test_installing_with_docker_never_runs_the_tests():
    compose = (ROOT / "compose.yaml").read_text()
    assert "build:\n      context: .\n      target: app" in compose


def test_linux_docker_can_reach_the_hosts_private_ollama():
    host = (ROOT / "compose.host.yaml").read_text()
    assert "network_mode: host" in host and "http://127.0.0.1:11434" in host
    assert "ports: !reset []" in host
    for guide in ("README.md", "README.de.md"):
        assert "compose.host.yaml" in (ROOT / "docs" / "user" / guide).read_text()


def test_the_models_page_knows_when_yusri_is_in_docker(monkeypatch):
    from household import models

    real = pathlib.Path.exists
    monkeypatch.setattr(pathlib.Path, "exists", lambda self: str(self) == "/.dockerenv" or real(self))
    assert models.in_container()
    monkeypatch.setattr(pathlib.Path, "exists", lambda self: str(self) != "/.dockerenv" and real(self))
    assert not models.in_container()
    for lang in ("en", "de"):
        assert "runtime_off_docker" in (ROOT / "household" / "web" / "i18n" / f"{lang}.js").read_text()


def test_the_start_message_names_the_port_the_computer_opens_not_the_one_inside_docker(monkeypatch):
    """Found 18 Dec 2026 on a new Docker install with HOUSEHOLD_PORT=8097: Yusri listens on 8080 inside its container,
    and its start message told people to open :8080. compose.yaml now hands the published port over as
    HOUSEHOLD_PUBLIC_PORT, and every address Yusri shows uses it."""
    from household import hosts
    monkeypatch.delenv("HOUSEHOLD_PUBLIC_PORT", raising=False)
    monkeypatch.delenv("HOUSEHOLD_PORT", raising=False)
    assert hosts.public_port() == 8080
    monkeypatch.setenv("HOUSEHOLD_PORT", "8091")
    assert hosts.public_port() == 8091  # no Docker: what it listens on is what people open
    monkeypatch.setenv("HOUSEHOLD_PUBLIC_PORT", "8097")
    assert hosts.public_port() == 8097  # Docker with a port of your own
    for name in ("compose.yaml", "compose.staging.yaml"):
        assert "HOUSEHOLD_PUBLIC_PORT: ${HOUSEHOLD_PORT" in (ROOT / name).read_text(), name


def test_the_docker_settings_example_leaves_the_ai_address_to_the_compose_files():
    """Found 19 Dec 2026 on a new install: a copied .env.example set OLLAMA_URL to host.docker.internal, which the Linux
    host-network file cannot resolve, so the AI model page said it got no answer. The line stays a comment."""
    lines = [x.strip() for x in (ROOT / ".env.example").read_text().splitlines()]
    assert not [x for x in lines if x.startswith("OLLAMA_URL=")], "OLLAMA_URL must not be set in the example"
    assert "# OLLAMA_URL=http://host.docker.internal:11434" in lines
