"""Covers the public request and response types, read directly."""
from __future__ import annotations

import pytest

from endpoint import (
    ResponseDecodingError,
    DefinitionError,
    RequestValidationError,
    HTTPStatusError,
    PathTemplate,
    OpMethod,
    Response,
    Request,
)
from endpoint.messages import (
    hide_credentials,
    fill_address,
    same_origin,
    ROOT_PATH,
)
from endpoint.messages.origins import origin_of


@pytest.mark.parametrize("status, success", [
    (199, False), (200, True), (299, True), (300, False), (500, False),
])
def test_success_is_the_2xx_range(status, success):
    assert Response(status).is_success is success


def test_a_response_has_defaults_that_read_as_nothing():
    empty = Response(200)
    assert (empty.headers, empty.content, empty.request) == ({}, b"", None)
    assert (empty.raw, empty.elapsed, empty.etag) == (None, None, None)
    assert (empty.media_type, empty.charset, empty.links) == (None, None, {})
    assert (empty.retry_after, empty.json(), empty.text()) == (None, None, "")
    assert str(empty) == "<Response 200 0b>"


@pytest.mark.parametrize("header, charset", [
    ("text/plain", None),
    ("text/plain; charset=latin-1", "latin-1"),
    ('text/plain; version=1; CHARSET="utf-16"', "utf-16"),
    ("text/plain; charset=", None),
])
def test_the_charset_is_read_from_the_content_type(header, charset):
    assert Response(200, {"Content-Type": header}).charset == charset


def test_text_uses_the_given_charset_then_the_named_one_then_utf_8():
    named = Response(200, {"Content-Type": "text/plain; charset=latin-1"}, b"\xe9")
    assert named.text() == "é"
    assert named.text("cp1251") == "й"
    for wrong in ("utf-8", "no-such-charset"):
        with pytest.raises(ResponseDecodingError, match=wrong):
            named.text(wrong)
    assert Response(200, {}, "é".encode()).text() == "é"


def test_an_error_body_is_read_as_json_or_not_at_all():
    assert Response(400, {}, b'{"a": 1}').error_body == {"a": 1}
    assert Response(400, {}, b"<html>").error_body is None


def test_headers_are_one_lowercase_mapping():
    headers = Response(200, {"X-One": "1", "X-Two": "2"}).headers
    assert (len(headers), list(headers)) == (2, ["x-one", "x-two"])
    assert headers["X-ONE"] == "1"
    assert repr(headers) == "{'x-one': '1', 'x-two': '2'}"


def test_an_error_keeps_the_response_it_came_with():
    error = HTTPStatusError("refused", Response(418, {}, b'{"why": "tea"}'))
    assert (error.status_code, error.body) == (418, {"why": "tea"})
    assert (error.detail, str(error)) == (None, "refused")


def test_every_method_is_its_own_text():
    methods = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}
    assert {str(method) for method in OpMethod} == methods


@pytest.mark.parametrize("method, safe", [
    ("GET", True), ("head", True), ("PUT", True), ("DELETE", True),
    ("OPTIONS", True), ("POST", False), ("PATCH", False), ("REPORT", False),
])
def test_only_some_methods_may_be_repeated(method, safe):
    assert Request(method, "https://a.test").is_idempotent is safe


def test_a_template_lists_its_placeholders_in_order():
    template = PathTemplate.parse("/b/{second}/a/{first}")
    assert list(template) == ["second", "first"]
    assert str(template) == "/b/{second}/a/{first}"


# ── Filling an address ───────────────────────────────────────────────────────

@pytest.mark.parametrize("path, sent", [
    ("/a?dir=a//", "/items/a?dir=a//"),
    ('/a?f={"a":1}', '/items/a?f={"a":1}'),
    ("?page=2", "/items?page=2"),
    ("#top", "/items#top"),
    ("https://a.test/x?q={q}", "https://a.test/x?q={q}"),
])
def test_what_follows_the_path_of_a_url_is_sent_as_given(path, sent):
    assert fill_address(PathTemplate.parse("/items"), path, {}, {}) == sent


@pytest.mark.parametrize("path", ["/a?q={q}", "/a#{q}", "?q={q}"])
def test_a_relative_path_takes_no_placeholder_in_its_query(path):
    with pytest.raises(DefinitionError, match=r"params="):
        fill_address(PathTemplate.parse("/items"), path, {}, {"q": "a&b=1"})


@pytest.mark.parametrize("path", ["/a?type={kind}", "/a#{kind}"])
def test_a_declared_path_takes_no_placeholder_in_its_query(path):
    with pytest.raises(DefinitionError, match="query or fragment"):
        PathTemplate.parse(path)
    assert PathTemplate.parse("/a?type=x").template == "/a?type=x"


