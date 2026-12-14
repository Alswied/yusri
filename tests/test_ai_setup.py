# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""AI4: setting up an AI server step by step. The page shows the steps; the script does them on the server."""
import os
import pathlib
import shutil
import subprocess

import pytest

from household import aisetup

SCRIPT = pathlib.Path(__file__).parent.parent / "scripts" / "ai-server.sh"
YUSRI = "192.168.1.5"


@pytest.mark.parametrize("system, expected", [
    ("linux", ["curl -fsSL https://ollama.com/install.sh | sh", "ollama.service.d/yusri.conf", f"ufw allow from {YUSRI} to any port 11434 proto tcp"]),
    ("macos", ["launchctl setenv OLLAMA_HOST 0.0.0.0:11434", f"pass in quick proto tcp from {YUSRI} to any port 11434", "pfctl -a com.apple/yusri"]),
    ("windows", ['SetEnvironmentVariable("OLLAMA_HOST", "0.0.0.0:11434", "User")', f"-RemoteAddress {YUSRI}", "New-NetFirewallRule"]),
])
def test_each_system_gets_its_own_steps_by_hand_with_the_address(system, expected):
    r = aisetup.steps(system, YUSRI, "en")
    commands = " ".join(s["command"] or "" for s in r["manual"])
    for part in expected:
        assert part in commands, part
    assert [s["key"] for s in r["steps"]] == ["install", "run", "connect", "off"]
    assert "ollama pull qwen3.5:4b" in commands
    assert YUSRI in next(s["text"] for s in r["manual"] if s["key"] == "firewall")


@pytest.mark.parametrize("system, run, off", [
    ("macos", f"curl -fsSL http://{YUSRI}:8080/api/ai-server/script.sh | sh -s -- {YUSRI}", "| sh -s -- --off"),
    ("linux", f"curl -fsSL http://{YUSRI}:8080/api/ai-server/script.sh | sh -s -- {YUSRI}", "| sh -s -- --off"),
    ("windows", f"irm http://{YUSRI}:8080/api/ai-server/script.ps1", "ai-server.ps1\" -Off"),
])
def test_one_line_runs_the_setup_and_one_line_switches_it_off(system, run, off):
    r = aisetup.steps(system, YUSRI, "en", base=f"http://{YUSRI}:8080")
    steps = {s["key"]: s for s in r["steps"]}
    assert run in steps["run"]["command"] and off in steps["off"]["command"]
    assert "This computer" in steps["off"]["text"] and "Find AI servers" in steps["connect"]["text"]
    assert r["script"].startswith(f"http://{YUSRI}:8080/api/ai-server/script.")


def test_the_steps_are_in_german_too():
    de = aisetup.steps("linux", YUSRI, "de")
    assert de["steps"][0]["title"] == "Ollama auf dem KI-Server installieren" and "Prüfen" in de["steps"][2]["text"]
    assert "hostname -I" in de["steps"][2]["text"]
    assert set(aisetup.TEXT["en"]) == set(aisetup.TEXT["de"])


def test_no_steps_for_a_public_address():
    with pytest.raises(ValueError, match="not_home"):
        aisetup.steps("linux", "8.8.8.8")


