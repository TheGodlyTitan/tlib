"""Covers what a client refuses to be made with, and how it reads a URL."""
from __future__ import annotations
from decimal import Decimal
from fractions import Fraction
from math import inf
from typing import Any

import httpx2
import pytest

from endpoint import (
    RequestValidationError,
    AsyncHTTPXTransport,
    ConfigurationError,
    HTTPXTransport,
    RequestOptions,
    StdlibAdapter,
    NotFoundError,
    RetryBudget,
    RetryPolicy,
    BearerAuth,
    Resource,
    operation,
    mount,
    Request,
    Client,
)
from endpoint.testing import Route
from endpoint.transports.httpx_messages import send_kwargs

from library import AWAITED, BLOCKING, HOST, serve


class Items(Resource[dict]):
    PATH = "/items"

    @operation.get("/{id}")
    def get(self, id: int) -> dict: ...


@pytest.mark.parametrize("attributes, settings", [
    ({"HOST": "library.test"}, {}),
    ({"HOST": "ftp://library.test"}, {}),
    ({"HOST": "https://"}, {}),
    ({"HOST": "http://[bad"}, {}),
    ({"HOST": "https://library.test?key=1"}, {}),
    ({"HOST": "https://library.test#part"}, {}),
    ({"ERRORS": {"404": NotFoundError}}, {}),
    ({"ERRORS": {404: "missing"}}, {}),
    ({}, {"auth": "t0ken"}),
    ({}, {"auth": BearerAuth}),
    ({}, {"adapter": StdlibAdapter}),
    ({}, {"adapter": object()}),
    ({}, {"timeout": 0}),
    ({}, {"timeout": "3"}),
    ({}, {"deadline": -1}),
    ({}, {"deadline": float("nan")}),
    ({}, {"bound": {"nobody": 1}}),
])
def test_a_setting_that_could_never_work_is_refused(mode, attributes, settings):
    with pytest.raises(ConfigurationError) as caught:
        mode.library(mode.mock(), settings, **attributes)
    assert "t0ken" not in str(caught.value)


@pytest.mark.parametrize("value", [Fraction(5, 2), Decimal("2.5")])
def test_a_client_reads_a_time_limit_as_a_call_does(mode, value):
    library = mode.library(mode.mock(), {"timeout": value, "deadline": value})
    for held in (library.runtime.timeout, library.runtime.deadline):
        assert (held, type(held)) == (2.5, float)


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf")])
def test_a_retry_budget_must_be_a_real_amount(value):
    for name in ("capacity", "refill"):
        with pytest.raises(ConfigurationError, match=name):
            RetryBudget(**{name: value})


@pytest.mark.parametrize("setting, name", [
    (RetryBudget, "capacity"),
    (RetryBudget, "refill"),
    (RetryPolicy, "base_delay"),
    (RetryPolicy, "max_delay"),
])
@pytest.mark.parametrize("value", [
    10 ** 400,
    -10 ** 400,
    10 ** 5000,
    Fraction(10 ** 400),
    Decimal("sNaN"),
], ids=["huge", "negative", "unprintable", "fraction", "signalling"])
def test_a_retry_number_no_float_can_hold_is_refused(setting, name, value):
    with pytest.raises(ConfigurationError, match=f"{name} is not a number"):
        setting(**{name: value})


@pytest.mark.parametrize("delays", [
    {"base_delay": Decimal("0.5")},
    {"max_delay": Decimal("0.1")},
])
def test_a_decimal_retry_delay_is_waited(delays):
    wait = RetryPolicy(**delays).next_delay(1, None)
    assert isinstance(wait, float)
    assert 0 <= wait <= 0.5


def test_a_codec_is_found_in_any_case():
    class Upper:
        def decode(self, content: bytes, charset: str | None) -> Any:
            return {"id": 7}

        def encode(self, value: Any) -> bytes:
            return b""

    class Api(Client):
        CODECS = {"Application/X-Upper": Upper()}

    api = serve(Items, b"?", kind="application/x-upper", base=Api)
    assert api.c.get(1) == {"id": 7}


# ── URLs ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("path, values, below, whole", [
    ("/{id}", {"id": 1}, "/items/1", "/1"),
    (f"{HOST}/{{id}}", {"id": 1}, "/1", "/1"),
    (f"{HOST}/a?q={{x}}", {}, "/a?q={x}", "/a?q={x}"),
])
def test_a_path_and_a_complete_url_are_filled_alike(path, values, below, whole):
    api = serve(Items)
    assert api.c.url_for(path, values) == HOST + below
    assert api.url_for(path, values)   == HOST + whole
    api.request("GET", path, dict, path_params=values)
    assert api.transport.last.url == HOST + whole
    api.c.request("GET", path, dict, path_params=values)
    assert api.transport.last.url == HOST + below


@pytest.mark.parametrize("path", ["/{id}", f"{HOST}/{{id}}"])
def test_an_unknown_or_missing_path_value_is_refused(path):
    api = serve(Items)
    for owner in (api, api.c):
        with pytest.raises(RequestValidationError, match="no placeholder"):
            owner.url_for(path, {"id": 1, "nope": 2})
        with pytest.raises(RequestValidationError, match="missing"):
            owner.url_for(path, {})


