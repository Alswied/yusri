# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The AI on modest hardware: benchmarks per machine (AI0), a model that fits (AI1), an optional AI computer (AI2)."""
import pathlib
import subprocess
import sys

import httpx

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "proof"))

import machine  # noqa: E402


def test_every_benchmark_takes_an_ollama_address():
    for script in ("typed.py", "bench_receipts.py", "bench_booklets.py", "bench_waste.py"):
        args = [sys.executable, str(ROOT / "proof" / script)] + (["run", "--help"] if script == "bench_receipts.py" else ["--help"])
        out = subprocess.run(args, capture_output=True, text=True, cwd=ROOT / "proof", timeout=60)
        assert out.returncode == 0, out.stderr
        assert "--ollama" in out.stdout, script


def test_the_machine_is_recorded(monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda url, **kw: httpx.Response(200, json={"version": "0.34.2"}, request=httpx.Request("GET", url)))
    m = machine.describe("http://127.0.0.1:11434")
    assert m["memory_gb"] > 0 and m["free_gb"] > 0 and m["chip"] and m["ollama"] == "0.34.2"
    assert m["runs_on"] in ("cpu", "gpu", "shared")
    assert "Ollama 0.34.2" in machine.label(m) and "Ollama at" not in machine.label(m)
    assert "Ollama at http://192.168.1.20:11434" in machine.label(m | {"ollama_url": "http://192.168.1.20:11434"})


def test_an_unreachable_ollama_is_recorded_as_unknown(monkeypatch):
    def down(url, **kw):
        raise httpx.ConnectError("down")
    monkeypatch.setattr(httpx, "get", down)
    assert machine.describe("http://127.0.0.1:1")["ollama"] is None


def test_the_least_free_memory_is_kept(monkeypatch):
    seen = iter([6.0, 4.5, 5.0, 5.5] + [5.5] * 100)

    class Memory:
        def __init__(self):
            self.available = next(seen) * 1024 ** 3
    monkeypatch.setattr(machine.psutil, "virtual_memory", Memory)
    with machine.Watch(every=0.01) as w:
        pass
    assert w.lowest_gb == 4.5


# --- AI1: a model that fits this computer ----------------------------------------------------------------------

import json  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient as _TestClient  # noqa: E402

from household import db, models, receipts, server  # noqa: E402
from household.server import create_app  # noqa: E402

LAPTOP_8GB = {"memory_gb": 8, "budget_gb": 4.0, "runs_on": "cpu", "chip": "Intel Core i5"}
M1_16GB = {"memory_gb": 16, "budget_gb": 10.4, "runs_on": "shared", "chip": "Apple M1"}
GPU_32GB = {"memory_gb": 32, "budget_gb": 11.0, "runs_on": "gpu", "chip": "AMD Ryzen 7"}


class TestClient(_TestClient):
    __test__ = False

    def __init__(self, app, base_url="http://localhost", **kw):
        super().__init__(app, base_url=base_url, **kw)


RECEIPT = {"store": "REWE", "branch": None, "date": "14.10.2026", "total": "3,78", "items": [
    {"name": "BIO VOLLM 1,5%", "quantity": 1, "barcode": None, "price": "1,29"}, {"name": "Butter", "quantity": 1, "barcode": None, "price": "2,49"}]}


