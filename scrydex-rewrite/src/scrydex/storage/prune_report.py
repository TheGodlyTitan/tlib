from __future__ import annotations
from dataclasses import dataclass


__all__ = (
    "PruneReport",
)


@dataclass(frozen=True, slots=True)
class PruneReport:
    """What a prune removed, or would have removed.

    Attributes
    ----------
    rows : `int`
        Responses deleted.
    bytes : `int`
        Bytes in their bodies. The file shrinks only on `vacuum`.
    """

    rows:  int
    bytes: int
