# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""HTTPS (P2, decision D1). Plain HTTP on the home network always works; two more ways sit beside it, each on its own:

- Secure at home, `caddy`: Caddy in front of Yusri with its own local certificate authority (`tls internal`). No
  accounts and no internet, also on a computer that is never online. Each phone trusts the root certificate once.
  Off by default; an admin switches it on (mode `caddy`).
- Anywhere, Tailscale Serve: a real certificate and access from outside the home. It needs the internet and a
  Tailscale account, so it follows the Remote access online extra (household/online.py), not a mode here.

The start scripts read the plan with `python -m household https` and start Caddy and/or Tailscale Serve; Yusri itself
keeps serving plain HTTP on its port. In Docker, Caddy runs in its own container and Tailscale Serve on the computer.
"""

import json
import os
import pathlib
import shutil

MODES = ("off", "caddy")  # an old stored "tailscale" reads as off: Tailscale follows Remote access now
PORT = int(os.environ.get("HOUSEHOLD_HTTPS_PORT", "8443"))
ROOT = pathlib.Path("caddy") / "pki" / "authorities" / "local" / "root.crt"  # under the data folder, Caddy's storage
CADDYFILE = pathlib.Path(__file__).parent.parent / "Caddyfile"


def mode(conn) -> str:
    row = conn.execute("SELECT value FROM settings WHERE key = 'https'").fetchone()
    value = json.loads(row[0]).get("mode") if row else "off"
    return value if value in MODES else "off"


def set_mode(conn, value: str, at: str) -> None:
    if value not in MODES:
        raise ValueError("bad_mode")
    conn.execute("INSERT INTO settings (key, value, updated_at) VALUES ('https', ?, ?) ON CONFLICT (key) DO UPDATE SET "
                 "value = excluded.value, updated_at = excluded.updated_at", (json.dumps({"mode": value}), at))


def root_certificate(data: pathlib.Path) -> pathlib.Path | None:
    """Caddy's root certificate, once Caddy has made it at its first start. Public: phones install it to trust Yusri."""
    path = pathlib.Path(data) / ROOT
    return path if path.is_file() else None


def sites(address: str, names: set[str], port: int = PORT) -> str:
    """The addresses Caddy makes a certificate for: this computer's address, localhost and its own names (.local too)."""
    hosts = ["localhost", address] + sorted(n for n in names if n and n != address)
    hosts += [f"{n}.local" for n in sorted(names) if n and "." not in n and not n[0].isdigit()]
    seen = []
    for h in hosts:
        if h not in seen:
            seen.append(h)
    return ", ".join(f"https://[{h}]:{port}" if ":" in h else f"https://{h}:{port}" for h in seen)


def in_docker() -> bool:
    """Yusri in a container: Caddy and Tailscale are then set up beside it, not started by a start script."""
    return pathlib.Path("/.dockerenv").exists()


def found(program: str) -> bool:
    return shutil.which(program) is not None


def plan(conn, data: pathlib.Path, address: str, names: set[str], http_port: int, tailscale_on: bool) -> dict[str, str]:
    """What the start scripts should run, as KEY=value lines (no spaces in values but HOUSEHOLD_SITES', which they quote)."""
    return {"HTTPS_MODE": mode(conn), "TAILSCALE": "on" if tailscale_on else "off", "HOUSEHOLD_SITES": sites(address, names), "HOUSEHOLD_UPSTREAM": f"127.0.0.1:{http_port}",
            "HOUSEHOLD_CADDY_DATA": str(pathlib.Path(data).resolve() / "caddy"), "HTTPS_PORT": str(PORT),
            "CADDYFILE": str(CADDYFILE), "DATA_DIR": str(pathlib.Path(data).resolve())}


def tailnet_name(run=None) -> str | None:
    """This computer's own Tailscale name (machine.tailnet.ts.net), asked of the Tailscale app on this computer. Only
    that name is then answered, not every *.ts.net. None when Tailscale isn't installed or signed in."""
    import subprocess
    run = run or (lambda: subprocess.run(["tailscale", "status", "--json"], capture_output=True, text=True, timeout=5).stdout)
    try:
        name = (json.loads(run() or "{}").get("Self") or {}).get("DNSName") or ""
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    name = name.strip().lower().rstrip(".")
    return name if name.endswith(".ts.net") and " " not in name else None


def given_tailnet_name() -> str | None:
    """The name set in HOUSEHOLD_TAILSCALE_NAME, for Yusri in Docker: the container has no Tailscale app to ask, and
    Tailscale Serve runs on the computer itself. Only a *.ts.net name counts."""
    name = os.environ.get("HOUSEHOLD_TAILSCALE_NAME", "").strip().lower().rstrip(".")
    return name if name.endswith(".ts.net") and " " not in name and "/" not in name else None


def save_tailnet_name(conn, name: str | None, at: str) -> None:
    if name:
        conn.execute("INSERT INTO settings (key, value, updated_at) VALUES ('tailnet_name', ?, ?) ON CONFLICT (key) DO UPDATE SET "
                     "value = excluded.value, updated_at = excluded.updated_at", (name, at))


def home_names(conn, tailscale_on: bool) -> list[str]:
    """Names to answer beside the usual home ones: this computer's Tailscale name, only while that online extra is on."""
    if not tailscale_on:
        return []
    row = conn.execute("SELECT value FROM settings WHERE key = 'tailnet_name'").fetchone()
    return [row[0]] if row else ["*.ts.net"]  # not known yet: the start script learns it at the next start
