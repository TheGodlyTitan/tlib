"""Covers the engine's decisions one at a time, without sending anything.

The tests that send a whole call are in `test_reliability.py`,
`test_renewal.py`, `test_sessions.py` and `test_execution.py`.
"""
from __future__ import annotations
from dataclasses import replace
import io

import pytest

from endpoint import (
    RequestValidationError,
    InternalServerError,
    RequestOptions,
    RateLimitError,
    StdlibAdapter,
    RetryBudget,
    RetryPolicy,
    Response,
    Request,
)
from endpoint.engine import Runtime, accepts_any_2xx, Call
from endpoint.engine.attempts import retry_delay
from endpoint.engine.hops import is_refused
from endpoint.engine.redirects import (
    leave_origin,
    reads_again,
    redirect_request,
    redirect_url,
)
from endpoint.engine.requests import (
    resolve_headers,
    resolve_key,
    resolve_params,
)


URL = "https://a.test/v1/x"


class Unseekable(io.BytesIO):
    """A reader that cannot go back, as a socket's cannot."""

    def seekable(self):
        return False


def make_runtime(**settings):
    return Runtime(None, "https://a.test", StdlibAdapter(), **settings)


def make_call(method="GET", retry=None, errors=None, **fields):
    return Call(
        Request(method, URL, **fields),
        accepts_any_2xx,
        retry  = retry,
        errors = errors or {},
    )


# ── Redirects ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("location, url", [
    ("y",                     "https://a.test/v1/y"),
    ("/y?q=1",                "https://a.test/y?q=1"),
    ("//b.test/y",            "https://b.test/y"),
    ("HTTP://b.test/y",       "HTTP://b.test/y"),
    ("http://b.test:8080/",   "http://b.test:8080/"),
    ("http://b.test:+80/",    "http://b.test:+80/"),
    ("http://[::1]:80/",      "http://[::1]:80/"),
    ("http://10.0.0.1/",      "http://10.0.0.1/"),
    ("http://u:p@b.test/",    "http://u:p@b.test/"),
    ("http://b.test:eighty/", None),
    ("http://999.0.0.1/",     None),
    ("http://[::zz]/",        None),
    ("http://[::1",           None),
    ("ftp://b.test/",         None),
    ("mailto:me@b.test",      None),
])
def test_a_location_is_an_address_or_refused(location, url):
    assert redirect_url(URL, location) == url


@pytest.mark.parametrize("method, status, followed", [
    ("GET",    301, "GET"),
    ("GET",    303, "GET"),
    ("HEAD",   307, "HEAD"),
    ("POST",   303, "GET"),
    ("DELETE", 303, "GET"),
    ("POST",   301, None),
    ("PUT",    308, None),
    ("GET",    300, None),
    ("GET",    304, None),
])
def test_only_a_303_changes_a_mutation_into_a_get(method, status, followed):
    request  = Request(method, URL, params=(("q", "1"),))
    response = Response(status, {"Location": "/y"})
    found    = redirect_request(request, response)
    assert (found and found.method) == followed
    if found is not None:
        assert (found.url, found.params) == ("https://a.test/y", ())


def test_a_303_leaves_the_body_and_what_describes_it():
    request = Request(
        "POST", URL,
        headers = {"Content-Type": "text/plain", "Digest": "x", "X-Kept": "1"},
        content = b"body",
    )
    found = redirect_request(request, Response(303, {"Location": "/y"}))
    assert found is not None
    assert (dict(found.headers), found.content) == ({"X-Kept": "1"}, None)


def test_another_origin_sees_no_credential_and_no_host():
    request = Request("GET", URL, headers={
        "authorization": "Bearer t", "Cookie": "s=1", "X-Api-Key": "k",
        "HOST": "a.test", "Accept": "text/plain",
    })
    bare = leave_origin(request)
    assert dict(bare.headers) == {"Accept": "text/plain"}
    assert bare.is_foreign and not request.is_foreign


@pytest.mark.parametrize("fields, expected", [
    ({}, True),
    ({"content": b"x"}, True),
    ({"content": iter([b"x"])}, False),
    ({"content": io.BytesIO(b"x")}, False),
    ({"files": (("f", b"x"),)}, True),
    ({"files": (("f", io.BytesIO(b"x")),)}, True),
    ({"files": (("f", Unseekable(b"x")),)}, False),
    ({"files": (("f", ("n", Unseekable(b"x"))),)}, False),
], ids=[
    "none", "bytes", "iterator", "file", "part", "file part",
    "unseekable part", "named unseekable part",
])
def test_a_body_is_read_again_only_from_its_start(fields, expected):
    assert reads_again(Request("GET", URL, **fields)) is expected


# ── Renewal ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("status, content, expected", [
    (401, None,          True),
    (401, b"x",          True),
    (401, iter([b"x"]),  False),
    (403, None,          False),
    (200, None,          False),
], ids=["401", "bytes", "iterator", "403", "200"])
def test_a_refused_login_is_one_that_can_be_repeated(status, content, expected):
    call = make_call()
    sent = replace(call.request, content=content)
    assert is_refused(call, sent, Response(status)) is expected


def test_a_401_the_call_accepts_is_not_a_refusal():
    call = replace(make_call(), accepts=lambda status: status == 401)
    assert not is_refused(call, call.request, Response(401))


# ── Retries ──────────────────────────────────────────────────────────────────

NOW = RetryPolicy(max_attempts=3, base_delay=0.0)


