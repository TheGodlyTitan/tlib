from __future__ import annotations
from typing import TYPE_CHECKING, Any
from collections.abc import Iterator, Mapping
from dataclasses import replace
from inspect import getgeneratorstate, GEN_CLOSED
from types import GeneratorType
from urllib.parse import parse_qsl, urlsplit, urljoin
from uuid import uuid4

from endpoint.errors import (
    DefinitionError,
    PaginationError,
    EndpointError,
)
from endpoint.messages import (
    headers_without,
    RequestOptions,
    read_iterators,
    same_origin,
    HTTPMethod,
    Headers,
    Result,
)
from endpoint.pagination import PageGuard

if TYPE_CHECKING:
    from collections.abc import (
        Generator,
        Callable,
        Hashable,
        Iterable,
        Sequence,
    )
    from endpoint.binding import ArgumentSpec, BindingPlan
    from endpoint.components import BaseComponent
    from endpoint.engine import (
        Runtime,
        Call,
    )
    from endpoint.messages import Request
    from .base import BaseOperation
    from .plan import RequestPlan


__all__ = (
    "page_calls",
    "page_items",
    "NextPage",
)


type NextPage = Callable[
    [Any, Mapping[str, Any]],
    Mapping[str, object] | str | None,
]
"""Reads what follows one page, given the arguments that fetched it."""


def page_calls(
    operation: BaseOperation[Any, ..., Any],
    component: BaseComponent,
    args:      tuple[object, ...],
    kwargs:    Mapping[str, object],
) -> Generator[tuple[RequestPlan, Runtime, Call], Any, None]:
    """Yield the call for each page, and be sent the page it returned.

    Raises
    ------
    `DefinitionError`
        If the operation declares no `next_page`.
    `PaginationError`
        If `next_page` fails or returns something else, a page names
        one already visited, or `page_limit` is reached.
    """
    if operation.next_page is None:
        raise DefinitionError(
            f"{operation.fn.__qualname__!r} declares no next_page=, so it has "
            f"no pages to walk",
        )
    binding = operation.plan_for(component).binding
    sent    = keep_iterators(
        binding, binding.arguments(args, kwargs, component.bound),
    )
    unread  = open_generators(binding.headers, sent)
    options = sent.get(binding.options or "")
    plan, runtime, first = operation.prepare(component, (), sent)
    used    = used_headers(first, unread)

    header = runtime.idempotency_header
    # A key covers the first page, so a spent one is not sent again.
    for spec, value in unread:
        if (header is not None and spec.wire.lower() == header.lower()
                and getgeneratorstate(value) == GEN_CLOSED):
            sent[spec.name] = None

    guard  = PageGuard(operation.page_limit)
    guard.start(page_token(first.request, header))
    call = replace(first, reached=[])
    page = yield plan, runtime, call
    while page is not None:
        following = read_next(operation, page, sent)
        if following is None or following == "":
            return
        if isinstance(following, str):
            call = linked_call(operation, call, first, following, header)
        else:
            sent = {**sent, **following}
            call = operation.prepare(component, (), sent)[2]
            # Either page's options may set the header themselves.
            given = (options, sent.get(binding.options or ""))
            call  = restore_headers(call, used, sent, given)
            call  = renew_key(call, first, header)
        guard.admit(page_token(call.request, header))
        call = replace(call, reached=[])
        page = yield plan, runtime, call


def keep_iterators(
    binding: BindingPlan,
    given:   Mapping[str, object],
) -> dict[str, object]:
    """Return a walk's arguments, those read once made fit for every page.

    A query argument that reads once is made a list. A header's encoder is
    handed a generator itself, so one it reads to the end for the first page
    has nothing left for the next, which `open_generators` can then tell.
    """
    sent = dict(given)
    for spec in binding.query:
        value = sent[spec.name]
        # An encoder may call methods of a collection's own.
        if spec.marker.encoder is None or isinstance(value, Iterator):
            sent[spec.name] = read_iterators(value)
    for spec in binding.headers:
        if spec.marker.encoder is not None:
            sent[spec.name] = tracked(sent[spec.name])
    return sent


def linked_call(
    operation:  BaseOperation[Any, ..., Any],
    call:       Call,
    first:      Call,
    link:       str,
    key_header: str | None,
) -> Call:
    """Return the call for a next page `call`'s response linked to.

    The link is relative to the URL that answered, which a redirect may have
    changed.

    Raises
    ------
    `PaginationError`
        If the link is not a URL.
    """
    assert call.reached
    try:
        target = urljoin(call.reached[0], link)
        return url_call(first, target, key_header)
    except ValueError:
        raise PaginationError(
            f"{operation.fn.__qualname__!r} was given a next page "
            f"that is not a URL",
        ) from None


def read_next(
    operation: BaseOperation[Any, ..., Any],
    page:      Any,
    sent:      Mapping[str, Any],
) -> Mapping[str, object] | str | None:
    """Return what `next_page` reads from one page.

    Raises
    ------
    `PaginationError`
        If it raises, or returns anything but a mapping, text or
        `None`. An Endpoint exception it raises is left as it is.
    """
    assert operation.next_page is not None
    try:
        following: object = operation.next_page(page, sent)
    except EndpointError:
        raise
    except Exception as exc:
        raise PaginationError(
            f"{operation.fn.__qualname__!r} could not read its next page: "
            f"{type(exc).__name__}",
        ) from exc
    if following is None or isinstance(following, (str, Mapping)):
        return following
    raise PaginationError(
        f"{operation.fn.__qualname__!r} has a next_page returning "
        f"{type(following).__name__}; return a mapping, a URL or None",
    )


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
