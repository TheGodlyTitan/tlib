from __future__ import annotations

from .scrydex_exception import ScrydexException


__all__ = (
    "WebhookError",
)


class WebhookError(ScrydexException):
    """Base class for rejected webhook deliveries."""
