"""Holds the httpbin client, one operation per HTTP behaviour."""
from __future__ import annotations
from typing import Annotated, Any

from endpoint import (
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
    operation,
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

    @operation.get("/get")
    async def get(
        self,
        tags:    Annotated[list[str] | None, Query("tag")]       = None,
        text:    Annotated[str | None, Query()]                  = None,
        x_trace: Annotated[str | None, Header()]                 = None,
    ) -> Echo: ...

    @operation.post("/post")
    async def post(self, body: dict[str, Any]) -> Echo: ...

    @operation.put("/put")
    async def put(self, body: dict[str, Any]) -> Echo: ...

    @operation.patch("/patch")
    async def patch(self, body: dict[str, Any]) -> Echo: ...

    @operation.delete("/delete")
    async def delete(self) -> Echo: ...

    @operation(OpMethod.HEAD, "/get")
    async def head(self) -> Response: ...

    @operation.post("/post")
    async def form(
        self,
        body: Annotated[dict[str, Any], Body(media_type=FORM_MEDIA)],
    ) -> Echo: ...

    @operation.post("/post")
    async def upload(
        self,
        body: Annotated[dict[str, Any], Body(media_type="multipart/form-data")],
    ) -> Echo: ...


class AsyncBodies(AsyncNamespace[Any]):
    """Responses in every shape a body takes."""

    @operation.get("/bytes/{size}")
    async def binary(self, size: int) -> bytes: ...

    @operation.get("/bytes/{size}")
    async def stream(self, size: int) -> AsyncStream: ...

    @operation.get("/gzip")
    async def gzip(self) -> Result[dict[str, Any]]: ...

    @operation.get("/xml")
    async def xml(self) -> dict[str, Any]: ...

    @operation.get("/robots.txt")
    async def text(self) -> str: ...


class AsyncBehaviour(AsyncNamespace[Any]):
    """Statuses, redirects, delays and challenges."""

    @operation.get("/status/{code}")
    async def status(self, code: int) -> Response: ...

    @operation.get("/redirect/{times}")
    async def redirect(self, times: int) -> Echo: ...

    @operation.get("/delay/{seconds}")
    async def delay(
        self,
        seconds: float,
        options: RequestOptions | None = None,
    ) -> Echo: ...

    @operation.get("/basic-auth/{user}/{password}")
    async def basic_auth(self, user: str, password: str) -> Authenticated: ...

    @operation.get("/bearer")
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
