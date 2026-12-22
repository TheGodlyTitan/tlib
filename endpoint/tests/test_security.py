"""Covers what keeps a credential, a path or a header where it belongs."""
from __future__ import annotations
from dataclasses import FrozenInstanceError
from traceback import format_exception

import pytest

from endpoint import (
    RequestValidationError,
    HTTPStatusError,
    EndpointError,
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

@pytest.mark.parametrize("value", [".", ".."])
def test_a_dot_segment_never_climbs_out_of_its_path(server, value):
    """An HTTP client resolves a literal one, which reaches another path."""
    server.requests.clear()
    with Library(host=server.url) as library, pytest.raises(HTTPStatusError):
        library.books.remove(value)
    encoded = value.replace(".", "%2E")
    assert server.requests == [("DELETE", f"/books/{encoded}")]


def test_a_url_an_api_supplied_is_not_joined_to_the_host():
    runtime = Library(transport=BLOCKING.mock()).runtime
    assert runtime.url_for("/books") == f"{HOST}/books"
    for url in ("http://cdn.test/a", "https://cdn.test/a"):
        assert runtime.url_for(url) == url
    assert runtime.is_own_origin(f"{HOST}/other")
    assert not runtime.is_own_origin("https://cdn.test/a")


def test_a_fixed_path_value_may_be_repeated_but_not_changed():
    check_fixed("id", "a/b", "a/b")
    for other in ("a", "z"):
        with pytest.raises(RequestValidationError, match="'id' is fixed to 'a/b'"):
            check_fixed("id", "a/b", other)


# ── Headers ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("break_", ["\n", "\r\nX-Evil: 1", "\0"])
def test_a_header_cannot_be_split_and_its_value_is_not_shown(server, break_):
    server.requests.clear()
    auth = BearerAuth(SECRET + break_)
    with Library(host=server.url, auth=auth) as library:
        with pytest.raises(EndpointError) as caught:
            library.books.get(1)
    assert server.requests == []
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


@pytest.mark.parametrize("shared, name", [
    (BearerAuth(SECRET), "token"),
    (BasicAuth("me", SECRET), "password"),
    (ApiKeyAuth(SECRET), "key"),
    (RetryPolicy(), "max_attempts"),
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
