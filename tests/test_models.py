# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for models, split from the old test_app.py (R3)."""
from shared import *  # noqa: F403


def test_hardware_fit():
    assert models.fit(3.3, 10.4) == "good" and models.fit(7.7, 10.4) == "tight" and models.fit(9.3, 10.4) == "too_big"


def test_every_listed_model_size_is_a_real_number():
    assert all(m["size_gb"] > 0 for m in models.CATALOG) and any(m.get("recommended") for m in models.CATALOG)


def test_models_screen_puts_the_active_model_first(client, ollama):
    c, _ = client
    assert c.post("/api/models/use", json={"id": "gemma4:e2b"}).json() == {"active": "gemma4:e2b"}
    view = c.get("/api/models").json()
    assert view["models"][0]["id"] == "gemma4:e2b" and view["models"][0]["active"]
    assert view["hardware"]["memory_gb"] > 0 and view["hardware"]["disk_free_gb"] > 0
    assert view["in_memory_gb"] == 3.1
    assert {m["fit"] for m in view["models"]} >= {"too_big"}  # heavy models stay in view


def test_the_chosen_model_survives_a_restart(tmp_path, ollama):
    c = TestClient(create_app(tmp_path, FakeReader()))
    c.post("/api/models/use", json={"id": "gemma4:e2b"})
    reader = FakeReader()
    create_app(tmp_path, reader)
    assert reader.model == "gemma4:e2b"


def test_a_model_must_be_installed_and_read_images(client, ollama):
    c, _ = client
    assert c.post("/api/models/use", json={"id": "gemma4:12b"}).json()["detail"] == "not_installed"
    assert c.post("/api/models/use", json={"id": "someone/model"}).json()["detail"] == "not_installed"  # any name, but installed first
    assert c.post("/api/models/use", json={"id": "bad name; rm"}).status_code == 422
    ollama.vision = False
    assert c.post("/api/models/use", json={"id": "gemma4:e2b"}).json()["detail"] == "no_vision"


def test_too_big_models_cant_be_installed(client, ollama, monkeypatch):
    c, _ = client
    monkeypatch.setattr(server, "hardware", lambda: {"budget_gb": 10.4})
    r = c.post("/api/models/install", json={"id": "qwen3.5:122b"})
    assert r.status_code == 409 and r.json()["detail"] == "too_big"


def test_the_model_yusri_picks_for_an_8_gb_computer_can_be_installed(client, ollama, monkeypatch):
    # Found on a new Docker install, 18 Dec 2026: 7.6 GB gives a 3.8 GB budget. The page said qwen3.5:2b needs 3.4 GB
    # ("Fits, but tight", from the measured held_gb) while Install checked a rough 3.9 GB and refused it.
    c, _ = client
    monkeypatch.setattr(server, "hardware", lambda: {"budget_gb": 3.8})
    m = models.entry("qwen3.5:2b")
    assert models.fit(m["size_gb"], 3.8, m.get("held_gb")) == "tight"  # what the page shows
    r = c.post("/api/models/install", json={"id": "qwen3.5:2b"})
    assert r.status_code != 409, r.text  # the same answer from the button


def test_free_memory_and_remove(client, ollama):
    c, _ = client
    c.post("/api/models/use", json={"id": "qwen3.5:4b"})
    assert c.delete("/api/models/qwen3.5:4b").json()["detail"] == "model_in_use"
    assert c.post("/api/models/free", json={"id": "qwen3.5:4b"}).json() == {"ok": True}
    assert c.post("/api/models/free", json={"id": "qwen3.5:4b"}).status_code == 409
    ollama.memory["qwen3.5:4b"] = 3.1
    assert c.delete("/api/models/qwen3.5:4b?force=true").json() == {"removed": "qwen3.5:4b"}  # freed first
    assert ollama.deleted == ["qwen3.5:4b"]


def test_memory_is_read_on_any_system():
    hw = models.hardware()
    assert hw["memory_gb"] > 0 and hw["budget_gb"] > 0
