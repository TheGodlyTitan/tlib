"""Covers what an HTTPX client brings with it: cookies, headers and redirects.

HTTPX's own ``MockTransport`` answers, so the real transports run and nothing
is sent. Each test runs in both modes.
"""
from __future__ import annotations
from http.cookiejar import CookieJar
from fractions import Fraction
from decimal import Decimal
import pickle
import math
import copy

import httpx2
import pytest

from endpoint import (
    DeadlineExceededError,
    ConfigurationError,
    AsyncHTTPXTransport,
    HTTPStatusError,
    HTTPXTransport,
    TransportError,
    AsyncResource,
    MemoryCache,
    RetryPolicy,
    ApiKeyAuth,
    Response,
    Resource,
    Request,
    mount,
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


@pytest.mark.parametrize("away, domain", [
    ("https://cdn.test/me",          ""),
    ("https://cdn.test/me",          "cdn.test"),
    ("https://library.test:8443/me", "library.test"),
    ("http://library.test/me",       "library.test"),
    ("https://sub.library.test/me",  ".library.test"),
])
@pytest.mark.parametrize("streamed", [False, True])
def test_no_given_cookie_leaves_the_clients_origin(mode, wire, away, domain, streamed):
    """Redirected there, redirected back, and by a followed link."""
    jar = httpx2.Cookies()
    jar.set("sid", "ada", domain=domain)
    seen = {}

    def answer(request):
        seen[str(request.url)] = request.headers.get("cookie")
        if request.url.path == "/go":
            return httpx2.Response(302, headers={"Location": away})
        if str(request.url) == away:
            return httpx2.Response(302, headers={"Location": f"{HOST}/back"})
        return httpx2.Response(200, stream=httpx2.ByteStream(b"{}"))

    transport = wire(transport=httpx2.MockTransport(answer), cookies=jar)
    library   = mode.library(transport, MAX_REDIRECTS=2)

    def get(call, url):
        if streamed:
            mode.read(lambda: call(url, mode.stream))
        else:
            mode.run(lambda: call(url, dict))

    get(lambda url, kind: library.request("GET", url, kind), "/go")
    own = None if domain == "cdn.test" else "sid=ada"
    assert seen == {f"{HOST}/go": own, away: None, f"{HOST}/back": None}
    seen.clear()
    get(library.follow, away)
    assert seen == {away: None, f"{HOST}/back": None}


def test_a_given_cookie_goes_to_a_components_host(mode, wire, site):
    base = Resource if mode is BLOCKING else AsyncResource
    part = type("Part", (base,), {"HOST": "https://cdn.test"})

    def cdn(self): ...

    cdn.__annotations__ = {"return": part}
    jar = httpx2.Cookies()
    jar.set("sid", "ada", domain="cdn.test")
    transport = wire(transport=httpx2.MockTransport(site), cookies=jar)
    library   = mode.library(transport, cdn=mount()(cdn))
    mode.run(lambda: library.cdn.request("GET", "/me", dict))
    assert site.cookies() == ["sid=ada"]


@pytest.mark.parametrize("away", [
    "https://cdn.test/me", "http://library.test/me",
])
def test_a_lent_clients_cookies_go_where_it_sends_them(
    mode, wire, site, session, away,
):
    jar = httpx2.Cookies()
    jar.set("sid", "ada", domain=httpx2.URL(away).host)
    library = mode.library(wire(session(cookies=jar)))
    mode.run(lambda: library.follow(away, dict))
    assert site.cookies() == ["sid=ada"]


@pytest.mark.parametrize("given", [{}, {"Cookie": "a=1"}])
def test_a_foreign_request_keeps_only_a_cookie_it_names(mode, wire, site, given):
    transport = wire(
        transport = httpx2.MockTransport(site),
        headers   = {"Cookie": "th=1"},
        cookies   = {"sid": "ada"},
    )
    request = Request("GET", HOST, headers=given, is_foreign=True)
    mode.run(lambda: transport.send(request))
    assert site.cookies() == [given.get("Cookie")]


@pytest.fixture(params=["send", "stream"])
def seen(request, mode):
    """Return a function giving what one transport puts on the wire."""
    def ask(transport, asked, sent):
        call = getattr(transport, request.param)
        mode.run(lambda: call(asked))
        return sent[-1]

    return ask


SHOWN = ("authorization", "proxy-authorization", "x-api-key", "cookie")
FIXED = {
    "headers": {**dict.fromkeys(SHOWN, "S"), "X-App": "a", "User-Agent": "u"},
    "auth":    ("me", "S"),
    "params":  {"key": "S"},
}


def shown(sent):
    """Return the credential headers and the query of a sent request."""
    names = {name for name in SHOWN if name in sent.headers}
    return names, sent.url.raw_path.partition(b"?")[2]


@pytest.mark.parametrize("names, own", [
    (["headers"], (set(SHOWN), b"")),
    (["auth"], ({"authorization"}, b"")),
    (["params"], (set(), b"key=S")),
    (["headers", "auth", "params"], (set(SHOWN), b"key=S")),
])
def test_no_credential_of_endpoints_transport_leaves_the_clients_origin(
    mode, carrying, seen, names, own,
):
    """A client passed in sends its own wherever it would by itself."""
    sent      = []
    options   = {name: FIXED[name] for name in names}
    transport = carrying(numbered(sent), **options)
    assert shown(seen(transport, Request("GET", HOST), sent)) == own

    away = seen(transport, Request("GET", HOST, is_foreign=True), sent)
    assert shown(away) == ((set(), b"") if transport.owns_client else own)
    if "headers" in names:
        assert (away.headers["x-app"], away.headers["user-agent"]) == ("a", "u")


def test_a_foreign_request_keeps_the_credentials_it_names(mode, wire, seen):
    sent      = []
    transport = wire(transport=numbered(sent), **FIXED)
    given     = dict.fromkeys(SHOWN, "own")
    asked     = Request("GET", f"{HOST}/?key=own&", headers=given, is_foreign=True)
    found     = seen(transport, asked, sent)
    assert {name: found.headers[name] for name in SHOWN} == given
    assert shown(found)[1] == b"key=own&"

    login = Request("GET", "https://ada:pw@a.test/", is_foreign=True)
    found = seen(transport, login, sent)
    assert found.headers["authorization"] == "Basic YWRhOnB3"


@pytest.mark.parametrize("query", ["", "?", "?a=1&&b", "?a=%2f+x"])
def test_a_foreign_urls_query_is_sent_as_given(mode, wire, seen, query):
    sent      = []
    transport = wire(transport=numbered(sent), params={"key": "S"})
    asked     = Request("GET", f"https://cdn.test/f{query}", is_foreign=True)
    found     = seen(transport, asked, sent)
    assert found.url.raw_path.decode() == f"/f{query}"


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


def numbered(sent):
    """Return the ``MockTransport`` of an API whose every page is ``"1"``.

    A page names the credential it was asked with. Each request is added to
    `sent`.
    """
    def answer(request):
        sent.append(request)
        if "if-none-match" in request.headers:
            return httpx2.Response(304)
        shown = request.headers.get("authorization")
        name  = shown or request.headers.get("x-api-key", "nobody")
        return httpx2.Response(200, json={"name": name}, headers={"ETag": '"1"'})

    return httpx2.MockTransport(answer)


@pytest.fixture(params=["lent", "made"])
def carrying(request, mode, wire):
    """Return a maker of transports whose HTTPX client has given options."""
    kind = httpx2.Client if mode is BLOCKING else httpx2.AsyncClient

    def build(answers, **options):
        if request.param == "made":
            return wire(transport=answers, **options)
        return wire(kind(transport=answers, **options))

    return build


@pytest.mark.parametrize("options", [
    lambda user: {"headers": {"Authorization": user}},
    lambda user: {"headers": {"X-Api-Key": user}},
    lambda user: {"auth": (user, "")},
])
def test_two_credentials_of_httpx_clients_never_share_a_stored_body(
    mode, carrying, name, options,
):
    cache = MemoryCache()
    seen  = []
    for user in ("ada", "bob"):
        transport = carrying(numbered([]), **options(user))
        library   = mode.library(transport, {"cache": cache})
        seen += [name(library), name(library)]
    assert seen[0] == seen[1] != seen[2] == seen[3]
    assert len(cache) == 0


@pytest.mark.parametrize("host, options, reused", [
    (HOST,                          {},                         True),
    (HOST,                          {"headers": {"X-App": "a"}}, True),
    ("https://ada:p%40s@api.test",  {},                         True),
    ("https://ada@api.test",        {},                         True),
    ("https://ada:p%40s@api.test",  {"auth": ("bob", "")},      False),
])
def test_only_a_credential_httpx_added_keeps_a_page_out_of_the_store(
    mode, carrying, name, host, options, reused,
):
    """HTTPX signs with a login in the URL, which the key already holds."""
    sent    = []
    library = mode.library(
        carrying(numbered(sent), **options),
        {"cache": MemoryCache(), "host": host},
    )
    assert name(library) == name(library)
    assert ["if-none-match" in one.headers for one in sent] == [False, reused]


def test_a_credential_the_request_names_twice_is_its_own():
    """HTTPX joins two spellings of one name, and the key holds both."""
    own = {"X-Api-Key": "a", "x-api-key": "b"}
    raw = httpx2.Response(200, request=httpx2.Request("GET", HOST, headers=own))
    assert build_response(raw, Request("GET", HOST, headers=own)).cacheable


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


# ── Timeouts ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("seconds", [Decimal("2.5"), Fraction(5, 2)])
def test_a_number_a_socket_refuses_reaches_httpx_as_a_float(wire, seconds):
    waits = wire(timeout=seconds).client.timeout
    assert (type(waits.read), waits.read) == (float, 2.5)


@pytest.mark.parametrize("given", [
    httpx2.Timeout(3, connect=1), (1, 3, 3, 3), 2.5, 2_147_483,
])
def test_any_other_timeout_reaches_httpx_as_given(wire, given):
    assert wire(timeout=given).client.timeout == httpx2.Timeout(given)


@pytest.mark.parametrize("given", [
    math.inf, Decimal("inf"), 10**400, 10**20, 2_147_484,
])
def test_a_transport_timeout_longer_than_a_socket_holds_is_none(wire, given):
    assert wire(timeout=given).client.timeout == httpx2.Timeout(None)


@pytest.mark.parametrize("given", [
    0, -1, -0.5, math.nan, -math.inf, -(10**400), Decimal("nan"), Fraction(-1, 2),
])
def test_a_transport_timeout_no_call_could_keep_is_refused(wire, given):
    with pytest.raises(ConfigurationError, match="timeout= must be a positive"):
        wire(timeout=given)


def test_a_host_header_of_the_transport_stays_with_its_own_server(
    mode, carrying, seen,
):
    """A client passed in sends its own wherever it would by itself."""
    sent      = []
    transport = carrying(numbered(sent), headers={"Host": "site.test"})
    assert seen(transport, Request("GET", HOST), sent).headers["host"] == "site.test"

    for url, name in (
        ("https://cdn.test/f", "cdn.test"), ("https://cdn.test:8/f", "cdn.test:8"),
    ):
        away = seen(transport, Request("GET", url, is_foreign=True), sent)
        assert away.headers.get_list("host") == [
            name if transport.owns_client else "site.test",
        ]
        named = Request("GET", url, headers={"Host": "own"}, is_foreign=True)
        assert seen(transport, named, sent).headers["host"] == "own"
