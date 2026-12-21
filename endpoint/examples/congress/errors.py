"""Holds the Congress.gov wrapper's exceptions.

The API sits behind api.data.gov, which answers an authentication failure
with 403 rather than 401. Endpoint's default map reads 403 as
`ForbiddenError`, which is right for most APIs and wrong for this one, so
the client overrides it. That override is what `ERRORS` exists for.

Every error body is ``{"error": {"code": ..., "message": ...}}``, which
`ApiDataGovError` reads. Endpoint imposes no error schema, so reading one
is the wrapper's job.

The gateway separates a missing key from an invalid one by `code` alone,
since both share a status. One class covers both and `code` says which:
a caller fixes its key either way, so splitting the class would buy
nothing.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint import (
    AuthenticationError,
    HTTPStatusError,
    NotFoundError,
    RateLimitError,
)

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "CongressNotFoundError",
    "ApiDataGovError",
    "RateLimitedError",
    "CongressError",
    "ApiKeyError",
)


class ApiDataGovError:
    """Mixin reading api.data.gov's error envelope.

    Fields are read off the response on access rather than parsed at
    construction, so an error whose body is not the documented envelope
    still raises cleanly with `code` as `None`.
    """

    @property
    def envelope(self) -> dict[str, Any]:
        """Return the ``error`` object, or an empty mapping if absent."""
        body = getattr(self, "body", None)
        if not isinstance(body, dict):
            return {}
        error = body.get("error")
        return error if isinstance(error, dict) else {}

    @property
    def code(self) -> str | None:
        """Return the gateway's error code, or `None` if it sent none.

        ``API_KEY_MISSING``, ``API_KEY_INVALID`` and ``OVER_RATE_LIMIT``
        are the documented values.
        """
        code = self.envelope.get("code")
        return code if isinstance(code, str) else None

    @property
    def detail(self) -> str | None:
        """Return the gateway's human-readable message, or `None`."""
        message = self.envelope.get("message")
        return message if isinstance(message, str) else None


class CongressError(ApiDataGovError, HTTPStatusError):
    """Any Congress.gov failure with no more specific class."""


class ApiKeyError(ApiDataGovError, AuthenticationError):
    """The API key is missing or was rejected.

    Arrives as HTTP 403, which this API uses for authentication failures
    where most use 401. Read `code` to tell a missing key
    (``API_KEY_MISSING``) from a rejected one (``API_KEY_INVALID``).
    """


class RateLimitedError(ApiDataGovError, RateLimitError):
    """The hourly request allowance was exhausted.

    Arrives as HTTP 429 with code ``OVER_RATE_LIMIT``.

    Notes
    -----
    api.data.gov sends no ``Retry-After`` header, so the inherited
    `retry_after` is always `None` here. `RateLimit` in ``ratelimit.py``
    reads the headers it does send.
    """


class CongressNotFoundError(ApiDataGovError, NotFoundError):
    """No item exists at the requested path.

    The API answers a well-formed path naming a nonexistent bill with
    404 as well, so this covers both a bad route and a missing record.
    """
