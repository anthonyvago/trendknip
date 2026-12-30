"""From the settings of the user to a working client."""

from __future__ import annotations

from urllib.parse import urlsplit

from .. import config
from . import address
from .client import PostizClient
from .errors import PublishError

#: Address of the API per address the user filled in, so it is only searched once.
_found: dict[str, str] = {}


def connect() -> PostizClient:
    """A client for the Postiz of the user."""
    key = config.get_secret("postiz_api_key")
    if key is None:
        raise PublishError("key_missing", "No Postiz key is set.")

    settings = config.load().publish
    if settings.postiz_mode == "cloud":
        return PostizClient(address.CLOUD_URL, key)

    pasted = settings.postiz_url
    base_url = _found.get(pasted)
    if base_url is None:
        _found[pasted] = base_url = _find(address.candidates(pasted), key)
    return PostizClient(base_url, key)


def test() -> None:
    """Raise unless the address and the key work."""
    _found.clear()
    connect().check()


def _find(urls: list[str], key: str) -> str:
    """The first address where the Postiz API answers, also if it refuses the key."""
    reached = False
    silent: set[str] = set()
    for url in urls:
        server = url.removesuffix(urlsplit(url).path)
        if server in silent:
            continue
        try:
            PostizClient(url, key).check()
        except PublishError as exc:
            if exc.code in ("key_invalid", "no_subscription"):
                raise
            if exc.code == "unreachable":
                silent.add(server)
            else:
                reached = True
            continue
        return url
    if reached:
        raise PublishError("bad_address", "There is no Postiz API at this address.")
    raise PublishError("unreachable", "The server does not answer.")
