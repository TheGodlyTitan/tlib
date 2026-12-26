from __future__ import annotations
from typing import TYPE_CHECKING
from collections.abc import AsyncIterable, Iterator, Mapping
import json

from endpoint.errors import RequestEncodingError
from endpoint.messages import (
    is_collection,
    read_charset,
    bare_media,
)
from endpoint.codecs import find_codec

from .parts import encode_part, is_file, is_open_file

if TYPE_CHECKING:
    from typing import Any
    from .runtime import Runtime


__all__ = (
    "encode_parts",
    "encode_body",
    "encode_text",
    "to_builtins",
)


def encode_body(
    runtime: Runtime,
    value:   object,
    label:   str,
) -> tuple[Any, tuple[tuple[str, Any], ...] | None]:
    """Return one body as its content or its multipart parts.

    Exactly one is set, and neither is where `value` is `None`. The content
    is `bytes`, but for an open file, or an iterator where nothing writes the
    format. Those are returned as they are, to be read as they are sent.

    Parameters
    ----------
    label
        The body's ``Content-Type``. The charset it names is used for a
        ``text`` type.

    Raises
    ------
    `RequestEncodingError`
        If the body cannot be written in its format, no codec writes that
        format, or a file is open for text.
    """
    if value is None:
        return None, None
    media = bare_media(label)
    if media == "multipart/form-data":
        return None, encode_parts(runtime, value)
    if isinstance(value, bytes) or is_open_file(value):
        return value, None

    codec   = find_codec(runtime.codecs, media)
    is_text = media.startswith("text/")
    try:
        if isinstance(value, str) and is_text:
            return encode_text(value, label), None
        if codec is not None:
            content = codec.encode(to_builtins(runtime, value))
            if is_text and read_charset(label) is not None:
                content = encode_text(content.decode("utf-8"), label)
            return content, None
        if media.endswith(("/json", "+json")):
            return runtime.adapter.encode(value), None
        if isinstance(value, (Iterator, AsyncIterable)):
            return value, None
        raise RequestEncodingError(
            f"no codec writes {media}; pass the body as bytes, an open file "
            f"or an iterator of bytes, or add one to CODECS",
        )
    except (UnicodeEncodeError, UnicodeDecodeError) as exc:
        raise RequestEncodingError(
            f"the body cannot be written as {exc.encoding}: {exc.reason}",
        ) from exc


def encode_parts(runtime: Runtime, value: Any) -> tuple[tuple[str, Any], ...]:
    """Return a multipart body's parts, in order.

    A mapping gives a part for each entry and a model one for each field.
    Anything else is sent under the name ``file``. A model's fields are read
    as its adapter writes them to JSON, so a `bytes` field is not a file.
    Pass a mapping to upload one.
    """
    if not (is_collection(value) or is_file(value)
            or isinstance(value, (str, Mapping))):
        built = to_builtins(runtime, value)
        value = built if isinstance(built, dict) else value
    named: Any = value if isinstance(value, Mapping) else {"file": value}
    return tuple(
        pair for name, part in named.items()
        for pair in encode_part(name, part)
    )


def encode_text(text: str, label: str) -> bytes:
    """Return text in the charset a media type names, or in UTF-8."""
    charset = read_charset(label) or "utf-8"
    try:
        return text.encode(charset)
    except LookupError as exc:
        raise RequestEncodingError(
            f"the body cannot be written as {charset}, which Python does "
            f"not know",
        ) from exc


def to_builtins(runtime: Runtime, value: object) -> Any:
    """Return a model as plain values, as its adapter would write them.

    Goes through JSON, so aliases, omitted fields and date formats match
    what the same model sends as a JSON body.
    """
    return json.loads(runtime.adapter.encode(value))
