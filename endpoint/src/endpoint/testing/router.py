from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import replace
from urllib.parse import parse_qsl, urlsplit
import re

from endpoint.errors import ConfigurationError, RequestValidationError
from endpoint.transports import read_upload
from endpoint.messages import (
    hide_credentials,
    is_complete,
    Response,
)

from .recorded_call import RecordedCall
from .sendable import check_sendable
from .sent_headers import SentHeaders

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from typing import Any
    from urllib.parse import SplitResult
    from endpoint.messages import (
        AsyncStream,
        Request,
        Stream,
    )
    from .route import Route


__all__ = (
    "MockRouter",
)


class MockRouter:
    """Routes requests to canned answers and records each one.

    Holds everything the two mock transports share. It declares no
    `send`, so neither transport protocol is satisfied by this class
    alone -- which is what keeps the blocking and awaited subclasses
    from being substitutable for one another.

    Parameters
    ----------
    routes
        The canned answers, keyed internally by method, host where the
        route names one, and exact path.
    fallback
        Called with a request no route matches, to build a response for
        it. `None` raises instead, which is usually what a test wants:
        an unmatched request means the framework built a path nobody
        expected.
    """

    def __init__(
        self,
        routes:   Sequence[Route]                      = (),
        fallback: Callable[[Request], Response] | None = None,
    ) -> None:
        self.routes: dict[tuple[str, str], Route] = {
            route.key: route for route in routes
        }
        self.fallback = fallback
        self.calls:   list[RecordedCall]                = []
        self.streams: list[Stream | AsyncStream]        = []
        self.queues:  dict[tuple[str, str], list[Any]]  = {}

    # ── Routing ──────────────────────────────────────────────────────────────

    def add(self, route: Route) -> None:
        """Register one route, replacing any with the same method and path."""
        self.routes[route.key] = route

    def script(self, *answers: Route | Exception) -> None:
        """Queue answers to give in turn, before the plain route.

        Each `Route` answers one request to its own method and path. An
        exception is raised in place of an answer, for the method and
        path of the route after it, which is how a dropped connection
        followed by a recovery is written.

        Raises
        ------
        `ConfigurationError`
            If no route follows an exception to say what it applies to.
        """
        pending: list[Exception] = []
        for answer in answers:
            if isinstance(answer, Exception):
                pending.append(answer)
                continue
            queue = self.queues.setdefault(answer.key, [])
            queue.extend((*pending, answer))
            pending = []
        if pending:
            raise ConfigurationError(
                "script() ends with an exception; end it with the Route "
                "that says which request it answers",
            )

    def record(self, request: Request) -> RecordedCall:
        """Append `request` to `calls` and return the recorded form.

        Query pairs already inside the URL are recorded alongside the
        ones in `Request.params`, so a test asserts a query the same way
        whether an operation built it or a followed URL carried it.

        Raises
        ------
        `ConfigurationError`
            If the URL has no ``http`` or ``https`` scheme, which a real
            transport could not send either.
        `RequestValidationError`
            If a real transport could not write it.
        """
        if not is_complete(request.url):
            raise ConfigurationError(
                f"{hide_credentials(request.url)!r} does not start with "
                f"http:// or https://, so no transport could send it",
            )
        check_sendable(request)
        content = request.content
        if not isinstance(content, (bytes, type(None))):
            # Read to its end, as sending it would leave it.
            content = b"".join(read_upload(request))
        split  = split_url(request)
        inline = tuple(parse_qsl(split.query, keep_blank_values=True))

        call = RecordedCall(
            method  = request.method,
            url     = request.url,
            path    = split.path,
            query   = (*inline, *request.params),
            headers = SentHeaders(request.headers),
            content = content,
            files   = request.files,
            timeout = request.timeout,
        )
        self.calls.append(call)
        return call

    def resolve(self, request: Request) -> Response:
        """Return the response for `request`, recording it first.

        Raises
        ------
        `ConfigurationError`
            If no route matches and no fallback was supplied. The
            message lists the routes that exist, since an unmatched path
            usually means the framework built a different one than the
            test expected.
        """
        call   = self.record(request)
        split  = split_url(request)
        origin = f"{split.scheme}://{split.netloc}".lower()
        method = request.method.upper()
        keys   = ((method, f"{origin}{call.path}"), (method, call.path))
        # A scripted answer comes before any plain route, the host's included.
        queue = next((found for key in keys if (found := self.queues.get(key))), None)
        route: Any = queue.pop(0) if queue else next(
            (plain for key in keys if (plain := self.routes.get(key))), None,
        )
        if isinstance(route, Exception):
            raise route

        if route is None:
            if self.fallback is not None:
                built = self.fallback(request)
                # Only a plain `Response` is rebuilt: a subclass or a stand-in
                # may not take `replace`.
                if type(built) is Response and built.request is None:
                    return replace(built, request=request)
                return built
            known = "\n  ".join(
                f"{method} {path}" for method, path in sorted(self.routes)
            ) or "none"
            raise ConfigurationError(
                f"no mock route for {call}; registered routes:\n  {known}",
            )

        return Response(
            status_code = route.status,
            headers     = {k.lower(): v for k, v in route.headers.items()},
            content     = route.content,
            request     = request,
        )

    # ── Assertions ───────────────────────────────────────────────────────────

    @property
    def last(self) -> RecordedCall:
        """Return the most recent recorded call.

        Raises
        ------
        `AssertionError`
            If nothing has been sent through this transport.
        """
        # style: ignore[property-io] -- raising is this helper's contract
        if not self.calls:
            raise AssertionError("no request was sent through this transport")
        return self.calls[-1]

    def paths(self) -> list[str]:
        """Return the path of every recorded call, in order."""
        return [call.path for call in self.calls]

    def reset(self) -> None:
        """Discard every recorded call, keeping the routes."""
        self.calls.clear()


def split_url(request: Request) -> SplitResult:
    """Return the request's URL split, its user name and password left out.

    Raises
    ------
    `RequestValidationError`
        If the rest of the URL cannot be split.
    """
    # `urlsplit` refuses a "[" in a password, which HTTPX sends. Anchored, so
    # that an "@" after a "//" in the path stays.
    url = re.sub(r"\A([^/?#]*//)[^/?#]*@", r"\1", request.url)
    try:
        return urlsplit(url)
    except ValueError:
        raise RequestValidationError(
            f"{request} is not sendable: its URL is not valid",
        ) from None
