"""Covers the public request and response types, read directly."""
from __future__ import annotations
from collections.abc import Collection
from datetime import datetime, timedelta, timezone, UTC
from decimal import Decimal
from enum import Enum
from time import process_time
import itertools
import re

import pytest

from endpoint import (
    ResponseDecodingError,
    DefinitionError,
    RequestValidationError,
    HTTPStatusError,
    PathTemplate,
    HTTPMethod,
    RequestOptions,
    Response,
    Request,
)
from endpoint.messages import (
    hide_credentials,
    encode_params,
    same_segment,
    fill_address,
    same_origin,
    decode_text,
    ROOT_PATH,
)
from endpoint.messages.addresses import LITERAL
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


def test_a_named_charset_is_known_by_its_codec_not_its_label():
    assert Response(200, {}, b"\xef\xbb\xbfhi").text("UTF8") == "hi"


def test_an_error_body_is_read_as_json_or_not_at_all():
    assert Response(400, {}, b'{"a": 1}').error_body == {"a": 1}
    assert Response(400, {}, b"<html>").error_body is None


def test_headers_are_one_lowercase_mapping():
    headers = Response(200, {"X-One": "1", "X-Two": "2"}).headers
    assert (len(headers), list(headers)) == (2, ["x-one", "x-two"])
    assert headers["X-ONE"] == "1"
    assert repr(headers) == "{'x-one': '1', 'x-two': '2'}"


class OneShot(Collection):
    """A collection, not an iterator, which can be read only once."""

    def __init__(self, *items):
        self.left = iter(items)

    def __iter__(self):
        return self.left

    def __len__(self):
        return 2

    def __contains__(self, item):
        return False


class OneShotGenerator(OneShot):
    def __iter__(self):
        yield from self.left


@pytest.mark.parametrize("make", [OneShot, OneShotGenerator])
@pytest.mark.parametrize("wrap", [
    lambda value: value,
    lambda value: {"k": value},
], ids=["alone", "in_a_mapping"])
def test_options_keep_what_a_one_shot_collection_held(make, wrap):
    options = RequestOptions(params={"q": wrap(make("a", "b"))})
    wanted  = encode_params({"q": wrap(["a", "b"])})
    assert encode_params(options.params) == wanted
    assert encode_params(options.params) == wanted


def test_an_error_keeps_the_response_it_came_with():
    error = HTTPStatusError("refused", Response(418, {}, b'{"why": "tea"}'))
    assert (error.status_code, error.body) == (418, {"why": "tea"})
    assert (error.detail, str(error)) == (None, "refused")


def test_every_method_is_its_own_text():
    methods = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}
    assert {str(method) for method in HTTPMethod} == methods


@pytest.mark.parametrize("method, safe", [
    ("GET", True), ("head", True), ("PUT", True), ("DELETE", True),
    ("OPTIONS", True), ("QUERY", True), ("POST", False), ("PATCH", False),
    ("REPORT", False),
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


@pytest.mark.parametrize("path", ["/", "/cards", "/cards/", "/a//b", "/a:b@c"])
def test_a_literal_path_under_the_root_is_not_parsed(path, monkeypatch):
    monkeypatch.setattr(PathTemplate, "parse", None)
    assert fill_address(ROOT_PATH, path, {}, {}) == path


def test_a_path_is_literal_where_it_is_sent_as_written():
    plain = re.compile(r"/(?:[^{}?#]*[^{}?#/]/?)?")
    for size in range(7):
        for letters in itertools.product("/a{?\n", repeat=size):
            path = "".join(letters)
            assert bool(LITERAL.fullmatch(path)) == bool(plain.fullmatch(path))


@pytest.mark.parametrize("path, sent", [
    ("cards", "/cards"), ("", "/"), ("//", "/"), ("/a//", "/a/"),
    ("/a//?b=//", "/a/?b=//"), ("/a#b", "/a#b"),
])
def test_a_path_not_written_as_it_is_sent_is_still_parsed(path, sent):
    assert fill_address(ROOT_PATH, path, {}, {}) == sent


@pytest.mark.parametrize("prefix, path, values", [
    (ROOT_PATH, "/a", {"id": 1}),
    (PathTemplate("/", frozenset({"x"})), "/", {}),
])
def test_a_literal_path_still_refuses_what_does_not_fit(prefix, path, values):
    with pytest.raises(RequestValidationError):
        fill_address(prefix, path, {}, values)


@pytest.mark.parametrize("path", ["/a}", "/{", "/{a-b}"])
def test_a_malformed_path_under_the_root_is_refused(path):
    with pytest.raises(DefinitionError, match="malformed"):
        fill_address(ROOT_PATH, path, {}, {})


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
    "http://user:/SECRET@h.test/x", "http://user:12/SECRET@h.test/x",
    "http:///SECRET/x@h.test/x", "http://u:p@ss/SECRET@h.test/x",
])
def test_a_credential_in_a_malformed_url_is_hidden(url):
    assert "SEC" not in hide_credentials(url)


