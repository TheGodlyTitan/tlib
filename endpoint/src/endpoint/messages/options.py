from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import (
    dataclass, 
    field,
)
from collections.abc import Mapping
import reprlib
import math

from endpoint.errors import RequestValidationError
from .query import read_iterators

if TYPE_CHECKING:
    from types import EllipsisType
    from typing import Any


__all__ = (
    "RequestOptions",
    "read_seconds",
    "show_seconds",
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
        The key that lets the API recognise a repeated mutation. A client
        that declares no header for it refuses one, and an empty one is
        refused when the call is made. `None` keeps a key already among the
        headers, else generates one for a method unsafe to repeat, where the
        client declares the header.
    headers : `Mapping[str, str | None]`
        Extra headers, winning over every declared one. `None` leaves out
        the declared one of that name.
    params : `Mapping[str, str | None]`
        Extra query parameters, winning over every declared one. `None`
        leaves out the declared one of that name. An iterator in it is
        read into a list when the options are made.

    Raises
    ------
    `RequestValidationError`
        If `timeout` is not a positive number, or `deadline` not a number.
        NaN is neither. A `deadline` of zero or less is accepted, and the
        call raises `DeadlineExceededError`.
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

    def __post_init__(self) -> None:
        for name, needed in (
            ("timeout",  "a positive number"),
            ("deadline", "a number"),
        ):
            given = getattr(self, name)
            if given is None or given is ...:
                continue
            seconds = read_seconds(given)
            # A spent deadline is left to raise `DeadlineExceededError`.
            is_usable = (
                seconds > 0 if name == "timeout" else seconds >= -math.inf
            )
            if not is_usable:
                raise RequestValidationError(
                    f"{name}= must be {needed} of seconds, got "
                    f"{show_seconds(given, seconds)}",
                )
            object.__setattr__(self, name, seconds)

        # One set of options is sent with every page and every reuse, and an
        # iterator would be empty after the first.
        if isinstance(self.params, Mapping):
            object.__setattr__(self, "params", read_iterators(self.params))


def read_seconds(value: Any) -> float:
    """Return a time limit as an `int` or `float`, NaN where it is none.

    A number no `float` holds is read as infinity, with its sign.
    """
    # A socket refuses a `Fraction` or a numpy scalar, which convert. Text
    # converts too, but has neither method.
    kind = type(value)
    if not (hasattr(kind, "__float__") or hasattr(kind, "__index__")):
        return math.nan
    try:
        try:
            seconds = float(value)
        except OverflowError:
            return math.inf if value > 0 else -math.inf
    except (TypeError, ValueError):
        # Also a value too large that `>` cannot compare with zero.
        return math.nan
    return value if isinstance(value, (int, float)) else seconds


def show_seconds(given: object, seconds: float) -> str:
    """Return a refused time limit as a message shows it, a long one cut."""
    if math.isinf(seconds):
        return repr(seconds)
    try:
        return reprlib.repr(given)
    except ValueError:
        # Python 3.12 writes no `int` of over 4,300 digits, held or not.
        return f"a {type(given).__name__}"
