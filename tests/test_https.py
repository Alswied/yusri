# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""P2: HTTPS as a choice. Off by default, plain HTTP keeps working; Caddy is the local way, Tailscale an online extra."""
import subprocess
import sys

import pytest
from shared import *  # noqa: F403

from household import online, secure
from household.__main__ import https_plan

ROOT = pathlib.Path(__file__).parent.parent


@pytest.fixture
def home(tmp_path):
    app = create_app(tmp_path, FakeReader())
    c = TestClient(app)
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    member = c.post("/api/people", json={"name": "Lena"}).json()["id"]
    return c, admin, member, tmp_path, app


def test_https_is_off_on_a_new_home_and_plain_http_works(home):
    c, *_ = home
    state = c.get("/api/https").json()
    assert state["mode"] == "off" and state["port"] == 8443 and not state["root_ready"] and not state["tailscale_on"]
    assert c.get("/api/https/root.crt").status_code == 404


def test_only_an_admin_switches_secure_at_home_and_anywhere_follows_remote_access(home):
    c, admin, member, folder, _ = home
    assert c.put("/api/https", json={"by": member, "mode": "caddy"}).status_code == 403
    assert c.put("/api/https", json={"by": admin, "mode": "sideways"}).status_code == 422
    assert c.put("/api/https", json={"by": admin, "mode": "tailscale"}).status_code == 422  # not a choice here any more
    assert c.put("/api/https", json={"by": admin, "mode": "caddy"}).json()["mode"] == "caddy"
    conn = db.connect(folder / "household.db")
    with db.tx(conn):
        conn.execute("UPDATE settings SET value = '{\"mode\": \"tailscale\"}' WHERE key = 'https'")  # an older home's choice
    conn.close()
    assert c.get("/api/https").json()["mode"] == "off" and c.get("/api/https").json()["in_docker"] is False


def test_the_root_certificate_is_offered_once_caddy_made_it(home):
    c, _, _, folder, _ = home
    cert = folder / secure.ROOT
    cert.parent.mkdir(parents=True)
    cert.write_text("-----BEGIN CERTIFICATE-----\nmade up\n-----END CERTIFICATE-----\n")
    r = c.get("/api/https/root.crt")
    assert r.status_code == 200 and r.headers["content-type"] == "application/x-x509-ca-cert" and "made up" in r.text
    assert c.get("/api/https").json()["root_ready"]


def test_the_start_scripts_learn_the_choice(tmp_path):
    assert https_plan(tmp_path) == "HTTPS_MODE=off"  # no household yet
    create_app(tmp_path, FakeReader())
    lines = dict(line.split("=", 1) for line in https_plan(tmp_path).splitlines())
    assert lines["HTTPS_MODE"] == "off" and lines["HTTPS_PORT"] == "8443" and lines["HOUSEHOLD_UPSTREAM"] == "127.0.0.1:8080"
    assert lines["HOUSEHOLD_CADDY_DATA"].endswith("caddy") and pathlib.Path(lines["CADDYFILE"]).name == "Caddyfile"
    assert lines["TAILSCALE"] == "off"  # Remote access off: nothing reaches the internet for it
    conn = db.connect(tmp_path / "household.db")
    with db.tx(conn):
        secure.set_mode(conn, "caddy", db.now())
        online.switch(conn, "tailscale", True, None, db.now())
    conn.close()
    both = dict(line.split("=", 1) for line in https_plan(tmp_path).splitlines())
    assert both["HTTPS_MODE"] == "caddy" and both["TAILSCALE"] == "on"  # each on its own, both at once


def test_caddy_makes_certificates_for_this_computer_only():
    text = secure.sites("192.168.1.20", {"yusri-air", "192.168.1.20"})
    assert text == "https://localhost:8443, https://192.168.1.20:8443, https://yusri-air:8443, https://yusri-air.local:8443"
    caddyfile = (ROOT / "Caddyfile").read_text()
    assert "tls internal" in caddyfile and "local_certs" in caddyfile and "skip_install_trust" in caddyfile
    assert "{$HOUSEHOLD_SITES" in caddyfile and "{$HOUSEHOLD_UPSTREAM" in caddyfile and "admin off" in caddyfile
    assert "protocols h1 h2" in caddyfile  # no HTTP/3: Safari kept loading behind a firewall that lets in TCP only
    for script in ("start.sh", "start.bat"):
        text = (ROOT / script).read_text()
        assert "-m household https" in text and "caddy run --config" in text and "tailscale serve --bg" in text, script
        assert "tailscale serve --https=443 off" in text, script  # switched off: only what Yusri started stops
    assert subprocess.run(["sh", "-n", str(ROOT / "start.sh")]).returncode == 0


def test_the_start_script_runs_caddy_only_when_chosen(tmp_path):
    """start.sh's HTTPS part with fake programs: Caddy starts with the plan's values, and nothing when it's off."""
    script = (ROOT / "start.sh").read_text()
    part = script[script.index("# HTTPS, if the family chose it"):script.index('echo "Starting Yusri..."')]
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "caddy").write_text('#!/bin/sh\necho "caddy $* sites=$HOUSEHOLD_SITES up=$HOUSEHOLD_UPSTREAM" >> "$LOG"\n')
    (bin_dir / "caddy").chmod(0o755)
    venv = tmp_path / ".venv" / "bin"
    venv.mkdir(parents=True)
    for chosen in ("caddy", "off"):
        (venv / "python").write_text(f"#!/bin/sh\nprintf 'HTTPS_MODE={chosen}\\nHOUSEHOLD_SITES=https://localhost:8443, https://10.0.0.5:8443\\n"
                                     f"HOUSEHOLD_UPSTREAM=127.0.0.1:8080\\nHTTPS_PORT=8443\\nCADDYFILE=/x/Caddyfile\\nDATA_DIR={tmp_path}\\n'\n")
        (venv / "python").chmod(0o755)
        log = tmp_path / f"{chosen}.log"
        env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "LOG": str(log)}
        out = subprocess.run(["sh", "-c", part + "\nwait\n"], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30)
        assert out.returncode == 0, out.stderr
        if chosen == "caddy":
            assert "HTTPS is on" in out.stdout
            assert log.read_text().strip() == ("caddy run --config /x/Caddyfile --adapter caddyfile "
                                               "sites=https://localhost:8443, https://10.0.0.5:8443 up=127.0.0.1:8080")
        else:
            assert not log.exists() and out.stdout == ""


