from __future__ import annotations

from .library_error import LibraryError


__all__ = (
    "UnknownPlanError",
)


class UnknownPlanError(LibraryError):
    """An unrecognized credit allowance with no explicit plan configured.

    Attributes
    ----------
    monthly_credits : `int`
        Monthly allowance in credits reported by the API.
    """

    def __init__(self, monthly_credits: int) -> None:
        self.monthly_credits = monthly_credits

        super().__init__(
            f"a monthly allowance of {monthly_credits:,} credits matches "
            f"no known plan; pass plan= to name the account's own",
        )