@pytest.mark.parametrize("url, shown", [
    ("https://a.test:/x@y", "https://..."),
    ("https://a.test/@me", "https://a.test/@me"),
    ("https://a.test:80/x?e=a@b", "https://a.test:80/x"),
    ("https://me:pw@a.test:80/x", "https://a.test:80/x"),
    ("/@me", "/@me"),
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


@pytest.mark.parametrize("tail", ["", "?a@b=c", "@a=b/"])
def test_a_long_run_of_colons_is_hidden_at_once(tail):
    start = process_time()
    hide_credentials("http://" + ":" * 50_000 + tail)
    # A few milliseconds, and over ten seconds if the time is quadratic.
    assert process_time() - start < 1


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


URL = "https://a.test/2"


@pytest.mark.parametrize("header, links", [
    (f'<{URL}>; rel = "next"', {"next": URL}),
    (f'<{URL}>; REL="Next"', {"next": URL}),
    (f'<{URL}>; title="a<b"; rel="next"', {"next": URL}),
    (f'<{URL}>; title="x; rel=prev"; rel="next"', {"next": URL}),
    (f'<{URL}>; rel="next"; rel="prev"', {"next": URL}),
    (f'<{URL}>; rel=next, </3>; rel=next', {"next": URL}),
    (f'<{URL}?q=<x>; rel="next"', {"next": URL + "?q=<x"}),
    (f'<{URL}>; title=5" disk; rel=next', {"next": URL}),
    (f'<{URL}>; title="bad, </3>; rel=next', {"next": "/3"}),
])
def test_links_follow_the_header_grammar(header, links):
    assert Response(200, {"Link": header}).links == links


def test_a_link_header_of_unclosed_urls_is_read_at_once():
    start = process_time()
    assert Response(200, {"Link": "<" * 30_000}).links == {}
    # Under a millisecond, and over three seconds if the time is quadratic.
    assert process_time() - start < 1


@pytest.mark.parametrize("value", [
    "Mon, 01 Jan 99999999999 00:00:00 GMT",
    "Mon, 01 Jan 2024 00:00:00 +9999999999999999",
])
def test_a_date_too_large_reads_as_absent(value):
    assert Response(429, {"retry-after": value}).retry_after is None
    dated = {"retry-after": "Mon, 01 Jan 2024 00:00:00 GMT", "date": value}
    assert Response(429, dated).retry_after == 0.0


@pytest.mark.parametrize("header", ["", "  ", "; charset=utf-8"])
def test_an_empty_content_type_is_unlabelled(header):
    assert Response(200, {"content-type": header}).media_type is None


@pytest.mark.parametrize("charset, content", [
    ("undefined", b"x"),
    ("punycode", b"YWI=\n"),
    ("a\0b", b"x"),
    # Host name codecs, too slow for a body though they can read these.
    ("Punycode", b"abc-"),
    ("IDNA", b"abc."),
])
def test_a_codec_that_fails_outright_is_a_decoding_error(charset, content):
    with pytest.raises(ResponseDecodingError):
        decode_text(content, charset)


@pytest.mark.parametrize("charset", ["undefined", "a\0b"])
def test_an_unusable_charset_is_a_decoding_error(charset):
    with pytest.raises(ResponseDecodingError):
        Response(200, {}, b"x").text(charset)
    labelled = {"content-type": f"text/plain; charset={charset}"}
    with pytest.raises(ResponseDecodingError):
        Response(200, labelled, b"x").text()


# ── Fixed Path Values ────────────────────────────────────────────────────────

NOON = datetime(2026, 1, 1, 12, tzinfo=UTC)


@pytest.mark.parametrize("first, second", [
    (NOON, NOON.astimezone(timezone(timedelta(hours=1)))),
    (Decimal("1.0"), Decimal("1.00")),
    (0.0, -0.0),
])
def test_equal_values_written_differently_are_not_alike(first, second):
    assert first == second
    assert not same_segment(first, second)


class Department(Enum):
    HR = "hr"


def test_values_are_alike_when_written_alike():
    assert same_segment(Department.HR, "hr")
    assert same_segment(119, "119")
    assert not same_segment(1, True)


def test_values_with_no_path_text_are_alike_when_equal_and_of_one_type():
    assert same_segment([1, 2], [1, 2])
    with pytest.raises(RequestValidationError, match="no text form"):
        same_segment({1}, frozenset({1}))


def test_space_before_a_parameter_is_not_part_of_the_value():
    label    = 'text/plain ; charset="latin-1" ; a=1'
    response = Response(200, {"content-type": label})
    assert (response.media_type, response.charset) == ("text/plain", "latin-1")


@pytest.mark.parametrize("zone", ["", " -0000"])
def test_a_date_without_a_zone_is_utc(zone):
    response = Response(429, {
        "retry-after": f"Wed, 21 Oct 2026 07:28:00{zone}",
        "date":        "Wed, 21 Oct 2026 07:27:30 GMT",
    })
    assert response.retry_after == 30


def test_bound_values_fill_a_path_and_values_win():
    root = PathTemplate.parse("/")
    assert fill_address(root, "/{a}", {"a": 1, "unused": 2}, {}) == "/1"
    assert fill_address(root, "/{a}", {"a": 1}, {"a": 2}) == "/2"


def test_only_an_http_scheme_makes_a_url_complete():
    root   = PathTemplate.parse("/")
    secure = "HTTPS://a.test/{a}"
    assert fill_address(root, "httpbin/get", {}, {}) == "/httpbin/get"
    assert fill_address(root, secure, {}, {"a": 1}) == "HTTPS://a.test/1"


def test_a_fragment_of_a_complete_url_is_returned_as_given():
    url = "https://a.test/x#{y}"
    assert fill_address(PathTemplate.parse("/"), url, {}, {}) == url


def test_a_header_with_an_empty_name_is_refused(mode):
    """h2 reads the first letter of each name."""
    with pytest.raises(RequestValidationError, match="empty name"):
        Request("GET", "https://a.test", headers={"": "SECRET"})
    with pytest.raises(RequestValidationError, match="empty name"):
        Request("GET", "https://a.test").with_headers({"": "SECRET"})
    library = mode.library(mode.mock())
    with pytest.raises(RequestValidationError, match="empty name") as caught:
        mode.run(lambda: library.request("GET", "/x", dict, headers={"": "SECRET"}))
    assert "SECRET" not in str(caught.value)