class FakeOllama:
    """Ollama on one or more computers. `down` hosts don't answer; every chat is recorded with the host it reached."""

    def __init__(self):
        self.hosts = {"127.0.0.1:11434": {"tags": ["qwen3.5:4b", "qwen3.5:2b"], "loaded": {}, "vision": True}}
        self.down, self.chats, self.contexts = set(), [], []

    def handler(self, request):
        host = f"{request.url.host}:{request.url.port}"
        if host in self.down or host not in self.hosts:
            raise httpx.ConnectError("no answer", request=request)
        state, path = self.hosts[host], request.url.path
        body = json.loads(request.content) if request.content else {}
        if path == "/api/version":
            return httpx.Response(200, json={"version": state.get("version", "0.34.2")})
        if path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": n} for n in state["tags"]]})
        if path == "/api/ps":
            return httpx.Response(200, json={"models": [{"name": n, "size": int(s * 1e9)} for n, s in state["loaded"].items()]})
        if path == "/api/show":
            return httpx.Response(200, json={"capabilities": ["vision"] if state["vision"] else ["completion"]})
        if path == "/api/generate":
            return httpx.Response(200, json={"response": "1 2 3", "eval_count": 40, "eval_duration": int(2e9)})
        if path == "/api/chat":
            if body["model"] not in state["tags"]:
                return httpx.Response(404, json={"error": f"model '{body['model']}' not found"})
            # As Ollama does: a call longer than the context it asks for is refused (PLAN-D4). Four characters a
            # token, near what qwen3.5 counts for English, so the reader's own estimate of three is on the safe side.
            used = sum(len(m.get("content") or "") for m in body["messages"]) // 4
            self.contexts.append((host, body["options"].get("num_ctx"), used))
            if used > body["options"].get("num_ctx", 2048):
                return httpx.Response(400, json={"error": "the input length exceeds the context length"})
            self.chats.append((host, body["model"], body.get("keep_alive")))
            state["loaded"][body["model"]] = 3.0
            wants = (body.get("format") or {}).get("properties", {})
            answer = (RECEIPT if "items" in wants else {"lines": []} if "lines" in wants else {"savings": []} if "savings" in wants
                      else state.get("answer", {"action": "out_of_scope"}))
            return httpx.Response(200, json={"message": {"content": json.dumps(answer)}})
        return httpx.Response(404)


@pytest.fixture
def ollama(monkeypatch):
    fake = FakeOllama()
    real = httpx.Client
    transport = httpx.MockTransport(fake.handler)

    def call(method):
        def go(url, **kw):
            kw.pop("timeout", None)
            with real(transport=transport) as x:
                return x.request(method, url, **kw)
        return go
    monkeypatch.setattr(httpx, "get", call("GET"))
    monkeypatch.setattr(httpx, "post", call("POST"))
    monkeypatch.setattr(httpx, "request", lambda method, url, **kw: call(method)(url, **kw))
    return fake


@pytest.mark.parametrize("hw, expected, reason", [
    (LAPTOP_8GB, "qwen3.5:2b", "tight"),  # measured on the 8 GB server: 4b holds about 4 GB, 2b about 3 GB
    (M1_16GB, "qwen3.5:4b", "best"),
    (GPU_32GB, "qwen3.5:4b", "best"),
    ({"memory_gb": 4, "budget_gb": 2.0, "runs_on": "cpu"}, "qwen3.5:2b", "too_small"),
])
def test_each_computer_gets_a_model_that_fits(hw, expected, reason):
    picked = models.pick(hw)
    assert (picked["id"], picked["reason"]) == (expected, reason)
    assert models.entry(picked["id"]), "only listed models are picked"


def test_the_model_stays_loaded_for_a_whole_read():
    """At 3 minutes a read on the 8 GB server failed: the model was unloaded between its steps."""
    assert models.keep_alive_default(LAPTOP_8GB) == 10 and models.keep_alive_default(M1_16GB) == 10
    assert min(models.KEEP_ALIVE_CHOICES) >= 10
    reader = receipts.Reader()
    reader.keep_alive, reader.timeout = "10m", 600
    assert reader.held() == "10m"
    reader.timeout = 900  # a step that may take 15 minutes keeps the model at least that long
    assert reader.held() == "15m"


def test_the_expected_time_comes_from_the_measured_table():
    assert models.speed("shared", "qwen3.5:4b") == {"seconds": 29, "measured": True, "on": "M1 Pro, 16 GB"}
    assert models.speed("cpu", "qwen3.5:2b") == {"seconds": 355, "measured": True, "on": "8 GB Linux server"}
    assert models.speed("cpu", "qwen3.5:4b")["measured"] is False  # it gave up at 180 s: scaled from its speed
    assert models.speed("cpu", "gemma4:31b") is None


def test_the_guard_keeps_the_reserve_free():
    assert models.guard("qwen3.5:4b", free_gb=8, reserve_gb=2) is None
    refused = models.guard("qwen3.5:4b", free_gb=4, reserve_gb=2)
    assert refused == {"need_gb": 4.4, "free_gb": 4, "reserve_gb": 2}