@pytest.mark.parametrize("url", [
    "https://a.test/{id", "https://a.test/{a-b}", "https://a.test/{a}/{a}",
])
def test_a_complete_url_is_checked_as_a_relative_path_is(url):
    with pytest.raises(DefinitionError):
        fill_address(ROOT_PATH, url, {"a": 1}, {})


def test_an_unknown_placeholder_error_hides_the_password():
    with pytest.raises(RequestValidationError) as error:
        fill_address(ROOT_PATH, "https://me:hunter2@a.test/x", {}, {"id": 1})
    assert "hunter2" not in str(error.value)


def test_a_placeholder_shared_with_the_prefix_is_a_definition_error():
    with pytest.raises(DefinitionError):
        fill_address(PathTemplate.parse("/x/{a}"), "/{a}", {}, {})


def test_path_errors_hide_the_password():
    url = "https://me:hunter2@a.test/{id}"
    with pytest.raises(RequestValidationError) as missing:
        PathTemplate(url, frozenset({"id"})).render({})
    assert "hunter2" not in str(missing.value)
    for broken in (url + "{", url + "/{id}"):
        with pytest.raises(DefinitionError) as malformed:
            PathTemplate.parse(broken)
        assert "hunter2" not in str(malformed.value)


@pytest.mark.parametrize("url", [
    "https://user:SEC/RET@api.test", "https://user:SEC#RET@api.test",
    "https://user:SEC?RET@api.test", "https:/user:SECRET@api.test",
    "https:///user:SECRET@api.test", "user:SECRET@h.test:/x",
    "/a#token=SECRET", "https//user:SECRET@api.test",
])
def test_a_credential_in_a_malformed_url_is_hidden(url):
    assert "SEC" not in hide_credentials(url)


@pytest.mark.parametrize("url, shown", [
    ("https://a.test:/x@y", "https://a.test:/x@y"),
    ("items:search?email=a@b.test&key=k", "items:search"),
    ("https://a.test:{port}?email=a@b.test&key=k", "https://a.test:{port}"),
])
def test_an_at_sign_after_the_host_hides_no_more(url, shown):
    assert hide_credentials(url) == shown


@pytest.mark.parametrize("url", [
    "user:SECRET@api.test//a:b/@me",
    "user:SECRET@h.test//items:batch?email=a@b.test",
    "https://h.test:x?token=abc@SECRET",
    "https://h.test:443\n?sig=ab@SECRET",
    "http://localhost:PORT?sig=xx@SECRET/more",
])
def test_a_secret_beside_a_bad_port_or_a_double_slash_is_hidden(url):
    assert "SECRET" not in hide_credentials(url)


@pytest.mark.parametrize("url, values", [
    ("https://me:PW{?x@a.test/x", {}),
    ("https://me:PW?x@a.test/x", {"id": 1}),
    ("https://me:PW{#x@a.test/x", {}),
    ("https:/me:PW?x@a.test/x", {"id": 1}),
])
def test_a_password_holding_a_query_mark_is_not_shown(url, values):
    with pytest.raises((DefinitionError, RequestValidationError)) as error:
        fill_address(ROOT_PATH, url, {}, values)
    assert "PW" not in str(error.value)


def test_a_path_error_does_not_show_a_fragment_as_a_host():
    url = "https://a.test:x#token=a@SECRET"
    with pytest.raises(RequestValidationError) as error:
        fill_address(ROOT_PATH, url, {}, {"id": 1})
    assert "SECRET" not in str(error.value)


def test_a_template_built_directly_has_its_placeholders():
    template = PathTemplate("/a/{id}")
    assert template.params == {"id"}
    with pytest.raises(RequestValidationError):
        template.render({})


# ── Origins ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("url, origin", [
    ("https://A.test/x", ("https", "a.test", 443)),
    ("HTTP://a.test", ("http", "a.test", 80)),
    ("https://a.test:8443?q", ("https", "a.test", 8443)),
    ("https://user:pw@a.test", ("https", "a.test", 443)),
    ("https://a.test:port", ("https", "a.test", None)),
    ("ftp://a.test", ("ftp", "a.test", None)),
    ("/relative", ("", "", None)),
])
def test_an_origin_is_a_scheme_a_host_and_a_port(url, origin):
    assert origin_of(url) == origin


@pytest.mark.parametrize("other", [
    "http://a.test", "https://a.test:8443", "https://b.test", "https://a.test.b",
    "https://a.test@b.test", "//a.test", "https://a.test:port",
    "http://a.test:443",
])
def test_any_other_scheme_host_or_port_is_another_origin(other):
    assert not same_origin("https://a.test", other)
