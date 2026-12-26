from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from endpoint.messages import (
        Response,
        Request,
    )
    from .attempt_event import AttemptEvent
    from .call_context import CallContext


__all__ = (
    "ResponseObserver",
    "RequestObserver",
    "AttemptObserver",
    "BeforeSend",
)


type ResponseObserver = Callable[[Response], None]
"""Reads one response and returns nothing.

Observes rather than intercepts: it cannot replace a response, retry a
request, or stop one being judged.

Called synchronously in both execution modes, so an observer must not
block or await. One that needs to do I/O queues the work instead.
"""

type RequestObserver = Callable[[Request], None]
"""Reads one request about to be sent, before credentials are applied.

Raising from it refuses the request, which is how a spending cap is
enforced. Called before each request sent: every attempt, every redirect
hop, and the resend after credentials are renewed.
"""

type AttemptObserver = Callable[[AttemptEvent], None]
"""Reads how one request ended, a lost connection or a timeout included.

Called once for each request sent, before `ResponseObserver`, and under the
same rules.
"""

type BeforeSend = Callable[[CallContext], Awaitable[None] | None]
"""Waits before one request is signed and sent, or refuses it by raising.

Called as often as `RequestObserver`, and before it. An `AsyncClient` awaits
it where it is a coroutine function, and cancels it when the call's deadline
passes. A blocking one cannot be interrupted, but nothing is sent if it
returns after the deadline.
"""