def test_a_new_home_starts_with_the_model_that_fits(tmp_path, monkeypatch, ollama):
    monkeypatch.setattr(server, "hardware", lambda: LAPTOP_8GB)
    c = TestClient(create_app(tmp_path))  # the app's own reader, as on a real first start
    assert c.get("/api/status").json()["active_model"] == "qwen3.5:2b"
    view = c.get("/api/models").json()
    assert view["picked"] == "tight" and view["suggested"]["id"] == "qwen3.5:2b"
    assert view["settings"]["keep_alive"] == 10 and view["settings"]["reserve_gb"] == 1.0  # 2 GB refused on a normal day
    assert models.for_start(tmp_path) == "qwen3.5:2b"  # start.sh downloads the same one


def test_an_existing_home_keeps_its_model(tmp_path, monkeypatch, ollama):
    db.create(tmp_path / "household.db")  # a home from before AI1, with no model saved
    monkeypatch.setattr(server, "hardware", lambda: LAPTOP_8GB)
    c = TestClient(create_app(tmp_path))
    assert c.get("/api/status").json()["active_model"] == receipts.MODEL
    assert models.for_start(tmp_path) == receipts.MODEL


def test_start_script_downloads_the_pick_for_a_new_home(tmp_path, monkeypatch):
    monkeypatch.setattr(models, "hardware", lambda: LAPTOP_8GB)
    assert models.for_start(tmp_path / "new") == "qwen3.5:2b"


def test_a_model_that_would_crowd_the_computer_is_not_loaded(tmp_path, monkeypatch, ollama):
    monkeypatch.setattr(server, "hardware", lambda: M1_16GB)
    monkeypatch.setattr(models, "free_gb", lambda: 5.0)
    c = TestClient(create_app(tmp_path))
    r = c.post("/api/ask", json={"text": "tell me a joke", "language": "en"})
    assert r.status_code == 503 and r.json()["detail"] == "not_enough_memory"
    assert not ollama.chats, "nothing reached the model"
    c.put("/api/models/settings", json={"reserve_gb": 0.5})
    assert c.post("/api/ask", json={"text": "tell me a joke", "language": "en"}).status_code == 200
    assert ollama.chats


def test_a_loaded_model_needs_no_more_memory(tmp_path, monkeypatch, ollama):
    monkeypatch.setattr(server, "hardware", lambda: M1_16GB)
    monkeypatch.setattr(models, "free_gb", lambda: 1.0)
    ollama.hosts["127.0.0.1:11434"]["loaded"]["qwen3.5:4b"] = 3.1
    c = TestClient(create_app(tmp_path))
    assert c.post("/api/ask", json={"text": "tell me a joke", "language": "en"}).status_code == 200


def test_keep_alive_is_a_setting(tmp_path, monkeypatch, ollama):
    monkeypatch.setattr(server, "hardware", lambda: M1_16GB)
    monkeypatch.setattr(models, "free_gb", lambda: 12.0)
    c = TestClient(create_app(tmp_path))
    c.post("/api/ask", json={"text": "tell me a joke", "language": "en"})
    assert ollama.chats[-1][2] == "10m"
    assert c.put("/api/models/settings", json={"keep_alive": 7}).status_code == 422
    assert c.put("/api/models/settings", json={"keep_alive": 30}).json()["keep_alive"] == 30
    c.post("/api/ask", json={"text": "tell me a joke", "language": "en"})
    assert ollama.chats[-1][2] == "30m"
    assert TestClient(create_app(tmp_path)).get("/api/models").json()["settings"]["keep_alive"] == 30


def test_the_models_page_shows_the_time_per_receipt_here(tmp_path, monkeypatch, ollama):
    monkeypatch.setattr(server, "hardware", lambda: M1_16GB)
    monkeypatch.setattr(models, "hardware", lambda: M1_16GB)
    view = TestClient(create_app(tmp_path)).get("/api/models").json()
    row = next(m for m in view["models"] if m["id"] == "qwen3.5:4b")
    assert row["speed"]["seconds"] == 29 and row["speed"]["measured"]


# --- AI2: an optional AI computer in the home ------------------------------------------------------------------

import io  # noqa: E402

