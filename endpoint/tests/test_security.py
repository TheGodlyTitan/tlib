"""Covers what keeps a credential, a path or a header where it belongs."""
from __future__ import annotations
from copy import deepcopy
from dataclasses import FrozenInstanceError
from io import BytesIO
from traceback import format_exception
import asyncio
import pickle

import pytest

from endpoint import (
    ConfigurationError,
    RequestValidationError,
    HTTPStatusError,
    RetryPolicy,
    ApiKeyAuth,
    BearerAuth,
    BasicAuth,
    Response,
    Request,
)
from endpoint.messages import check_fixed
from endpoint.testing import Route

from library import BLOCKING, HOST, Library
from loopback import LoopbackServer


SECRET = "s3cr3t"


@pytest.fixture(scope="module")
def server():
    with LoopbackServer() as running:
        yield running


# ── Paths ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("value", [
    "", ".", "..", "../admin", "a/../b", "a/.", "/a", "a/", "a//b",
])
def test_a_path_value_that_names_nothing_is_refused(mode, value):
    """``remove("")`` would send ``DELETE /books/``, perhaps every book."""
    transport = mode.mock()
    library   = mode.library(transport)
    with pytest.raises(RequestValidationError, match="path value"):
        mode.run(lambda: library.books.remove(value))
    with pytest.raises(RequestValidationError, match="path value"):
        mode.run(lambda: library.request("GET", "/books/{id}", dict, {"id": value}))
    assert transport.calls == []


@pytest.mark.parametrize("value, sent", [
    ("...", "..."), (".a", ".a"), ("a..b", "a..b"), ("a/b", "a%2Fb"), (0, "0"),
])
def test_a_path_value_that_only_looks_like_one_is_sent(mode, value, sent):
    transport = mode.mock(Route("DELETE", f"/books/{sent}", 204))
    mode.run(lambda: mode.library(transport).books.remove(value))
    assert transport.last.path == f"/books/{sent}"


def test_a_url_an_api_supplied_is_not_joined_to_the_host():
    runtime = Library(transport=BLOCKING.mock()).runtime
    assert runtime.url_for("/books") == f"{HOST}/books"
    for url in ("http://cdn.test/a", "https://cdn.test/a"):
        assert runtime.url_for(url) == url
    assert runtime.is_own_origin(f"{HOST}/other")
    assert not runtime.is_own_origin("https://cdn.test/a")


def url_fillers(mode):
    """Return a transport, and each call that fills an address for it."""
    answer    = Route("GET", "/x", 200, b"{}")
    transport = mode.mock(routes=[answer])
    library   = mode.library(transport)
    return transport, (
        library.url_for,
        library.books.url_for,
        lambda url, values: mode.run(
            lambda: library.request("GET", url, dict, values),
        ),
        lambda url, values: mode.run(
            lambda: library.books.request("GET", url, dict, values),
        ),
    )


@pytest.mark.parametrize("url, values", [
    ("https://api.test:{port}/x", {"port": "@evil.test"}),
    ("https://api.test:{port}", {"port": "@evil.test"}),
    ("https://api.test:{port}?a=1", {"port": "@evil.test"}),
    ("HTTPS://api.test:{port}/x", {"port": "80@evil.test"}),
    ("https://api.test:80{port}/x", {"port": "@evil.test"}),
    ("https://[::1]:{port}/x", {"port": "@evil.test"}),
    (
        "https://{user}:{password}@api.test:{port}/x",
        {"user": "me", "password": SECRET, "port": "@evil.test"},
    ),
    (
        "https://{user}:{password}/x",
        {"user": "me", "password": f"{SECRET}@evil"},
    ),
])
def test_a_port_value_cannot_name_another_host(mode, url, values):
    transport, fillers = url_fillers(mode)
    for fill in fillers:
        with pytest.raises(RequestValidationError, match="a port cannot") as info:
            fill(url, values)
        assert "@evil" not in str(info.value)
        assert SECRET not in str(info.value)
        assert info.value.__cause__ is None
    assert transport.calls == []


