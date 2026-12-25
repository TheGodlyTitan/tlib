from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field, replace

from endpoint.messages import CREDENTIAL_HEADERS

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from endpoint.errors import ErrorRule
    from endpoint.messages import Request


__all__ = (
    "strip_credentials",
    "accepts_any_2xx",
    "Call",
)


def accepts_any_2xx(status_code: int) -> bool:
    """Return whether a status is in the success range."""
    return 200 <= status_code < 300


@dataclass(frozen=True, slots=True)
class Call:
    """One logical call, however many attempts it takes.

    Attributes
    ----------
    accepts : `Callable[[int], bool]`
        Whether a status is this call's success case.
    signed : `bool`
        Whether to apply the client's credentials.
    retry : `bool` | `None`
        Whether a retry policy may repeat this call. `None` asks whether
        the request is idempotent.
    deadline : `float` | `None`
        Seconds the whole call may take. `None` sets no limit.
    is_stream : `bool`
        Whether to hand back an open response instead of a whole one.
    errors : `Mapping[int, ErrorRule]`
        The rules naming the exception a rejected status becomes, which
        a retry policy reads too.
    sent : `list[Request]` | `None`
        Where the engine leaves the request as it was last sent, signed and
        after any redirect. `None` keeps none.
    reached : `list[str]` | `None`
        Where the engine leaves the URL it last requested, after any redirect
        and before signing. `None` keeps none.
    """

    request:   Request
    accepts:   Callable[[int], bool]
    signed:    bool         = True
    retry:     bool | None  = None
    deadline:  float | None = None
    is_stream: bool         = False
    errors:    Mapping[int, ErrorRule] = field(default_factory=dict)
    sent:      list[Request] | None = field(
        default = None,
        repr    = False,
        compare = False,
    )
    reached:   list[str] | None = field(
        default = None,
        repr    = False,
        compare = False,
    )

    def without_credentials(self) -> Call:
        """Return this call unsigned, its credential headers removed."""
        bare = strip_credentials(self.request)
        return replace(self, request=bare, signed=False)


def strip_credentials(request: Request) -> Request:
    """Return `request` marked foreign, `CREDENTIAL_HEADERS` removed."""
    headers = {
        name: value for name, value in request.headers.items()
        if name.lower() not in CREDENTIAL_HEADERS
    }
    return replace(request, headers=headers, is_foreign=True)
