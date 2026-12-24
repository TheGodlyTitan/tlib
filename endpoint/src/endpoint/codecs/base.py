from __future__ import annotations
from typing import TYPE_CHECKING, runtime_checkable, Protocol

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "Codec",
)


@runtime_checkable
class Codec(Protocol):
    """Converts between body bytes and plain Python values."""

    def decode(self, content: bytes, charset: str | None = None) -> Any:
        """Return `content` as dictionaries, lists and scalars.

        Raises
        ------
        `ResponseDecodingError`
            If `content` is not valid in this format.
        """
        ...

    def encode(self, value: Any) -> bytes:
        """Return plain values serialised in this format.

        A codec for a ``text/`` type returns UTF-8. The client writes it
        in the charset the request's ``Content-Type`` names.

        Raises
        ------
        `RequestEncodingError`
            If this format cannot carry `value`.
        """
        ...
