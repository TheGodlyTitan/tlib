"""Holds the Congress.gov wrapper's exceptions.

`CongressError` is the client's `ERROR_BASE`, so every failure is one, and
is also Endpoint's exception for its status.

The API sits behind api.data.gov, which answers an authentication failure
with 403 rather than 401. Endpoint's default map reads 403 as
`ForbiddenError`, which is right for most APIs and wrong for this one, so
the client overrides it. That override is what `ERRORS` exists for.

The gateway's error body is ``{"error": {"code": ..., "message": ...}}``,
whose `code` `CongressError` reads. The API behind it sends
``{"error": "<message>"}`` and no code. The client's `error_message` finds
the message in both. Endpoint imposes no error schema, so reading one is
the wrapper's job.

The gateway separates a missing key from an invalid one by `code` alone,
since both share a status. Both are an `AuthenticationError` and `code`
says which: a caller fixes its key either way, so splitting the class
would buy nothing.

A spent allowance is a 429 with no ``Retry-After`` header, so
`retry_after` is `None`. `RateLimit` in ``ratelimit.py`` reads the headers
the gateway does send.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint import HTTPStatusError

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "CongressError",
)


class CongressError(HTTPStatusError):
    """Any failure Congress.gov or the gateway in front of it reports.

    Fields are read off the response on access rather than parsed at
    construction, so an error whose body is not the documented envelope
    still raises cleanly with `code` as `None`.
    """

    @property
    def envelope(self) -> dict[str, Any]:
        """Return the gateway's ``error`` object, or an empty mapping."""
        body = self.body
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
