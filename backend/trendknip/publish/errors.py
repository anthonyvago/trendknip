"""Everything that can go wrong with Postiz, as codes the interface explains."""

from __future__ import annotations

from datetime import datetime


class PublishError(Exception):
    """A failure with a code from docs/API.md.

    ``uncertain`` is True when the request may have reached Postiz all the same.
    """

    def __init__(
        self,
        code: str,
        message: str,
        *,
        uncertain: bool = False,
        retry_after_s: int | None = None,
        retry_at: datetime | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.uncertain = uncertain
        self.retry_after_s = retry_after_s
        self.retry_at = retry_at
