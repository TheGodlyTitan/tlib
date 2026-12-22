"""Holds the exception reading FRED's message from either format.

It is the client's `ERROR_BASE`, so every failure is a `FREDError` and
also the framework exception for its status.
"""
from __future__ import annotations

from endpoint import HTTPStatusError


__all__ = (
    "FREDError",
)


class FREDError(HTTPStatusError):
    """Any failure FRED reports."""

    @property
    def reason(self) -> str | None:
        """Return FRED's explanation, or `None` if it sent none."""
        return self.detail
