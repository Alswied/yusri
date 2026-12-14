# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which machine a benchmark ran on, so results from the Mac and an 8 GB laptop can sit side by side in the proof test.

Every benchmark takes `--ollama <url>` and stores `describe(url)` with its results. `Watch` samples the memory
left free on this computer while a receipt is read: the rest of the machine needs it too.
"""

import platform
import subprocess
import threading

import httpx
import psutil

from household import models


def chip() -> str:
    if platform.system() == "Darwin":
        out = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()
        return out or platform.machine()
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def gpu() -> str | None:
    if platform.system() == "Darwin" and platform.machine() == "arm64":
        return "Apple, shared memory"
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=5, check=True).stdout.strip()
        return out or None
    except (OSError, subprocess.SubprocessError):
        return None


def ollama_version(url: str) -> str | None:
    try:
        return httpx.get(f"{url}/api/version", timeout=5).json().get("version")
    except (httpx.HTTPError, ValueError):
        return None


def describe(url: str) -> dict:
    """The machine as a row for the proof test. When Ollama runs on another computer, the chip and memory here are
    still this computer's: the label says where the model ran."""
    memory = psutil.virtual_memory()
    return {"system": f"{platform.system()} {platform.release()}", "chip": chip(), "gpu": gpu(),
            "memory_gb": round(memory.total / 1024 ** 3, 1), "free_gb": round(memory.available / 1024 ** 3, 1),
            "runs_on": models.hardware()["runs_on"], "ollama": ollama_version(url), "ollama_url": url}


def label(machine: dict) -> str:
    """Short enough for a table cell: chip, memory, and where the model ran."""
    where = "" if machine.get("ollama_url", "").startswith(("http://127.0.0.1", "http://localhost")) else f", Ollama at {machine['ollama_url']}"
    return f"{machine['chip']}, {machine['memory_gb']:g} GB, {machine['runs_on']}{where}, Ollama {machine.get('ollama') or '?'}"


class Watch:
    """The least memory free on this computer while the block runs, sampled every half second."""

    def __init__(self, every: float = 0.5):
        self.every, self.lowest_gb = every, None
        self.stop = threading.Event()

    def sample(self) -> None:
        free = psutil.virtual_memory().available / 1024 ** 3
        self.lowest_gb = free if self.lowest_gb is None else min(self.lowest_gb, free)

    def run(self) -> None:
        while not self.stop.is_set():
            self.sample()
            self.stop.wait(self.every)

    def __enter__(self):
        self.sample()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.stop.set()
        self.thread.join()
        self.sample()
        self.lowest_gb = round(self.lowest_gb, 2)
