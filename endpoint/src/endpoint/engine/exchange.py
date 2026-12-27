from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import replace
from functools import partial
import time

from endpoint.messages import headers_without, HTTPMethod
from endpoint.cache import request_key

from .log import LOG
from .reply import head_of
from .entries import (
    write_entry,
    read_entry,
)
from .attempts import open_attempts

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any
    from endpoint.cache import AsyncCache, Cache
    from endpoint.messages import Request, Response
    from .steps import Steps
    from .reply import Reply
    from .call import Call
    from .runtime import Runtime


__all__ = (
    "STORED_BODY_HEADERS",
    "exchange",
)


STORED_BODY_HEADERS: frozenset[str] = frozenset({
    "content-encoding",
    "content-length",
    "content-type",
})
"""Headers describing the stored body, which a 304 does not replace."""


def exchange(
    runtime: Runtime,
    call:    Call,
    sleep:   Callable[[float], Any],
) -> Steps[Reply]:
    """Send one call, revalidating a cached copy where one exists.

    A cache is consulted for GET requests alone, and never answers by
    itself: the stored validator is sent, and the stored body is used
    only when the API replies 304. A caller sending its own
    ``If-None-Match`` bypasses the cache and sees the 304. A 304's headers
    replace the stored ones, except those in `STORED_BODY_HEADERS`. A store
    that raises is logged and treated as empty. Time spent in it counts
    towards the deadline.

    Notes
    -----
    A response is stored, or a stored body used, only where the request it
    answers is the one the key was made from. After a redirect or renewed
    credentials, or where a signature covers the validator, it is not, and a
    304 then has the request made again without the validator.

    A response that is not `cacheable` depends on a credential the key
    leaves out. It is never stored, and a 304 like that may mean another
    user's body, so the request is made again without the validator.
    """
    request = call.request
    cache   = runtime.cache
    started = time.monotonic()

    if cache is None or not may_use_cache(call):
        return (yield from open_attempts(runtime, call, sleep, started))

    key   = cache_key(runtime, call)
    saved = yield from load_entry(cache, key)
    # Filled with the request as it was last sent.
    sent: list[Request] = []
    call  = prepare_call(call, saved, sent)

    reply = yield from open_attempts(runtime, call, sleep, started)
    head  = head_of(reply)

    if saved is not None and head.status_code == 304:
        if head.cacheable and answers_key(key, sent[0]):
            return merge_revalidated(saved, head)
        fresh = replace(call, request=request)
        return (yield from open_attempts(runtime, fresh, sleep, started))
    if is_storable(head, key, sent[0]):
        yield from store_entry(cache, key, head)
    return reply


def may_use_cache(call: Call) -> bool:
    """Return whether a cache may be consulted for `call`."""
    request = call.request
    names   = {name.lower() for name in request.headers}
    return (
        not call.is_stream
        and request.method == HTTPMethod.GET
        and request.files is None
        and request.is_replayable
        and "if-none-match" not in names
    )


def cache_key(runtime: Runtime, call: Call) -> str:
    """Return the key `call` is cached under, its credentials included."""
    request = call.request
    # Keyed as signed: two users may hold the same ETag for different bodies.
    if call.signed and runtime.auth is not None:
        request = runtime.auth.apply(request)
    return request_key(request)


def load_entry(cache: Cache | AsyncCache, key: str) -> Steps[Response | None]:
    """Return the response stored under `key`, or `None`.

    A store that raises is logged and reads as empty.
    """
    try:
        return read_entry((yield partial(cache.get, key)))
    except Exception as exc:
        LOG.warning("the cache could not be read: %s", type(exc).__name__)
        return None


def prepare_call(
    call:  Call,
    saved: Response | None,
    sent:  list[Request],
) -> Call:
    """Return `call` recording into `sent`, revalidating `saved` if given."""
    request = call.request
    if saved is not None:
        request = request.with_headers({"If-None-Match": saved.etag or ""})
    return replace(call, request=request, sent=sent)


def merge_revalidated(saved: Response, head: Response) -> Response:
    """Return `saved` brought up to date by `head`, the 304 confirming it."""
    updated = {
        name: value for name, value in head.headers.items()
        if name not in STORED_BODY_HEADERS
    }
    return replace(
        saved,
        headers = {**saved.headers, **updated},
        request = head.request,
        elapsed = head.elapsed,
    )


def is_storable(head: Response, key: str, sent: Request) -> bool:
    """Return whether `head`, the answer to `sent`, may be stored as `key`."""
    return (
        head.status_code == 200
        and bool(head.etag)
        and head.cacheable
        and answers_key(key, sent)
    )


def store_entry(
    cache:    Cache | AsyncCache,
    key:      str,
    response: Response,
) -> Steps[None]:
    """Store `response` under `key`, logging a store that raises."""
    try:
        yield partial(cache.set, key, write_entry(response))
    except Exception as exc:
        LOG.warning("the cache could not be written: %s", type(exc).__name__)


def answers_key(key: str, sent: Request) -> bool:
    """Return whether `sent` is the request `key` was made from.

    A redirect leads to another resource, and other credentials may be
    another caller's. A validator added to `sent` does not count.
    """
    # Not `merge_headers`, which would also join other names differing in case.
    headers = headers_without(sent, "If-None-Match")
    # Signing again would prove nothing: an auth may pick another key.
    return request_key(replace(sent, headers=headers)) == key
