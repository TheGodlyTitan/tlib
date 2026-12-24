from __future__ import annotations
from typing import TYPE_CHECKING
import json

from endpoint.errors import RequestEncodingError

from .parsing import parse_json

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "DictAdapter",
)


class DictAdapter:
    """Returns parsed JSON and ignores any declared response model.

    For an SDK that wants dictionaries whatever its operations declare.
    Depends on nothing outside the standard library.
    """

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` parsed as JSON, or `None` when it is empty."""
        return parse_json(content) if content else None

    def convert(self, value: Any, target: Any) -> Any:
        """Return `value` unchanged."""
        return value

    def encode(self, value: Any) -> bytes:
        """Return `value` serialised as JSON."""
        if isinstance(value, bytes):
            return value
        try:
            return json.dumps(value, allow_nan=False).encode("utf-8")
        except (TypeError, ValueError, RecursionError) as exc:
            raise RequestEncodingError(
                f"cannot serialise {type(value).__name__} as JSON: {exc}",
            ) from exc
