"""Holds the exception carrying Open-Meteo's stated reason."""
from __future__ import annotations

from endpoint import BadRequestError


__all__ = (
    "InvalidForecastRequest",
)


class InvalidForecastRequest(BadRequestError):
    """HTTP 400. A parameter was rejected, and `reason` says which."""

    @property
    def reason(self) -> str | None:
        """Return the API's explanation, or `None` if it sent none."""
        body = self.body
        return body.get("reason") if isinstance(body, dict) else None

    def __str__(self) -> str:
        return self.reason or super().__str__()
