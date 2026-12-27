from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from endpoint.errors import ResponseDecodingError, TransportError
    from .call_context import CallContext


__all__ = (
    "AttemptEvent",
)


@dataclass(frozen=True, slots=True)
class AttemptEvent:
    """How one request that was sent ended.

    Attributes
    ----------
    status : `int` | `None`
        The status it was answered with. `None` if no usable response came.
    error : `TransportError` | `ResponseDecodingError` | `None`
        Why none came, such as an `EndpointTimeoutError`, or a body that is
        not compressed as it says. `None` if one did, whatever its status.
    elapsed : `float`
        Seconds from sending it to the response, or to the failure. The body
        is included unless the operation returns a stream.
    """

    call:    CallContext
    status:  int | None
    error:   TransportError | ResponseDecodingError | None
    elapsed: float
