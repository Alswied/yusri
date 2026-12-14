# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Choosing the AI model for this computer. Only models that can read images are offered, because
receipts need that. Memory, not disk space, decides what can run.
"""

import json
import pathlib
import platform
import shutil
import subprocess
import threading

import httpx
import psutil

# The catalogue is a data file an update can refresh (AI3), and only a hint: any model can be typed in, downloaded and
# tested on this computer. `catalog.json` says what each field means.
CATALOG_FILE = pathlib.Path(__file__).with_name("catalog.json")


def load_catalog(path: pathlib.Path = CATALOG_FILE) -> tuple[list[dict], list[str], dict]:
    data = json.loads(path.read_text("utf-8"))
    speeds = {(x["runs_on"], x["model"]): {k: v for k, v in x.items() if k not in ("runs_on", "model")} for x in data.get("speeds", [])}
    return data["models"], data.get("pick_order", []), speeds


CATALOG, PICK_ORDER, SPEEDS = load_catalog()


# Memory kept free for the rest of the computer when a model loads: other programs may share it. Changeable. A computer
# with 8 GB or less starts at 1 GB: at 2 GB the small model was refused on the 8 GB server on a normal day.
RESERVE_GB = 2.0
SMALL_RESERVE_GB = 1.0
# How long a model stays in memory after its last answer, in minutes. Never shorter than one whole read: at 3 minutes a
# read on the 8 GB server failed because the model was unloaded between its steps, at 10 it worked.
KEEP_ALIVE_CHOICES = [10, 30, 60]
KEEP_ALIVE_LEAST = 10
SMALL_GB = 8


class ModelError(Exception):
    pass


def _gpu_memory_gb() -> float:
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5, check=True).stdout
        return max(float(x) for x in out.split()) / 1024
    except (OSError, subprocess.SubprocessError, ValueError):
        return 0.0


def hardware() -> dict:
    ram = psutil.virtual_memory().total / 1024 ** 3
    apple = platform.system() == "Darwin" and platform.machine() == "arm64"
    gpu = 0.0 if apple else _gpu_memory_gb()
    if apple:  # macOS gives the graphics chip about two thirds of shared memory
        budget, runs_on = ram * 0.65, "shared"
    elif gpu:
        budget, runs_on = gpu - 1, "gpu"
    else:
        budget, runs_on = ram * 0.5, "cpu"
    return {"memory_gb": round(ram), "budget_gb": round(budget, 1), "runs_on": runs_on,
            "chip": subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()
            if platform.system() == "Darwin" else platform.processor()}


def memory_need(size_gb: float, held_gb: float | None = None) -> float:
    """The model, its working memory and the runtime. What Ollama held in a real run is better than a guess."""
    return round(held_gb + 0.4, 1) if held_gb else round(size_gb * 1.15 + 0.8, 1)


def entry(model_id: str) -> dict | None:
    return next((m for m in CATALOG if m["id"] == model_id), None)


def need_of(model_id: str) -> float | None:
    m = entry(model_id)
    return memory_need(m["size_gb"], m.get("held_gb")) if m else None


def fit(size_gb: float, budget: float, held_gb: float | None = None) -> str:
    need = memory_need(size_gb, held_gb)
    return "good" if need <= budget * 0.8 else "tight" if need <= budget else "too_big"


def pick(hw: dict) -> dict:
    """The model for a computer like this one, and why, in words the AI model page can show."""
    fits = {i: fit(entry(i)["size_gb"], hw["budget_gb"], entry(i).get("held_gb")) for i in PICK_ORDER}
    for model_id in PICK_ORDER:
        if fits[model_id] == "good":
            return {"id": model_id, "reason": "best" if model_id == PICK_ORDER[0] else "smaller", "budget_gb": hw["budget_gb"]}
    usable = [i for i in PICK_ORDER if fits[i] != "too_big"] or PICK_ORDER
    smallest = min(usable, key=need_of)
    return {"id": smallest, "reason": "tight" if fits[smallest] != "too_big" else "too_small", "budget_gb": hw["budget_gb"]}


def pick_there(installed: list[str]) -> str | None:
    """The model for an AI server, from what is installed there: the best tested first, else any listed one.
    Its memory isn't known here, and what is installed there runs there."""
    for model_id in PICK_ORDER + [m["id"] for m in CATALOG]:
        if model_id in installed:
            return model_id
    return None


