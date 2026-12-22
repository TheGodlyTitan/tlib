from __future__ import annotations


__all__ = (
    "CHUNK_SIZE",
    "chunk_body",
)


CHUNK_SIZE = 1024
"""Bytes per chunk of a mocked stream."""


def chunk_body(content: bytes) -> list[bytes]:
    """Return `content` cut into pieces of `CHUNK_SIZE`."""
    return [
        content[start:start + CHUNK_SIZE]
        for start in range(0, len(content), CHUNK_SIZE)
    ]