from PIL import Image  # noqa: E402

from household import hosts  # noqa: E402

OTHER = "192.168.1.20:11434"


def photo() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (400, 600), "white").save(out, "PNG")
    return out.getvalue()


@pytest.fixture
def home(tmp_path, monkeypatch, ollama):
    """A home with an admin, plenty of memory, and a stronger computer at 192.168.1.20 with qwen3.5:9b."""
    monkeypatch.setattr(server, "hardware", lambda: M1_16GB)
    monkeypatch.setattr(models, "free_gb", lambda: 12.0)
    ollama.hosts[OTHER] = {"tags": ["qwen3.5:9b", "qwen3.5:4b"], "loaded": {}, "vision": True, "version": "0.35.0"}
    c = TestClient(create_app(tmp_path))
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    return c, admin, ollama, tmp_path


def use_other(c, admin, address="192.168.1.20"):
    r = c.put("/api/ai-place", json={"by": admin, "where": "other", "other": address})
    assert r.status_code == 200, r.text
    assert c.post("/api/models/use", json={"id": "qwen3.5:9b", "where": "other"}).json() == {"active": "qwen3.5:9b"}
    return r.json()


@pytest.mark.parametrize("address", ["8.8.8.8", "1.1.1.1:11434", "ollama.example.com", "http://my-pc.dyndns.org:11434"])
def test_an_address_outside_the_home_is_refused(home, address):
    c, admin, _, _ = home
    r = c.put("/api/ai-place", json={"by": admin, "where": "other", "other": address})
    assert r.status_code == 422 and r.json()["detail"] == "not_home"
    assert c.get("/api/ai-place").json()["where"] == "here"


def test_a_name_that_points_outside_the_home_is_refused(monkeypatch):
    monkeypatch.setattr(hosts, "resolve", lambda name: ["203.0.113.9"])
    with pytest.raises(hosts.NotHome, match="not_home"):
        hosts.home_url("desktop.local")
    monkeypatch.setattr(hosts, "resolve", lambda name: ["192.168.1.20"])
    assert hosts.home_url("desktop.local") == "http://desktop.local:11434"


@pytest.mark.parametrize("address, url", [("192.168.1.20", "http://192.168.1.20:11434"), ("10.0.0.5:11500", "http://10.0.0.5:11500"),
                                          ("http://172.16.4.2:11434/", "http://172.16.4.2:11434"), ("[fd00::2]", "http://[fd00::2]:11434")])
def test_home_addresses_are_accepted(address, url):
    assert hosts.home_url(address) == url


def test_https_and_junk_are_refused():
    for text in ("https://192.168.1.20", "192.168.1.20:99999", "", "user@192.168.1.20"):
        with pytest.raises(hosts.NotHome, match="bad_address"):
            hosts.home_url(text)


def test_only_an_admin_chooses_where_the_ai_runs(home):
    c, admin, _, _ = home
    child = c.post("/api/people", json={"name": "Selim"}).json()["id"]
    assert c.put("/api/ai-place", json={"by": child, "where": "other", "other": "192.168.1.20"}).status_code == 403


def test_the_other_computer_is_used_and_recorded(home):
    c, admin, ollama, tmp_path = home
    view = use_other(c, admin)
    assert view["check"]["ok"] and view["check"]["version"] == "0.35.0" and view["check"]["vision"]
    answer = c.post("/api/ask", json={"text": "tell me a joke", "language": "en"}).json()
    assert answer["ai"] == {"host": OTHER, "model": "qwen3.5:9b", "fell_back": False}
    assert {h for h, _, _ in ollama.chats} == {OTHER}
    row = db.connect(tmp_path / "household.db").execute("SELECT model, ai_host FROM requests").fetchone()
    assert (row["model"], row["ai_host"]) == ("qwen3.5:9b", OTHER)
    assert c.get("/api/ai-place").json()["last"]["ai_host"] == OTHER


def test_a_receipt_read_on_the_other_computer_records_it(home):
    c, admin, ollama, tmp_path = home
    use_other(c, admin)
    r = c.post("/api/scan", files={"file": ("r.png", photo())})
    assert r.status_code == 200, r.text
    assert r.json()["ai"]["host"] == OTHER and len(r.json()["lines"]) == 2
    row = db.connect(tmp_path / "household.db").execute("SELECT model, ai_host FROM extractions").fetchone()
    assert (row["model"], row["ai_host"]) == ("qwen3.5:9b", OTHER)


