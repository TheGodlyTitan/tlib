# Generated from aio.py by endpoint.twin. Edit that file instead.
"""Holds the httpbin client, one operation per HTTP behaviour."""
from __future__ import annotations
from typing import Annotated, Any

from endpoint import (
    RequestOptions,
    StdlibAdapter,
    Client,
    Stream,
    FORM_MEDIA,
    HTTPMethod,
    Response,
    Header,
    Result,
    Query,
    Body,
    Resource,
    mount,
    operation,
)

from .models import Authenticated, Echo


__all__ = (
    "Inspection",
    "Behaviour",
    "HTTPBin",
    "Bodies",
)


class Inspection(Resource[Echo]):
    """Requests echoed back."""

    @operation.get("/get")
    def get(
        self,
        tags:    Annotated[list[str] | None, Query("tag")]       = None,
        text:    Annotated[str | None, Query()]                  = None,
        x_trace: Annotated[str | None, Header()]                 = None,
    ) -> Echo: ...

    @operation.post("/post")
    def post(self, body: dict[str, Any]) -> Echo: ...

    @operation.put("/put")
    def put(self, body: dict[str, Any]) -> Echo: ...

    @operation.patch("/patch")
    def patch(self, body: dict[str, Any]) -> Echo: ...

    @operation.delete("/delete")
    def delete(self) -> Echo: ...

    @operation(HTTPMethod.HEAD, "/get")
    def head(self) -> Response: ...

    @operation.post("/post")
    def form(
        self,
        body: Annotated[dict[str, Any], Body(media_type=FORM_MEDIA)],
    ) -> Echo: ...

    @operation.post("/post")
    def upload(
        self,
        body: Annotated[dict[str, Any], Body(media_type="multipart/form-data")],
    ) -> Echo: ...


class Bodies(Resource[Any]):
    """Responses in every shape a body takes."""

    @operation.get("/bytes/{size}")
    def binary(self, size: int) -> bytes: ...

    @operation.get("/bytes/{size}")
    def stream(self, size: int) -> Stream: ...

    @operation.get("/gzip")
    def gzip(self) -> Result[dict[str, Any]]: ...

    @operation.get("/xml")
    def xml(self) -> dict[str, Any]: ...

    @operation.get("/robots.txt")
    def text(self) -> str: ...


class Behaviour(Resource[Any]):
    """Statuses, redirects, delays and challenges."""

    @operation.get("/status/{code}")
    def status(self, code: int) -> Response: ...

    @operation.get("/redirect/{times}")
    def redirect(self, times: int) -> Echo: ...

    @operation.get("/delay/{seconds}")
    def delay(
        self,
        seconds: float,
        options: RequestOptions | None = None,
    ) -> Echo: ...

    @operation.get("/basic-auth/{user}/{password}")
    def basic_auth(self, user: str, password: str) -> Authenticated: ...

    @operation.get("/bearer")
    def bearer(self) -> Authenticated: ...


class HTTPBin(Client):
    """An httpbin server. Pass `host` to use a local one."""

    HOST          = "https://httpbin.org"
    ADAPTER       = StdlibAdapter
    MAX_REDIRECTS = 5

    @mount()
    def inspect(self) -> Inspection: ...

    @mount()
    def bodies(self) -> Bodies: ...

    @mount()
    def behaviour(self) -> Behaviour: ...
