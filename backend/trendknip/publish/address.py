"""From what a person pastes to the possible base addresses of the Postiz API."""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlsplit

from .errors import PublishError

CLOUD_URL = "https://api.postiz.com/public/v1"

API_PATH = "/public/v1"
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


def candidates(pasted: str) -> list[str]:
    """Addresses to try, most likely first.

    A self-hosted Postiz answers on ``<server>/api/public/v1``. With a separate
    address for its backend, that is ``<backend>/public/v1``.
    """
    text = pasted.strip()
    has_scheme = "://" in text
    try:
        parts = urlsplit(text if has_scheme else f"https://{text}")
        host, port = parts.hostname, parts.port
    except ValueError:
        host = None
    if (
        not host
        or parts.scheme not in ("http", "https")
        or parts.username is not None
        or any(char.isspace() for char in text)
        or _is_disguised(host)
    ):
        raise PublishError("bad_address", "This is not a web address.")

    private = is_private_host(host)
    if parts.scheme == "http" and not private:
        raise PublishError("https_required", "The key would travel unencrypted over the internet.")
    schemes = [parts.scheme] if has_scheme else ["https", "http"] if private else ["https"]

    server = f"[{host}]" if ":" in host else host
    if port is not None:
        server = f"{server}:{port}"

    path = parts.path.rstrip("/").removesuffix(API_PATH)
    paths = [f"{path}{API_PATH}"] if path.endswith("/api") else []
    # A link to a page of Postiz also has a path, so the server itself comes last.
    for prefix in dict.fromkeys([path, ""]):
        paths += [f"{prefix}/api{API_PATH}", f"{prefix}{API_PATH}"]

    return [f"{scheme}://{server}{path}" for scheme in schemes for path in dict.fromkeys(paths)]


def _is_disguised(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return _NUMERIC_NAME.search(host) is not None
    return False
