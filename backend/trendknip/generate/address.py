"""Where ComfyUI may be."""

from __future__ import annotations

from ..addresses import AddressError, check, is_private

DEFAULT_PORT = 8188


def normalise(text: str) -> str:
    """The server in what the user typed, such as ``192.168.1.20``, with its port.

    Raises :class:`AddressError` for a server outside the user's own network: ComfyUI asks
    for no password there either.
    """
    text = text.strip()
    if not text:
        return ""
    parts = check(text if "://" in text else f"http://{text}")
    if not is_private(parts.geturl()):
        raise AddressError("own_network_only", "This is not in the user's own network.")
    host = parts.hostname or ""
    name = f"[{host}]" if ":" in host else host
    port = parts.port or (443 if parts.scheme == "https" else DEFAULT_PORT)
    return f"{parts.scheme}://{name}:{port}"
