"""From what a person pastes to the possible base addresses of the Postiz API."""

from __future__ import annotations

from .. import addresses
from .errors import PublishError

API_PATH = "/public/v1"


def candidates(pasted: str) -> list[str]:
    """Addresses to try on the server that was pasted, most likely first.

    A self-hosted Postiz answers on ``<server>/api/public/v1``. With a separate
    address for its backend, that is ``<backend>/public/v1``.
    """
    text = addresses.with_scheme(pasted)
    try:
        parts = addresses.check(text)
    except addresses.AddressError as exc:
        raise PublishError(exc.code, str(exc)) from None

    path = parts.path.rstrip("/").removesuffix(API_PATH)
    paths = [f"{path}{API_PATH}"] if path.endswith("/api") else []
    # A link to a page of Postiz also has a path, so the server itself comes last.
    for prefix in dict.fromkeys([path, ""]):
        paths += [f"{prefix}/api{API_PATH}", f"{prefix}{API_PATH}"]
    return [f"{addresses.origin(text)}{path}" for path in dict.fromkeys(paths)]