def test_when_the_other_computer_is_down_this_one_reads_and_says_so(home):
    c, admin, ollama, tmp_path = home
    use_other(c, admin)
    ollama.down.add(OTHER)
    r = c.post("/api/scan", files={"file": ("r.png", photo())})
    assert r.status_code == 200 and r.json()["ai"] == {"host": "here", "model": "qwen3.5:4b", "fell_back": True}
    assert {h for h, _, _ in ollama.chats} == {"127.0.0.1:11434"}
    answer = c.post("/api/ask", json={"text": "tell me a joke", "language": "en"}).json()
    assert answer["ai"]["fell_back"] and answer["ai"]["host"] == "here"
    rows = db.connect(tmp_path / "household.db").execute("SELECT ai_host FROM extractions UNION ALL SELECT ai_host FROM requests").fetchall()
    assert [r["ai_host"] for r in rows] == ["here", "here"]
    assert c.get("/api/status").json()["model"]  # the screens still have an AI


def test_the_other_computer_is_used_again_once_it_answers(home):
    c, admin, ollama, _ = home
    use_other(c, admin)
    ollama.down.add(OTHER)
    c.post("/api/ask", json={"text": "tell me a joke", "language": "en"})
    ollama.down.clear()
    assert c.post("/api/ai-place/check").json()["check"]["ok"]  # the check every minute does the same
    assert c.post("/api/ask", json={"text": "tell me a joke", "language": "en"}).json()["ai"]["host"] == OTHER


def test_a_model_missing_on_the_other_computer_is_reported_not_swapped(home):
    c, admin, ollama, _ = home
    use_other(c, admin)
    ollama.hosts[OTHER]["tags"].remove("qwen3.5:9b")
    view = c.post("/api/ai-place/check").json()
    assert view["check"]["ok"] and view["check"]["installed"] is False
    r = c.post("/api/ask", json={"text": "tell me a joke", "language": "en"})
    assert r.status_code == 503 and r.json()["detail"] == "other_model_missing"
    assert not [h for h, _, _ in ollama.chats if h != OTHER], "this computer's model wasn't used instead"


def test_with_no_model_anywhere_the_screens_keep_working(home):
    c, admin, ollama, _ = home
    use_other(c, admin)
    ollama.down |= {OTHER, "127.0.0.1:11434"}
    assert c.post("/api/ask", json={"text": "tell me a joke", "language": "en"}).status_code == 503
    assert c.post("/api/additions", json={"name": "Milk", "quantity": 1, "category": "food"}).status_code == 201


def test_the_check_reports_version_models_images_and_speed(home):
    c, admin, ollama, _ = home
    use_other(c, admin)
    check = c.post("/api/ai-place/check").json()["check"]
    assert check["models"] == ["qwen3.5:4b", "qwen3.5:9b"] and check["installed"] and check["vision"]
    assert check["speed"]["tokens_per_s"] == 20.0
    ollama.down.add(OTHER)
    later = c.post("/api/ai-place/check").json()["check"]
    assert not later["ok"] and later["error"] == "no_answer"


def test_models_are_managed_on_the_other_computer(home):
    c, admin, ollama, _ = home
    assert c.get("/api/models?where=other").json()["detail"] == "no_other_computer"
    use_other(c, admin)
    view = c.get("/api/models?where=other").json()
    assert view["where"] == "other" and view["active"] == "qwen3.5:9b"
    nine = next(m for m in view["models"] if m["id"] == "qwen3.5:9b")
    assert nine["installed"] and nine["active"] and nine["fit"] == "unknown"
    assert c.delete("/api/models/qwen3.5:9b?where=other").json()["detail"] == "model_in_use"
    assert c.get("/api/models").json()["active"] == "qwen3.5:4b", "this computer keeps its own model"


