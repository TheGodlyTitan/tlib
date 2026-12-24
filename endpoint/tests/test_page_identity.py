"""Covers what tells one page from another, and what a later page is sent."""
from __future__ import annotations
from typing import Annotated, Any

import pytest

from endpoint import (
    PaginationError,
    RequestOptions,
    operation,
    Resource,
    Client,
    Header,
    Body,
    mount,
)
from endpoint.testing import MockTransport, Route


def followed(page: dict[str, Any], sent: object) -> str | None:
    """Return the link a page names."""
    return page.get("next")


def changed(page: dict[str, Any], sent: object) -> dict[str, object] | None:
    """Return the arguments a page changes: a header, a file or a key."""
    change: dict[str, object] = {}
    if "mark" in page:
        change["mark"] = page["mark"]
    if "file" in page:
        change["body"] = {"f": page["file"].encode()}
    if "key" in page:
        change["options"] = RequestOptions(idempotency_key=page["key"])
    return change or None


class Walked(Resource[dict]):
    PATH = "/x"

    @operation.get("", next_page=followed)
    def linked(self, a: int = 1, b: int = 2) -> dict: ...

    @operation.post("", next_page=followed)
    def searched(self) -> dict: ...

    @operation.post("", next_page=followed)
    def upload(
        self,
        body:    Annotated[Any, Body(media_type="multipart/form-data")],
        options: RequestOptions | None = None,
    ) -> dict: ...

    @operation.get("", next_page=changed)
    def marked(
        self,
        mark:    Annotated[str, Header("X-Mark")] = "1",
        options: RequestOptions | None            = None,
    ) -> dict: ...

    @operation.post("", next_page=changed)
    def posted(
        self,
        body:    Annotated[Any, Body(media_type="multipart/form-data")],
        options: RequestOptions | None = None,
    ) -> dict: ...


class Walking(Client):
    HOST               = "https://api.test"
    IDEMPOTENCY_HEADER = "Idempotency-Key"

    @mount()
    def x(self) -> Walked: ...


def walking(*answers: tuple[str, dict[str, Any]]) -> Any:
    """Return a client given each method and page in turn, and what it sent."""
    transport = MockTransport()
    transport.script(*(Route.json(method, "/x", page) for method, page in answers))
    return Walking(transport=transport).x, transport


@pytest.mark.parametrize("link", ["/x?b=2&a=1", "/x?a=1&b=2#part"])
def test_the_same_page_written_another_way_is_refused(link):
    x, transport = walking(("GET", {"next": link}))
    with pytest.raises(PaginationError):
        list(x.linked.pages())
    assert len(transport.calls) == 1


def test_a_blank_value_in_a_link_names_another_page():
    x, _ = walking(("GET", {"next": "/x?a=1&b=2&c="}), ("GET", {}))
    assert len([*x.linked.pages()]) == 2


def test_a_cursor_in_a_header_names_another_page():
    x, _ = walking(("GET", {"mark": "2"}), ("GET", {}))
    assert len([*x.marked.pages()]) == 2


def test_another_file_names_another_page():
    x, _ = walking(("POST", {"file": "2"}), ("POST", {}))
    assert len([*x.posted.pages({"f": b"1"})]) == 2


def test_a_post_answered_by_a_link_to_itself_is_followed():
    x, transport = walking(("POST", {"next": "/x"}), ("GET", {}))
    assert len([*x.searched.pages()]) == 2
    assert transport.last.method == "GET"


def test_a_link_is_asked_for_with_no_file_and_no_key():
    requests = []

    class Keeping(MockTransport):
        def send(self, request):
            requests.append(request)
            return super().send(request)

    transport = Keeping()
    transport.script(
        Route.json("POST", "/x", {"next": "/x?page=2"}),
        Route.json("GET", "/x", {}),
    )
    list(Walking(transport=transport).x.upload.pages({"f": b"1"}))
    first, later = requests
    assert first.files and first.idempotency_key
    assert (later.files, later.idempotency_key) == (None, None)


def test_a_key_a_later_page_chose_is_sent():
    x, transport = walking(("POST", {"file": "2", "key": "mine"}), ("POST", {}))
    list(x.posted.pages({"f": b"1"}, options=RequestOptions(idempotency_key="one")))
    assert [sent.headers["Idempotency-Key"] for sent in transport.calls] == [
        "one", "mine",
    ]


def test_a_later_get_is_given_no_new_key():
    x, transport = walking(("GET", {"mark": "2"}), ("GET", {}))
    list(x.marked.pages(options=RequestOptions(idempotency_key="one")))
    assert [sent.headers.get("Idempotency-Key") for sent in transport.calls] == [
        "one", None,
    ]
