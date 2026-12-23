"""Whom a limit counts a request as: the sign-in's waits (`account/throttle.py`) and the public
server's forms (`sites/inbound.py`). Standard library only, as the public server imports it."""

from __future__ import annotations

import ipaddress

# The network a home is given, often a /56 (and a server a /64 out of a /48 or a /56), which one
# visitor can send from: sign-in's waits and blocks, and the forms' site limit, count it.
WIDE = 56


def visitor(address: str, bits: int = 64) -> str:
    """Its IPv4 address, or its IPv6 address's /64 (or `bits`), the network one home or server is
    given, any address of which it can send from."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address
    if ip.version == 6 and ip.ipv4_mapped is None:
        return str(ipaddress.ip_network(f"{ip}/{bits}", strict=False))
    return str(ip.ipv4_mapped or ip) if ip.version == 6 else str(ip)
