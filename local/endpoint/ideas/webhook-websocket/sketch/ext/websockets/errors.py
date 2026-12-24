from __future__ import annotations

from endpoint.errors import TransportError


__all__ = (
    "SocketClosedError",
)


class SocketClosedError(TransportError):
    """The socket is closed, so nothing more can be sent or received.

    Attributes
    ----------
    code : `int` | `None`
        The close code. `None` where the connection was lost without one.
    reason : `str`
        The server's explanation, often empty.
    """

    def __init__(self, code: int | None, reason: str = "") -> None:
        shown = "the connection was lost" if code is None else f"code {code}"
        super().__init__(f"the socket is closed: {shown} {reason}".rstrip())
        self.code   = code
        self.reason = reason

    @property
    def is_clean(self) -> bool:
        """Return whether either side ended the socket normally."""
        return self.code in (1000, 1001)
