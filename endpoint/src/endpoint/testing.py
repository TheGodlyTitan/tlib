"""Holds the transports and assertions an SDK tests against.

A mock transport answers from fixtures and records every request it was
given, so a test can assert what the framework built without a network
call, a key, or a running server.

`from_manifest` reads the operation index a reference API ships and
builds a transport serving all of it at once. ``examples/minecraft``
carries one such manifest.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, urlsplit
import json

from .errors import ConfigurationError
from .response import Response

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from pathlib import Path as FilePath
    from typing import Any

    from .request import Request


__all__ = (
    "AsyncMockTransport",
    "MockTransport",
    "from_manifest",
    "MockRouter",
    "RecordedCall",
    "Route",
)


@dataclass(frozen=True, slots=True)
class RecordedCall:
    """One request a mock transport was asked to send.

    Attributes
    ----------
    query : `tuple[tuple[str, str], ...]`
        Every query pair the request carried, those inside `url` first
        and those from `Request.params` after. Order is preserved within
        each, so a test can assert a repeated key survived.
    """

    method:  str
    url:     str
    path:    str
    query:   tuple[tuple[str, str], ...]
    headers: Mapping[str, str]
    content: bytes | None

    @property
    def query_map(self) -> dict[str, list[str]]:
        """Return the query pairs grouped by key."""
        grouped: dict[str, list[str]] = {}
        for key, value in self.query:
            grouped.setdefault(key, []).append(value)
        return grouped

    def json(self) -> Any:
        """Return the request body parsed as JSON, or `None` if absent."""
        if not self.content:
            return None
        return json.loads(self.content)

    def __str__(self) -> str:
        return f"{self.method} {self.path}"


@dataclass(frozen=True, slots=True)
class Route:
    """One canned answer, matched by method and exact path.

    Attributes
    ----------
    path : `str`
        The concrete path this route answers, with no placeholders. A
        mock transport matches the literal path a request resolved to,
        which is what makes it able to prove the path was built right.
    """

    method:  str
    path:    str
    status:  int                  = 200
    content: bytes               = b""
    headers: Mapping[str, str]   = field(default_factory=dict)

    @property
    def key(self) -> tuple[str, str]:
        """Return the lookup key this route is stored under."""
        return (self.method.upper(), self.path)

    @classmethod
    def json(
        cls,
        method: str,
        path:   str,
        body:   Any,
        status: int = 200,
    ) -> Route:
        """Return a route answering with `body` serialised as JSON."""
        return cls(
            method  = method,
            path    = path,
            status  = status,
            content = json.dumps(body).encode("utf-8"),
            headers = {"content-type": "application/json"},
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
        The canned answers, keyed internally by method and exact path.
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
        self.calls: list[RecordedCall] = []

    # ── Routing ──────────────────────────────────────────────────────────────

    def add(self, route: Route) -> None:
        """Register one route, replacing any with the same method and path."""
        self.routes[route.key] = route

    def record(self, request: Request) -> RecordedCall:
        """Append `request` to `calls` and return the recorded form.

        Query pairs already inside the URL are recorded alongside the
        ones in `Request.params`, so a test asserts a query the same way
        whether an operation built it or a followed URL carried it.
        """
        split  = urlsplit(request.url)
        inline = tuple(parse_qsl(split.query, keep_blank_values=True))

        call = RecordedCall(
            method  = request.method,
            url     = request.url,
            path    = split.path,
            query   = (*inline, *request.params),
            headers = dict(request.headers),
            content = request.content,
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
        call  = self.record(request)
        route = self.routes.get((request.method.upper(), call.path))

        if route is None:
            if self.fallback is not None:
                return self.fallback(request)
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


class MockTransport(MockRouter):
    """Answers a blocking client's requests from routes.

    Satisfies `SyncTransport`, so a `Client` accepts it with no other
    change.

    Examples
    --------
    .. code-block:: python

        transport = MockTransport([
            Route.json("GET", "/v1/servers/srv_001", {"id": "srv_001"}),
        ])
        client = Minecraft(transport=transport)
        client.servers.retrieve("srv_001")
        assert transport.last.path == "/v1/servers/srv_001"
    """

    def send(self, request: Request) -> Response:
        """Return the canned response for `request`."""
        return self.resolve(request)

    def close(self) -> None:
        """Do nothing; a mock transport holds no connections."""


class AsyncMockTransport(MockRouter):
    """Answers an async client's requests from routes.

    Satisfies `AsyncTransport`. A sibling of `MockTransport` rather than
    a subclass: one awaits and the other does not, so neither can stand
    in for the other.

    Examples
    --------
    .. code-block:: python

        transport = AsyncMockTransport([
            Route.json("GET", "/v1/servers/srv_001", {"id": "srv_001"}),
        ])
        async with Minecraft(transport=transport) as client:
            await client.servers.retrieve("srv_001")
    """

    async def send(self, request: Request) -> Response:
        """Return the canned response for `request`."""
        return self.resolve(request)

    async def close(self) -> None:
        """Do nothing; a mock transport holds no connections."""


def from_manifest(
    manifest:     FilePath,
    base_path:    str             = "",
    is_async:     bool            = False,
    fixture_root: FilePath | None = None,
) -> MockRouter:
    """Return a transport serving every operation a manifest indexes.

    The manifest is the machine-readable operation index a reference API
    ships: each entry names a method, a concrete example path and the
    fixture holding its response.

    Parameters
    ----------
    manifest
        Path to the ``manifest.json`` file.
    base_path
        Prefix to prepend to every manifest path, where the API's paths
        are relative to a versioned host such as ``/v1``.
    is_async
        Whether to build an `AsyncMockTransport` instead.
    fixture_root
        Directory the manifest's fixture paths resolve against. `None`
        uses the manifest's own directory, which is right only where the
        manifest records fixtures relative to itself.

    Notes
    -----
    An entry whose fixture is `null` becomes an empty-bodied response,
    which is how a 204 operation is indexed.
    """
    root = fixture_root if fixture_root is not None else manifest.parent
    data = json.loads(manifest.read_text(encoding="utf-8"))

    routes: list[Route] = []
    for entry in data.get("operations", []):
        response = entry.get("response") or {}
        fixture  = response.get("fixture")
        example  = entry["example_path"]
        path     = f"{base_path}{example}"

        # The success status sits beside `response`, not inside it; a
        # manifest that nests it there is read too.
        declared = entry.get("status", response.get("status", 200))
        status   = int(declared)

        if fixture is None:
            content = b""
            headers: dict[str, str] = {}
        else:
            content = (root / fixture).read_bytes()
            headers = {"content-type": media_type_of(fixture)}

        routes.append(Route(
            method  = entry["method"],
            path    = path,
            status  = status,
            content = content,
            headers = headers,
        ))

    if is_async:
        return AsyncMockTransport(routes)
    return MockTransport(routes)


def media_type_of(fixture: str) -> str:
    """Return the media type one fixture filename implies."""
    suffixes = {
        ".json": "application/json",
        ".zip":  "application/zip",
        ".png":  "image/png",
    }
    for suffix, media in suffixes.items():
        if fixture.endswith(suffix):
            return media
    return "application/octet-stream"