@pytest.mark.parametrize("call, head, delay", [
    (make_call(),                             None,          0.0),
    (make_call(),                             Response(503), 0.0),
    (make_call(),                             Response(404), None),
    (make_call("POST"),                       Response(503), None),
    (make_call("POST", retry=True),           Response(503), 0.0),
    (make_call("POST", idempotency_key="k"),  Response(503), 0.0),
    (make_call(retry=False),                  Response(503), None),
    (make_call(content=iter([b"x"])),         None,          None),
    (make_call(errors={403: RateLimitError}), Response(403), 0.0),
    (make_call(errors={403: InternalServerError}), Response(403), None),
], ids=[
    "no answer", "503", "404", "post", "post allowed", "keyed post",
    "retry off", "one-shot body", "403 as a rate limit", "403 as another error",
])
def test_a_retry_needs_a_call_and_a_failure_that_allow_it(call, head, delay):
    runtime = make_runtime(retry=NOW)
    assert retry_delay(runtime, call, 1, head, None) == delay
    assert retry_delay(runtime, call, 3, head, None) is None
    assert retry_delay(make_runtime(), call, 1, head, None) is None


@pytest.mark.parametrize("left, delay", [(5.0, None), (4.0, None), (5.1, 5.0)])
def test_a_wait_that_reaches_the_deadline_is_not_begun(clock, left, delay):
    budget  = RetryBudget(capacity=1)
    runtime = make_runtime(retry=RetryPolicy(budget=budget))
    head    = Response(503, {"Retry-After": "5"})
    found   = retry_delay(runtime, make_call(), 1, head, clock.now + left)
    assert found == delay
    assert budget.tokens == (1 if delay is None else 0)


def test_an_empty_budget_stops_retries():
    runtime = make_runtime(retry=replace(NOW, budget=RetryBudget(capacity=1)))
    delays  = [
        retry_delay(runtime, make_call(), 1, None, None) for _ in range(2)
    ]
    assert delays == [0.0, None]


# ── Requests ─────────────────────────────────────────────────────────────────

JSON  = "application/json"
TYPED = {"Content-Type": JSON}


@pytest.mark.parametrize("own, media, headers, options, expected", [
    ({}, JSON, {}, {}, JSON),
    ({"content-type": "a/json"}, JSON, {}, {}, "a/json"),
    ({"content-type": "a/json"}, "text/csv", {}, {}, "text/csv"),
    ({"content-type": "a/json"}, JSON, {"Content-type": "b/b"}, {}, "b/b"),
    ({}, JSON, {"Content-type": "b/b"}, {"CONTENT-TYPE": "c/c"}, "c/c"),
    ({}, JSON, {}, {"CONTENT-TYPE": None}, None),
])
def test_a_header_comes_from_the_source_nearest_the_call(
    own, media, headers, options, expected,
):
    merged = resolve_headers(
        make_runtime(headers=own), {"Content-Type": media}, media, headers,
        RequestOptions(headers=options),
    )
    assert list(merged.values()) == ([] if expected is None else [expected])


@pytest.mark.parametrize("method, headers, given, expected", [
    ("POST",  {},                  "k",  "k"),
    ("POST",  {"idem-key": "h"},   "k",  "k"),
    ("POST",  {"idem-key": "h"},   None, "h"),
    ("GET",   {"idem-key": "h"},   None, "h"),
    ("GET",   {},                  None, None),
    ("PUT",   {},                  None, None),
])
def test_a_key_is_the_callers_or_the_headers(method, headers, given, expected):
    runtime = make_runtime(idempotency_header="Idem-Key")
    options = RequestOptions(idempotency_key=given)
    assert resolve_key(runtime, method, headers, options) == expected


def test_a_key_is_made_afresh_for_each_mutation_without_one():
    runtime = make_runtime(idempotency_header="Idem-Key")
    options = RequestOptions()
    keys    = {resolve_key(runtime, "patch", {}, options) for _ in range(2)}
    assert len(keys) == 2 and None not in keys


@pytest.mark.parametrize("header, headers, given, message", [
    ("Idem-Key", {},               "",  "is empty"),
    ("Idem-Key", {"idem-key": ""}, None, "is empty"),
    (None,       {},               "k", "declares no IDEMPOTENCY_HEADER"),
    (None,       {},               "",  "declares no IDEMPOTENCY_HEADER"),
])
def test_a_key_that_protects_nothing_is_refused(header, headers, given, message):
    runtime = make_runtime(idempotency_header=header)
    options = RequestOptions(idempotency_key=given)
    with pytest.raises(RequestValidationError, match=message):
        resolve_key(runtime, "POST", headers, options)


def test_a_client_with_no_key_header_ignores_one_like_it():
    headers = {"Idempotency-Key": "h"}
    assert resolve_key(make_runtime(), "POST", headers, RequestOptions()) is None


@pytest.mark.parametrize("query, options, defaults, expected", [
    ([], {}, True, [("lang", "en"), ("v", "1")]),
    ([], {}, False, []),
    ([("v", "2")], {}, True, [("lang", "en"), ("v", "2")]),
    ([("v", "2"), ("v", "3")], {}, True,
     [("lang", "en"), ("v", "2"), ("v", "3")]),
    ([("v", "2")], {"v": "9"}, True, [("lang", "en"), ("v", "9")]),
    ([("q", "x")], {"lang": None}, True, [("v", "1"), ("q", "x")]),
])
def test_a_parameter_comes_from_the_source_nearest_the_call(
    query, options, defaults, expected,
):
    runtime = make_runtime(query_params=(("lang", "en"), ("v", "1")))
    given   = RequestOptions(params=options)
    found   = resolve_params(runtime, query, given, defaults)
    assert list(found) == expected
