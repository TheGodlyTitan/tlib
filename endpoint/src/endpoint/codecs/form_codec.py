from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import parse_qsl, urlencode
from collections.abc import Mapping

from endpoint.errors import (
    RequestValidationError,
    ResponseDecodingError,
    RequestEncodingError,
)
from endpoint.messages import (
    flatten_pairs,
    decode_text,
    key_text,
)

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "FORM_MEDIA",
    "FormCodec",
)


FORM_MEDIA = "application/x-www-form-urlencoded"
"""The media type of a form-encoded body."""


class FormCodec:
    """Reads and writes ``application/x-www-form-urlencoded``.

    A nested mapping becomes ``parent[key]`` and a list becomes
    ``parent[0]``, which Stripe and PHP read as a list. Rails reads
    ``parent[0]`` as a mapping keyed ``"0"``, not as a list.
    """

    def decode(self, content: bytes, charset: str | None = None) -> Any:
        """Return the pairs as a mapping; a repeated key keeps its last."""
        text = decode_text(content, charset)
        # Escapes are UTF-8 whatever the charset, as WHATWG reads them.
        try:
            return dict(parse_qsl(
                text, keep_blank_values=True, errors="strict",
            ))
        except UnicodeDecodeError as exc:
            raise ResponseDecodingError(
                "response body has an escaped byte that is not UTF-8",
            ) from exc

    def encode(self, value: Any) -> bytes:
        """Return one mapping as form pairs, nesting written in brackets."""
        if not isinstance(value, Mapping):
            raise RequestEncodingError(
                f"a form body must be a mapping, got {type(value).__name__}",
            )
        try:
            pairs = [
                pair for name, item in value.items()
                for pair in flatten_pairs(key_text(name, name), item)
            ]
        except RequestValidationError as exc:
            raise RequestEncodingError(str(exc)) from exc
        try:
            return urlencode(pairs).encode("ascii")
        except UnicodeEncodeError as exc:
            raise RequestEncodingError(
                f"the body cannot be written as {exc.encoding}: {exc.reason}",
            ) from exc
