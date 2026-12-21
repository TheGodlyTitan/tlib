"""Holds the httpbin client, one operation per HTTP behaviour."""
from __future__ import annotations
from typing import Annotated, Any

from endpoint import (
    async_operation,
    RequestOptions,
    StdlibAdapter,
    AsyncClient,
    AsyncStream,
    FORM_MEDIA,
    OpMethod,
    Response,
    Header,
    Result,
    Query,
    Body,
    AsyncNamespace,
    namespace,
)

from .models import Authenticated, Echo


__all__ = (
    "AsyncInspection",
    "AsyncBehaviour",
    "AsyncHTTPBin",
    "AsyncBodies",
)


class AsyncInspection(AsyncNamespace[Echo]):
    """Requests echoed back."""

    @async_operation(OpMethod.GET, "/get")
    async def get(
        self,
        tags:    Annotated[list[str] | None, Query("tag")]       = None,
        text:    Annotated[str | None, Query()]                  = None,
        x_trace: Annotated[str | None, Header()]                 = None,
    ) -> Echo: ...

    @async_operation(OpMethod.POST, "/post")
    async def post(self, body: dict[str, Any]) -> Echo: ...

    @async_operation(OpMethod.PUT, "/put")
    async def put(self, body: dict[str, Any]) -> Echo: ...

    @async_operation(OpMethod.PATCH, "/patch")
    async def patch(self, body: dict[str, Any]) -> Echo: ...

    @async_operation(OpMethod.DELETE, "/delete")
    async def delete(self) -> Echo: ...

    @async_operation(OpMethod.HEAD, "/get")
    async def head(self) -> Response: ...

    @async_operation(OpMethod.POST, "/post")
    async def form(
        self,
        body: Annotated[dict[str, Any], Body(media_type=FORM_MEDIA)],
    ) -> Echo: ...

    @async_operation(OpMethod.POST, "/post")
    async def upload(
        self,
        body: Annotated[dict[str, Any], Body(media_type="multipart/form-data")],
    ) -> Echo: ...


class AsyncBodies(AsyncNamespace[Response]):
    """Responses in every shape a body takes."""

    @async_operation(OpMethod.GET, "/bytes/{size}")
    async def binary(self, size: int) -> bytes: ...

    @async_operation(OpMethod.GET, "/bytes/{size}")
    async def stream(self, size: int) -> AsyncStream: ...

    @async_operation(OpMethod.GET, "/gzip")
    async def gzip(self) -> Result[dict[str, Any]]: ...

    @async_operation(OpMethod.GET, "/xml")
    async def xml(self) -> dict[str, Any]: ...

    @async_operation(OpMethod.GET, "/robots.txt")
    async def text(self) -> str: ...


class AsyncBehaviour(AsyncNamespace[Response]):
    """Statuses, redirects, delays and challenges."""

    @async_operation(OpMethod.GET, "/status/{code}")
    async def status(self, code: int) -> Response: ...

    @async_operation(OpMethod.GET, "/redirect/{times}")
    async def redirect(self, times: int) -> Echo: ...

    @async_operation(OpMethod.GET, "/delay/{seconds}")
    async def delay(
        self,
        seconds: float,
        options: RequestOptions | None = None,
    ) -> Echo: ...

    @async_operation(OpMethod.GET, "/basic-auth/{user}/{password}")
    async def basic_auth(self, user: str, password: str) -> Authenticated: ...

    @async_operation(OpMethod.GET, "/bearer")
    async def bearer(self) -> Authenticated: ...


class AsyncHTTPBin(AsyncClient):
    """An httpbin server. Pass `host` to use a local one."""

    HOST          = "https://httpbin.org"
    ADAPTER       = StdlibAdapter
    MAX_REDIRECTS = 5

    @namespace()
    def inspect(self) -> AsyncInspection: ...

    @namespace()
    def bodies(self) -> AsyncBodies: ...

    @namespace()
    def behaviour(self) -> AsyncBehaviour: ...
