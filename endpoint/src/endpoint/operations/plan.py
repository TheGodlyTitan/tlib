from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

from endpoint.engine import accepts_any_2xx

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any
    from endpoint.errors import ErrorRule
    from endpoint.messages import PathTemplate
    from endpoint.binding import BindingPlan


__all__ = (
    "RequestPlan",
)


@dataclass(frozen=True, slots=True)
class RequestPlan:
    """One operation's resolved declaration, ready to serve calls.

    Built on first use of an operation at a given mount point, when the
    component's prefix is finally known, and reused for every later call
    through that mount.

    Attributes
    ----------
    path : `PathTemplate`
        The operation's own path joined beneath its component's mount
        path. Path-parameter inference reads this, which is why it
        cannot be resolved while the class is still being defined.
    status : `int` | `None`
        The status the operation treats as success. `None` accepts any
        2xx.
    host : `str` | `None`
        The host a component declared for itself. `None` uses the
        client's.
    """

    method:     str
    path:       PathTemplate
    binding:    BindingPlan
    response:   Any
    status:     int | None
    errors:     Mapping[int, ErrorRule]
    auth:       bool
    media_type: str | None
    headers:    Mapping[str, str]
    retry:      bool | None
    host:       str | None

    def accepts(self, status_code: int) -> bool:
        """Return whether `status_code` is this operation's success case."""
        if self.status is not None:
            return status_code == self.status
        return accepts_any_2xx(status_code)