def speed(runs_on: str, model_id: str) -> dict | None:
    return SPEEDS.get((runs_on, model_id))


def keep_alive_default(hw: dict) -> int:
    return KEEP_ALIVE_LEAST


def receipt_seconds(runs_on: str, model_id: str, tokens_per_s: float | None = None) -> int | None:
    """About how long one receipt takes: measured or estimated for this kind of computer, or for an AI server from its
    speed test (the M1 Pro read a receipt in 29 s at 68.5 tokens a second)."""
    if tokens_per_s:
        return max(15, round(29 * 68.5 / tokens_per_s))
    known = speed(runs_on, model_id)
    return known["seconds"] if known else None


def reserve_default(hw: dict) -> float:
    return SMALL_RESERVE_GB if hw["memory_gb"] <= SMALL_GB else RESERVE_GB


# Seconds one step of reading may take. Without a graphics chip one step of a receipt can take minutes: at 180 s the
# 8 GB server gave up on qwen3.5:4b even with memory free.
SLOW_SECONDS = 120  # a receipt slower than this gets an honest note and the AI server suggestion


def step_timeout(hw: dict) -> int:
    return 600 if hw["runs_on"] == "cpu" else 180


def guard(model_id: str, free_gb: float, reserve_gb: float) -> dict | None:
    """Refuses a load that would leave less than the reserve free for the rest of the computer."""
    need = need_of(model_id) or 0
    if free_gb - need < reserve_gb:
        return {"need_gb": need, "free_gb": round(free_gb, 1), "reserve_gb": reserve_gb}
    return None


def free_gb() -> float:
    return psutil.virtual_memory().available / 1024 ** 3


