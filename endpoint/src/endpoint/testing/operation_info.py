from __future__ import annotations
from dataclasses import dataclass


__all__ = (
    "OperationInfo",
)


@dataclass(frozen=True, slots=True)
class OperationInfo:
    """One operation a client declares, and where it is reached.

    Attributes
    ----------
    name : `str`
        Its attribute path from the client, such as ``bills.item.retrieve``.
    path : `str`
        Its whole path template, the mounts above it included.
    """

    name:   str
    method: str
    path:   str
