"""Holds the exceptions Stripe's error ``type`` selects."""
from __future__ import annotations
from typing import TYPE_CHECKING, Any

from endpoint import HTTPStatusError, BadRequestError, ConflictError

if TYPE_CHECKING:
    from endpoint import Response


__all__ = (
    "IdempotencyError",
    "InvalidRequest",
    "classify_error",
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

    def __str__(self) -> str:
        return self.details.get("message") or super().__str__()


class CardError(StripeError):
    """The card was refused. Repeating the request will not help."""

    @property
    def decline_code(self) -> str | None:
        """Return the issuer's reason, where it gave one."""
        return self.details.get("decline_code")


class IdempotencyError(StripeError, ConflictError):
    """An idempotency key was reused with different parameters."""


class InvalidRequest(StripeError, BadRequestError):
    """A parameter was missing or invalid."""


ERROR_TYPES: dict[str, type[HTTPStatusError]] = {
    "card_error":            CardError,
    "idempotency_error":     IdempotencyError,
    "invalid_request_error": InvalidRequest,
}
"""The exception per ``type``. One not listed keeps its status's own."""


def classify_error(response: Response) -> type[HTTPStatusError] | None:
    """Return the exception an error body's ``type`` names, or `None`."""
    body  = response.json_or_none()
    error = body.get("error") if isinstance(body, dict) else None
    if not isinstance(error, dict):
        return None
    return ERROR_TYPES.get(str(error.get("type")))