@pytest.mark.parametrize("url, values", [
    ("https://api.test{tail}/x", {"tail": "@evil.test"}),
    ("https://api.test{tail}", {"tail": "@evil.test"}),
    ("https://api.test{tail}?a=1", {"tail": "@evil.test"}),
    ("https://api.test{tail}:443/x", {"tail": "@evil.test"}),
    ("https://api.test{tail}:{port}/x", {"tail": "@evil.test", "port": 443}),
    ("HTTPS://api.{tld}/x", {"tld": "test@evil.test"}),
    ("https://api.{a}{b}/x", {"a": "test@evil", "b": ".test"}),
    ("https://{sub}.test{tail}/x", {"sub": "api", "tail": "@evil.test"}),
    ("https://[::1]{p}/x", {"p": "@evil.test"}),
    (
        "https://{user}:{password}@api.test{tail}/x",
        {"user": "me", "password": SECRET, "tail": "@evil.test"},
    ),
])
def test_a_value_that_ends_a_host_name_cannot_name_another(mode, url, values):
    transport, fillers = url_fillers(mode)
    for fill in fillers:
        with pytest.raises(RequestValidationError, match="a host name cannot") as info:
            fill(url, values)
        assert "@evil" not in str(info.value)
        assert SECRET not in str(info.value)
        assert info.value.__cause__ is None
    assert transport.calls == []


@pytest.mark.parametrize("url, values, sent", [
    ("https://{host}/x", {"host": "u:p@h.test"}, "https://u:p@h.test/x"),
    ("https://{a}{b}/x", {"a": "u:p@h", "b": ".test"}, "https://u:p@h.test/x"),
    ("https://{user}@{host}/x", {"user": "a", "host": "h.test"}, "https://a@h.test/x"),
    ("https://api.{tld}/@{name}", {"tld": "test", "name": "a@b"},
     "https://api.test/@a@b"),
    ("https://api.test:{port}/x", {"port": 8080}, "https://api.test:8080/x"),
    (
        "https://{user}:{password}@api.test:{port}/x",
        {"user": "a@b", "password": "c@d", "port": "8080"},
        "https://a@b:c@d@api.test:8080/x",
    ),
    (
        "https://{user}:{password}@api.test/x",
        {"user": "me", "password": "c@d"},
        "https://me:c@d@api.test/x",
    ),
    ("https://{host}/x", {"host": "u:p@h.test"}, "https://u:p@h.test/x"),
    ("https://api.test:8080/{id}", {"id": "a@b"}, "https://api.test:8080/a@b"),
    ("https://api.test/a:{id}", {"id": "@b"}, "https://api.test/a:@b"),
    ("https://api.test:8080/x?to=a@b", {}, "https://api.test:8080/x?to=a@b"),
])
def test_an_at_sign_outside_the_port_is_kept(mode, url, values, sent):
    _, (url_for, component_url_for, *_) = url_fillers(mode)
    assert url_for(url, values) == sent
    assert component_url_for(url, values) == sent


def test_a_fixed_path_value_may_be_repeated_but_not_changed():
    check_fixed("id", "a/b", "a/b")
    for other in ("a", "z"):
        with pytest.raises(RequestValidationError, match="'id' is fixed to 'a/b'"):
            check_fixed("id", "a/b", other)


@pytest.mark.parametrize("supplied", [None, "", "..", object()])
def test_a_fixed_path_value_refused_for_its_form_names_the_parameter(supplied):
    with pytest.raises(RequestValidationError, match="'id' is fixed") as info:
        check_fixed("id", SECRET, supplied)
    assert SECRET not in str(info.value)


