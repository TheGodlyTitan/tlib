"""Holds the exception reading FRED's message from either format."""
from __future__ import annotations
from typing import Any

from endpoint import BadRequestError, ResponseDecodingError, XMLCodec


__all__ = (
    "FREDError",
)


class FREDError(BadRequestError):
    """HTTP 400. FRED also answers an unknown series or key with one."""

    @property
    def body(self) -> Any:
        """Return the error body, from JSON or XML, or `None`."""
        if self.response.media_type != "text/xml":
            return super().body
        try:
            return XMLCodec().decode(self.response.content)
        except ResponseDecodingError:
            return None

    @property
    def reason(self) -> str | None:
        """Return FRED's explanation, or `None` if it sent none."""
        body = self.body
        if not isinstance(body, dict):
            return None
        return body.get("error_message") or body.get("message")

    def __str__(self) -> str:
        return self.reason or super().__str__()
