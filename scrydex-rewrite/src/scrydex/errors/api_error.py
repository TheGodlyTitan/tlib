from __future__ import annotations

from .scrydex_exception import ScrydexException


__all__ = (
    "APIError",
)


class APIError(ScrydexException):
    """Base class for API failures, including local lookup misses.

    A request that got no usable response raises `ConnectionFailedError`.

    Attributes
    ----------
    status_code : `int` | `None`
        HTTP status, or `None` if omitted and the subclass has no default.
    """

    status_code: int | None = None

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        # An omitted status preserves the subclass default.
        if status_code is not None:
            self.status_code = status_code