def test_only_this_computers_tailscale_name_is_answered_and_only_while_on(home):
    c, admin, _, folder, app = home
    conn = db.connect(folder / "household.db")
    with db.tx(conn):
        secure.save_tailnet_name(conn, "yusri-air.tail1234.ts.net", db.now())
    conn.close()
    named = TestClient(app, base_url="https://yusri-air.tail1234.ts.net")
    assert named.get("/api/status").status_code == 400  # the extra is off
    assert c.put("/api/online/tailscale", json={"by": admin, "on": True}).status_code == 200
    assert named.get("/api/status").status_code == 200
    assert TestClient(app, base_url="https://other.tail1234.ts.net").get("/api/status").status_code == 400
    c.put("/api/online/tailscale", json={"by": admin, "on": False})
    assert named.get("/api/status").status_code == 400


def test_the_tailscale_name_comes_from_the_tailscale_app():
    assert secure.tailnet_name(lambda: '{"Self": {"DNSName": "Yusri-Air.tail1234.ts.net."}}') == "yusri-air.tail1234.ts.net"
    assert secure.tailnet_name(lambda: '{"Self": {"DNSName": "evil.example.com."}}') is None
    assert secure.tailnet_name(lambda: "not json") is None

    def missing():
        raise FileNotFoundError("tailscale")
    assert secure.tailnet_name(missing) is None


def test_the_python_module_prints_the_plan(tmp_path):
    out = subprocess.run([sys.executable, "-m", "household", "https"], capture_output=True, text=True, cwd=ROOT,
                         env={**__import__("os").environ, "HOUSEHOLD_DATA": str(tmp_path)}, timeout=60)
    assert out.stdout.strip() == "HTTPS_MODE=off"


def test_in_docker_the_tailscale_name_is_given_and_the_switch_works_at_once(tmp_path, monkeypatch):
    """Yusri in Docker can't ask the Tailscale app: the name comes from HOUSEHOLD_TAILSCALE_NAME. Tailscale Serve stays
    on the computer, and Remote access in Yusri decides at once whether that name is answered, with no restart."""
    monkeypatch.setenv("HOUSEHOLD_TAILSCALE_NAME", "Hanna-Mac.tail1234.ts.net")
    monkeypatch.setattr(secure, "found", lambda program: False)  # inside the container: no caddy, no tailscale
    app = create_app(tmp_path, FakeReader())
    c = TestClient(app)
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    state = c.get("/api/https").json()
    assert state["tailscale_found"] and not state["caddy_found"]
    away = TestClient(app, base_url="https://hanna-mac.tail1234.ts.net")
    assert away.get("/api/status").status_code == 400
    c.put("/api/online/tailscale", json={"by": admin, "on": True})
    assert away.get("/api/status").status_code == 200 and c.get("/api/https").json()["tailnet_name"] == "hanna-mac.tail1234.ts.net"
    c.put("/api/online/tailscale", json={"by": admin, "on": False})
    assert away.get("/api/status").status_code == 400
    root = tmp_path / secure.ROOT  # Caddy in its own container made the certificate in the shared data folder
    root.parent.mkdir(parents=True)
    root.write_text("cert")
    assert c.get("/api/https").json()["caddy_found"]
    monkeypatch.setenv("HOUSEHOLD_TAILSCALE_NAME", "evil.example.com")
    assert secure.given_tailnet_name() is None


def test_the_start_script_starts_caddy_and_tailscale_each_on_its_own(tmp_path):
    script = (ROOT / "start.sh").read_text()
    part = script[script.index("# HTTPS, if the family chose it"):script.index('echo "Starting Yusri..."')]
    bin_dir, venv = tmp_path / "bin", tmp_path / ".venv" / "bin"
    bin_dir.mkdir()
    venv.mkdir(parents=True)
    for program in ("caddy", "tailscale"):
        (bin_dir / program).write_text(f'#!/bin/sh\necho "{program} $*" >> "$LOG"\n')
        (bin_dir / program).chmod(0o755)
    (venv / "python").write_text(f"#!/bin/sh\nprintf 'HTTPS_MODE=caddy\\nTAILSCALE=on\\nHOUSEHOLD_SITES=https://localhost:8443\\n"
                                 f"HOUSEHOLD_UPSTREAM=127.0.0.1:8080\\nHTTPS_PORT=8443\\nCADDYFILE=/x/Caddyfile\\nDATA_DIR={tmp_path}\\n'\n")
    (venv / "python").chmod(0o755)
    log = tmp_path / "both.log"
    out = subprocess.run(["sh", "-c", part + "\nwait\n"], cwd=tmp_path, env={"PATH": f"{bin_dir}:/usr/bin:/bin", "LOG": str(log)},
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    ran = log.read_text()
    assert "caddy run" in ran and "tailscale serve --bg http://127.0.0.1:8080" in ran
