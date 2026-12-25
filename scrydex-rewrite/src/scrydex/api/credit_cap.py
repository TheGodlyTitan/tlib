from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from .account import USAGE_PATH

if TYPE_CHECKING:
    from endpoint import Request
    from scrydex.errors import CreditCapError


__all__ = (
    "CreditCap",
)


class CreditCap:
    """Refuses every request once the account has hit its credit cap.

    Usage can still be read, since it is free and shows when the cap lifts.
    """

    def __init__(self) -> None:
        self._error: CreditCapError | None = None

    def close(self, error: CreditCapError) -> None:
        """Refuse later requests with `error`."""
        self._error = error

    def check(self, request: Request) -> None:
        """Raise if the cap was hit and `request` would be billed.

        Raises
        ------
        `CreditCapError`
            The error the API answered with when the cap was hit.
        """
        path = urlsplit(request.url).path
        if self._error is not None and not path.endswith(USAGE_PATH):
            # One error is raised many times, and would keep every traceback.
            raise self._error.with_traceback(None)
