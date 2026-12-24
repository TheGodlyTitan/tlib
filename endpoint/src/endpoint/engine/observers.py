from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from endpoint.messages import (
        Response,
        Request,
    )


__all__ = (
    "ResponseObserver",
    "RequestObserver",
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
