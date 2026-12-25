"""Covers `endpoint.testing`, which an SDK's own tests rely on."""
from __future__ import annotations
from dataclasses import asdict
import json

import pytest

from endpoint import (
    ConfigurationError,
    Request,
    RequestValidationError,
    Response,
)
from endpoint.testing import (
    AsyncMockTransport,
    MockTransport,
    from_manifest,
    chunk_body,
    Route,
)

from library import HOST


# ── Mock Transports ──────────────────────────────────────────────────────────

def test_an_unmatched_request_names_the_routes_there_are(mode):
    with pytest.raises(ConfigurationError, match="registered routes:\n  none"):
        library = mode.library(mode.mock())
        mode.run(lambda: library.books.get(1))

    transport = mode.mock(routes=[Route("GET", "/books/2")])
    library   = mode.library(transport)
    with pytest.raises(ConfigurationError, match="GET /books/2"):
        mode.run(lambda: library.books.get(1))


def test_a_fallback_answers_what_no_route_does(mode):
    transport = mode.transport(
        fallback=lambda request: Response(200, {}, b'{"id": 7}'),
    )
    library = mode.library(transport)
    assert mode.run(lambda: library.books.get(7)).id == 7
    assert transport.last.path == "/books/7"


def test_a_transport_records_each_call_until_it_is_reset(mode):
    transport = mode.mock(routes=[Route.json("POST", "/books", {"id": 1})])
    library   = mode.library(transport)
    with pytest.raises(AssertionError, match="no request was sent"):
        transport.last

    mode.run(lambda: library.request(
        "POST", "/books", dict, params={"a": [1, 2]}, body={"id": 1},
    ))
    call = transport.last
    assert (str(call), call.json()) == ("POST /books", {"id": 1})
    assert call.query_map == {"a": ["1", "2"]}
    assert transport.paths() == ["/books"]

    mode.run(lambda: library.request("POST", "/books", dict))
    assert transport.last.json() is None
    transport.reset()
    assert transport.calls == []


def test_a_route_added_later_replaces_the_one_before(mode):
    transport = mode.mock(routes=[Route.json("GET", "/books/1", {"id": 1})])
    transport.add(Route.json("get", "/books/1", {"id": 2}))
    library = mode.library(transport)
    assert mode.run(lambda: library.books.get(1)).id == 2


def test_a_recorded_header_is_found_in_any_case():
    transport = MockTransport([Route("GET", "/x")])
    sent      = {"x-Key": "k"}
    transport.send(Request("GET", "https://h.test/x", headers=sent))
    headers = transport.last.headers
    assert "X-KEY" in headers and headers["X-Key"] == "k"
    assert headers.get("X-KEY") == "k" and headers.get("Other", "-") == "-"
    assert "Other" not in headers and list(headers) == ["x-Key"]
    assert headers == sent and json.loads(json.dumps(headers)) == sent
    assert asdict(transport.last)["headers"] == sent
    assert "X-KEY" in headers.keys() and ("X-KEY", "k") in headers.items()
    assert ("X-KEY", "other") not in headers.items()
    assert "X-KEY" in headers.copy()
    assert headers.pop("X-KEY") == "k" and headers.pop("X-KEY", None) is None


def test_a_scripted_answer_comes_before_a_hosts_plain_route():
    transport = MockTransport([
        Route("GET", "/x", 200, host="https://h.test"),
        Route("GET", "/x", 201),
    ])
    transport.script(Route("GET", "/x", 503))
    transport.script(Route("GET", "/x", 502, host="https://h.test"))
    request = Request("GET", "https://h.test/x")
    given   = [transport.send(request).status_code for _ in range(3)]
    assert given == [502, 503, 200]


def test_a_fallbacks_response_names_its_request():
    link      = {"Link": "</x?page=2>; rel=next"}
    transport = MockTransport(fallback=lambda request: Response(200, link))
    request   = Request("GET", "https://h.test/x")
    answer    = transport.send(request)
    assert answer.request is request
    assert answer.links == {"next": "https://h.test/x?page=2"}


def test_a_fallbacks_own_request_is_kept():
    other     = Request("GET", "https://other.test")
    canned    = Response(200, request=other)
    transport = MockTransport(fallback=lambda request: canned)
    assert transport.send(Request("GET", "https://h.test/x")) is canned


