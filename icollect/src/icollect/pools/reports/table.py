from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..types import (
        TableHeaders,
        TableAligns,
        TableRows,
        TableRow,
    )


__all__ = (
    "format_odds",
    "render_table",
)


def format_odds(rate: float) -> str:
    """
    Format a probability as a "1 in N" fraction.

    Parameters
    ----------
    rate : `float`
        A probability in the range [0, 1].

    Returns
    -------
    `str`
        e.g. ``"1 in 4,321.00"``, or ``"never"`` for a rate of zero or
        less — a print that cannot come up has no meaningful denominator.
    """
    if rate <= 0:
        return "never"
    return f"1 in {1 / rate:,.2f}"


def render_table(
    headers: TableHeaders,
    rows:    TableRows,
    aligns:  TableAligns | None = None,
) -> str:
    """
    Render a column-aligned, pipe-divided plain-text table.

    Every column is padded to the width of its longest value (header
    included), so the table lines up wherever it is read — v2 returns the
    text instead of writing it to `output/pools/`, because the only
    consumer is the admin panel, which attaches it to a message.

    Parameters
    ----------
    headers : `TableHeaders`
        Column headers, in order.
    rows : `TableRows`
        Row values, in order, matching `headers`' column count.
    aligns : `TableAligns` | `None`
        Per-column alignment — True right-aligns. None left-aligns every
        column, as v1 always did, which left columns of odds and counts
        ragged and unreadable down the page.

    Returns
    -------
    `str`
        The rendered table, newline-terminated.

    Raises
    ------
    `ValueError`
        If any row's column count doesn't match `headers`, or if `aligns`
        is given and doesn't either.
    """
    if aligns is None:
        aligns = tuple(False for _ in headers)
    elif len(aligns) != len(headers):
        raise ValueError(
            f"aligns has {len(aligns)} entr(ies), expected {len(headers)}"
        )

    widths = [len(header) for header in headers]
    for row in rows:
        if len(row) != len(headers):
            raise ValueError(
                f"Row has {len(row)} value(s), expected {len(headers)}: {row!r}"
            )
        for index, value in enumerate(row):
            widths[index] = max(widths[index], len(value))

    def fmt(values: TableRow) -> str:
        return " | ".join(
            value.rjust(width) if right else value.ljust(width)
            for value, width, right in zip(values, widths, aligns)
        )

    lines = [
        fmt(list(headers)),
        "-+-".join("-" * width for width in widths),
    ]
    lines.extend(fmt(row) for row in rows)

    return "\n".join(lines) + "\n"