# ── Headers ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("break_", ["\n", "\r\nX-Evil: 1", "\0"])
def test_a_header_that_cannot_be_sent_is_refused_and_not_repeated(
    mode, server, clock, break_,
):
    server.requests.clear()
    auth   = BearerAuth(SECRET + break_)
    policy = RetryPolicy(max_attempts=2, base_delay=1.0)
    kind   = type("Wire", (mode.client,), {})

    async def go():
        async with kind(host=server.url, auth=auth, retry=policy) as library:
            await library.books.get(1)

    with pytest.raises(RequestValidationError) as caught:
        if mode is BLOCKING:
            with kind(host=server.url, auth=auth, retry=policy) as library:
                library.books.get(1)
        else:
            asyncio.run(go())
    assert (server.requests, clock.waits) == ([], [])
    assert SECRET not in "".join(format_exception(caught.value))


def test_a_header_outside_ascii_is_refused_as_invalid(server):
    auth = BearerAuth(f"{SECRET}é")
    with Library(host=server.url, auth=auth) as library:
        with pytest.raises(RequestValidationError) as caught:
            library.books.get(1)
    assert SECRET not in "".join(format_exception(caught.value))


# ── Redirects ────────────────────────────────────────────────────────────────

BAD_URLS = ("http://[::1", "https://[bad]/x")


@pytest.mark.parametrize("location", BAD_URLS)
def test_a_redirect_to_a_malformed_url_is_not_followed(mode, location):
    """The rejected status says more than a parsing error would."""
    moved   = Route("GET", "/books/1", 302, b"", {"Location": location})
    library = mode.library(mode.mock(moved), MAX_REDIRECTS=3)
    with pytest.raises(HTTPStatusError) as caught:
        mode.run(lambda: library.books.get(1))
    assert caught.value.status_code == 302


@pytest.mark.parametrize("url", BAD_URLS)
def test_following_a_malformed_url_is_refused(mode, url):
    transport = mode.mock()
    library   = mode.library(transport)
    with pytest.raises(RequestValidationError):
        mode.run(lambda: library.follow(url, dict))
    assert transport.calls == []


def test_a_malformed_urls_password_is_not_shown(mode):
    """Python quotes the whole address when a host holds such a character."""
    library = mode.library(mode.mock())
    url     = f"https://me:{SECRET}@library\u2100.test/"
    with pytest.raises(RequestValidationError) as caught:
        mode.run(lambda: library.follow(url, dict))
    assert SECRET not in "".join(format_exception(caught.value))


def test_a_malformed_link_is_left_out():
    request  = Request("GET", f"{HOST}/books")
    header   = '<http://[bad>; rel="next", </books?page=9>; rel="last"'
    response = Response(200, {"Link": header}, request=request)
    assert response.links == {"last": f"{HOST}/books?page=9"}


# ── What is shown ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("auth", [
    BearerAuth(SECRET), BasicAuth("me", SECRET), ApiKeyAuth(SECRET),
])
def test_a_credential_object_does_not_show_its_secret(auth):
    assert SECRET not in f"{auth!r} {auth}"


def test_a_key_used_as_a_username_is_not_shown():
    assert SECRET not in repr(BasicAuth(SECRET, ""))


@pytest.mark.parametrize("shared, name", [
    (BearerAuth(SECRET), "token"),
    (BasicAuth("me", SECRET), "password"),
    (ApiKeyAuth(SECRET), "key"),
    (RetryPolicy(), "max_attempts"),
    (Request("GET", HOST), "url"),
])
def test_what_clients_share_cannot_be_changed(shared, name):
    with pytest.raises(FrozenInstanceError):
        setattr(shared, name, "other")


def test_a_runtime_does_not_show_a_secret():
    library = Library(
        host      = f"https://me:{SECRET}@library.test",
        auth      = BearerAuth(SECRET),
        headers   = {"X-Token": SECRET},
        params    = {"key": SECRET},
        transport = BLOCKING.mock(),
    )
    assert SECRET not in repr(library.runtime)


