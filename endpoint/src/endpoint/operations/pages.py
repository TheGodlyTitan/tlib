from __future__ import annotations
from typing import TYPE_CHECKING, Any
from collections.abc import Iterator
from dataclasses import replace
from inspect import getgeneratorstate, GEN_CLOSED
from types import GeneratorType
from urllib.parse import parse_qsl, urlsplit, urljoin
from uuid import uuid4

from endpoint.errors import DefinitionError
from endpoint.messages import (
    RequestOptions,
    same_origin,
    HTTPMethod,
    Headers,
    Result,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Hashable, Iterable, Mapping, Sequence
    from endpoint.binding import ArgumentSpec
    from endpoint.engine import Call
    from endpoint.messages import Request


__all__ = (
    "open_generators",
    "restore_headers",
    "headers_without",
    "used_headers",
    "page_token",
    "page_items",
    "renew_key",
    "url_call",
    "NextPage",
    "tracked",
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
        link against the URL that answered with it, after any redirect,
        before passing it.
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
    call    = replace(first.renamed(), request=replace(
        request,
        method          = str(HTTPMethod.GET),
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
    split   = urlsplit(request.url)
    content = request.content
    query   = [*parse_qsl(split.query, keep_blank_values=True), *request.params]
    return (
        request.method,
        split._replace(query="", fragment="").geturl(),
        tuple(sorted(query, key=lambda pair: pair[0])),
        frozenset(headers_without(request, key_header).items()),
        # A body read as it is sent has no value to compare.
        content if isinstance(content, (bytes, type(None))) else id(content),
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


def tracked(value: object) -> object:
    """Return an iterator of the standard library as a generator.

    A generator tells whether it has ended. Any other value is returned as
    it is, since an encoder may call its methods.
    """
    if (isinstance(value, Iterator) and not isinstance(value, GeneratorType)
            and type(value).__module__ in ("builtins", "itertools")):
        return (item for item in value)
    return value


def open_generators(
    specs: Iterable[ArgumentSpec],
    sent:  Mapping[str, object],
) -> list[tuple[ArgumentSpec, GeneratorType[Any, Any, Any]]]:
    """Return each header with an encoder given a generator not yet ended."""
    return [
        (spec, value) for spec in specs
        if spec.marker.encoder is not None
        and isinstance(value := sent[spec.name], GeneratorType)
        and getgeneratorstate(value) != GEN_CLOSED
    ]


def used_headers(
    first:  Call,
    unread: Sequence[tuple[ArgumentSpec, GeneratorType[Any, Any, Any]]],
) -> list[tuple[str, object, str, str]]:
    """Return the headers whose generator encoding `first` read to its end.

    Each as its argument's name, the generator, the header's name and the
    text `first` sends in it. Only a generator tells whether it has ended,
    so any other iterator is left as it is.
    """
    headers = Headers(first.request.headers)
    return [
        (spec.name, value, spec.wire, text) for spec, value in unread
        if getgeneratorstate(value) == GEN_CLOSED
        and (text := headers.get(spec.wire)) is not None
    ]


def restore_headers(
    call:    Call,
    used:    Sequence[tuple[str, object, str, str]],
    sent:    Mapping[str, object],
    options: Sequence[object],
) -> Call:
    """Return a later page's call with the first page's `used` headers.

    One whose argument `next_page` has since replaced is left as built, and
    so is one that the `RequestOptions` among `options` name.
    """
    named = {
        name.lower() for each in options if isinstance(each, RequestOptions)
        for name in each.headers
    }
    kept  = {
        wire: text for name, value, wire, text in used
        if sent[name] is value and wire.lower() not in named
    }
    return replace(call, request=call.request.with_headers(kept))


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