def test_back_to_this_computer(home):
    c, admin, ollama, _ = home
    use_other(c, admin)
    assert c.put("/api/ai-place", json={"by": admin, "where": "here"}).json()["where"] == "here"
    c.post("/api/ask", json={"text": "tell me a joke", "language": "en"})
    assert ollama.chats[-1][0] == "127.0.0.1:11434"
    assert c.get("/api/ai-place").json()["other"] == "http://192.168.1.20:11434"  # kept for next time


def test_a_computer_without_a_graphics_chip_waits_longer_for_each_step(tmp_path, monkeypatch, ollama):
    monkeypatch.setattr(server, "hardware", lambda: LAPTOP_8GB)
    reader = receipts.Reader()
    create_app(tmp_path, reader)
    assert reader.timeout == 600  # 4b gave up at 180 s on the 8 GB server
    monkeypatch.setattr(server, "hardware", lambda: M1_16GB)
    other = receipts.Reader()
    create_app(tmp_path / "m1", other)
    assert other.timeout == 180


def test_the_server_uses_a_model_installed_there_not_this_computers_pick(tmp_path, monkeypatch, ollama):
    """Found in the live test: the 8 GB server picked qwen3.5:2b for itself, and the Mac had only qwen3.5:4b."""
    monkeypatch.setattr(server, "hardware", lambda: LAPTOP_8GB)
    monkeypatch.setattr(models, "free_gb", lambda: 6.0)
    ollama.hosts[OTHER] = {"tags": ["qwen3.5:4b"], "loaded": {}, "vision": True}
    c = TestClient(create_app(tmp_path))
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    assert c.get("/api/status").json()["active_model"] == "qwen3.5:2b"
    view = c.post("/api/ai-place/check", json={"by": admin, "other": "192.168.1.20"}).json()
    assert view["saved"] and view["check"]["installed"] and view["check"]["model"] == "qwen3.5:4b"
    assert view["other_model"] == "qwen3.5:4b"
    answer = c.post("/api/ask", json={"text": "tell me a joke", "language": "en"}).json()
    assert answer["ai"] == {"host": OTHER, "model": "qwen3.5:4b", "fell_back": False}
    ollama.down.add(OTHER)
    assert c.post("/api/ask", json={"text": "tell me a joke", "language": "en"}).json()["ai"] == {"host": "here", "model": "qwen3.5:2b", "fell_back": True}


def test_check_saves_the_address_only_once_it_answers(home):
    c, admin, ollama, _ = home
    ollama.down.add(OTHER)
    view = c.post("/api/ai-place/check", json={"by": admin, "other": "192.168.1.20"}).json()
    assert view["saved"] is False and view["check"]["error"] == "no_answer"
    assert view["where"] == "here" and view["other"] is None
    ollama.down.clear()
    view = c.post("/api/ai-place/check", json={"by": admin, "other": "192.168.1.20"}).json()
    assert view["saved"] and view["where"] == "other" and view["other"] == "http://192.168.1.20:11434"
    assert view["check"]["speed"]["tokens_per_s"] == 20.0


def test_a_server_with_no_listed_model_is_reported(home):
    c, admin, ollama, _ = home
    ollama.hosts[OTHER]["tags"] = ["llama3:8b"]
    check = c.post("/api/ai-place/check", json={"by": admin, "other": "192.168.1.20"}).json()["check"]
    assert check["ok"] and check["model"] is None and check["error"] == "no_model_there"


def test_an_old_three_minute_choice_counts_as_ten(tmp_path, monkeypatch, ollama):
    monkeypatch.setattr(server, "hardware", lambda: LAPTOP_8GB)
    monkeypatch.setattr(models, "free_gb", lambda: 6.0)
    c = TestClient(create_app(tmp_path))
    con = db.connect(tmp_path / "household.db")
    con.execute("INSERT INTO settings (key, value, updated_at) VALUES ('ai_keep_alive', '3', 'x')")
    con.close()
    c = TestClient(create_app(tmp_path))
    assert c.get("/api/models").json()["settings"]["keep_alive"] == 10
    assert c.put("/api/models/settings", json={"keep_alive": 3}).status_code == 422
    c.post("/api/ask", json={"text": "tell me a joke", "language": "en"})
    assert ollama.chats[-1][2] == "10m"


