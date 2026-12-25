from __future__ import annotations

from .authorization_error import AuthorizationError


__all__ = (
    "CreditCapError",
)


class CreditCapError(AuthorizationError):
    """An account credit cap refusal (HTTP 403, ``CREDIT_CAP_HIT``).

    The cap applies to the account and persists across requests.
    """