UNSENDABLE = (
    ("https://h.test/x",     {"headers": {"X-A": "t\n"}}),
    ("https://h.test/x",     {"headers": {"X-A": " t"}}),
    ("https://h.test/x",     {"headers": {"X-A": "caf\xe9"}}),
    ("https://h.test/x",     {"headers": {"X A": "t"}}),
    ("https://h.test/a\nb",  {}),
    ("https://h.test:abc/x", {}),
    ("https://[zz]/x",       {}),
    ("https:///x",           {}),
    ("https://h.test/x",     {"params": (("q", "\ud800"),)}),
    ("https://h.test/x",     {"headers": {"Content-Length": "5"}}),
    ("https://h.test/x",     {"headers": {"Content-Length": "5,6"}}),
    ("https://h.test/x",     {
        "headers": {"Content-Length": "3"},
        "files":   (("f", ("a.txt", b"hello")),),
    }),
    ("https://h.test/x",     {"headers": {"Content-Length": "3"}, "files": ()}),
    ("https://h.test/x",     {
        "headers": {"Content-Length": "9", "content-length": "5"},
        "content": b"hello",
    }),
    ("https://h.test/x",     {
        "headers": {"Transfer-Encoding": "chunked", "transfer-encoding": "chunked"},
    }),
    ("https://h.test/x",     {"headers": {"Host": "a", "host": "b"}}),
    ("https://h.test/x",     {"headers": {"Transfer-Encoding": "gzip"}}),
)


@pytest.mark.parametrize(("url", "given"), UNSENDABLE)
def test_the_mock_refuses_what_no_transport_could_send(url, given):
    transport = MockTransport(fallback=lambda request: Response(200))
    with pytest.raises(RequestValidationError, match="not sendable"):
        transport.send(Request("GET", url, **given))
    assert transport.calls == []


@pytest.mark.parametrize("given", [
    {"headers": {"X-A": "a \t b", "X-B": ""}},
    {"headers": {"Content-Length": "05"}, "content": b"hello"},
    {"headers": {"Content-Length": "5, 5"}, "content": b"hello"},
    {"headers": {"Content-Length": "9", "Transfer-Encoding": "chunked"}},
    {"headers": {"transfer-encoding": "Chunked"}},
    {"params": (("q", "a\nb"),)},
    {"headers": {"Content-Length": "5", "content-length": "5"}, "content": b"hello"},
    {"headers": {"X-A": "1", "x-a": "2"}},
    {"headers": {"Content-Length": "0"}, "files": ()},
    {
        "headers": {"Content-Length": "169"},
        "files":   (("f", ("a.txt", b"hello")),),
    },
])
def test_the_mock_takes_what_a_transport_sends(given):
    transport = MockTransport(fallback=lambda request: Response(200))
    transport.send(Request("POST", "https://h.test/x", **given))
    assert len(transport.calls) == 1


@pytest.mark.parametrize("size", [0, 1, 1024, 5000])
def test_a_body_is_cut_into_pieces_that_make_it_whole(size):
    body   = bytes(at % 256 for at in range(size))
    pieces = list(chunk_body(body))
    assert b"".join(pieces) == body
    assert all(pieces)


# ── Manifests ────────────────────────────────────────────────────────────────

@pytest.fixture
def manifest(tmp_path):
    (tmp_path / "data").mkdir()
    for name in ("book.json", "cover.png", "all.zip", "notes.txt"):
        (tmp_path / "data" / name).write_bytes(name.encode())
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"operations": [
        {"method": "GET", "example_path": "/books/1",
         "response": {"fixture": "book.json"}},
        {"method": "GET", "example_path": "/cover", "status": 206,
         "response": {"fixture": "cover.png", "status": 200}},
        {"method": "GET", "example_path": "/all",
         "response": {"fixture": "all.zip", "status": 203}},
        {"method": "GET", "example_path": "/notes",
         "response": {"fixture": "notes.txt"}},
        {"method": "DELETE", "example_path": "/books/1", "status": 204,
         "response": None},
    ]}), encoding="utf-8")
    return path


