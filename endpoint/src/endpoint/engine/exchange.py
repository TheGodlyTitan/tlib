from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import replace
from functools import partial
import time

from endpoint.messages import OpMethod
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
    from endpoint.messages import Request
    from .steps import Steps
    from .reply import Reply
    from .call import Call
    from .runtime import Runtime


__all__ = (
    "BODY_HEADERS",
    "exchange",
)


BODY_HEADERS: frozenset[str] = frozenset({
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
    replace the stored ones, except those in `BODY_HEADERS`. A store that
    raises is logged and treated as empty. Time spent in it counts towards
    the deadline.

    Notes
    -----
    A response is stored, or a stored body used, only where the request it
    answers is the one the key was made from. After a redirect or renewed
    credentials it is not, and a 304 then has the request made again
    without the validator.

    A response that is not `cacheable` depends on a credential the key
    leaves out. It is never stored, and a 304 like that may mean another
    user's body, so the request is made again without the validator.
    """
    request = call.request
    cache   = runtime.cache
    names   = {name.lower() for name in request.headers}
    started = time.monotonic()

    if (cache is None or call.is_stream or request.method != OpMethod.GET
            or request.files is not None or "if-none-match" in names):
        return (yield from open_attempts(runtime, call, sleep, started))

    # Keyed as signed: two users may hold the same ETag for different bodies.
    signed = request
    if call.signed and runtime.auth is not None:
        signed = runtime.auth.apply(request)
    key   = request_key(signed)
    saved = None
    # Filled with the request as it was last sent.
    sent: list[Request] = []
    call  = replace(call, sent=sent)
    try:
        saved = read_entry((yield partial(cache.get, key)))
    except Exception as exc:
        LOG.warning("the cache could not be read: %s", type(exc).__name__)
    if saved is not None:
        validated = request.with_headers({"If-None-Match": saved.etag or ""})
        call      = replace(call, request=validated)

    reply = yield from open_attempts(runtime, call, sleep, started)
    head  = head_of(reply)

    if saved is not None and head.status_code == 304:
        if not (head.cacheable
                and answers_key(runtime, call, request, key, sent[0])):
            fresh = replace(call, request=request)
            return (yield from open_attempts(runtime, fresh, sleep, started))
        updated = {
            name: value for name, value in head.headers.items()
            if name not in BODY_HEADERS
        }
        return replace(
            saved,
            headers = {**saved.headers, **updated},
            request = head.request,
            elapsed = head.elapsed,
        )
    if (head.status_code == 200 and head.etag and head.cacheable
            and answers_key(runtime, call, request, key, sent[0])):
        try:
            yield partial(cache.set, key, write_entry(head))
        except Exception as exc:
            LOG.warning("the cache could not be written: %s", type(exc).__name__)
    return reply


def answers_key(
    runtime: Runtime,
    call:    Call,
    request: Request,
    key:     str,
    sent:    Request,
) -> bool:
    """Return whether `sent` is the request `key` was made from.

    A redirect leads to another resource, and renewed credentials may be
    another caller's. The validator `call` adds to `request` does not count.
    """
    # Not `merge_headers`, which would also join other names differing in case.
    headers = {
        name: value for name, value in sent.headers.items()
        if name.lower() != "if-none-match"
    }
    if request_key(replace(sent, headers=headers)) == key:
        return True
    if call.request is request or not call.signed or runtime.auth is None:
        return False
    # A signature may cover the validator, so both requests are signed again.
    return (
        request_key(runtime.auth.apply(call.request)) == request_key(sent)
        and request_key(runtime.auth.apply(request)) == key
    )
