from __future__ import annotations


__all__ = (
    "whole_number",
    "CONFIRMATION",
    "confirmed",
)


CONFIRMATION = "DELETE"
"""The word that has to be typed before a deletion runs."""


def confirmed(typed: str | None, /, word: str = CONFIRMATION) -> bool:
    """
    Report whether what was typed matches the confirmation word.

    Exact apart from surrounding space and case, so "delete" passes and
    "deleted" does not. A near miss is refused rather than accepted,
    because the whole point of the field is that it cannot be satisfied
    by accident.

    Parameters
    ----------
    typed : `str` | `None`
        The raw field value.
    word : `str`
        The word the field asked for. Defaults to `CONFIRMATION`, the
        word a deletion asks for; a modal that is not a deletion names
        its own.

    Returns
    -------
    `bool`
        True if the action should go ahead.
    """
    return (typed or "").strip().upper() == word


def whole_number(typed: str | None, /) -> int | None:
    """
    Read a non-negative whole number out of a text field.

    A leading sign is refused along with everything else that is not a
    digit, so this is the parse for a count, a total or an ID rather
    than for a signed adjustment. `BalanceModal` reads its own field,
    because a debit is the point of it.

    A modal cannot reject a value and reopen itself, so an unusable
    entry resolves to `None` for the page to report rather than
    raising, which `Modal.on_error` would render as an internal error.

    Parameters
    ----------
    typed : `str` | `None`
        The raw field value.

    Returns
    -------
    `int` | `None`
        The number, or `None` if the field held anything else.
    """
    raw = (typed or "").strip()
    return int(raw) if raw.isdigit() else None
