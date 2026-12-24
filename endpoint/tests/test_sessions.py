"""Covers what an HTTPX client brings with it: cookies, headers and redirects.

HTTPX's own ``MockTransport`` answers, so the real transports run and nothing
is sent. Each test runs in both modes.
"""
from __future__ import annotations
from http.cookiejar import CookieJar
import pickle
import copy

import httpx2
import pytest

from endpoint import (
    DeadlineExceededError,
    AsyncHTTPXTransport,
    HTTPStatusError,
    HTTPXTransport,
    TransportError,
    MemoryCache,
    RetryPolicy,
    ApiKeyAuth,
    Response,
    Request,
)
from endpoint.transports.httpx_messages import build_response

from library import BLOCKING, HOST


class Site:
    """Answers like a site whose every page has one ``ETag``.

    ``/login`` sets a cookie, ``/me`` names whoever the cookie belongs to, and
    ``/go`` redirects to another host.
    """

    def __init__(self):
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        path = request.url.path
        if path == "/login":
            sid = request.url.params["user"]
            return httpx2.Response(200, headers={"Set-Cookie": f"sid={sid}"})
        if path == "/go":
            return httpx2.Response(302, headers={"Location": "https://cdn.test/me"})
        if "if-none-match" in request.headers:
            return httpx2.Response(304)
        name = request.headers.get("cookie", "=nobody").partition("=")[2]
        return httpx2.Response(200, json={"name": name}, headers={"ETag": '"1"'})

    def cookies(self):
        """Return the ``Cookie`` header each request carried."""
        return [request.headers.get("cookie") for request in self.requests]


@pytest.fixture
def site():
    return Site()


@pytest.fixture
def wire(mode):
    """Return the mode's transport class."""
    return HTTPXTransport if mode is BLOCKING else AsyncHTTPXTransport


@pytest.fixture
def session(mode, site):
    """Return a maker of HTTPX clients answered by `site`."""
    kind = httpx2.Client if mode is BLOCKING else httpx2.AsyncClient
    return lambda **options: kind(transport=httpx2.MockTransport(site), **options)


@pytest.fixture
def name(mode):
    """Return a function giving the name ``/me`` answers a library with."""
    return lambda library: mode.run(
        lambda: library.request("GET", "/me", dict),
    )["name"]


def login(mode, library, user):
    mode.run(lambda: library.request("GET", "/login", bytes, params={"user": user}))


# ── Cookies ──────────────────────────────────────────────────────────────────

def test_endpoints_own_transport_keeps_no_cookie(mode, wire, site, name):
    transport = wire(transport=httpx2.MockTransport(site))
    library   = mode.library(transport)
    login(mode, library, "ada")
    assert name(library) == "nobody"
    assert site.cookies() == [None, None]


def test_two_logins_never_share_a_stored_body(mode, wire, session, name):
    """Both users' pages have one ETag, so a shared entry would answer both."""
    cache = MemoryCache()
    seen  = []
    for user in ("ada", "bob"):
        library = mode.library(wire(session()), {"cache": cache})
        login(mode, library, user)
        seen += [name(library), name(library)]
    assert seen == ["ada", "ada", "bob", "bob"]
    assert len(cache) == 0


def test_a_page_stored_without_a_cookie_is_not_given_to_a_login(
    mode, wire, site, session, name,
):
    cache     = MemoryCache()
    anonymous = mode.library(wire(session()), {"cache": cache})
    assert name(anonymous) == "nobody"

    library = mode.library(wire(session()), {"cache": cache})
    login(mode, library, "ada")
    assert name(library) == "ada"
    asked = ["if-none-match" in sent.headers for sent in site.requests[-2:]]
    assert asked == [True, False]
    assert name(anonymous) == "nobody"
    assert "if-none-match" in site.requests[-1].headers


@pytest.mark.parametrize("options", [
    {"headers": {"Cookie": "sid=ada"}}, {"cookies": {"sid": "ada"}},
])
def test_a_cookie_set_on_a_session_keeps_its_page_out_of_the_store(
    mode, wire, session, name, options,
):
    cache = MemoryCache()
    assert name(mode.library(wire(session()), {"cache": cache})) == "nobody"
    before  = len(cache)
    library = mode.library(wire(session(**options)), {"cache": cache})
    assert name(library) == "ada"
    assert len(cache) == before == 1


