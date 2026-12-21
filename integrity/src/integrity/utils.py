from __future__ import annotations


__all__ = (
    "is_invalid_null",
)


INVALID_NULL_VALUES = {
    "none",
    "null",
    "",
}


def is_invalid_null(value: object) -> bool:
    """Check whether a value is a string representation of null."""
    return (
        isinstance(value, str)
        and value.strip().casefold() in INVALID_NULL_VALUES
    )