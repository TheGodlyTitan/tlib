from __future__ import annotations

from .scrydex_exception import ScrydexException


__all__ = (
    "ImageError",
)


class ImageError(ScrydexException):
    """An invalid image URL or a failed image response.

    Image requests are unmetered. A lost connection raises
    `ConnectionFailedError` instead.

    Attributes
    ----------
    url : `str`
        Requested image URL.
    status_code : `int` | `None`
        HTTP status, including 200 for a non-image response, or `None`
        if the URL was rejected before sending the request.
    """

    def __init__(
        self,
        message:     str,
        *,
        url:         str,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.url         = url
        self.status_code = status_code
