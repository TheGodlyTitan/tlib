"""Covers one operation answering in several representations."""
from __future__ import annotations
from dataclasses import dataclass
import asyncio

import pytest

from endpoint import (
    AsyncClient,
    AsyncNamespace,
    Client,
    DefinitionError,
    Format,
    Namespace,
    namespace,
    NotFoundError,
    operation,
    PaginationError,
    Response,
    ResponseDecodingError,
)
from endpoint.testing import (
    AsyncMockTransport,
    list_operations,
    MockTransport,
    uncalled_operations,
)


@dataclass
class File:
    name: str


@dataclass
class Folder:
    entries: list[File]


TREE    = "application/vnd.test.object+json"
FOLDER  = Format(TREE, Folder, label="application/json")
STRICT  = Format(TREE, Folder)
RAW     = Format("application/vnd.test.raw", bytes)
UNKNOWN = Format("text/html", str)


def next_page(page, sent):
    return None


class Contents(Namespace[File]):
    PATH = "/contents"

    @operation(
        "GET", "/{path}",
        media_type = "application/json",
        headers    = {"X-Kept": "yes", "accept": "application/json"},
        unwrap     = lambda files: files[0],
        response   = list[File],
        next_page  = next_page,
        formats    = (FOLDER, STRICT, RAW),
        errors     = {404: NotFoundError},
    )
    def read(self, path: str, ref: str = "main") -> File: ...


class Api(Client):
    HOST = "https://api.test"

    @namespace()
    def contents(self) -> Contents: ...

    @namespace(path="/other")
    def others(self) -> Contents: ...


class AsyncContents(AsyncNamespace[File]):
    PATH = "/contents"

    @operation("GET", "/{path}", formats=(FOLDER, RAW))
    async def read(self, path: str) -> list[File]: ...


class AsyncApi(AsyncClient):
    HOST = "https://api.test"

    @namespace()
    def contents(self) -> AsyncContents: ...


def answer(request):
    """Answer as GitHub does: JSON of either shape has the plain label."""
    accept = {k.lower(): v for k, v in request.headers.items()}.get("accept")
    if request.url.endswith("/missing"):
        return Response(404, {}, b"", request)
    if accept == RAW.accept:
        return Response(200, {"content-type": RAW.accept}, b"raw", request)
    body = b'{"entries": [{"name": "a"}]}' if accept == TREE else b'[{"name": "a"}]'
    return Response(200, {"content-type": "application/json"}, body, request)


@pytest.fixture
def api():
    return Api(transport=MockTransport(fallback=answer))


def test_each_format_has_its_model(api):
    read = api.contents.read
    assert read("docs")               == File("a")
    assert read.using(FOLDER)("docs") == Folder([File("a")])
    assert read.using(RAW)("docs")    == b"raw"


def test_a_format_takes_the_operations_own_arguments(api):
    api.contents.read.using(FOLDER)("docs", ref="dev")
    sent = api.transport.last
    assert sent.path  == "/contents/docs"
    assert sent.query == (("ref", "dev"),)
    kept = {k.lower(): v for k, v in sent.headers.items()}
    assert (kept["accept"], kept["x-kept"]) == (TREE, "yes")


def test_a_format_is_held_to_its_label(api):
    with pytest.raises(ResponseDecodingError, match="vnd.test.object"):
        api.contents.read.using(STRICT)("docs")


def test_a_format_shares_the_operations_errors(api):
    with pytest.raises(NotFoundError):
        api.contents.read.using(FOLDER)("missing")


def test_a_format_not_listed_is_refused_before_sending(api):
    with pytest.raises(DefinitionError, match="does not list text/html"):
        api.contents.read.using(UNKNOWN)
    assert not api.transport.calls


def test_a_format_has_no_pages(api):
    assert list(api.contents.read.pages("docs")) == [File("a")]
    with pytest.raises((DefinitionError, PaginationError), match="next_page"):
        api.contents.read.using(FOLDER).pages("docs")


def test_repeated_calls_keep_one_plan(api):
    for _ in range(3):
        api.contents.read("docs")
        api.contents.read.using(FOLDER)("docs")
    assert len(api.runtime.plans) == 2


def test_a_format_nothing_calls_is_reported(api):
    names = [info.name for info in list_operations(Api)]
    assert f"contents.read.using({TREE})" in names
    assert len(names) == 8
    api.contents.read("docs")
    api.contents.read.using(RAW)("docs")
    left = [
        info.name for info in uncalled_operations(api)
        if info.name.startswith("contents")
    ]
    assert left == [f"contents.read.using({TREE})"] * 2


def test_an_awaited_operation_answers_in_formats_too():
    api = AsyncApi(transport=AsyncMockTransport(fallback=answer))

    async def run():
        read = api.contents.read
        return (
            await read("docs"),
            await read.using(FOLDER)("docs"),
            await read.using(RAW)("docs"),
        )

    assert asyncio.run(run()) == ([File("a")], Folder([File("a")]), b"raw")
    assert uncalled_operations(api) == []
    with pytest.raises(DefinitionError):
        api.contents.read.using(UNKNOWN)
