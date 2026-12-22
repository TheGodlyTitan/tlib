"""Holds the Scrydex SDK's own exceptions.

`ScrydexError` is the client's `ERROR_BASE`, so every failure is one and is
also the framework exception for its status.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint import EndpointError, ForbiddenError, HTTPStatusError

if TYPE_CHECKING:
    from typing import Any
    from endpoint import Response


__all__ = (
    "classify_forbidden",
    "read_message",
    "CreditBudgetError",
    "CreditCapError",
    "ScrydexError",
)


def read_message(body: Any) -> str | None:
    """Return Scrydex's message, sent as text or inside an object."""
    error        = body["error"]
    message: str = error if isinstance(error, str) else error["message"]
    return message


# ── What The API Answered ────────────────────────────────────────────────────

class ScrydexError(HTTPStatusError):
    """Any failure the Scrydex API reports."""

    @property
    def code(self) -> str | None:
        """Return the API's own code, or `None` where it sends only text."""
        return read_code(self.body)


class CreditCapError(ScrydexError, ForbiddenError):
    """The account's own credit cap stopped the request.

    Arrives as 403 with the code ``CREDIT_CAP_HIT``. Repeating the request
    cannot succeed until the cap is raised or the period ends.
    """


def classify_forbidden(response: Response) -> type[ScrydexError] | None:
    """Return `CreditCapError` for a reached cap, else `None`."""
    code = read_code(response.error_body)
    return CreditCapError if code == "CREDIT_CAP_HIT" else None


def read_code(body: Any) -> str | None:
    """Return the code in an error body, or `None` if it carries none."""
    error = body.get("error") if isinstance(body, dict) else None
    return error.get("code") if isinstance(error, dict) else None


# ── What This Package Refused ────────────────────────────────────────────────

class CreditBudgetError(EndpointError):
    """A request would pass the caller's own budget, and was not sent."""
