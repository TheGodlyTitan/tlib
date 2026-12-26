from __future__ import annotations
from typing import (
    runtime_checkable,
    TYPE_CHECKING, 
    Protocol
)

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "ResponseAdapter",
)


@runtime_checkable
class ResponseAdapter(Protocol):
    """Converts between JSON bytes and an SDK's own types."""

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` decoded into `target`.

        Raises
        ------
        `ResponseDecodingError`
            If `content` is not JSON.
        `ResponseValidationError`
            If it is, and does not satisfy `target`.
        """
        ...

    def encode(self, value: Any) -> bytes:
        """Return `value` serialised as a JSON request body.

        Raises
        ------
        `RequestEncodingError`
            If `value` holds something JSON cannot carry.
        """
        ...