def test_the_page_gets_the_steps_with_this_computers_address(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from household import server
    monkeypatch.setattr(server, "own_address", lambda: "192.168.1.7")
    c = TestClient(server.create_app(tmp_path, None), base_url="http://localhost:8095")
    r = c.get("/api/ai-server/steps?system=windows&language=de").json()
    assert r["address"] == "192.168.1.7" and r["system"] == "windows"
    assert "-RemoteAddress 192.168.1.7" in r["manual"][1]["command"] and r["steps"][0]["title"] == "Ollama auf dem KI-Server installieren"
    assert "http://192.168.1.7:8095/api/ai-server/script.ps1" in r["steps"][1]["command"]  # opened on localhost: the port Yusri listens on
    home = TestClient(server.create_app(tmp_path, None), base_url="http://192.168.1.7:8091")
    assert "http://192.168.1.7:8091/api/ai-server/script.sh" in home.get("/api/ai-server/steps?system=macos").json()["steps"][1]["command"]
    assert c.get("/api/ai-server/steps?system=amiga").status_code == 422


def test_yusri_hands_out_the_scripts_themselves(tmp_path):
    from fastapi.testclient import TestClient

    from household import server
    c = TestClient(server.create_app(tmp_path, None), base_url="http://192.168.1.7:8080")
    sh, ps1 = c.get("/api/ai-server/script.sh"), c.get("/api/ai-server/script.ps1")
    assert sh.status_code == ps1.status_code == 200
    assert sh.text == SCRIPT.read_text() and ps1.text == (SCRIPT.parent / "ai-server.ps1").read_text()
    assert "attachment" in sh.headers["content-disposition"]


def test_find_knocks_only_on_the_home_network_and_only_for_an_admin(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from household import place, server
    knocked = []
    monkeypatch.setattr(place, "knock", lambda a, timeout=0.7: knocked.append(a) or ({"address": a, "version": "0.12"} if a == "192.168.1.20" else None))
    monkeypatch.setattr(server, "own_address", lambda: "192.168.1.7")
    c = TestClient(server.create_app(tmp_path, None), base_url="http://localhost")
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    lena = c.post("/api/people", json={"name": "Lena"}).json()["id"]
    assert c.post("/api/ai-server/find", json={"by": lena}).status_code == 403 and knocked == []
    # The answer gained "network" and "whole" in 0.1.190: a home network can be wider than Yusri can knock on, and
    # "nothing answered" said of a part of it would be a claim about addresses nobody looked at. This computer has no
    # 192.168.1.7, so its width cannot be read and a /24 is assumed, which is what this test knew before.
    assert c.post("/api/ai-server/find", json={"by": admin}).json() == {
        "found": [{"address": "192.168.1.20", "version": "0.12"}], "network": "192.168.1.0/24", "whole": True}
    assert len(knocked) == 253 and "192.168.1.7" not in knocked and all(a.startswith("192.168.1.") for a in knocked)
    knocked.clear()
    away = {"found": [], "network": None, "whole": True}
    assert place.find("8.8.8.8") == away and place.find("127.0.0.1") == away and knocked == []


# --- the script, with fake system commands that only write down what they were asked --------------------------------

FAKE = """#!/bin/sh
echo "$(basename "$0") $*" >> "$YUSRI_LOG"
case "$(basename "$0") $1" in
  "launchctl getenv") [ -f "$YUSRI_ENV" ] && cat "$YUSRI_ENV" ;;
  "launchctl setenv") printf '%s' "$3" > "$YUSRI_ENV" ;;
  "launchctl unsetenv") rm -f "$YUSRI_ENV" ;;
esac
exit 0
"""


@pytest.fixture
def server_box(tmp_path):
    """A pretend server: its own / folder, and fake system tools, so a test never quits or opens the real Ollama."""
    if not shutil.which("sh"):
        pytest.skip("needs a POSIX shell")
    bin_dir, root = tmp_path / "bin", tmp_path / "root"
    bin_dir.mkdir()
    (root / "etc").mkdir(parents=True)
    for name in ("systemctl", "ufw", "ollama", "launchctl", "pfctl", "curl", "osascript", "pkill", "open", "sleep", "ipconfig", "hostname", "lsof"):
        (bin_dir / name).write_text(FAKE)
        (bin_dir / name).chmod(0o755)
    log, env_file = tmp_path / "log", tmp_path / "launchctl-env"
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "YUSRI_ROOT": str(root), "YUSRI_LOG": str(log),
           "YUSRI_ENV": str(env_file), "YUSRI_STATE": str(tmp_path / "state"), "HOME": str(tmp_path)}

    def run(*args, system="Linux"):
        return subprocess.run(["sh", str(SCRIPT), *args], capture_output=True, text=True, env={**env, "YUSRI_SYSTEM": system}, timeout=30)
    return run, root, log, env_file, tmp_path / "state"


@pytest.mark.parametrize("address", ["8.8.8.8", "1.1.1.1", "192.169.0.1", "172.32.0.1", "10.0.0", "evil.example.com", "256.1.1.1", ""])
def test_the_script_refuses_an_address_outside_the_home(server_box, address):
    run, root, log, _, state = server_box
    r = run(address, "--yes")
    assert r.returncode == 2, r.stdout + r.stderr
    assert not state.exists() and not (root / "etc/systemd").exists()
    assert not log.exists() or "ufw" not in log.read_text()


def test_the_script_sets_up_linux_and_off_puts_it_back(server_box):
    run, root, log, _, state = server_box
    dropins = root / "etc/systemd/system/ollama.service.d"
    dropins.mkdir(parents=True)
    (dropins / "override.conf").write_text("[Service]\nEnvironment=\"OLLAMA_MODELS=/data\"\n")  # the family's own setting
    r = run(YUSRI, "--yes")
    assert r.returncode == 0, r.stderr
    assert 'OLLAMA_HOST=0.0.0.0:11434' in (dropins / "yusri.conf").read_text()
    calls = log.read_text()
    assert f"ufw allow from {YUSRI} to any port 11434 proto tcp" in calls
    assert "systemctl restart ollama" in calls and "ollama pull qwen3.5:4b" in calls
    assert f"ADDRESS={YUSRI}" in state.read_text()

    r = run("--off", "--yes")
    assert r.returncode == 0, r.stderr
    assert not (dropins / "yusri.conf").exists() and not state.exists()
    assert (dropins / "override.conf").read_text().startswith("[Service]"), "the family's own setting stays"
    assert f"ufw delete allow from {YUSRI} to any port 11434 proto tcp" in log.read_text()


def test_the_script_sets_up_a_mac_and_off_restores_the_old_value(server_box):
    run, _, log, env_file, state = server_box
    env_file.write_text("127.0.0.1:11500")  # what OLLAMA_HOST was before
    assert run(YUSRI, "--yes", system="Darwin").returncode == 0
    assert env_file.read_text() == "0.0.0.0:11434"
    calls = log.read_text()
    assert "pfctl -a com.apple/yusri -f -" in calls and "open -a Ollama" in calls and "ipconfig getifaddr en0" in calls
    assert run(YUSRI, "--yes", system="Darwin").returncode == 0  # a second run keeps the first old value
    assert run("--off", "--yes", system="Darwin").returncode == 0
    assert env_file.read_text() == "127.0.0.1:11500"
    assert "pfctl -a com.apple/yusri -F all" in log.read_text() and not state.exists()


def test_off_on_a_mac_with_nothing_before_unsets_it(server_box):
    run, _, _, env_file, _ = server_box
    assert run(YUSRI, "--yes", system="Darwin").returncode == 0
    assert run("--off", "--yes", system="Darwin").returncode == 0
    assert not env_file.exists()


@pytest.mark.parametrize("before", ["0.0.0.0:11434", "0.0.0.0", ":11434"])
def test_off_never_puts_back_a_value_open_to_the_whole_network(server_box, before):
    """A Mac already open to the network from an earlier setup: switching off closes it, it doesn't restore it."""
    run, _, _, env_file, _ = server_box
    env_file.write_text(before)
    assert run(YUSRI, "--yes", system="Darwin").returncode == 0
    assert run("--off", "--yes", system="Darwin").returncode == 0
    assert not env_file.exists()


def test_off_on_a_mac_says_only_what_is_true(server_box, tmp_path):
    """Switching off restarts Ollama without a second question, then checks: it claims "only on this Mac" only when
    Ollama really stopped listening on the network, and otherwise says what to switch off in the app."""
    run, _, log, _, _ = server_box
    assert run(YUSRI, "--yes", system="Darwin").returncode == 0
    r = run("--off", "--yes", system="Darwin")
    assert "pkill -x Ollama" in log.read_text() and "open -a Ollama --env OLLAMA_HOST=127.0.0.1:11434" in log.read_text()
    assert "open -a Ollama --env OLLAMA_HOST=0.0.0.0:11434" in log.read_text()  # the setup gave it the network directly
    assert "listens only on this Mac" in r.stdout
    assert run(YUSRI, "--yes", system="Darwin").returncode == 0
    lsof = tmp_path / "bin" / "lsof"
    lsof.write_text('#!/bin/sh\necho "ollama 1 me 3u IPv6 0x1 0t0 TCP *:11434 (LISTEN)"\n')  # still open, as the app may keep it
    r = run("--off", "--yes", system="Darwin")
    assert "still open to the network" in r.stdout and "listens only on this Mac" not in r.stdout


def test_off_on_a_mac_without_a_setup_still_closes_an_open_ollama(server_box, tmp_path):
    run, _, log, _, _ = server_box
    r = run("--off", "--yes", system="Darwin")
    assert r.returncode == 0 and "Nothing to switch off" in r.stdout and "pkill" not in (log.read_text() if log.exists() else "")
    (tmp_path / "bin" / "lsof").write_text('#!/bin/sh\necho "ollama 1 me 3u IPv6 0x1 0t0 TCP *:11434 (LISTEN)"\n')
    r = run("--off", "--yes", system="Darwin")
    assert r.returncode == 0 and "launchctl unsetenv OLLAMA_HOST" in log.read_text()
    assert "open -a Ollama --env OLLAMA_HOST=127.0.0.1:11434" in log.read_text()


def test_off_without_a_setup_says_so(server_box):
    run, *_ = server_box
    r = run("--off", "--yes")
    assert r.returncode == 2 and "nothing to switch off" in r.stderr


def test_the_windows_script_checks_the_address_and_can_switch_off():
    text = (SCRIPT.parent / "ai-server.ps1").read_text()
    for part in ("[switch]$Off", "Test-HomeAddress", "New-NetFirewallRule", "Remove-NetFirewallRule", "OLLAMA_HOST", "Read-Host"):
        assert part in text, part
