"""Covers how one part of a message is read or written, with nothing sent."""
from __future__ import annotations
import ast

import httpx2
import pytest

from endpoint import (
    RequestValidationError,
    TransportError,
    Response,
    Request,
)
from endpoint.engine.failures import decode_error
from endpoint.messages.options import show_seconds
from endpoint.messages.response import read_relations
from endpoint.testing.manifest import read_route
from endpoint.transports.checks import sends_coroutine
from endpoint.transports.httpx_errors import refused_error, translate_errors
from endpoint.transports.httpx_messages import merge_query
from endpoint.transports.sendable import length_fits
from endpoint.twin import bound_names, renamed_text, shadowed_calls


REQUEST = Request("GET", "https://a.test/x")


# ── Errors ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("text, kind, message", [
    ("Invalid input ConnectionInputs.SEND_HEADERS in state CLOSED",
     TransportError, "its connection had ended"),
    ("Too little data for declared Content-Length",
     RequestValidationError, "does not match its Content-Length"),
    ("Illegal header value b'content-length secret'",
     RequestValidationError, "a header is not valid HTTP"),
    ("Only Transfer-Encoding: chunked is supported",
     RequestValidationError, "may only be chunked"),
    ("Missing mandatory Host: header",
     RequestValidationError, "a header is not valid HTTP"),
    ("can't handle event secret", TransportError, "it is not valid HTTP"),
])
def test_a_protocol_violation_is_blamed_without_quoting_it(text, kind, message):
    error = refused_error(REQUEST, httpx2.LocalProtocolError(text))
    assert type(error) is kind
    assert message in str(error)
    assert "secret" not in str(error)


def test_an_error_httpx_quotes_a_header_in_is_not_kept_as_the_cause():
    with pytest.raises(RequestValidationError) as caught:
        with translate_errors(REQUEST):
            raise httpx2.LocalProtocolError("Illegal header value b'secret'")
    assert caught.value.__cause__ is None
    assert caught.value.__suppress_context__


class Unreadable:
    """A codec for a media type whose bodies never decode."""

    def decode(self, content, charset):
        raise ValueError("secret")


@pytest.mark.parametrize("media, codecs", [
    ("text/x", {"text/x": Unreadable()}),
    ("text/x", {}),
])
def test_an_error_body_nothing_reads_is_none(media, codecs):
    response = Response(
        400, {"content-type": media}, b"<oops>", REQUEST,
    )
    assert decode_error(codecs, response) is None


# ── Requests ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("url, params, added, expected", [
    ("https://a.test/x", (), (), None),
    ("https://a.test/x?", (), (), b""),
    ("https://a.test/x", (), (("k", "1"),), b"k=1"),
    ("https://a.test/x?a=1", (("b", "2"),), (("k", "3"),), b"a=1&b=2&k=3"),
    # One the request names itself is not added, wherever it names it.
    ("https://a.test/x?k=1", (), (("k", "2"), ("j", "3")), b"k=1&j=3"),
    ("https://a.test/x", (("k", ""),), (("k", "2"),), b"k="),
    # A repeated parameter of the client's is added whole.
    ("https://a.test/x", (), (("k", "1"), ("k", "2")), b"k=1&k=2"),
])
def test_a_clients_parameters_follow_the_requests_own(
    url, params, added, expected,
):
    request = Request("GET", url, params=params)
    assert merge_query(request, added) == expected


@pytest.mark.parametrize("headers, content, fits", [
    ({}, b"abc", True),
    ({"Content-Length": "3"}, b"abc", True),
    ({"Content-Length": "4"}, b"abc", False),
    ({"Content-Length": "3, 3", "content-length": "3"}, b"abc", True),
    ({"Content-Length": "3, 4"}, b"abc", False),
    ({"Content-Length": "0"}, None, True),
    ({"Content-Length": "4", "Transfer-Encoding": "chunked"}, b"abc", True),
    # The length of a stream is not known before it is read.
    ({"Content-Length": "4"}, iter([b"abc"]), True),
])
def test_a_length_given_by_hand_is_that_of_a_body_of_known_size(
    headers, content, fits,
):
    request = Request("POST", REQUEST.url, headers=headers, content=content)
    assert length_fits(request) is fits


def test_an_object_that_cannot_send_awaits_nothing():
    assert sends_coroutine(object()) is False


def test_a_refused_time_limit_is_shown_short():
    assert show_seconds("x", float("inf")) == "inf"
    assert show_seconds(-1, -1.0) == "-1"
    assert len(show_seconds("9" * 9000, float("nan"))) < 100


# ── Responses ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("parameters, expected", [
    ("", []),
    ('; rel="next"', ["next"]),
    ("; rel=next", ["next"]),
    ('; REL="Next Last"', ["next", "last"]),
    ('; title="rel=prev"; rel="next"', ["next"]),
    ('; rel=""; rel="last"', ["last"]),
    ('; rel="next"; rel="last"', ["next"]),
])
def test_a_links_relations_are_those_of_its_first_rel(parameters, expected):
    assert read_relations(parameters) == expected


# ── Manifests ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("response, media", [
    ({"fixture": "a.json"}, "application/json"),
    ({"fixture": "a.json", "content_type": " ; q=1"}, "application/json"),
    ({"fixture": "a.json", "content_type": "text/x; q=1"}, "text/x; q=1"),
])
def test_a_manifest_entry_serves_its_fixture(tmp_path, response, media):
    (tmp_path / "a.json").write_bytes(b"{}")
    entry = {"method": "GET", "example_path": "/x", "response": response}
    route = read_route(entry, tmp_path, "/v1")
    assert (route.method, route.path) == ("GET", "/v1/x")
    assert (route.status, route.content) == (200, b"{}")
    assert route.headers == {"content-type": media}


@pytest.mark.parametrize("given, status", [
    ({"status": 201, "response": {"status": 202}}, 201),
    ({"response": {"status": "202"}}, 202),
    ({"response": None}, 200),
])
def test_a_manifest_entry_with_no_fixture_is_empty(tmp_path, given, status):
    entry = {"method": "GET", "example_path": "/x", **given}
    route = read_route(entry, tmp_path)
    assert (route.path, route.status) == ("/x", status)
    assert (route.content, dict(route.headers)) == (b"", {})


# ── Twins ────────────────────────────────────────────────────────────────────

def nodes_of(source):
    return list(ast.walk(ast.parse(source)))


def test_text_a_twin_would_rename_is_found_outside_docstrings():
    source = (
        '"""Wraps read_async."""\n'
        '__all__ = ("read_async",)\n'
        'NAME = "read_async"\n'
    )
    (found,) = renamed_text(source, nodes_of(source), "api.py")
    assert found.startswith("api.py:3:")
    assert "read_async" in found


def test_a_call_of_the_modules_own_anext_is_found():
    source = "def anext(x): ...\nasync def f(x):\n    return await anext(x)\n"
    nodes  = nodes_of(source)
    (found,) = shadowed_calls(source, nodes, "api.py", bound_names(nodes))
    assert found.startswith("api.py:3:")
    assert shadowed_calls(source, nodes, "api.py", frozenset()) == []
