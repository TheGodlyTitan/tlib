from __future__ import annotations
from typing import TYPE_CHECKING, Any
from dataclasses import replace
from urllib.parse import urljoin

from endpoint.errors import DefinitionError
from endpoint.messages import (
    RequestOptions,
    same_origin,
    OpMethod,
    Result,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Hashable, Iterable, Mapping
    from endpoint.engine import Call
    from endpoint.messages import Request


__all__ = (
    "headers_without",
    "forget_key",
    "page_token",
    "page_items",
    "url_call",
    "NextPage",
)


type NextPage = Callable[
    [Any, Mapping[str, Any]],
    Mapping[str, object] | str | None,
]
"""Reads what follows one page, given the arguments that fetched it."""


def url_call(first: Call, url: str, key_header: str | None) -> Call:
    """Return the GET for a next page an API named by its URL.

    It keeps what the caller set on `first`: headers, timeout, deadline
    and signing. Credentials are removed where the URL is on another
    origin, because a response body is data and may name any host.

    Parameters
    ----------
    url
        An absolute URL, or one relative to the first page's.
    key_header
        The header carrying an idempotency key, which belongs to the
        first page alone.
    """
    request = first.request
    target  = urljoin(request.url, url)
    call    = replace(first, request=replace(
        request,
        method          = str(OpMethod.GET),
        url             = target,
        params          = (),
        headers         = headers_without(request, "Content-Type", key_header),
        content         = None,
        files           = None,
        idempotency_key = None,
    ))
    if same_origin(request.url, target):
        return call
    return call.without_credentials()


def page_token(request: Request, key_header: str | None) -> Hashable:
    """Return what tells one page's request from another's.

    An idempotency key is left out, since each call may generate one.
    """
    return (
        request.method,
        request.url,
        request.params,
        frozenset(headers_without(request, key_header).items()),
        request.content,
        repr(request.files),
    )


def page_items(page: Any) -> Iterable[Any]:
    """Return the items one page holds.

    A list holds its own, and any other page names them `items`. A
    `Result` is opened first. An absent page or list holds none.

    Raises
    ------
    `DefinitionError`
        If the page names none. A dictionary cannot, since its `items`
        is a method.
    """
    if isinstance(page, Result):
        page = page.value
    if page is None or isinstance(page, list):
        return page or ()
    found = getattr(page, "items", ...)
    if found is ... or callable(found):
        raise DefinitionError(
            f"{type(page).__name__} does not say where its items are; "
            f"add a property named `items` that returns them, or read "
            f".pages()",
        )
    return found or ()


def headers_without(request: Request, *names: str | None) -> dict[str, str]:
    """Return a request's headers without the ones named, in any case."""
    dropped = {name.lower() for name in names if name is not None}
    return {
        name: value for name, value in request.headers.items()
        if name.lower() not in dropped
    }


def forget_key(value: object) -> object:
    """Return an argument, with no idempotency key if it is the options.

    A key names one request, so sending the first page's again would
    fail, or return that page a second time.
    """
    if isinstance(value, RequestOptions):
        return replace(value, idempotency_key=None)
    return value
