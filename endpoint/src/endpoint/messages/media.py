from __future__ import annotations


__all__ = (
    "JSON_MEDIA",
    "read_charset",
    "bare_media",
)


JSON_MEDIA = "application/json"
"""The media type a body is sent as unless its marker says otherwise."""


def bare_media(label: str) -> str:
    """Return a media type in lowercase, without its parameters."""
    return label.split(";")[0].strip().lower()


def read_charset(label: str) -> str | None:
    """Return the charset a media type names, or `None`."""
    for part in label.split(";")[1:]:
        name, _, value = part.partition("=")
        if name.strip().lower() == "charset":
            return value.strip().strip('"') or None
    return None
