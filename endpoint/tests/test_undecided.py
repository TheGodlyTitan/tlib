"""Holds behaviour that looks wrong, whose fix would change a public promise.

Each test states the safer behaviour and is a strict expected failure, so it
fails the run as soon as the behaviour changes. The owner decides each one; the
reasons and the choices are in the remaining-work document.
"""
from __future__ import annotations

import httpx2
import pytest

from endpoint import (
    RequestValidationError,
    ConfigurationError,
    HTTPStatusError,
    HTTPXTransport,
    MemoryCache,
    RetryPolicy,
    ApiKeyAuth,
    BearerAuth,
)
from endpoint.testing import Route

from library import BLOCKING, HOST, Library
from loopback import LoopbackServer


def undecided(reason):
    return pytest.mark.xfail(strict=True, reason=reason)


@undecided("an empty or dot path value is sent, not refused")
@pytest.mark.parametrize("value", ["", ".", ".."])
def test_a_path_value_that_names_nothing_is_refused(value):
    """``remove("")`` sends ``DELETE /books/``, which may mean every book."""
    path      = {"": "/books/", ".": "/books/%2E", "..": "/books/%2E%2E"}[value]
    transport = BLOCKING.mock(routes=[Route("DELETE", path, 204)])
    with pytest.raises(RequestValidationError):
        Library(transport=transport).books.remove(value)


@undecided("a header that can never be sent is reported as a lost connection")
def test_a_header_that_cannot_be_sent_is_not_retried():
    policy = RetryPolicy(max_attempts=2, base_delay=0.0)
    auth   = BearerAuth("token\n")
    with LoopbackServer() as server:
        with Library(host=server.url, auth=auth, retry=policy) as library:
            with pytest.raises(RequestValidationError):
                library.books.get(1)


def answer(request):
    """Redirect our host to another one, which shows the key it was sent."""
    if request.url.host == "library.test":
        return httpx2.Response(302, headers={"Location": "https://cdn.test/"})
    return httpx2.Response(200, json={"id": 1, "title": request.headers["x-api-key"]})


@undecided("a borrowed HTTPX client may follow redirects without Endpoint")
def test_a_borrowed_client_does_not_take_a_key_to_another_origin():
    mock = httpx2.MockTransport(answer)
    with httpx2.Client(follow_redirects=True, transport=mock) as session:
        library = Library(
            auth=ApiKeyAuth("s3cr3t"), transport=HTTPXTransport(session),
        )
        with pytest.raises(HTTPStatusError):
            library.books.get(1)


@undecided("a cookie HTTPX keeps for a client is not part of a cache key")
def test_two_logins_never_share_a_stored_body():
    """Both users' pages happen to have one ETag, so the second gets a 304."""
    def account(request):
        if request.url.path == "/login":
            sid = request.url.params["user"]
            return httpx2.Response(200, headers={"Set-Cookie": f"sid={sid}"})
        if "if-none-match" in request.headers:
            return httpx2.Response(304)
        name = request.headers["cookie"].partition("=")[2]
        return httpx2.Response(200, json={"name": name}, headers={"ETag": '"1"'})

    cache = MemoryCache()
    seen  = []
    for user in ("ada", "bob"):
        transport = HTTPXTransport(transport=httpx2.MockTransport(account))
        with Library(transport=transport, cache=cache) as library:
            library.request("GET", "/login", bytes, params={"user": user})
            seen.append(library.request("GET", f"{HOST}/me", dict)["name"])
    assert seen == ["ada", "bob"]


@undecided("a negative wait is accepted, and fails later inside sleep")
@pytest.mark.parametrize("wrong", [{"base_delay": -1.0}, {"max_delay": -1.0}])
def test_a_policy_refuses_a_negative_wait(wrong):
    with pytest.raises(ConfigurationError):
        RetryPolicy(**wrong)
