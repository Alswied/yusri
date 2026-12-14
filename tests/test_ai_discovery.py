# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""T-5: finding the AI server on a home network bigger than a /24.

Measured on 9 December 2026 on a Mac behind a mesh router: `en0 inet 192.168.8.66 netmask 0xfffffc00` (the address is
changed for publication) - a /22. The
home network is 192.168.8.0 to 192.168.11.255, 1022 addresses, and the search covered 192.168.8.1-254: a quarter
of it. A computer the router put on 192.168.9.x would never have been found, and the page would simply have shown
nothing, with no hint that the search had not reached it.
"""
import ipaddress

from shared import *  # noqa: F403

from household import hosts, place

MAC = """lo0: flags=8049<UP,LOOPBACK,RUNNING,MULTICAST> mtu 16384
\tinet 127.0.0.1 netmask 0xff000000
en0: flags=8863<UP,BROADCAST,SMART,RUNNING,SIMPLEX,MULTICAST> mtu 1500
\tinet 192.168.8.66 netmask 0xfffffc00 broadcast 192.168.11.255
en1: flags=8863<UP,BROADCAST,SMART,RUNNING,SIMPLEX,MULTICAST> mtu 1500
\tinet 10.0.0.4 netmask 0xffffff00 broadcast 10.0.0.255
"""

LINUX = """1: lo    inet 127.0.0.1/8 scope host lo\\       valid_lft forever preferred_lft forever
2: eth0    inet 192.168.8.66/22 brd 192.168.11.255 scope global eth0\\       valid_lft forever
3: wlan0    inet 10.0.0.4/24 brd 10.0.0.255 scope global wlan0\\       valid_lft forever
"""


def test_the_real_width_of_the_network_is_read_from_this_computer():
    """A hexadecimal mask on a Mac, a slash on Linux. Both say /22 for the address this was measured on."""
    assert hosts.prefix_in(MAC, "192.168.8.66") == 22
    assert hosts.prefix_in(MAC, "10.0.0.4") == 24
    assert hosts.prefix_in(LINUX, "192.168.8.66") == 22
    assert hosts.prefix_in(LINUX, "10.0.0.4") == 24
    assert hosts.prefix_in(MAC, "192.168.99.9") is None      # not this computer's address
    assert hosts.prefix_in("", "192.168.8.66") is None      # nothing to read


def test_a_network_wider_than_a_slash_24_is_searched_whole():
    """The fault itself: 1022 addresses, and only 254 were looked at."""
    searched, whole = place.to_search("192.168.8.66", prefix=22)
    assert str(searched) == "192.168.8.0/22"
    assert whole is True
    assert ipaddress.IPv4Address("192.168.9.7") in searched, "the computer that was never found is still left out"
    assert ipaddress.IPv4Address("192.168.11.250") in searched


def test_a_network_too_big_to_knock_on_is_searched_in_part_and_says_so():
    """A /16 is 65534 addresses. Knocking on all of them would take an hour, so the quarter around this computer is
    searched and the page is told it was only a part, which is what sends somebody to type the address by hand."""
    searched, whole = place.to_search("192.168.8.66", prefix=16)
    assert str(searched) == "192.168.8.0/24"
    assert whole is False


def test_nothing_outside_the_home_is_ever_knocked_on():
    """The rule that was there before and must survive being made wider."""
    for away in ("8.8.8.8", "203.0.113.5", "127.0.0.1"):
        assert place.find(away) == {"found": [], "network": None, "whole": True}, away
    # Every address a wider search reaches is still a home one. This holds because the block is aligned around this
    # computer's own address and so nests inside the home range it belongs to; it is not evidence that the check in
    # `find` does any work, and taking that check out fails nothing. Said plainly rather than left to look covered.
    searched, _ = place.to_search("192.168.8.66", prefix=22)
    assert all(hosts.is_home_address(str(a)) for a in searched.hosts())


def test_the_search_leaves_this_computer_out_and_says_what_it_covered():
    """Nothing is knocked on here: the knocking is replaced, so this is about which addresses were chosen."""
    knocked = []
    answer = place.find("192.168.8.66", prefix=22, knocker=lambda a, timeout=0.7: knocked.append(a) or None)
    assert answer["network"] == "192.168.8.0/22" and answer["whole"] is True
    assert len(knocked) == 1021, f"a /22 has 1022 addresses and this computer is one of them, not {len(knocked)}"
    assert "192.168.8.66" not in knocked, "it knocked on itself"
    assert "192.168.9.7" in knocked, "the computer that used to be missed is still missed"
