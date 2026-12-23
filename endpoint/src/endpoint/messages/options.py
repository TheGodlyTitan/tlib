from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from collections.abc import Mapping
    from types import EllipsisType


__all__ = (
    "RequestOptions",
)


@dataclass(frozen=True, slots=True)
class RequestOptions:
    """Per-call settings an operation accepts by declaring a parameter.

    An operation opts in with ``options: RequestOptions | None = None``.
    The parameter is recognised by its annotation, whatever its name.

    Attributes
    ----------
    timeout : `float` | `None`
        Seconds for one attempt. Left out, the client's applies. `None`
        leaves it to the transport, and ``math.inf`` sets no limit.
    deadline : `float` | `None`
        Seconds for the whole call, retries and waits included. Left
        out, the client's applies. `None` sets no limit.
    idempotency_key : `str` | `None`
        The key that lets the API recognise a repeated mutation. `None`
        generates one where the client declares a header for it.
    headers : `Mapping[str, str | None]`
        Extra headers, winning over every declared one. `None` leaves out
        the declared one of that name.
    params : `Mapping[str, str | None]`
        Extra query parameters, winning over every declared one. `None`
        leaves out the declared one of that name.
    """

    timeout:         float | EllipsisType | None = ...
    deadline:        float | EllipsisType | None = ...
    idempotency_key: str | None                  = field(
        default = None,
        repr    = False,
    )
    headers:         Mapping[str, str | None]    = field(
        default_factory = dict,
        repr            = False,
    )
    params:          Mapping[str, str | None]    = field(
        default_factory = dict,
        repr            = False,
    )
