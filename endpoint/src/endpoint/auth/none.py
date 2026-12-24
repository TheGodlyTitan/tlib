from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from endpoint.messages import Request


__all__ = (
    "NoAuth",
)


@dataclass(frozen=True, slots=True)
class NoAuth:
    """Applies nothing, for a client that needs no credential.

    Notes
    -----
    An operation or a component takes no auth object. Turn credentials off
    there with ``auth=False`` or ``AUTH = False``.
    """

    def apply(self, request: Request) -> Request:
        """Return `request` unchanged."""
        return request
