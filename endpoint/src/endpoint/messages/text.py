from __future__ import annotations
import codecs

from endpoint.errors import ResponseDecodingError


__all__ = (
    "body_codec",
    "decode_text",
)


HOST_CODECS = frozenset({"idna", "punycode"})
"""Codecs for host names, far too slow to run over a body a server chose."""


def body_codec(charset: str) -> str:
    """Return the name of the codec that reads a body in `charset`.

    The one for UTF-8 drops a byte order mark.

    Raises
    ------
    `LookupError`
        If Python has no codec for it, or it is one for host names.
    `ValueError`
        If the name holds a NUL.
    """
    name = codecs.lookup(charset).name
    if name in HOST_CODECS:
        raise LookupError(f"{charset} is for host names, not for a body")
    return "utf-8-sig" if name == "utf-8" else charset


def decode_text(content: bytes, charset: str | None) -> str:
    """Return `content` as text, reading an absent charset as UTF-8.

    A byte order mark before UTF-8 text is dropped.

    Raises
    ------
    `ResponseDecodingError`
        If the bytes are not valid in that charset, or it is unknown or one
        for host names.
    """
    named = charset or "utf-8"
    try:
        return content.decode(body_codec(named))
    except (ValueError, LookupError) as exc:
        raise ResponseDecodingError(
            f"response body is not valid {named}",
        ) from exc
