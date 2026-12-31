"""From the settings of the user to a working client."""

from __future__ import annotations

from .. import config
from . import address
from .client import PostizClient
from .errors import PublishError

#: Address of the API per address the user filled in, so it is only searched once.
_found: dict[str, str] = {}


def connect() -> PostizClient:
    """A client for the Postiz of the user."""
    settings = config.load()
    chosen = settings.address_for("postiz_api_key")
    if chosen is None:
        raise PublishError("bad_address", "The address of the server is not filled in.")
    own_server = settings.publish.postiz_mode == "self_hosted"
    urls = address.candidates(chosen) if own_server else [chosen]

    key = config.get_secret("postiz_api_key", chosen)
    if key is None:
        raise PublishError("key_missing", "There is no Postiz key for this server.")
    if not own_server:
        return PostizClient(chosen, key)
    base_url = _found.get(chosen)
    if base_url is None:
        _found[chosen] = base_url = _find(urls, key)
    return PostizClient(base_url, key)


def test() -> None:
    """Raise unless the address and the key work."""
    _found.clear()
    connect().check()


def _find(urls: list[str], key: str) -> str:
    """The first address where the Postiz API answers. They are all on one server."""
    for url in urls:
        try:
            PostizClient(url, key).check()
        except PublishError as exc:
            if exc.code in ("key_invalid", "no_subscription", "unreachable"):
                raise
            continue
        return url
    raise PublishError("bad_address", "There is no Postiz API at this address.")
