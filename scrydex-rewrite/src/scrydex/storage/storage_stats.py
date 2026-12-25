from __future__ import annotations
from dataclasses import dataclass, field


__all__ = (
    "StorageStats",
)


@dataclass(frozen=True, slots=True)
class StorageStats:
    """What the database holds, and its size.

    Attributes
    ----------
    path : `str`
        The database file, or ``":memory:"``.
    bytes : `int`
        The file's size, indexes and free pages included.
    responses : `tuple[int, int]`
        How many responses are stored, and the bytes in their bodies.
    entities : `dict[str, tuple[int, int]]`
        Rows and payload bytes by table. Empty tables are left out.
    """

    path:      str
    bytes:     int
    responses: tuple[int, int]
    entities:  dict[str, tuple[int, int]] = field(default_factory=dict)
