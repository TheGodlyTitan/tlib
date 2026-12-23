from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field
import json

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any


__all__ = (
    "Route",
)


@dataclass(frozen=True, slots=True)
class Route:
    """One canned answer, matched by method and exact path.

    Attributes
    ----------
    path : `str`
        The concrete path this route answers, with no placeholders. A
        mock transport matches the literal path a request resolved to,
        which is what makes it able to prove the path was built right.
    host : `str` | `None`
        The scheme and host it answers for, such as
        ``https://api.example.com``. `None` answers for any, and a route
        naming the request's own host is preferred to it.
    """

    method:  str
    path:    str
    status:  int                  = 200
    content: bytes               = b""
    headers: Mapping[str, str]   = field(default_factory=dict)
    host:    str | None          = None

    @property
    def key(self) -> tuple[str, str]:
        """Return the lookup key this route is stored under."""
        host = (self.host or "").lower().rstrip("/")
        return (self.method.upper(), f"{host}{self.path}")

    @classmethod
    def json(
        cls,
        method:  str,
        path:    str,
        body:    Any,
        status:  int                      = 200,
        headers: Mapping[str, str] | None = None,
        host:    str | None               = None,
    ) -> Route:
        """Return a route answering with `body` serialised as JSON."""
        return cls(
            method  = method,
            path    = path,
            status  = status,
            content = json.dumps(body).encode("utf-8"),
            headers = {"content-type": "application/json", **(headers or {})},
            host    = host,
        )
