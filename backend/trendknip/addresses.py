"""Checking the web addresses a person fills in, before a key or a text goes there."""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import SplitResult, urlsplit

_LOCAL_SUFFIXES = (".localhost", ".local", ".lan", ".internal", ".home.arpa")

#: Written out, because ``is_private`` in Python also covers ranges that lead to the
#: internet, such as 6to4 addresses.
_PRIVATE_NETWORKS = [
    ipaddress.ip_network(network)
    for network in (
        *("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16"),
        "100.64.0.0/10",  # home VPNs such as Tailscale
        *("::1/128", "fc00::/7", "fe80::/10"),
    )
]

#: A name whose last part is a number is an IPv4 address in disguise: 127.1,
#: 010.8.8.8, 134744072, and 0x08080808 all lead somewhere.
_NUMERIC_NAME = re.compile(r"(?:^|\.)(?:[0-9]+|0x[0-9a-f]*)\.?$", re.IGNORECASE)

#: Characters that programs read differently, so a host could turn out to be another.
_AMBIGUOUS = re.compile(r"[\s\x00-\x1f\x7f\\<>\"^`{|}]")

_DEFAULT_PORTS = {"http": 80, "https": 443}


class AddressError(ValueError):
    """An address that may not be used. ``code`` is one of the codes in docs/API.md."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def is_private_host(host: str) -> bool:
    """Whether traffic to this host stays on the computer or the local network."""
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        name = host.lower().rstrip(".")
        return name.isascii() and ("." not in name or name.endswith(_LOCAL_SUFFIXES))
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    return any(address in network for network in _PRIVATE_NETWORKS)


def is_this_computer(address: str) -> bool:
    """Whether nothing sent to this address leaves the computer."""
    try:
        host = _split(address)[1].rstrip(".")
        return host.endswith(".localhost") or ipaddress.ip_address(host).is_loopback
    except AddressError:
        return False
    except ValueError:  # a name
        return host == "localhost"


def is_private(address: str) -> bool:
    """The same for a whole address. False when it makes no sense."""
    try:
        return is_private_host(_split(address)[1])
    except AddressError:
        return False


def check(address: str) -> SplitResult:
    """Raise :class:`AddressError` unless a key and texts can safely go there.

    On the internet that takes https. Login details do not belong in an address:
    they would end up in the settings file, and every program shows them.
    """
    parts, host = _split(address)
    if "@" in parts.netloc:
        raise AddressError("bad_address", "An address cannot hold a name or password.")
    if parts.scheme == "http" and not is_private_host(host):
        raise AddressError("https_required", "This would travel unencrypted over the internet.")
    return parts


def origin(address: str) -> str:
    """Scheme, host, and port: what decides who receives a request."""
    parts, host = _split(address)
    name = f"[{host}]" if ":" in host else host.rstrip(".")
    usual = parts.port in (None, _DEFAULT_PORTS[parts.scheme])
    return f"{parts.scheme}://{name}" + ("" if usual else f":{parts.port}")


def with_scheme(address: str) -> str:
    """Without a scheme we use https, never quietly the version anyone can read."""
    text = address.strip()
    return text if "://" in text else f"https://{text}"


def _split(address: str) -> tuple[SplitResult, str]:
    """The parts of an address, and its host in lower case."""
    try:
        parts = urlsplit(address)
        host, _ = parts.hostname, parts.port  # the port raises when it is impossible
    except ValueError:
        host = None
    if (
        not host
        or parts.scheme not in _DEFAULT_PORTS
        or _AMBIGUOUS.search(address)
        or ("%" in host and ":" not in host)
        or _is_disguised(host)
    ):
        raise AddressError("bad_address", "This is not a web address.")
    return parts, host


def _is_disguised(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return _NUMERIC_NAME.search(host) is not None
    return False
