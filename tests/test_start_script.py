# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""./start.sh with the AI on another computer (Hadi, 19 Dec 2026): the script checked 127.0.0.1 for Ollama whatever
OLLAMA_URL said, so a computer using another one's AI was told to install Ollama, or got a second one started. It is run
here for real in a sandbox: a stand-in Python that only prints what the script asks of it, a fake Ollama on another
address, and a PATH with no ollama at all."""
import http.server
import json
import pathlib
import shutil
import subprocess
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture
def sandbox(tmp_path):
    shutil.copy(ROOT / "start.sh", tmp_path / "start.sh")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    (tmp_path / ".venv" / "bin").mkdir(parents=True)
    shutil.copy(ROOT / "pyproject.toml", tmp_path / ".venv" / ".installed")  # "already installed": no uv needed
    py = tmp_path / ".venv" / "bin" / "python"
    py.write_text('#!/bin/sh\ncase "$2" in household.models) echo qwen3.5:2b ;; https) ;; *) echo "APP OLLAMA_URL=$OLLAMA_URL" ;; esac\n')
    py.chmod(0o755)
    return tmp_path


def fake_ollama(models):
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = json.dumps({"version": "0"} if self.path == "/api/version" else {"models": [{"name": m} for m in models]}).encode()
            self.send_response(200)
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    class V6(http.server.HTTPServer):
        address_family = __import__("socket").AF_INET6

    server = V6(("::1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://[::1]:{server.server_address[1]}"


def run(sandbox, url):
    return subprocess.run(["sh", "start.sh"], cwd=sandbox, capture_output=True, text=True, timeout=60,
                          env={"PATH": "/usr/bin:/bin", "OLLAMA_URL": url, "HOME": str(sandbox)})


def test_the_ai_on_another_computer_is_used_without_ollama_here(sandbox):
    server, url = fake_ollama(["qwen3.5:2b"])
    try:
        out = run(sandbox, url)
    finally:
        server.shutdown()
    assert out.returncode == 0, out.stdout + out.stderr
    assert f"The AI model qwen3.5:2b is ready on {url}" in out.stdout
    assert "needs Ollama" not in out.stdout
    assert f"APP OLLAMA_URL={url}" in out.stdout, "the app must be handed the same address"


def test_a_model_missing_on_the_other_computer_is_said_not_downloaded_here(sandbox):
    server, url = fake_ollama(["llama3:8b"])
    try:
        out = run(sandbox, url)
    finally:
        server.shutdown()
    assert "qwen3.5:2b isn't on" in out.stdout and "More → Settings → AI model" in out.stdout


def test_an_unreachable_other_computer_is_named_not_replaced_by_a_local_start(sandbox):
    out = run(sandbox, "http://[::1]:9")  # nothing listens there
    assert "isn't running at http://[::1]:9" in out.stdout
    assert "Starting Yusri..." in out.stdout, "Yusri still opens"
