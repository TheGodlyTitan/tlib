from __future__ import annotations
from typing import TYPE_CHECKING
from inspect import iscoroutinefunction
from io import TextIOBase

from endpoint.errors import (
    RequestValidationError,
    RequestEncodingError,
)
from endpoint.messages import is_collection, query_scalar

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "is_open_file",
    "encode_part",
    "is_file",
)


def encode_part(name: str, part: Any) -> list[tuple[str, Any]]:
    """Return one multipart value as the parts it sends.

    Bytes, open files and ``(name, content)`` tuples are files, and text,
    numbers and other scalars are plain fields. A collection repeats its
    name for each item, and `None` sends nothing.

    Raises
    ------
    `RequestEncodingError`
        If the value is none of these, a file is open for text, or its
        `read` must be awaited.
    """
    if is_collection(part) and not is_file(part):
        items = list(part)
        if any(is_collection(each) and not is_file(each) for each in items):
            raise RequestEncodingError(
                f"multipart field {name!r} holds a list inside a list",
            )
        return [pair for item in items for pair in encode_part(name, item)]
    if part is None:
        return []
    if is_file(part):
        check_file(name, part)
        if isinstance(part, tuple):
            part = (part[0], as_bytes(part[1]), *part[2:])
        return [(name, as_bytes(part))]
    try:
        return [(name, (None, query_scalar(part)))]
    except RequestValidationError as exc:
        if exc.__cause__ is not None:  # The right kind, but it has no text.
            raise RequestEncodingError(
                f"multipart field {name!r} cannot be sent: {exc}",
            ) from exc
        raise RequestEncodingError(
            f"multipart field {name!r} cannot be a {type(part).__name__}; "
            f"pass text, a number, bytes, an open file or a list of these",
        ) from exc


def as_bytes(content: Any) -> Any:
    """Return a buffer as `bytes`, and anything else unchanged."""
    if isinstance(content, (bytearray, memoryview)):
        return bytes(content)
    return content


def is_file(part: Any) -> bool:
    """Return whether a multipart value is sent as a file."""
    return isinstance(
        part, (bytes, bytearray, memoryview, tuple),
    ) or hasattr(part, "read")


def is_open_file(value: Any) -> bool:
    """Return whether a whole body is a file to read as it is sent.

    One with an awaited `read` is not, nor is a model with a `read` field.

    Raises
    ------
    `RequestEncodingError`
        If it is open for text.
    """
    if isinstance(value, TextIOBase):
        raise RequestEncodingError(
            "the body is a file open for text; open it in binary mode",
        )
    read = getattr(value, "read", None)
    return (
        callable(read)
        and callable(getattr(value, "close", None))
        and not isinstance(value, type)
        and not iscoroutinefunction(read)
    )


def check_file(name: str, part: Any) -> None:
    """Raise if a file's content is not something that can be uploaded."""
    content = part
    if isinstance(part, tuple):
        content = part[1] if 2 <= len(part) <= 4 else None
    if iscoroutinefunction(getattr(content, "read", None)):
        raise RequestEncodingError(
            f"multipart file {name!r} is read with `await`, which an upload "
            f"cannot do; read it first and pass its bytes",
        )
    if isinstance(content, TextIOBase) or not (
        isinstance(content, (str, bytes, bytearray, memoryview))
        or hasattr(content, "read")
    ):
        raise RequestEncodingError(
            f"multipart file {name!r} must be bytes, a file open in binary "
            f"mode, or a (name, content) tuple of one",
        )
