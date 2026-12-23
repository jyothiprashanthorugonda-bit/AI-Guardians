"""SSRF protection for user-provided source_url and every fetched evidence URL."""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

ResolverFn = Callable[[str, int | None], list[tuple[Any, ...]]]

# Explicit extra blocks covering cloud metadata and carrier-grade NAT.
_EXTRA_BLOCKED_NETWORKS = (
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("192.0.0.0/24"),
    ipaddress.ip_network("fe80::/10"),
)


class UnsafeURLError(ValueError):
    """Raised when a URL fails scheme, hostname, or SSRF IP validation."""


def is_ip_blocked(ip_str: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return True

    # Unwrap IPv4-mapped IPv6 addresses (e.g. ::ffff:127.0.0.1).
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped

    if (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
    ):
        return True

    return any(addr in net for net in _EXTRA_BLOCKED_NETWORKS)


def validate_safe_url(
    raw_url: str,
    *,
    resolver: ResolverFn | None = None,
) -> str:
    """Validate scheme (http/https only) and resolved IPs against SSRF blocklists."""
    url = raw_url.strip()
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("http", "https"):
        raise UnsafeURLError("Only http and https URLs are allowed.")
    if parsed.username or parsed.password:
        raise UnsafeURLError("URLs with embedded credentials are not allowed.")
    hostname = parsed.hostname
    if not hostname:
        raise UnsafeURLError("URL must include a valid hostname.")

    # Direct IP literal check before DNS lookup.
    try:
        ipaddress.ip_address(hostname)
    except ValueError:
        pass
    else:
        if is_ip_blocked(hostname):
            raise UnsafeURLError("URL resolves to a blocked IP address.")
        return url

    lowered = hostname.lower()
    if lowered in ("localhost", "localhost.localdomain", "metadata.google.internal"):
        raise UnsafeURLError("Local or metadata hostnames are not allowed.")

    resolve = resolver or (lambda host, port: socket.getaddrinfo(host, port, type=socket.SOCK_STREAM))
    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    try:
        records = resolve(hostname, port)
    except OSError as exc:
        raise UnsafeURLError("Could not resolve URL hostname.") from exc

    if not records:
        raise UnsafeURLError("URL hostname did not resolve to any address.")

    for record in records:
        sockaddr = record[4]
        ip_str = sockaddr[0]
        if is_ip_blocked(str(ip_str)):
            raise UnsafeURLError("URL resolves to a blocked or private IP address.")

    return url
