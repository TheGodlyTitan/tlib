from __future__ import annotations

from .webhook_error import WebhookError


__all__ = (
    "WebhookSignatureError",
)


class WebhookSignatureError(WebhookError):
    """A missing, malformed, stale or mismatched webhook signature.

    Attributes
    ----------
    reason : `str`
        Failure description without the digest, secret or request body.
    """

    def __init__(self, reason: str) -> None:
        super().__init__(f"webhook signature rejected: {reason}")
        self.reason = reason
