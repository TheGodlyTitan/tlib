from __future__ import annotations


__all__ = (
    "normalize",
)


def normalize(weight: float, total: float) -> float:
    """
    Express a weight as a share of its sibling group's total.

    Takes the total rather than the sibling weights themselves. v1 took
    the full `list[float]` and summed it per call, so a level of N
    siblings re-summed the same N weights N times — O(N^2) per level,
    repeated for every pool built. The caller now sums once per sibling
    group and passes the figure down.

    Parameters
    ----------
    weight : `float`
        The weight to normalize.
    total : `float`
        The sum of every weight in the sibling group, `weight` included.

    Returns
    -------
    `float`
        `weight` as a share of `total`, or `0.0` when `total` is
        non-positive — a group that carries no weight is unreachable, not
        a division to attempt.
    """
    return weight / total if total > 0 else 0.0
