from __future__ import annotations
from typing import TYPE_CHECKING, overload
from contextlib import AsyncExitStack, asynccontextmanager
import re

from endpoint.errors import ConfigurationError, TransportError
from endpoint.messages import JSON_MEDIA
from endpoint.transports import AsyncHTTPXTransport
# The real package would export these from `endpoint.transports`.
from endpoint.transports.log_filter import hide_queries
from endpoint.transports.httpx_messages import (
    translate_errors,
    send_kwargs,
    build_head,
    check_open,
)
from endpoint.engine import status_failure, direct_call

from .socket import Socket

if TYPE_CHECKING:
    from contextlib import AbstractAsyncContextManager
    from collections.abc import AsyncIterator, Mapping, Sequence
    from typing import Any
    from endpoint.clients import AsyncClient


__all__ = (
    "MAX_MESSAGE",
    "connect",
)


MAX_MESSAGE = 1024 * 1024
"""Bytes one message may hold before the socket is closed with code 1009."""


@overload
def connect[T](
    client:       AsyncClient,
    path:         str,
    message:      type[T],
    path_params:  Mapping[str, object] | None      = None,
    params:       Mapping[str, object] | None      = None,
    headers:      Mapping[str, str | None] | None  = None,
    subprotocols: Sequence[str]                    = (),
    max_message:  int                              = MAX_MESSAGE,
) -> AbstractAsyncContextManager[Socket[T]]: ...
@overload
def connect(
    client:       AsyncClient,
    path:         str,
    message:      Any,
    path_params:  Mapping[str, object] | None      = None,
    params:       Mapping[str, object] | None      = None,
    headers:      Mapping[str, str | None] | None  = None,
    subprotocols: Sequence[str]                    = (),
    max_message:  int                              = MAX_MESSAGE,
) -> AbstractAsyncContextManager[Socket[Any]]: ...
@asynccontextmanager
async def connect(
    client:       AsyncClient,
    path:         str,
    message:      Any,
    path_params:  Mapping[str, object] | None      = None,
    params:       Mapping[str, object] | None      = None,
    headers:      Mapping[str, str | None] | None  = None,
    subprotocols: Sequence[str]                    = (),
    max_message:  int                              = MAX_MESSAGE,
) -> AsyncIterator[Socket[Any]]:
    """Open a socket on a client's host and close it with the block.

    The handshake is a request like any other: it carries the client's
    headers and query parameters, is shown to `on_request`, and is signed
    only on the client's own origin.

    Parameters
    ----------
    path
        Relative to the host, or a complete ``wss`` or ``https`` URL. Give
        an API whose sockets are on another host a client of its own.
    message
        What to decode each message into.
    max_message
        Bytes one message may hold.

    Raises
    ------
    `ConfigurationError`
        If ``endpoint[websockets]`` is not installed, or the client's
        transport is not an `AsyncHTTPXTransport`.
    `HTTPStatusError`
        If the server refuses the handshake. The client's `ERRORS` names
        the class.
    `TransportError`
        If the server cannot be reached.

    Examples
    --------
    .. code-block:: python

        async with connect(client, "/stream", Trade) as trades:
            await trades.send({"subscribe": "BTC"})
            async for trade in trades:
                print(trade.price)
    """
    try:
        from httpx2.websockets import HTTPXWSException, WebSocketUpgradeError
    except ImportError as exc:
        raise ConfigurationError(
            "WebSockets need: pip install 'endpoint[websockets]'",
        ) from exc

    runtime   = client.require_runtime()
    transport = runtime.transport
    if not isinstance(transport, AsyncHTTPXTransport):
        raise ConfigurationError(
            f"{type(transport).__name__} cannot open a WebSocket; use "
            f"AsyncHTTPXTransport",
        )
    check_open(transport.client)

    # HTTPX opens a socket from an http address, and so origins compare.
    path = re.sub(r"^ws(s?)://", r"http\1://", path, flags=re.IGNORECASE)
    url  = client.url_for(path, path_params or {})
    call = direct_call(
        runtime, "GET", url, message, params, headers, None, JSON_MEDIA, None,
        True,
    )
    request = call.request
    if runtime.on_request is not None:
        runtime.on_request(request)
    if call.signed and runtime.auth is not None:
        request = runtime.auth.apply(request)

    options = send_kwargs(request)
    del options["method"]
    opening = transport.client.websocket(
        **options,
        subprotocols           = list(subprotocols) or None,
        max_message_size_bytes = max_message,
        follow_redirects       = False,
    )

    async with AsyncExitStack() as stack:
        try:
            with translate_errors(request), hide_queries():
                session = await stack.enter_async_context(opening)
        except WebSocketUpgradeError as exc:
            head = build_head(exc.response, request)
            raise status_failure(runtime, head, runtime.errors) from exc
        except HTTPXWSException as exc:
            raise TransportError(f"{request} did not open a socket") from exc

        try:
            yield Socket(session, runtime.adapter, message)
        except BaseException as exc:
            failure = exc
        else:
            return
        # HTTPX's task group would wrap this in an `ExceptionGroup`, which
        # no `except` naming the real class catches.
        try:
            await stack.aclose()
        finally:
            raise failure
