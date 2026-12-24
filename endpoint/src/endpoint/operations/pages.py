from __future__ import annotations
from typing import TYPE_CHECKING, Any
from dataclasses import replace
from urllib.parse import parse_qsl, urlsplit, urljoin
from uuid import uuid4

from endpoint.errors import DefinitionError
from endpoint.messages import (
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
    "page_token",
    "page_items",
    "renew_key",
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
    and signing. Its query parameters are not kept, `options.params`
    included, because the URL is sent with its own. Credentials are
    removed where the URL is on another origin, because a response body is
    data and may name any host.

    Parameters
    ----------
    url
        An absolute URL, or one relative to `first`'s. A walk resolves a
        link against the page that gave it before passing it.
    key_header
        The header carrying an idempotency key, which belongs to the
        first page alone.

    Raises
    ------
    `ValueError`
        If `url` is not a URL.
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

    An idempotency key is left out, since each call may generate one. A
    query reads the same inside the URL as beside it, and in any order.
    """
    split = urlsplit(request.url)
    query = [*parse_qsl(split.query, keep_blank_values=True), *request.params]
    return (
        request.method,
        split._replace(query="", fragment="").geturl(),
        tuple(sorted(query, key=lambda pair: pair[0])),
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
    # Not `getattr` with a default, which loses the error a property raised.
    found: Any = ...
    cause      = None
    try:
        found = page.items
    except AttributeError as exc:
        cause = exc
    if found is ... or callable(found):
        raise DefinitionError(
            f"{type(page).__name__} does not say where its items are; "
            f"add a property named `items` that returns them, or read "
            f".pages()",
        ) from cause
    return found or ()


def headers_without(request: Request, *names: str | None) -> dict[str, str]:
    """Return a request's headers without the ones named, in any case."""
    dropped = {name.lower() for name in names if name is not None}
    return {
        name: value for name, value in request.headers.items()
        if name.lower() not in dropped
    }


def renew_key(call: Call, first: Call, key_header: str | None) -> Call:
    """Return a later page's call without the first page's key.

    A key names one request, so sending the first page's again would
    fail, or return that page a second time. A method unsafe to repeat is
    given a new one.
    """
    request = call.request
    key     = request.idempotency_key
    if key is None or key != first.request.idempotency_key:
        return call

    headers = headers_without(request, key_header)
    fresh   = None if request.is_idempotent else uuid4().hex
    if key_header is not None and fresh is not None:
        headers[key_header] = fresh
    return replace(call, request=replace(
        request,
        headers         = headers,
        idempotency_key = fresh,
    ))