def test_a_response_does_not_show_its_headers_or_body():
    response = Response(200, {"Set-Cookie": SECRET}, SECRET.encode())
    assert SECRET not in f"{response!r} {response}"


def test_a_username_with_a_colon_is_refused_unseen():
    with pytest.raises(ConfigurationError, match="colon") as caught:
        BasicAuth(f"a:{SECRET}", "p")
    assert SECRET not in str(caught.value)
    BasicAuth("key", "")


class Masked:
    """Reads as a mask, the way pydantic's `SecretStr` does."""

    def get_secret_value(self):
        return SECRET

    def __str__(self):
        return "**********"


@pytest.mark.parametrize("make", [
    lambda value: BearerAuth(value),
    lambda value: ApiKeyAuth(value, "key", "query"),
    lambda value: BasicAuth(value, "p"),
    lambda value: BasicAuth("me", value),
])
@pytest.mark.parametrize("value", [
    None, b"real", bytearray(b"real"), memoryview(b"real"), Masked(),
])
def test_a_credential_that_would_be_sent_as_something_else_is_refused(
    make, value,
):
    with pytest.raises(ConfigurationError) as caught:
        make(value)
    assert "real" not in str(caught.value)
    assert SECRET not in str(caught.value)


def test_an_observer_cannot_change_a_request():
    def meddle(request):
        request.headers["X-Added"] = "1"

    given   = {"X-Own": "1"}
    library = Library(
        transport  = BLOCKING.mock(Route.json("GET", "/books/1", {"id": 1})),
        on_request = meddle,
    )
    with pytest.raises(TypeError):
        library.request("GET", "/books/1", dict, headers=given)
    assert given == {"X-Own": "1"}


def test_a_header_that_is_not_text_is_refused_by_name():
    with pytest.raises(RequestValidationError, match="'X-N' must be text"):
        Request("GET", HOST, headers={"X-N": 5})


def test_a_request_can_still_be_copied_and_pickled():
    request = Request("GET", HOST, headers={"a": "1"})
    for copied in (deepcopy(request), pickle.loads(pickle.dumps(request))):
        assert copied == request


@pytest.mark.parametrize("password, header", [
    ("a:b", "Basic dTphOmI="),
    ("é>?", "Basic dTrDqT4/"),
])
def test_basic_auth_sends_any_password_as_utf_8(password, header):
    applied = BasicAuth("u", password).apply(Request("GET", HOST))
    assert applied.headers["Authorization"] == header


def test_bearer_auth_sends_the_scheme_it_was_given():
    applied = BearerAuth("t", scheme="token").apply(Request("GET", HOST))
    assert applied.headers["Authorization"] == "token t"


# ── What a request holds ─────────────────────────────────────────────────────

def test_a_request_keeps_its_own_copy_of_the_headers():
    given   = {"a": "1"}
    request = Request("GET", HOST, headers=given)
    given["b"] = "2"
    assert dict(request.headers) == {"a": "1"}


@pytest.mark.parametrize("part, again", [
    ((None, "2"), True),
    (("a.txt", b"x", "text/plain", {"X-A": "1"}), True),
    (("a.txt", BytesIO(b"x")), False),
])
def test_a_named_part_is_replayable_unless_it_is_an_open_file(part, again):
    assert Request("PUT", HOST, files=(("f", part),)).is_replayable is again


def test_a_pickled_request_keeps_every_field():
    request = Request(
        "POST", HOST, (("q", "1"),), {"a": "1"}, b"x", (("f", b"y"),), 2.0, "k",
    )
    assert pickle.loads(pickle.dumps(request)) == request


def test_with_headers_replaces_a_name_in_any_case():
    request = Request("GET", HOST, headers={"x-key": "old"})
    merged  = request.with_headers({"X-Key": "new"})
    assert dict(merged.headers) == {"X-Key": "new"}
