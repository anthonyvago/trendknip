"""From the settings of the user to a working client."""

from __future__ import annotations

from .. import config
from . import address
from .client import PostizClient
from .errors import PublishError

#: Address of the API per address the user filled in, so it is only searched once.
_found: dict[str, str] = {}


def connect() -> PostizClient:
    """A client for the Postiz of the user. The caller closes it."""
    key = config.get_secret("postiz_api_key")
    if key is None:
        raise PublishError("key_missing", "No Postiz key is set.")

    settings = config.load().publish
    if settings.postiz_mode == "cloud":
        return PostizClient(address.CLOUD_URL, key)

    pasted = settings.postiz_url
    if pasted not in _found:
        _found[pasted] = _find(address.candidates(pasted), key)
    return PostizClient(_found[pasted], key)


def test() -> None:
    """Raise unless the address and the key work."""
    _found.clear()
    with connect() as client:
        client.check()


def _find(urls: list[str], key: str) -> str:
    """The first address where the Postiz API answers, also if it refuses the key."""
    reached = False
    for url in urls:
        try:
            with PostizClient(url, key) as client:
                client.check()
        except PublishError as exc:
            if exc.code in ("key_invalid", "no_subscription"):
                raise
            reached = reached or exc.code != "unreachable"
            continue
        return url
    if reached:
        raise PublishError("bad_address", "There is no Postiz API at this address.")
    raise PublishError("unreachable", "The server does not answer.")
