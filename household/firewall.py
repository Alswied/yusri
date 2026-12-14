# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Does a Linux firewall keep the phones out? On start, Yusri looks at ufw and firewalld and prints the one command that
lets the home network in, and only the home network (I1). It never changes the firewall itself."""

import ipaddress
import platform
import shutil
import subprocess


def _routes() -> str:
    try:
        with open("/proc/net/route") as f:
            return f.read()
    except OSError:
        return ""


def network_size(address: str, routes: str) -> int | None:
    """The size of the home network this address is in, from the computer's own routes (/proc/net/route on Linux, which
    a container on the host's network sees too). A mesh router often hands out a /22 (192.168.8.0 to 192.168.11.255):
    a /24 rule would shut out every phone that gets a .69, .70 or .71 address. None when the routes don't say."""
    ip = ipaddress.ip_address(address)
    best = None
    for line in routes.splitlines()[1:]:
        parts = line.split()
        if len(parts) < 8:
            continue
        try:  # the kernel writes them as little-endian hex
            dest = ipaddress.ip_address(int.from_bytes(bytes.fromhex(parts[1]), "little"))
            mask = ipaddress.ip_address(int.from_bytes(bytes.fromhex(parts[7]), "little"))
            net = ipaddress.ip_network(f"{dest}/{mask}", strict=False)
        except ValueError:
            continue
        if net.prefixlen and ip in net and (best is None or net.prefixlen > best):
            best = net.prefixlen
    return best


def home_network(address: str, routes=_routes) -> str | None:
    """The home network around this computer's address, as big as it really is, such as 192.168.1.0/24 or
    192.168.8.0/22. Never wider than a /16, and a /24 when the routes can't be read."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return None
    if ip.version != 4 or not ip.is_private or ip.is_loopback:
        return None
    size = network_size(address, routes())
    size = 24 if size is None else max(size, 16)
    return str(ipaddress.ip_network(f"{address}/{size}", strict=False))


def _run(*cmd: str) -> str | None:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return None


def ufw_blocks(status: str, port: int) -> bool:
    """`ufw status` output: active, and no rule that opens this port."""
    lines = status.lower().splitlines()
    if not any(line.startswith("status: active") for line in lines):
        return False
    for line in lines:
        rule = line.split()
        if rule and rule[0] in (str(port), f"{port}/tcp") and "allow" in line:
            return False
    return True


def advice(address: str, port: int, run=_run, which=shutil.which) -> str | None:
    """The command to print when a firewall is on and Yusri's port isn't open in it, else None."""
    net = home_network(address)
    if not net:
        return None
    if which("ufw"):
        status = run("ufw", "status")
        if status is None or "status:" not in status.lower():
            status = run("sudo", "-n", "ufw", "status")  # ufw needs root to show its state; -n never asks for a password
        if status and ufw_blocks(status, port):
            return f"sudo ufw allow from {net} to any port {port} proto tcp comment 'Yusri'"
    if which("firewall-cmd") and (run("firewall-cmd", "--state") or "").strip() == "running":
        ports = run("firewall-cmd", "--list-ports") or ""
        if f"{port}/tcp" not in ports.split():
            return (f"sudo firewall-cmd --permanent --add-rich-rule='rule family=ipv4 source address={net} port port={port} "
                    f"protocol=tcp accept' && sudo firewall-cmd --reload")
    return None


def unknown(address: str, port: int, run=_run, which=shutil.which) -> str | None:
    """ufw is installed but its state can't be read without a password: the command, to show as a hint."""
    net = home_network(address)
    if not net or not which("ufw"):
        return None
    for cmd in (("ufw", "status"), ("sudo", "-n", "ufw", "status")):
        if "status:" in (run(*cmd) or "").lower():
            return None  # readable: advice() already knows
    return f"sudo ufw allow from {net} to any port {port} proto tcp comment 'Yusri'"


def note(address: str, port: int, run=_run, which=shutil.which, system=platform.system) -> str | None:
    """What start prints on Linux, in plain words, or None when nothing is in the way."""
    if system() != "Linux":
        return None
    command = advice(address, port, run, which)
    if command:
        return ("  A firewall on this computer may keep phones out. To let in only your home network, run:\n"
                f"    {command}\n")
    command = unknown(address, port, run, which)
    if command:
        return ("  If phones can't open Yusri, the firewall (ufw) may be in the way. To let in only your home network, run:\n"
                f"    {command}\n")
    return None
