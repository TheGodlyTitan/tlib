from __future__ import annotations
from enum import Enum


__all__ = (
    "coerce_enum",
)


def coerce_enum[E: Enum](enum_cls: type[E], value: str | E) -> E:
    """
    Coerce a raw value into an enum member, idempotently.

    Parameters
    ----------
    enum_cls : `type[E]`
        The enum class to coerce into.
    value : `str` | `E`
        The value to coerce — either already a member of `enum_cls`,
        or a raw value to construct one from.

    Returns
    -------
    E
        The corresponding enum member.

    Raises
    ------
    ValueError
        If `value` doesn't match any member of `enum_cls`.
    """
    return value if isinstance(value, enum_cls) else enum_cls(value)