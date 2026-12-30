"""From what a person pastes to the possible base addresses of the Postiz API."""

from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit

from .errors import PublishError

CLOUD_URL = "https://api.postiz.com/public/v1"

API_PATH = "/public/v1"
_LOCAL_SUFFIXES = (".localhost", ".local", ".lan", ".internal", ".home.arpa")
#: Used by home VPNs such as Tailscale. Python does not count it as private.
_SHARED_NETWORK = ipaddress.ip_network("100.64.0.0/10")


def is_private_host(host: str) -> bool:
    """Whether traffic to this host stays on the computer or the local network."""
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return "." not in host or host.endswith(_LOCAL_SUFFIXES)
    return address.is_private or (address.version == 4 and address in _SHARED_NETWORK)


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
