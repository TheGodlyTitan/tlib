from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint.messages import Stream

from .log_filter import (
    hide_queries,
    watch_log,
)
from .client_options import read_client_options
from .httpx_errors import translate_errors
from .httpx_messages import (
    build_response,
    choose_auth,
    build_call,
    build_head,
    check_open,
)

if TYPE_CHECKING:
    from .client_options import ClientTimeout
    from collections.abc import Iterator
    from types import TracebackType
    from typing import Any
    import httpx2
    from endpoint.messages import (
        Response,
        Request,
    )


__all__ = (
    "HTTPXTransport",
)


class HTTPXTransport:
    """Sends requests through a blocking ``httpx2.Client``.

    Parameters
    ----------
    client
        An externally managed client to use instead of a new one. The
        transport does not close a client it was given, since whoever
        created it owns its lifetime.

    timeout
        Seconds a new client waits. `None` is 30, and infinity no limit. An
        ``httpx2.Timeout``, or its four numbers, is passed on as it is.
    options
        Passed to the new client. ``cookies``, ``auth``, ``params`` and
        credential ``headers`` go to the client's own origin and a
        component's `HOST`, whatever domain a cookie names, and not where a
        redirect, a link or a complete URL leads off them. No cookie a
        server sets is kept: pass a `client` to keep them. A response can
        still expire one given with a domain.

    Raises
    ------
    `ConfigurationError`
        If `client` is not an ``httpx2.Client``, or comes with a
        timeout or options, which belong to the client itself. If `timeout`
        is a number that is zero, negative or NaN. Also when a
        request is sent after a lent client was closed.
    """

    def __init__(
        self,
        client:  httpx2.Client | None = None,
        timeout: ClientTimeout        = None,
        **options: Any,
    ) -> None:
        import httpx2

        made = read_client_options(client, httpx2.Client, timeout, options)
        watch_log()
        self.owns_client = client is None
        self.client      = client or httpx2.Client(**made)

    def send(self, request: Request) -> Response:
        """Return the response to `request`."""
        check_open(self.client)
        with translate_errors(request), hide_queries(request):
            raw = self.client.send(
                build_call(self.client, request, self.owns_client),
                auth             = choose_auth(request, self.owns_client),
                stream           = request.expires is not None,
                follow_redirects = False,
            )
            if request.expires is not None:
                from .limited_body import read_limited

                read_limited(raw, request)
        return build_response(raw, request)

    def stream(self, request: Request) -> Stream:
        """Return the response to `request` with its body unread."""
        check_open(self.client)
        with translate_errors(request), hide_queries(request):
            built = build_call(self.client, request, self.owns_client)
            raw   = self.client.send(
                built,
                auth             = choose_auth(request, self.owns_client),
                stream           = True,
                follow_redirects = False,
            )

        def chunks() -> Iterator[bytes]:
            with translate_errors(request):
                yield from raw.iter_bytes()

        return Stream(build_head(raw, request), chunks(), raw.close)

    def close(self) -> None:
        """Close the client, unless it was supplied from outside."""
        if self.owns_client:
            self.client.close()

    def __enter__(self) -> HTTPXTransport:
        return self

    def __exit__(
        self,
        exc_type:  type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()
