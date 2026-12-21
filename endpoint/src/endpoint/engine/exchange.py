from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import replace
from functools import partial

from endpoint.messages import OpMethod
from endpoint.cache import request_key

from .reply import head_of
from .entries import (
    write_entry,
    read_entry,
)
from .attempts import open_attempts

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any
    from .steps import Steps
    from .reply import Reply
    from .call import Call
    from .runtime import Runtime


__all__ = (
    "exchange",
)


def exchange(
    runtime: Runtime,
    call:    Call,
    sleep:   Callable[[float], Any],
) -> Steps[Reply]:
    """Send one call, revalidating a cached copy where one exists.

    A cache is consulted for GET requests alone, and never answers by
    itself: the stored validator is sent, and the stored body is used
    only when the API replies 304. A caller sending its own
    ``If-None-Match`` bypasses the cache and sees the 304.
    """
    request = call.request
    cache   = runtime.cache
    names   = {name.lower() for name in request.headers}

    if (cache is None or call.is_stream or request.method != OpMethod.GET
            or "if-none-match" in names):
        return (yield from open_attempts(runtime, call, sleep))

    # Keyed as signed: two users may hold the same ETag for different bodies.
    signed = request
    if call.signed and runtime.auth is not None:
        signed = runtime.auth.apply(request)
    key   = request_key(signed)
    saved = read_entry((yield partial(cache.get, key)))
    if saved is not None:
        validated = request.with_headers({"If-None-Match": saved.etag or ""})
        call      = replace(call, request=validated)

    reply = yield from open_attempts(runtime, call, sleep)
    head  = head_of(reply)

    if saved is not None and head.status_code == 304:
        return replace(
            saved,
            headers = {**saved.headers, **head.headers},
            request = head.request,
            elapsed = head.elapsed,
        )
    if head.status_code == 200 and head.etag:
        yield partial(cache.set, key, write_entry(head))
    return reply
