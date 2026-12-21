from __future__ import annotations

from endpoint.errors import ResponseDecodingError


__all__ = (
    "decode_text",
)


def decode_text(content: bytes, charset: str | None) -> str:
    """Return `content` as text, reading an absent charset as UTF-8.

    Raises
    ------
    `ResponseDecodingError`
        If the bytes are not valid in that charset, or it is unknown.
    """
    named = charset or "utf-8-sig"
    try:
        return content.decode(named)
    except (UnicodeDecodeError, LookupError) as exc:
        raise ResponseDecodingError(
            f"response body is not valid {named}",
        ) from exc
