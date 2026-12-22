"""Holds the exceptions Stripe's error ``type`` selects.

`StripeError` is the client's `ERROR_BASE`, so every failure is one and is
also the framework exception for its status.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Any

from endpoint import ConflictError, HTTPStatusError

if TYPE_CHECKING:
    from endpoint import ErrorRule, Response


__all__ = (
    "IdempotencyError",
    "classify_error",
    "STATUS_ERRORS",
    "ERROR_TYPES",
    "StripeError",
    "CardError",
)


class StripeError(HTTPStatusError):
    """Base for a failure Stripe described in its own error object."""

    @property
    def details(self) -> dict[str, Any]:
        """Return the error object, empty where there is none."""
        body  = self.body
        error = body.get("error") if isinstance(body, dict) else None
        return error if isinstance(error, dict) else {}

    @property
    def code(self) -> str | None:
        """Return the machine-readable code, such as ``card_declined``."""
        return self.details.get("code")

    @property
    def param(self) -> str | None:
        """Return the request parameter at fault, where one is."""
        return self.details.get("param")


class CardError(StripeError):
    """The card was refused. Repeating the request will not help."""

    @property
    def decline_code(self) -> str | None:
        """Return the issuer's reason, where it gave one."""
        return self.details.get("decline_code")


class IdempotencyError(StripeError, ConflictError):
    """An idempotency key was reused with different parameters."""


ERROR_TYPES: dict[str, type[HTTPStatusError]] = {
    "card_error":        CardError,
    "idempotency_error": IdempotencyError,
}
"""The exception per ``type``. One not listed keeps its status's own."""


def classify_error(response: Response) -> type[HTTPStatusError] | None:
    """Return the exception an error body's ``type`` names, or `None`."""
    body  = response.error_body
    error = body.get("error") if isinstance(body, dict) else None
    if not isinstance(error, dict):
        return None
    return ERROR_TYPES.get(str(error.get("type")))


STATUS_ERRORS: dict[int, ErrorRule] = {
    400: classify_error,
    402: classify_error,
    409: classify_error,
}
"""The statuses shared by several kinds of failure."""
