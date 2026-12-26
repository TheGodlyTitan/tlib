from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from endpoint.messages import Request


__all__ = (
    "CallContext",
)


@dataclass(frozen=True, slots=True)
class CallContext:
    """Which call one request belongs to.

    Attributes
    ----------
    operation : `str` | `None`
        The operation's attribute path from the client, such as
        ``bills.item.retrieve``. `None` for ``request`` and ``follow``, which
        name no operation.
    template : `str` | `None`
        The operation's whole path template, such as ``/bills/{number}``.
        `None` where `operation` is.
    call_id : `str`
        The same for every request one call sends, and for no other call.
    attempt : `int`
        Counts from 1. A redirect and the resend after credentials are
        renewed belong to the attempt that led to them.
    request : `Request`
        The request, without the client's credentials.
    """

    operation: str | None
    template:  str | None
    call_id:   str
    attempt:   int
    request:   Request
