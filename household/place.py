# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where the AI runs: this computer (the default), or an AI server on the home network that has only Ollama.

Yusri itself stays where it is. The AI server gets only AI work: a photo or a typed request goes there over the
home network, unencrypted, because Ollama speaks plain HTTP and has no password. Only home addresses are accepted
(`hosts.home_url`), the address is checked again every minute, and when it doesn't answer this computer's own model
does the work and the screen says so (HH-AI-15, HH-AI-16).
"""

import ipaddress
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.parse import urlparse

import httpx

from . import hosts, models

EVERY = 60  # seconds between checks of the AI server
SPEED_PROMPT = "Count from 1 to 40, separated by spaces."


def where_name(url: str) -> str:
    """host:port, as the requests table and the page show it."""
    return urlparse(url).netloc


def knock(address: str, timeout: float = 0.7) -> dict | None:
    """Is Ollama answering at this address? Its version, or None."""
    try:
        r = httpx.get(f"http://{address}:11434/api/version", timeout=timeout)
        return {"address": address, "version": r.json().get("version")} if r.status_code == 200 else None
    except (httpx.HTTPError, ValueError, AttributeError):
        return None


MOST = 1024  # addresses worth knocking on: a /22. More than this takes minutes, so only a part is searched.


def to_search(own: str, prefix: int | None = None) -> tuple[ipaddress.IPv4Network, bool]:
    """Which addresses to knock on, and whether that is the whole home network.

    It used to be a /24 around this computer whatever the network really was. Measured on 9 December 2026 on the Mac
    this is written on: the network is a /22, 1022 addresses, so 768 of them were never looked at and a computer the
    router had put on 192.168.9.x could not be found at all. The real width is used now, up to MOST addresses; a
    network wider than that is searched around this computer only, and the page is told so, because a part-search
    that looks like a whole one is what sends somebody hunting instead of typing the address in.
    """
    wide = prefix if prefix is not None else hosts.own_prefix(own)
    if wide is None or not 8 <= wide <= 32:
        wide = 24                                            # cannot ask, or nonsense: as before
    whole = ipaddress.IPv4Network(f"{own}/{wide}", strict=False).num_addresses <= MOST
    return ipaddress.IPv4Network(f"{own}/{wide if whole else 24}", strict=False), whole


def find(own: str, prefix: int | None = None, knocker=None) -> dict:
    """Every AI server (Ollama) on this computer's home network, this computer left out, with what was searched.
    Only a home address is ever tried: from anything else nothing is knocked on at all, and no address outside the
    home is knocked on even if a wider network somehow reached one."""
    away = {"found": [], "network": None, "whole": True}
    try:
        me = ipaddress.IPv4Address(own)
    except ValueError:
        return away
    if not hosts.is_home_address(own) or me.is_loopback:
        return away
    net, whole = to_search(own, prefix)
    # `knock` is looked up here, by name, every time. Written as a default argument (knocker=knock) it would be the
    # function this module had when it was first read, and a test that replaces place.knock would be ignored - which
    # means a test meaning to knock on nothing would quietly knock on the real home network instead.
    ping = knocker or knock
    # The home check on each address removes nothing today and is kept on purpose. `to_search` hands back an aligned
    # block around this computer's own address, and such a block always sits wholly inside whichever home range that
    # address belongs to, so there is nothing outside the home left to drop. Taking this out was tried on 9 December
    # 2026 and no test failed, which is the honest state of it: it guards a later change to `to_search` that worked
    # out a range some other way, not anything that happens now.
    targets = [str(a) for a in net.hosts() if a != me and hosts.is_home_address(str(a))]
    with ThreadPoolExecutor(max_workers=min(128, max(16, len(targets)))) as pool:
        found = [hit for hit in pool.map(ping, targets) if hit]
    return {"found": found, "network": str(net), "whole": whole}


def check(url: str, model: str | None, speed: bool = False) -> dict:
    """Can Yusri reach it, which Ollama, which models, can the chosen one read images, and (with speed) a 10-second
    speed test. Never raises: what went wrong is in `error`."""
    out = {"at": datetime.now().isoformat(timespec="seconds"), "ok": False, "version": None, "models": [],
           "model": model, "installed": None, "vision": None, "speed": None, "error": None}
    try:
        name = urlparse(url).hostname or ""
        if not hosts.is_home_address(name) and any(not hosts.is_home_address(a) for a in hosts.resolve(name)):
            out["error"] = "not_home"  # the name points outside the home now: nothing is sent
            return out
        out["version"] = httpx.get(f"{url}/api/version", timeout=3).json().get("version")
        out["models"] = sorted(m["name"] for m in httpx.get(f"{url}/api/tags", timeout=5).json()["models"])
        out["ok"] = True
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        out["error"] = "no_answer"
        return out
    if not model:  # nothing chosen there yet: the best tested model installed there
        model = models.pick_there(out["models"])
        out["model"], out["chosen"] = model, "auto"
        if not model:
            out["error"] = "no_model_there"
    if model:
        out["installed"] = model in out["models"]
        if out["installed"]:
            try:
                info = httpx.post(f"{url}/api/show", json={"model": model}, timeout=5).json()
                out["vision"] = "vision" in (info.get("capabilities") or [])
            except (httpx.HTTPError, ValueError):
                pass
    if speed and out["installed"]:
        out["speed"] = speed_test(url, model)
    return out


def speed_test(url: str, model: str) -> dict:
    """At most 10 seconds of writing. The first time can include loading the model, which the result says."""
    started = time.monotonic()
    try:
        r = httpx.post(f"{url}/api/generate", timeout=httpx.Timeout(10, connect=3), json={
            "model": model, "prompt": SPEED_PROMPT, "stream": False, "think": False, "keep_alive": "5m",
            "options": {"temperature": 0, "num_predict": 80}})
        r.raise_for_status()
        answer = r.json()
    except httpx.TimeoutException:
        return {"seconds": 10, "tokens_per_s": None, "error": "slow"}
    except (httpx.HTTPError, ValueError):
        return {"seconds": round(time.monotonic() - started, 1), "tokens_per_s": None, "error": "failed"}
    took = (answer.get("eval_duration") or 0) / 1e9
    return {"seconds": round(time.monotonic() - started, 1), "error": None,
            "tokens_per_s": round(answer.get("eval_count", 0) / took, 1) if took else None,
            "load_seconds": round((answer.get("load_duration") or 0) / 1e9, 1)}