def test_the_scan_screen_knows_who_reads_and_how_long(tmp_path, monkeypatch, ollama):
    monkeypatch.setattr(server, "hardware", lambda: LAPTOP_8GB)
    monkeypatch.setattr(models, "free_gb", lambda: 6.0)
    ollama.hosts[OTHER] = {"tags": ["qwen3.5:4b"], "loaded": {}, "vision": True}
    c = TestClient(create_app(tmp_path))
    assert c.get("/api/status").json()["reading"] == {"where": "here", "model": "qwen3.5:2b", "away": False, "seconds": 355}
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    c.post("/api/ai-place/check", json={"by": admin, "other": "192.168.1.20"})
    reading = c.get("/api/status").json()["reading"]
    assert reading["where"] == "server" and reading["model"] == "qwen3.5:4b" and reading["seconds"] == 99  # 20 tokens/s in the fake
    ollama.down.add(OTHER)
    c.post("/api/ask", json={"text": "tell me a joke", "language": "en"})  # the server didn't answer: it counts as away
    assert c.get("/api/status").json()["reading"] == {"where": "here", "model": "qwen3.5:2b", "away": True, "seconds": 355}


def test_the_scan_screen_says_what_this_home_measured_not_another_computers_figure(tmp_path, monkeypatch, ollama):
    """Hadi, 10 Dec 2026: the scan screen said a receipt takes about 6 minutes, the catalogue's figure from an 8 GB
    server, while receipts here are read in well under one. Once this home has read receipts with the model, the
    middle of its last 10 real times is shown; before that, the catalogue's figure as before."""
    monkeypatch.setattr(server, "hardware", lambda: LAPTOP_8GB)
    monkeypatch.setattr(models, "free_gb", lambda: 6.0)
    c = TestClient(create_app(tmp_path))
    assert c.get("/api/status").json()["reading"]["seconds"] == 355
    con = db.connect(tmp_path / "household.db")
    for n, seconds in enumerate([31.0, 44.6, 52.2, 900.0, 38.4]):  # one slow outlier doesn't move the middle
        con.execute("INSERT INTO extractions (draft_id, model, prompt_version, seconds, photo_sha256, raw, lines_found, adds_up, created_at) "
                    "VALUES (?, 'qwen3.5:2b', 1, ?, 'x', '{}', 3, 1, 'x')", (n, seconds))
    con.execute("INSERT INTO extractions (draft_id, model, prompt_version, seconds, photo_sha256, raw, lines_found, adds_up, created_at) "
                "VALUES (9, 'another:7b', 1, 5.0, 'x', '{}', 3, 1, 'x')")  # another model's times don't count
    con.close()
    assert c.get("/api/status").json()["reading"] == {"where": "here", "model": "qwen3.5:2b", "away": False, "seconds": 45}
    assert c.get("/api/scan/status").json()["reading"]["seconds"] == 45


# --- started with OLLAMA_URL for another computer (Hadi, 19 Dec 2026) --------------------------------------------------

def test_ollama_url_for_another_computer_is_the_ai_server_until_the_page_says_otherwise(tmp_path, monkeypatch, ollama):
    """`OLLAMA_URL=http://192.168.1.20:11434 ./start.sh` used to leave the AI model page on "This computer" with the model
    picked for this computer's memory, while every call went to the other one: the small model, which cannot translate
    into Spanish. It is now the saved choice, like Find AI servers would have made it, unless something was chosen."""
    monkeypatch.setattr(server, "hardware", lambda: M1_16GB)
    ollama.hosts[OTHER] = {"tags": ["qwen3.5:4b"], "loaded": {}, "vision": True, "version": "0.35.0"}
    monkeypatch.setenv("OLLAMA_URL", "http://192.168.1.20:11434")
    c = TestClient(create_app(tmp_path))
    view = c.get("/api/ai-place").json()
    assert view["where"] == "other" and view["other"] == "http://" + OTHER
    # the family's own choice on the page always stands over the variable
    admin = c.post("/api/people", json={"name": "Hanna"}).json()["id"]
    assert c.put("/api/ai-place", json={"by": admin, "where": "here"}).json()["where"] == "here"
    assert TestClient(create_app(tmp_path)).get("/api/ai-place").json()["where"] == "here"


