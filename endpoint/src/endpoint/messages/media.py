from __future__ import annotations


__all__ = (
    "JSON_MEDIA",
    "bare_media",
)


JSON_MEDIA = "application/json"
"""The media type a body is sent as unless its marker says otherwise."""


def bare_media(label: str) -> str:
    """Return a media type in lowercase, without its parameters."""
    return label.split(";")[0].strip().lower()