@pytest.mark.parametrize("url", [
    f"{HOST}/items?page=2", "/items?page=2", "items?page=2",
])
def test_a_relative_link_is_followed_from_the_host(mode, url):
    transport = mode.mock(routes=[Route.json("GET", "/items", {})])
    library   = mode.library(transport)
    mode.run(lambda: library.follow(url, dict))
    assert transport.last.url == f"{HOST}/items?page=2"


def test_a_link_that_is_no_url_is_refused(mode):
    library = mode.library(mode.mock())
    with pytest.raises(RequestValidationError, match="not a valid URL"):
        mode.run(lambda: library.follow("//[bad", dict))


# ── Lent HTTPX Clients ───────────────────────────────────────────────────────

LENT = [
    (BLOCKING, HTTPXTransport, httpx2.Client),
    (AWAITED, AsyncHTTPXTransport, httpx2.AsyncClient),
]


@pytest.mark.parametrize("mode, transport, client", LENT)
def test_a_lent_client_takes_no_options(mode, transport, client):
    pool = client()
    for options in ({"timeout": 9}, {"verify": False}):
        with pytest.raises(ConfigurationError, match=next(iter(options))):
            transport(pool, **options)
    assert transport(pool).client is pool
    mode.run(pool.close if mode is BLOCKING else pool.aclose)

    made = transport()
    assert made.client.timeout.read == 30.0
    mode.run(made.close)


@pytest.mark.parametrize("mode, transport, client", LENT)
def test_a_closed_lent_client_is_an_endpoint_error(mode, transport, client):
    pool = client()
    mode.run(pool.close if mode is BLOCKING else pool.aclose)
    library = mode.library(transport(pool))
    for call in (library.books.get, library.books.text):
        with pytest.raises(ConfigurationError, match="client is closed"):
            mode.run(lambda: call(1))


# ── One Call Without A Default ───────────────────────────────────────────────

def test_none_turns_a_client_default_off_for_one_call(mode):
    transport = mode.mock(routes=[Route.json("POST", "/x", {})])
    library   = mode.library(
        transport,
        {"timeout": 5, "deadline": 60},
        HEADERS      = {"X-Team": "a", "X-Own": "b"},
        QUERY_PARAMS = {"format": "json", "page": "1"},
    )

    def send(**settings):
        mode.run(lambda: library.request("POST", "/x", dict, body={}, **settings))
        return transport.last

    plain = send()
    assert 0 < plain.timeout <= 5
    assert send(options=RequestOptions(timeout=None)).timeout > 5
    bare = send(options=RequestOptions(
        timeout  = None,
        deadline = None,
        headers  = {"x-team": None, "Content-Type": None, "X-New": "c"},
        params   = {"format": None, "page": "2"},
    ))
    assert bare.timeout is None
    assert dict(bare.headers) == {"X-Own": "b", "X-New": "c"}
    assert bare.query == (("page", "2"),)
    assert dict(send(headers={"X-Team": None}).headers) == {
        "Content-Type": "application/json", "X-Own": "b",
    }


def test_infinity_is_no_limit_at_all():
    for limit in (inf, 1e9, 10**400, 2_147_484):
        sent = send_kwargs(Request("GET", HOST, timeout=limit))
        assert sent["timeout"] is None
    assert send_kwargs(Request("GET", HOST, timeout=2e6))["timeout"] == 2e6
    assert send_kwargs(Request("GET", HOST, timeout=3.0))["timeout"] == 3.0
    assert "timeout" not in send_kwargs(Request("GET", HOST))


# ── Trailing Slashes ─────────────────────────────────────────────────────────

class Notes(Resource[dict]):
    PATH = "/{id}/notes/"

    @operation.get("/")
    def list(self) -> dict: ...

    @operation.get("/{note}/")
    def get(self, note: int) -> dict: ...


class Users(Resource[dict]):
    PATH = "/users/"

    @operation.get("/")
    def list(self) -> dict: ...

    @operation.get("/{id}")
    def bare(self, id: int) -> dict: ...

    @operation.get("/{id}/")
    def get(self, id: int) -> dict: ...

    @mount()
    def notes(self) -> Notes: ...


def test_a_path_ends_as_it_is_written():
    api = serve(Users)
    api.c.list()
    api.c.bare(1)
    api.c.get(1)
    api.c.bind(id=1).notes.list()
    api.c.bind(id=1).notes.get(2)
    api.c.request("GET", "/", dict)
    api.request("POST", "/users/", dict)
    api.request("POST", "/users", dict)
    assert api.transport.paths() == [
        "/users/", "/users/1", "/users/1/", "/users/1/notes/",
        "/users/1/notes/2/", "/users/", "/users/", "/users",
    ]


def test_options_hide_what_may_be_a_credential():
    secrets = {
        "idempotency_key": "k-secret",
        "headers":         {"Authorization": "h-secret"},
        "params":          {"key": "p-secret"},
    }
    options = RequestOptions(**secrets)
    with pytest.raises(RequestValidationError) as refused:
        RequestOptions(timeout=-1, **secrets)
    for text in (repr(options), str(options), str(refused.value)):
        assert "secret" not in text
