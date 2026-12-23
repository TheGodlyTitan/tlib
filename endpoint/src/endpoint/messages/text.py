from __future__ import annotations
import codecs

from endpoint.errors import ResponseDecodingError


__all__ = (
    "decode_text",
)


def decode_text(content: bytes, charset: str | None) -> str:
    """Return `content` as text, reading an absent charset as UTF-8.

    A byte order mark before UTF-8 text is dropped.

    Raises
    ------
    `ResponseDecodingError`
        If the bytes are not valid in that charset, or it is unknown.
    """
    named = charset or "utf-8"
    try:
        is_utf8 = codecs.lookup(named).name == "utf-8"
        return content.decode("utf-8-sig" if is_utf8 else named)
    except (UnicodeDecodeError, LookupError) as exc:
        raise ResponseDecodingError(
            f"response body is not valid {named}",
        ) from exc
