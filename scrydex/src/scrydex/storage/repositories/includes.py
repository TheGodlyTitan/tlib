"""What a card payload came back carrying, as the bits storage keeps."""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "CardIncludes",
    "includes_filter",
)


COLUMNS = {
    "pop_reports":   "includes_pop_report",
    "raw_prices":    "includes_raw_prices",
    "graded_prices": "includes_graded_prices",
}
"""Each ``include`` name, to the column recording whether a row carries
it."""


@dataclass(frozen=True, slots=True)
class CardIncludes:
    """Which of the ``include`` fields a card payload actually holds.

    Every card request asks for all of them, because they cost no extra
    credit, so a field that did not come back is the API declining to
    serve it.

    Read off the payload rather than the model: the models default an
    absent ``pop_reports`` to `[]`, which is also what a card nobody has
    ever graded looks like, and only the payload tells the two apart.
    These bits are what a storage read filters on, and decide nothing on
    their own.

    Attributes
    ----------
    pop_reports : `bool`
        Whether any variant carried a population report key.
    raw_prices : `bool`
        Whether any variant carried a raw price.
    graded_prices : `bool`
        Whether any variant carried a graded price.
    """

    pop_reports:   bool
    raw_prices:    bool
    graded_prices: bool

    @classmethod
    def of(cls, payload: dict[str, Any]) -> CardIncludes:
        """Return the three bits read off a card payload.

        Parameters
        ----------
        payload : `dict[str, Any]`
            The card payload, as the API sent it.

        Returns
        -------
        `CardIncludes`
            What the payload holds.
        """
        variants = payload.get("variants") or ()
        prices   = [p for v in variants for p in (v.get("prices") or ())]

        return cls(
            # Absent on a card the API will not serve reports for, `[]`
            # on one simply nobody has graded. A card with several
            # variants carries the key on each.
            pop_reports    = any(
                v.get("pop_reports") is not None for v in variants
            ),
            # Both kinds of price arrive under the one `include`, and the
            # two are recorded apart because a card may carry raw prices
            # and no graded ones, on any plan.
            raw_prices     = any(p.get("type") == "raw" for p in prices),
            graded_prices = any(p.get("type") == "graded" for p in prices),
        )


def includes_filter(
    pop_reports:   bool = False,
    raw_prices:    bool = False,
    graded_prices: bool = False,
) -> str:
    """Return a ``WHERE`` fragment narrowing a cards read to rows that
    carry the includes asked for.

    Parameters
    ----------
    pop_reports, raw_prices, graded_prices : `bool`
        Which includes a row must carry. Each defaults to `False`.

    Returns
    -------
    `str`
        The fragment, beginning with ``" AND "``. Empty when nothing was
        asked for. A row written before the SDK asked for an include
        carries 0, so it reads as absent and the retrieval that wanted
        it falls through to the API.
    """
    return "".join(
        f" AND {COLUMNS[name]} = 1"
        for name, wanted in (
            ("pop_reports", pop_reports),
            ("raw_prices", raw_prices),
            ("graded_prices", graded_prices),
        )
        if wanted
    )
