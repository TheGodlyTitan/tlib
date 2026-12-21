from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from collections.abc import Mapping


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
        Seconds for one attempt. `None` uses the client's.
    deadline : `float` | `None`
        Seconds for the whole call, retries and waits included. `None`
        uses the client's.
    idempotency_key : `str` | `None`
        The key that lets the API recognise a repeated mutation. `None`
        generates one where the client declares a header for it.
    headers : `Mapping[str, str]`
        Extra headers, winning over every declared one.
    """

    timeout:         float | None      = None
    deadline:        float | None      = None
    idempotency_key: str | None        = field(default=None, repr=False)
    headers:         Mapping[str, str] = field(
        default_factory = dict,
        repr            = False,
    )
