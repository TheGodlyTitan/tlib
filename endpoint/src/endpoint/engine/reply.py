from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint.messages import Response

if TYPE_CHECKING:
    from endpoint.messages import (
        AsyncStream,
        Stream,
    )


__all__ = (
    "head_of",
    "Reply",
)


type Reply = Response | Stream | AsyncStream
"""What a transport hands back: a whole response, or an open one."""


def head_of(reply: Reply) -> Response:
    """Return the status and headers of either kind of reply."""
    return reply if isinstance(reply, Response) else reply.response
