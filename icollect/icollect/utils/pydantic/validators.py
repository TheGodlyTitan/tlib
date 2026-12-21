"""
Shared validators for use as `field_validator`/`model_validator` bodies
across Pydantic config models.

Scope
-----
Config validation checks *shape*, not *environment state*. A validator
here should answer "is this data well-formed and internally
consistent", never "does this correspond to something real, right
now, on this machine."

Belongs here:
    - Format/pattern checks (`validate_dotted_path`, snowflake shape)
    - Cross-field consistency (`validate_unique` ids, required-if-X)
    - Type/range normalization (`allow_null_as_empty_list`)

Does NOT belong here:
    - Filesystem checks (path exists, is readable/writable)
    - Network calls (URL is reachable, API key is valid)
    - Anything whose answer can change between validation and use
      (TOCTOU), or differs by environment for an otherwise-valid config

A config that fails shape validation is *always* wrong, everywhere.
A config that fails an environment check might just be wrong *here*,
*right now*. that's a startup/operational concern, not a config
concern, and belongs in a separate verification step (e.g. a
`verify_environment()` call after the config is loaded), not a
`model_validator`.
"""

from __future__ import annotations
from warnings import deprecated
from typing import (
    Iterable, 
    Callable,
)

__all__ = (
    "validate_snowflake",
    "validate_dotted_path",
    "validate_unique",
    "allow_null_as_empty_list",
    "validate_no_duplicates", # Depricated // 26 SEP 2026
)       


# ── Singletons ────────────────────────────────────────────────────────────────

def validate_snowflake(
    value: str | int,
    kind: str = "Discord",
    exception: type[Exception] = ValueError,
) -> int:
    """
    Validate that a value is a Discord snowflake ID.

    Parameters
    ----------
    value : `str | int`
        The value to validate — a numeric string or int representing
        a Discord snowflake.
    kind : `str`
        Human-readable label for what this snowflake represents (e.g.
        "guild", "channel", "user"), used in the error message so a
        validation failure points at the right field.
    exception : `type[Exception]`
        Exception type to raise on failure. Defaults to `ValueError`.

    Returns
    -------
    `int`
        The validated snowflake ID.

    Raises
    ------
    `Exception`
        If `value` is not a valid Discord snowflake — `exception`,
        defaulting to `ValueError`.
    """
    text = str(value)
    if not text.isdecimal() or not (17 <= len(text) <= 20):
        raise exception(
            f"Invalid {kind} ID: {value!r} — expected a numeric "
            f"snowflake ID (17-20 digits), not a channel name, "
            f"mention, or URL."
        )
    return int(text)


def validate_dotted_path(
    value: str,
    exception: type[Exception] = ValueError,
) -> str:
    """
    Validate that a value is a dotted Python path (e.g. `"lib.types.Card"`).

    Parameters
    ----------
    value : `str`
        The value to validate.
    exception : `type[Exception]`
        Exception type to raise on failure. Defaults to `ValueError`.

    Returns
    -------
    `str`
        The value unchanged.

    Raises
    ------
    `Exception`
        If `value` is empty or any segment isn't a valid identifier —
        `exception`, defaulting to `ValueError`.
    """
    if not value or not all(
        segment.isidentifier() for segment in value.split(".")
    ):
        raise exception(f"Invalid dotted path: {value!r}")
    return value


# ── Iterables ─────────────────────────────────────────────────────────────────

def validate_unique[T, K](
    items: Iterable[T],
    key: Callable[[T], K] = lambda x: x,
    *,
    label: str = "item",
    exception: type[Exception] = ValueError,
) -> None:
    """
    Ensure all items are unique by some key.

    Parameters
    ----------
    items : `Iterable[T]`
        The items to validate.
    key : `Callable[[T], K]`
        Function extracting the value to check uniqueness on.
        Defaults to the identity function, i.e. compares items directly.
    label : `str`
        Human-readable label for the item type, used in the default
        `ValueError` message. Ignored if `exception` is overridden.
    exception : `type[Exception]`
        Exception type to raise on a duplicate. Defaults to `ValueError`,
        raised with a formatted message. Any other type is raised with
        just the duplicate key as its sole argument.

    Raises
    ------
    `Exception`
        If any two items share the same key — `exception`, defaulting
        to `ValueError`.
    """
    seen: set[K] = set()
    for item in items:
        k = key(item)
        if k in seen:
            raise exception(f"Duplicate {label}: {k!r}") if exception is ValueError else exception(k)
        seen.add(k)
    

# ── Utilities ─────────────────────────────────────────────────────────────────

def allow_null_as_empty_list[T](
    value: list[T] | None
) -> list[T]:
    """
    Treat a YAML null for a list field the same as an empty list.
    For use as a shared `field_validator` body across models.

    Parameters
    ----------
    value : `list[T] | None`
        The raw value provided for the field.

    Returns
    -------
    `list[T]`
        The value unchanged, or an empty list if it was None.
    """
    return value if value is not None else []


# ── Depricated ────────────────────────────────────────────────────────────────

@deprecated("Removed in favor of `validate_unique` // 26 SEP 2026")
def validate_no_duplicates(value: list[str]) -> list[str]:
    seen: set[str] = set()
    duplicates: set[str] = set()
    for item in value:
        if item in seen:
            duplicates.add(item)
        seen.add(item)

    if duplicates:
        raise ValueError(f"Duplicate entries: {sorted(duplicates)}")

    return value
    