class Models:
    def __init__(self, url: str):
        self.url = url
        self.pulls: dict[str, dict] = {}

    def _get(self, path: str):
        return httpx.get(f"{self.url}{path}", timeout=5).json()

    def installed(self) -> set[str]:
        return {m["name"] for m in self._get("/api/tags")["models"]}

    def sizes(self) -> dict[str, float | None]:
        """Installed models and their download size in GB, for models the catalogue doesn't know."""
        return {m["name"]: round(m["size"] / 1e9, 1) if m.get("size") else None for m in self._get("/api/tags")["models"]}

    def loaded(self) -> dict[str, float]:
        return {m["name"]: round(m.get("size", 0) / 1e9, 1) for m in self._get("/api/ps").get("models", [])}

    def can_read_images(self, name: str) -> bool:
        info = httpx.post(f"{self.url}/api/show", json={"model": name}, timeout=5).json()
        return "vision" in (info.get("capabilities") or [])

    def free_memory(self, name: str) -> None:
        httpx.post(f"{self.url}/api/generate", json={"model": name, "keep_alive": 0}, timeout=30).raise_for_status()

    def remove(self, name: str) -> None:
        if name in self.loaded():  # deleting alone leaves it in memory until its timer ends
            self.free_memory(name)
        httpx.request("DELETE", f"{self.url}/api/delete", json={"model": name}, timeout=30).raise_for_status()

    def install(self, name: str) -> dict:
        current = self.pulls.get(name)
        if current and not current["done"]:
            return current
        state = {"done": False, "percent": 0, "error": None, "custom": entry(name) is None}
        self.pulls[name] = state

        def run() -> None:
            try:
                with httpx.Client(timeout=httpx.Timeout(30, read=None)) as client:
                    with client.stream("POST", f"{self.url}/api/pull", json={"model": name, "stream": True}) as r:
                        r.raise_for_status()
                        for line in r.iter_lines():
                            event = json.loads(line) if line else {}
                            if "error" in event:
                                raise ModelError(event["error"])
                            if event.get("total"):
                                state["percent"] = round(event.get("completed", 0) * 100 / event["total"])
                if not self.can_read_images(name):  # receipts need a model that sees pictures: say so plainly (AI3)
                    state["error"] = "no_vision"
            except (httpx.HTTPError, ModelError, ValueError) as exc:
                state["error"] = str(exc)
            finally:
                state["done"] = True

        threading.Thread(target=run, daemon=True).start()
        return state

    def view(self, active: str, data_dir, scores: dict, hw: dict | None = None, tests: dict | None = None) -> dict:
        hw = hw or hardware()
        tests = tests or {}
        try:
            sizes, loaded, ok = self.sizes(), self.loaded(), True
        except (httpx.HTTPError, ValueError, KeyError):
            sizes, loaded, ok = {}, {}, False
        installed = set(sizes)
        order = {"good": 0, "tight": 1, "unknown": 1, "too_big": 2}
        there = hw["budget_gb"] is None  # an AI server: Yusri can't see its memory
        rows = [{**m, "memory_gb": memory_need(m["size_gb"], m.get("held_gb")),
                 "fit": "unknown" if there else fit(m["size_gb"], hw["budget_gb"], m.get("held_gb")),
                 "speed": speed(hw["runs_on"], m["id"]),
                 "installed": m["id"] in installed, "loaded": m["id"] in loaded, "active": m["id"] == active,
                 "used": scores.get(m["id"]), "pull": self.pulls.get(m["id"]), "tested": tests.get(m["id"])} for m in CATALOG]
        # Models the catalogue doesn't know (AI3): installed here, typed in and downloading, or tested before
        known = {m["id"] for m in CATALOG}
        for name in sorted((installed | set(self.pulls) | ({active} if active else set())) - known):
            size = sizes.get(name)
            rows.append({"id": name, "family": None, "custom": True, "size_gb": size, "memory_gb": memory_need(size) if size else None,
                         "fit": "unknown" if there or not size else fit(size, hw["budget_gb"]), "speed": None,
                         "installed": name in installed, "loaded": name in loaded, "active": name == active,
                         "used": scores.get(name), "pull": self.pulls.get(name), "tested": tests.get(name)})
        rows.sort(key=lambda m: (not m["active"], not m.get("custom") or not m["installed"], order[m["fit"]], m["size_gb"] or 0))
        if there:
            return {"hardware": hw, "runtime": ok, "suggested": None, "active": active,
                    "in_memory_gb": round(sum(loaded.values()), 1), "models": rows}
        # In Docker, "Ollama isn't running" is usually the host's Ollama refusing the container (Linux, 127.0.0.1)
        return {"hardware": {**hw, "disk_free_gb": round(shutil.disk_usage(data_dir).free / 1e9, 1), "free_gb": round(free_gb(), 1)},
                "runtime": ok, "suggested": pick(hw), "container": in_container(),
                "active": active, "in_memory_gb": round(sum(loaded.values()), 1), "models": rows}


def for_start(data_dir) -> str:
    """The model start.sh makes sure is downloaded: the family's choice, or for a new home the one the app will pick."""
    import pathlib
    import sqlite3

    path = pathlib.Path(data_dir) / "household.db"
    if not path.exists():
        return pick(hardware())["id"]
    c = sqlite3.connect(path)
    try:
        row = c.execute("SELECT value FROM settings WHERE key = 'model'").fetchone()
    except sqlite3.Error:
        row = None
    c.close()
    from .receipts import MODEL
    return row[0] if row else MODEL


if __name__ == "__main__":  # used by start.sh
    import os
    import pathlib

    print(for_start(os.environ.get("HOUSEHOLD_DATA", pathlib.Path(__file__).parent.parent / "data")))


def in_container() -> bool:
    """Yusri runs in Docker: then the Models page explains how the container reaches the host's Ollama."""
    import pathlib

    return pathlib.Path("/.dockerenv").exists()