def test_a_manifest_becomes_a_transport(manifest, tmp_path):
    transport = from_manifest(manifest, "/v1", fixture_root=tmp_path / "data")
    assert type(transport) is MockTransport
    found = {
        (route.method, route.path): (
            route.status, route.content, route.headers.get("content-type"),
        )
        for route in transport.routes.values()
    }
    assert found == {
        ("GET", "/v1/books/1"): (200, b"book.json", "application/json"),
        ("GET", "/v1/cover"): (206, b"cover.png", "image/png"),
        ("GET", "/v1/all"): (203, b"all.zip", "application/zip"),
        ("GET", "/v1/notes"): (200, b"notes.txt", "application/octet-stream"),
        ("DELETE", "/v1/books/1"): (204, b"", None),
    }


def test_a_manifests_fixtures_sit_beside_it_by_default(tmp_path):
    (tmp_path / "a.json").write_bytes(b"{}")
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"operations": [
        {"method": "GET", "example_path": "/a", "response": {"fixture": "a.json"}},
    ]}), encoding="utf-8")
    transport = from_manifest(path, is_async=True)
    assert type(transport) is AsyncMockTransport
    assert transport.routes[("GET", "/a")].content == b"{}"


@pytest.mark.parametrize("declared, served", [
    ("text/csv",                 "text/csv"),
    ("application/problem+json", "application/problem+json"),
    (None,                       "application/json"),
    ("",                         "application/json"),
    ("   ",                      "application/json"),
    (";charset=utf-8",           "application/json"),
    (["text/csv"],               "application/json"),
])
def test_a_manifests_content_type_is_served(tmp_path, declared, served):
    (tmp_path / "r.json").write_bytes(b"{}")
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"operations": [
        {"method": "GET", "example_path": "/r",
         "response": {"content_type": declared, "fixture": "r.json"}},
    ]}), encoding="utf-8")
    response = from_manifest(path).send(Request("GET", "https://h.test/r"))
    assert response.media_type == served


def test_the_mock_records_and_matches_as_documented():
    transport = MockTransport([
        Route.json("GET", "/x", {}, host="https://api.test"),
    ])
    transport.send(Request("get", "https://API.test/x?a=1&b=", (("c", "2"),)))
    assert transport.last.query == (("a", "1"), ("b", ""), ("c", "2"))


def test_a_refused_url_keeps_its_password():
    with pytest.raises(ConfigurationError) as error:
        MockTransport().send(Request("GET", "ftp://u:hunter2@h.test/x"))
    assert "hunter2" not in str(error.value)


@pytest.mark.parametrize("url, path", [
    ("http://a[b:pw@h.test/x",      "/x"),
    ("http://u:p]w@h.test/x",       "/x"),
    ("http://u:p\uff0f@h.test/x",   "/x"),
    ("http://h.test//u@v/x",        "//u@v/x"),
    ("http://u[@h.test//u@v/x?@=1", "//u@v/x"),
])
def test_a_urls_password_does_not_stop_the_mock(mode, url, path):
    transport = mode.transport([Route("GET", path, 201, host="http://h.test")])
    answer    = mode.run(lambda: transport.send(Request("GET", url)))
    assert answer.status_code == 201
    assert (transport.last.url, transport.last.path) == (url, path)


def test_a_host_the_mock_cannot_split_is_refused(mode):
    transport = mode.transport(fallback=lambda request: Response(200))
    with pytest.raises(RequestValidationError, match="not valid") as error:
        mode.run(lambda: transport.send(Request("GET", "http://u:hunter2@a[b]/x")))
    assert "hunter2" not in str(error.value)


def test_a_url_no_transport_could_send_is_refused(mode):
    transport = mode.transport(fallback=lambda request: Response(200))
    with pytest.raises(ConfigurationError, match="does not start with http"):
        mode.run(lambda: transport.send(Request("GET", "api.test/x")))
    assert transport.calls == []


def test_a_route_may_name_its_host(mode):
    transport = mode.mock(
        Route.json("GET", "/books/1", {"id": 9}, host=HOST),
        routes=[
            Route.json("GET", "/books/1", {"id": 1}),
            Route.json("GET", "/books/1", {"id": 2}, host="https://CDN.test/"),
            Route.json("GET", "/only", {}, host="https://cdn.test"),
        ],
    )
    library = mode.library(transport)
    found   = [
        mode.run(lambda: library.follow(f"{host}/books/1", dict))["id"]
        for host in (HOST, HOST, "https://user:pw@cdn.test")
    ]
    assert found == [9, 1, 2]
    with pytest.raises(ConfigurationError, match="GET https://cdn.test/only"):
        mode.run(lambda: library.request("GET", "/only", dict))
