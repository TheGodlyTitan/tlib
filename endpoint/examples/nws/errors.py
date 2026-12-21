"""Holds the exception carrying an RFC 9457 problem document."""
from __future__ import annotations

from endpoint import NotFoundError


__all__ = (
    "WeatherNotFound",
)


class WeatherNotFound(NotFoundError):
    """HTTP 404. Usually a point outside the service's area."""

    @property
    def detail(self) -> str | None:
        """Return the problem's explanation, or `None` if absent."""
        body = self.body
        return body.get("detail") if isinstance(body, dict) else None

    def __str__(self) -> str:
        return self.detail or super().__str__()
