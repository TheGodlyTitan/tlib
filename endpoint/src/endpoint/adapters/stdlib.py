from __future__ import annotations
from typing import TYPE_CHECKING
import json

from endpoint.errors import (
    ResponseValidationError,
    RequestEncodingError,
)

from .structure import (
    REFUSALS, 
    build_value
)
from .dumping import plain_value
from .parsing import parse_json

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "StdlibAdapter",
)


class StdlibAdapter:
    """Builds dataclasses, `TypedDict` types and native containers.

    The default. Needs nothing installed. It builds structure and does
    not validate scalars: a dataclass missing a required field is
    rejected, while a string where an `int` was declared is passed
    through.

    A dataclass field reads its wire name from ``metadata["alias"]``.
    Unknown keys are dropped. When encoding, a field holding `None` is
    omitted. A Pydantic dataclass is read and sent by Pydantic's rules.
    """

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` built into `target`."""
        if not content:
            return None
        return self.convert(parse_json(content), target)

    def convert(self, value: Any, target: Any) -> Any:
        """Return plain values built into `target`."""
        try:
            return build_value(value, target)
        except REFUSALS as exc:     # `Mismatch` too.
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc
        except RecursionError as exc:
            raise ResponseValidationError(
                f"response nests too deeply for {target!r}",
            ) from exc

    def encode(self, value: Any) -> bytes:
        """Return `value` serialised as JSON, by alias where one is set."""
        if isinstance(value, bytes):
            return value
        try:
            return json.dumps(
                value, default=plain_value, allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError, RecursionError) as exc:
            raise RequestEncodingError(
                f"cannot serialise {type(value).__name__} as JSON: {exc}",
            ) from exc
