from __future__ import annotations
from typing import TYPE_CHECKING
from codecs import BOM_UTF8
import json

from endpoint.errors import (
    ResponseValidationError,
    ResponseDecodingError,
    RequestEncodingError,
    DefinitionError,
)

from .libraries import require_library
from .structure import REFUSALS
from .parsing import parse_json

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "MsgspecAdapter",
)


class MsgspecAdapter:
    """Decodes responses into ``msgspec.Struct`` types and plain types.

    Validation is strict for JSON. A body that arrived as text, such as
    XML or CSV, has its scalars read from strings.

    Notes
    -----
    Requires ``msgspec``, which the framework does not depend on. A
    field holding `None` is sent as ``null``; declare a request struct
    with ``omit_defaults=True`` to leave it out.
    """

    def __init__(self) -> None:
        require_library("msgspec")

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` decoded into `target`."""
        if not content:
            return None
        if target is None:
            return parse_json(content)

        import msgspec

        if content[:3] == BOM_UTF8:
            content = content[3:]

        try:
            return msgspec.json.decode(content, type=target)
        except (TypeError, NameError, SyntaxError) as exc:
            raise unbuildable(target, exc) from exc
        except msgspec.ValidationError as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc
        except (msgspec.DecodeError, UnicodeDecodeError, RecursionError) as exc:
            raise ResponseDecodingError(
                f"response body is not valid JSON: {exc}",
            ) from exc
        except REFUSALS as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

    def convert(self, value: Any, target: Any) -> Any:
        """Return plain values converted to `target`."""
        import msgspec

        try:
            return msgspec.convert(value, type=target, strict=False)
        except (TypeError, NameError, SyntaxError) as exc:
            raise unbuildable(target, exc) from exc
        except (
            # msgspec 0.18.4 raises the last for an int too large for a float.
            msgspec.ValidationError, RecursionError, *REFUSALS, SystemError,
        ) as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

    def encode(self, value: Any) -> bytes:
        """Return `value` serialised as JSON."""
        if isinstance(value, bytes):
            return value

        import msgspec

        try:
            content = bytes(msgspec.json.encode(value))
            if b"null" in content:
                # msgspec writes a NaN or infinite float as null.
                plain = msgspec.to_builtins(
                    value, builtin_types=(msgspec.Raw,), str_keys=True,
                )
                json.dumps(plain, allow_nan=False, default=str)
            return content
        except (
            msgspec.MsgspecError, TypeError, ValueError, RecursionError,
        ) as exc:
            raise RequestEncodingError(
                f"cannot serialise {type(value).__name__} as JSON: {exc}",
            ) from exc


def unbuildable(target: Any, exc: Exception) -> DefinitionError:
    """Return the error for a type msgspec cannot build."""
    return DefinitionError(f"MsgspecAdapter cannot build {target!r}: {exc}")