def test_a_cookie_sent_before_a_redirect_counts(mode, wire, site, session):
    """The last host sees no cookie, but the first one chose it by its own."""
    jar = httpx2.Cookies()
    jar.set("sid", "ada", domain="library.test")
    cache   = MemoryCache()
    library = mode.library(
        wire(session(cookies=jar)), {"cache": cache}, MAX_REDIRECTS=1,
    )
    found = mode.run(lambda: library.request("GET", "/go", dict))
    assert found == {"name": "nobody"}
    assert site.cookies() == ["sid=ada", None]
    assert len(cache) == 0


def test_a_cookie_endpoint_was_given_is_part_of_the_key(
    mode, wire, site, session, name,
):
    cache = MemoryCache()
    for user in ("ada", "bob"):
        library = mode.library(wire(session()), {
            "cache": cache, "headers": {"Cookie": f"sid={user}"},
        })
        assert [name(library), name(library)] == [user, user]
    assert len(cache) == 2
    assert ["if-none-match" in sent.headers for sent in site.requests] == [
        False, True, False, True,
    ]


def test_cookies_given_to_endpoints_transport_are_sent_but_not_added_to(
    mode, wire, site, name,
):
    jar   = CookieJar()
    given = httpx2.Cookies(jar)
    given.set("theme", "dark")
    cache     = MemoryCache()
    transport = wire(transport=httpx2.MockTransport(site), cookies=jar)
    library   = mode.library(transport, {"cache": cache})
    login(mode, library, "ada")
    assert name(library) == "dark"
    assert site.cookies() == ["theme=dark", "theme=dark"]
    assert len(cache) == 0
    assert [cookie.name for cookie in jar] == ["theme"]


@pytest.mark.parametrize("domain, kept", [("", "sid=ada"), ("library.test", None)])
def test_a_response_can_expire_only_a_given_cookie_that_has_a_domain(
    mode, wire, domain, kept,
):
    jar = httpx2.Cookies()
    jar.set("sid", "ada", domain=domain)
    seen = []

    def answer(request):
        seen.append(request.headers.get("cookie"))
        return httpx2.Response(200, headers={"Set-Cookie": "sid=; Max-Age=0; Path=/"})

    transport = wire(transport=httpx2.MockTransport(answer), cookies=jar)
    for _ in range(2):
        mode.run(lambda: transport.send(Request("GET", HOST)))
    assert seen == ["sid=ada", kept]


@pytest.mark.parametrize("away", [
    "https://cdn.test/me", "http://library.test/me", "https://library.test:8443/me",
])
def test_a_cookie_with_no_domain_stays_on_the_clients_origin(mode, wire, away):
    jar = httpx2.Cookies()
    jar.set("free", "1")
    jar.set("cdn", "2", domain="cdn.test")
    seen = {}

    def answer(request):
        seen[str(request.url)] = request.headers.get("cookie", "")
        if request.url.path == "/go":
            return httpx2.Response(302, headers={"Location": away})
        if str(request.url) == away:
            return httpx2.Response(302, headers={"Location": f"{HOST}/back"})
        return httpx2.Response(200, json={})

    transport = wire(transport=httpx2.MockTransport(answer), cookies=jar)
    library   = mode.library(transport, MAX_REDIRECTS=2)
    mode.run(lambda: library.request("GET", "/go", dict))
    off = "cdn=2" if "cdn.test" in away else ""
    assert seen == {f"{HOST}/go": "free=1", away: off, f"{HOST}/back": ""}
    seen.clear()
    mode.run(lambda: library.follow("https://other.test/me", dict))
    assert seen == {"https://other.test/me": ""}


def test_a_lent_clients_cookies_go_where_it_sends_them(mode, wire, site, session):
    library = mode.library(wire(session(cookies={"sid": "ada"})))
    mode.run(lambda: library.follow("https://cdn.test/me", dict))
    assert site.cookies() == ["sid=ada"]


def test_a_cookie_header_of_the_transports_own_is_left_as_it_is(mode, wire, site):
    transport = wire(transport=httpx2.MockTransport(site), headers={"Cookie": "a=1"})
    mode.run(lambda: mode.library(transport).follow("https://cdn.test/me", dict))
    assert site.cookies() == ["a=1"]


@pytest.mark.parametrize("copied", [
    copy.copy, copy.deepcopy, lambda request: pickle.loads(pickle.dumps(request)),
    lambda request: request.with_headers({"X": "1"}),
    lambda request: request.with_params([("a", "1")]),
])
def test_a_copy_of_a_foreign_request_is_still_foreign(copied):
    assert copied(Request("GET", HOST, is_foreign=True)).is_foreign
    assert not copied(Request("GET", HOST)).is_foreign


