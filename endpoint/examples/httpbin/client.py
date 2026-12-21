# Generated from aio.py by endpoint.twin. Edit that file instead.
"""Holds the httpbin client, one operation per HTTP behaviour."""
from __future__ import annotations
from typing import Annotated, Any

from endpoint import (
    operation,
    RequestOptions,
    StdlibAdapter,
    Client,
    Stream,
    FORM_MEDIA,
    OpMethod,
    Response,
    Header,
    Result,
    Query,
    Body,
    Namespace,
    namespace,
)

from .models import Authenticated, Echo


__all__ = (
    "Inspection",
    "Behaviour",
    "HTTPBin",
    "Bodies",
)


class Inspection(Namespace[Echo]):
    """Requests echoed back."""

    @operation(OpMethod.GET, "/get")
    def get(
        self,
        tags:    Annotated[list[str] | None, Query("tag")]       = None,
        text:    Annotated[str | None, Query()]                  = None,
        x_trace: Annotated[str | None, Header()]                 = None,
    ) -> Echo: ...

    @operation(OpMethod.POST, "/post")
    def post(self, body: dict[str, Any]) -> Echo: ...

    @operation(OpMethod.PUT, "/put")
    def put(self, body: dict[str, Any]) -> Echo: ...

    @operation(OpMethod.PATCH, "/patch")
    def patch(self, body: dict[str, Any]) -> Echo: ...

    @operation(OpMethod.DELETE, "/delete")
    def delete(self) -> Echo: ...

    @operation(OpMethod.HEAD, "/get")
    def head(self) -> Response: ...

    @operation(OpMethod.POST, "/post")
    def form(
        self,
        body: Annotated[dict[str, Any], Body(media_type=FORM_MEDIA)],
    ) -> Echo: ...

    @operation(OpMethod.POST, "/post")
    def upload(
        self,
        body: Annotated[dict[str, Any], Body(media_type="multipart/form-data")],
    ) -> Echo: ...


class Bodies(Namespace[Response]):
    """Responses in every shape a body takes."""

    @operation(OpMethod.GET, "/bytes/{size}")
    def binary(self, size: int) -> bytes: ...

    @operation(OpMethod.GET, "/bytes/{size}")
    def stream(self, size: int) -> Stream: ...

    @operation(OpMethod.GET, "/gzip")
    def gzip(self) -> Result[dict[str, Any]]: ...

    @operation(OpMethod.GET, "/xml")
    def xml(self) -> dict[str, Any]: ...

    @operation(OpMethod.GET, "/robots.txt")
    def text(self) -> str: ...


class Behaviour(Namespace[Response]):
    """Statuses, redirects, delays and challenges."""

    @operation(OpMethod.GET, "/status/{code}")
    def status(self, code: int) -> Response: ...

    @operation(OpMethod.GET, "/redirect/{times}")
    def redirect(self, times: int) -> Echo: ...

    @operation(OpMethod.GET, "/delay/{seconds}")
    def delay(
        self,
        seconds: float,
        options: RequestOptions | None = None,
    ) -> Echo: ...

    @operation(OpMethod.GET, "/basic-auth/{user}/{password}")
    def basic_auth(self, user: str, password: str) -> Authenticated: ...

    @operation(OpMethod.GET, "/bearer")
    def bearer(self) -> Authenticated: ...


class HTTPBin(Client):
    """An httpbin server. Pass `host` to use a local one."""

    HOST          = "https://httpbin.org"
    ADAPTER       = StdlibAdapter
    MAX_REDIRECTS = 5

    @namespace()
    def inspect(self) -> Inspection: ...

    @namespace()
    def bodies(self) -> Bodies: ...

    @namespace()
    def behaviour(self) -> Behaviour: ...
