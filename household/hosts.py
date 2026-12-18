# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which addresses count as home. Yusri answers only requests whose Host is one of them, which closes DNS rebinding:
a website can point its own domain name at this computer, but the browser still sends that domain as the Host."""
import ipaddress
import os
import re
import socket
import subprocess

HOME_NETWORKS = [ipaddress.ip_network(n) for n in (
    "127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10",
    "::1/128", "fc00::/7", "fe80::/10")]


def public_port() -> int:
    """The port people open, not the one Yusri listens on. They are the same, except in Docker with a port of your own:
    Yusri still listens on 8080 inside its container while the computer publishes, say, 8097, and the start message and
    the addresses Yusri shows must name 8097. compose.yaml hands it over as HOUSEHOLD_PUBLIC_PORT."""
    return int(os.environ.get("HOUSEHOLD_PUBLIC_PORT") or os.environ.get("HOUSEHOLD_PORT") or 8080)


def prefix_in(text: str, address: str) -> int | None:
    """How wide this computer's network is, read out of what `ifconfig` (a Mac) or `ip -4 -o addr` (Linux) printed:
    the number after the slash on Linux, the hexadecimal mask on a Mac. None if that address is not in there.

    Yusri used to assume a /24 around itself. Measured on 9 December 2026 on the Mac it is written on: the mask is
    0xfffffc00, a /22, so three quarters of the home network was never searched for an AI server.
    """
    for line in text.splitlines():
        if address not in line:
            continue
        slashed = re.search(rf"{re.escape(address)}/(\d{{1,2}})", line)
        if slashed:
            return int(slashed.group(1))
        hexed = re.search(r"netmask\s+0x([0-9a-fA-F]{8})", line)
        if hexed:
            return bin(int(hexed.group(1), 16)).count("1")
        dotted = re.search(r"netmask\s+((?:\d{1,3}\.){3}\d{1,3})", line)
        if dotted:
            return ipaddress.IPv4Network(f"0.0.0.0/{dotted.group(1)}").prefixlen
    return None


def own_prefix(address: str) -> int | None:
    """Asks this computer how wide its network is. None when it cannot be asked, and then a /24 is assumed."""
    for command in (["ip", "-4", "-o", "addr"], ["ifconfig"]):
        try:
            said = subprocess.run(command, capture_output=True, text=True, timeout=5, check=False).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        found = prefix_in(said, address)
        if found is not None:
            return found
    return None


def split_host(host: str) -> str:
    """The name or address in a Host header, without the port, brackets, trailing dot or capitals."""
    host = (host or "").strip().lower()
    if host.startswith("["):  # [::1]:8080
        return host[1:].split("]", 1)[0]
    if host.count(":") == 1:  # name:port or 1.2.3.4:port; more colons is a bare IPv6 address
        host = host.split(":", 1)[0]
    return host.rstrip(".")


def is_home_address(address: str) -> bool:
    """True when the text is an IP address on the home network (or this computer). Names are never home addresses."""
    try:
        ip = ipaddress.ip_address(address.split("%", 1)[0])  # fe80::1%eth0
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return any(ip in net for net in HOME_NETWORKS)


def extra_hosts(text: str | None = None) -> list[str]:
    """Names the family added in HOUSEHOLD_HOSTS, separated by commas or spaces. `*.example` allows every sub-name."""
    text = os.environ.get("HOUSEHOLD_HOSTS", "") if text is None else text
    return [n.strip().lower().rstrip(".") for n in text.replace(",", " ").split() if n.strip()]


def own_names() -> set[str]:
    try:
        name = socket.gethostname().lower().rstrip(".")
    except OSError:
        return set()
    return {name, name.split(".", 1)[0]} - {""}


def allowed(host: str, extra: list[str], own: set[str]) -> bool:
    """Whether a request with this Host header comes for a home address."""
    name = split_host(host)
    if not name:
        return False
    if name == "localhost" or name.endswith(".local") or name in own or is_home_address(name):
        return True
    for entry in extra:
        if entry.startswith("*.") and name.endswith(entry[1:]) or name == entry:
            return True
    return False


class NotHome(ValueError):
    """An address Yusri won't send anything to. The text is the reason: bad_address or not_home."""


def resolve(name: str) -> list[str]:
    try:
        return sorted({info[4][0] for info in socket.getaddrinfo(name, None)})
    except (OSError, UnicodeError):
        return []


def home_url(text: str, port: int = 11434, extra: list[str] | None = None) -> str:
    """The address of an AI server on the home network, as http://host:port. Only home addresses are accepted, so a typo
    can't send family data to the internet: an IP address on the home network, or a name ending in .local, a name
    without dots (the router's) or one in HOUSEHOLD_HOSTS, and a name only if every address it has is a home one."""
    text = (text or "").strip()
    if "://" in text:
        scheme, text = text.split("://", 1)
        if scheme.lower() != "http":
            raise NotHome("bad_address")
    text = text.split("/", 1)[0]
    name = split_host(text)
    if text.startswith("["):
        tail = text.split("]", 1)[1]
    else:
        tail = text[len(name):] if text.count(":") == 1 else ""
    if tail.startswith(":"):
        if not tail[1:].isdigit() or not 0 < int(tail[1:]) < 65536:
            raise NotHome("bad_address")
        port = int(tail[1:])
    if not name or any(ch in name for ch in " @?#") or len(name) > 253:
        raise NotHome("bad_address")
    shown = f"[{name}]" if ":" in name else name
    if is_home_address(name):
        return f"http://{shown}:{port}"
    try:
        ipaddress.ip_address(name.split("%", 1)[0])
        raise NotHome("not_home")  # an address on the internet
    except ValueError as exc:
        if isinstance(exc, NotHome):
            raise
    extra = extra_hosts() if extra is None else extra
    named = name.endswith(".local") or "." not in name or any(
        e.startswith("*.") and name.endswith(e[1:]) or name == e for e in extra)
    if not named:
        raise NotHome("not_home")
    if any(not is_home_address(a) for a in resolve(name)):
        raise NotHome("not_home")  # a home-looking name that points outside the home
    return f"http://{shown}:{port}"