@pytest.mark.parametrize("url", ["http://127.0.0.1:11434", "http://localhost:11434", "http://host.docker.internal:11434",
                                 "http://ollama:11434", "http://203.0.113.9:11434"])
def test_ollama_url_for_this_computer_or_outside_the_home_is_not_another_computer(tmp_path, monkeypatch, ollama, url):
    monkeypatch.setattr(server, "hardware", lambda: M1_16GB)
    monkeypatch.setenv("OLLAMA_URL", url)
    assert TestClient(create_app(tmp_path)).get("/api/ai-place").json()["where"] == "here"


def many_products(c, admin, n=700):
    """A made-up home with a long stock list in many family categories: its facts once passed 4096 tokens."""
    for i in range(n):
        assert c.post("/api/additions", json={"name": f"Produkt Nummer {i} extra lang", "quantity": 2, "category": f"Regal {i % 35}",
                                              "expires_on": "2027-01-15", "person_id": admin}).status_code == 201


@pytest.mark.parametrize("question", ["tell me a joke", "what can I cook with what I have?"])
def test_a_long_question_is_answered_by_the_chosen_ai_server(home, question):
    """PLAN-D4: with many products the facts passed 4096 tokens, Ollama refused (400), and Yusri took that for 'the AI
    server is away' and used this computer for a minute. Now the call is sized to fit, and the server answers it."""
    c, admin, ollama, _ = home
    use_other(c, admin)
    many_products(c, admin)
    ollama.hosts[OTHER]["answer"] = {"action": "chat" if "joke" in question else "advise"}
    answer = c.post("/api/ask", json={"text": question, "language": "en"}).json()
    assert answer["ai"] == {"host": OTHER, "model": "qwen3.5:9b", "fell_back": False}, answer
    long_ones = [(size, used) for host, size, used in ollama.contexts if used > 3000]
    assert long_ones and all(size == 8192 and used <= size for size, used in long_ones)  # sized up, and it fits
    assert {h for h, _, _ in ollama.chats} == {OTHER}


def test_a_refusal_from_the_ai_server_is_not_taken_for_away(home):
    """An AI server that answers 'no' to a call is there: the next question still goes to it, not to this computer."""
    _, _, ollama, _ = home
    from household.receipts import Reader, ReaderError
    r = Reader()
    r.other, r.other_model, r.other_ok = f"http://{OTHER}", "qwen3.5:9b", True
    too_long = [{"role": "user", "content": "x" * 40000}]
    with pytest.raises(ReaderError, match="model_unavailable"):
        r.send({"model": "qwen3.5:4b", "stream": False, "messages": too_long, "options": {"num_ctx": 4096}})
    assert r.away_until == 0.0 and r.other_ok  # still counted as there
    assert [h for h, _, _ in ollama.contexts] == [OTHER]  # and this computer was not asked to try the same call


def test_a_call_is_sent_with_a_context_that_holds_it():
    from household.receipts import CONTEXT_SIZES, context_for
    assert context_for([{"role": "user", "content": "Milch"}], 150) == 4096  # every short call as measured so far
    assert context_for([{"role": "system", "content": "x" * 20000}, {"role": "user", "content": "?"}], 260) == 8192
    assert context_for([{"role": "user", "content": "read this", "images": ["..."]}], 1600) == 4096  # receipts unchanged
    assert context_for([{"role": "user", "content": "x" * 100000}], 260) == CONTEXT_SIZES[-1]  # never past the largest


def test_the_facts_are_cut_to_fit_and_every_page_keeps_its_line():
    from household.ask import CUT_MARK, fit_facts
    lines = ["Today is 2026-12-23.", "Family: Hanna, Selim",
             "In stock, food: " + "; ".join(f"item {i} 2" for i in range(2000)), "Open tasks: " + "; ".join(f"task {i}" for i in range(300))]
    fitted = fit_facts(lines, 5000)
    assert sum(len(x) + 1 for x in fitted) <= 5000 and len(fitted) == 4
    assert fitted[:2] == lines[:2]  # short lines are never touched
    assert fitted[2].startswith("In stock, food: item 0 2; item 1 2") and fitted[2].endswith(CUT_MARK)
    assert fit_facts(lines[:2], 5000) == lines[:2]
