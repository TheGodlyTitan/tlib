from __future__ import annotations

from .api_error import APIError


__all__ = (
    "NotFoundError",
)


class NotFoundError(APIError):
    """A missing resource (HTTP 404 or a local lookup miss).

    A 404 is not cached. A local client cannot fetch a missing record.

    Attributes
    ----------
    tcg : `str`
        API path prefix, such as ``pokemon`` or ``account``.
    resource : `str`
        Resource path segment, such as ``cards``.
    id : `str`
        Requested ID, empty when absent from the path.
    """

    status_code = 404

    def __init__(self, tcg: str, resource: str, id: str) -> None:
        self.tcg      = tcg
        self.resource = resource
        self.id       = id

        super().__init__(f"No {tcg} {resource} found with ID {id!r}")
