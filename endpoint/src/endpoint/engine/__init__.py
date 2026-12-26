"""Holds the engine that carries one call from request to response.

The engine is a generator yielding steps: thunks that send a request,
wait, or touch the cache. `run_sync` calls each one and `run_async` also
awaits what it returns, so retries, redirects, deadlines and caching are
written once and behave the same in both modes.

A call contains attempts, and an attempt contains hops. The deadline
covers the call, a retry repeats an attempt, and credentials are applied
afresh at every hop.
"""
from .observers import (
    ResponseObserver,
    AttemptObserver,
    RequestObserver,
    BeforeSend,
)
from .call_context import CallContext
from .attempt_event import AttemptEvent
from .reply import Reply
from .call import (
    accepts_any_2xx,
    Call,
)
from .runtime import Runtime
from .renewal import Renewal
from .bodies import to_builtins
from .failures import status_failure
from .responses import (
    check_response,
    plain_model,
    decode_result,
    decode_body,
    is_stream,
)
from .requests import (
    direct_call,
    follow_call,
    build_call,
)
from .drivers import (
    run_async,
    run_sync,
)


__all__ = (
    "check_response",
    "plain_model",
    "ResponseObserver",
    "AttemptObserver",
    "RequestObserver",
    "accepts_any_2xx",
    "status_failure",
    "decode_result",
    "decode_body",
    "direct_call",
    "follow_call",
    "to_builtins",
    "build_call",
    "AttemptEvent",
    "CallContext",
    "BeforeSend",
    "is_stream",
    "run_async",
    "run_sync",
    "Renewal",
    "Runtime",
    "Reply",
    "Call",
)
