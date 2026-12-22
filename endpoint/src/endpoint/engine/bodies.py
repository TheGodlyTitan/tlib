from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import date, time
from enum import Enum
import json

from endpoint.errors import RequestEncodingError
from endpoint.messages import (
    query_scalar,
    bare_media,
)
from endpoint.codecs import find_codec

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any
    from .runtime import Runtime


__all__ = (
    "encode_body",
    "encode_part",
    "to_builtins",
)


def encode_body(
    runtime: Runtime,
    value:   object,
    media:   str,
) -> tuple[bytes | None, Mapping[str, Any] | None]:
    """Return one body as its bytes or its multipart parts.

    Exactly one is set, and neither is where `value` is `None`.

    Raises
    ------
    `RequestEncodingError`
        If the body cannot be written in its format.
    """
    if value is None:
        return None, None
    media = bare_media(media)
    if media == "multipart/form-data":
        parts = value if isinstance(value, dict) else {"file": value}
        return None, {name: encode_part(part) for name, part in parts.items()}
    if isinstance(value, bytes):
        return value, None

    codec = find_codec(runtime.codecs, media)
    try:
        if isinstance(value, str) and media.startswith("text/"):
            return value.encode("utf-8"), None
        if codec is None:
            return runtime.adapter.encode(value), None
        return codec.encode(to_builtins(runtime, value)), None
    except UnicodeEncodeError as exc:
        raise RequestEncodingError(
            f"the body cannot be written as {exc.encoding}: {exc.reason}",
        ) from exc


def encode_part(part: Any) -> Any:
    """Return one multipart value, a scalar becoming a plain field.

    Bytes, open files and ``(name, content)`` tuples are files, and are
    returned unchanged.
    """
    if isinstance(part, (str, int, float, date, time, Enum)):
        return None, query_scalar(part)
    return part


def to_builtins(runtime: Runtime, value: object) -> Any:
    """Return a model as plain values, as its adapter would write them.

    Goes through JSON, so aliases, omitted fields and date formats match
    what the same model sends as a JSON body.
    """
    return json.loads(runtime.adapter.encode(value))
