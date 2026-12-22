"""Holds the shapes httpbin echoes a request back in."""
from __future__ import annotations
from typing import Any, NotRequired, TypedDict


__all__ = (
    "Authenticated",
    "Echo",
)


class Echo(TypedDict):
    """The request as the server received it.

    `args` and `headers` hold text, or a list where a name repeated.
    """

    args:    dict[str, Any]
    headers: dict[str, Any]
    url:     str
    method:  NotRequired[str]
    data:    NotRequired[str]
    form:    NotRequired[dict[str, Any]]
    files:   NotRequired[dict[str, Any]]
    json:    NotRequired[Any]


class Authenticated(TypedDict):
    """What a passed authentication challenge answers with."""

    authenticated: bool
    user:          NotRequired[str]
    token:         NotRequired[str]