def test_asking_again_stays_within_the_deadline(mode, wire, site, session, clock):
    cache = MemoryCache()
    mode.run(lambda: mode.library(
        wire(session()), {"cache": cache},
    ).request("GET", "/me", dict))

    def slow(_):
        clock.now += 3.0

    def library(deadline):
        return mode.library(wire(session(cookies={"sid": "ada"})), {
            "cache": cache, "deadline": deadline, "on_response": slow,
        })

    site.requests.clear()
    assert mode.run(lambda: library(5.0).request("GET", "/me", dict)) == {
        "name": "ada",
    }
    allowed = [sent.extensions["timeout"]["read"] for sent in site.requests]
    assert allowed == [5.0, 2.0]

    with pytest.raises(DeadlineExceededError):
        mode.run(lambda: library(2.0).request("GET", "/me", dict))


def test_a_response_says_whether_a_cookie_of_the_clients_own_was_sent():
    def answered(own, sent):
        raw = httpx2.Response(200, request=httpx2.Request("GET", HOST, headers=sent))
        return build_response(raw, Request("GET", HOST, headers=own)).cacheable

    assert Response(200).cacheable
    assert answered({}, {})
    assert answered({"cookie": "a=1"}, {"Cookie": "a=1"})
    assert not answered({}, {"Cookie": "a=1"})
    assert not answered({"Cookie": "a=1"}, {"Cookie": "a=1; b=2"})


@pytest.mark.parametrize("streamed", [False, True])
def test_a_header_sent_twice_keeps_both_values(mode, wire, streamed):
    links  = [("Link", "<a>; rel=prev"), ("Link", "<b>; rel=next")]
    kind   = httpx2.Client if mode is BLOCKING else httpx2.AsyncClient
    answer = httpx2.MockTransport(lambda request: httpx2.Response(
        200, headers=links, stream=httpx2.ByteStream(b""),
    ))
    transport = wire(kind(transport=answer))
    send      = transport.stream if streamed else transport.send

    found = mode.run(lambda: send(Request("GET", HOST)))
    head  = found.response if streamed else found
    assert head.headers["link"] == "<a>; rel=prev, <b>; rel=next"


# ── Redirects ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("kind", [dict, "stream"])
def test_a_borrowed_client_does_not_take_a_key_to_another_origin(
    mode, wire, site, session, kind,
):
    borrowed = session(follow_redirects=True)
    library  = mode.library(wire(borrowed), {"auth": ApiKeyAuth("s3cr3t")})
    response = mode.stream if kind == "stream" else kind
    with pytest.raises(HTTPStatusError) as caught:
        mode.run(lambda: library.request("GET", "/go", response))
    assert caught.value.status_code == 302
    assert [sent.url.host for sent in site.requests] == ["library.test"]
    assert borrowed.follow_redirects is True


def test_endpoints_own_transport_does_not_follow_for_itself(mode, wire, site):
    transport = wire(transport=httpx2.MockTransport(site), follow_redirects=True)
    with pytest.raises(HTTPStatusError):
        mode.run(lambda: mode.library(transport).request("GET", "/go", dict))
    assert len(site.requests) == 1


@pytest.mark.parametrize("follows", [False, True])
def test_endpoints_own_limit_applies_whatever_the_client_says(
    mode, wire, site, session, follows,
):
    seen    = []
    library = mode.library(wire(session(follow_redirects=follows)), {
        "auth":       ApiKeyAuth("s3cr3t"),
        "on_request": lambda request: seen.append(request.url),
    }, MAX_REDIRECTS=1)
    assert mode.run(lambda: library.request("GET", "/go", dict)) == {"name": "nobody"}
    assert ["x-api-key" in sent.headers for sent in site.requests] == [True, False]
    assert seen == [f"{HOST}/go", "https://cdn.test/me"]


# ── Requests HTTPX refuses ───────────────────────────────────────────────────

def test_a_protocol_error_that_is_not_about_a_header_is_still_repeated(mode, wire):
    """HTTP/2 raises one for a connection that ended, which may pass."""
    tries = []

    def answer(request):
        tries.append(request)
        if len(tries) == 1:
            raise httpx2.LocalProtocolError("Invalid input in state CLOSED")
        return httpx2.Response(200, json={})

    transport = wire(transport=httpx2.MockTransport(answer))
    policy    = RetryPolicy(max_attempts=2, base_delay=0.0)
    library   = mode.library(transport, {"retry": policy})
    assert mode.run(lambda: library.request("GET", "/", dict)) == {}
    del tries[:]
    with pytest.raises(TransportError):
        mode.run(lambda: mode.library(transport).request("GET", "/", dict))
