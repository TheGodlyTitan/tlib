"""Covers the Stripe example: mutations, retries and structured errors.

Nothing here reaches Stripe. The key is a placeholder of the right shape.
"""
from __future__ import annotations
from pathlib import Path
from urllib.parse import parse_qsl

import pytest

from endpoint import (
    AuthenticationError,
    ConfigurationError,
    InternalServerError,
    RequestOptions,
    TransportError,
    HTTPStatusError,
    BadRequestError,
    RateLimitError,
    ForbiddenError,
    ConflictError,
    NotFoundError,
    ResponseValidationError,
)
from endpoint.testing import MockTransport, Route, uncalled_operations
from stripe import (
    CreatePaymentIntent,
    IdempotencyError,
    CreateCustomer,
    StripeError,
    StripeRetry,
    CardError,
    Customer,
    Deleted,
    Stripe,
)


FIXTURES  = Path(__file__).parent / "fixtures"
KEY       = "sk_test_placeholder"
CUSTOMERS = "/v1/customers"
INTENTS   = "/v1/payment_intents"
ADA       = CreateCustomer(email="ada@example.com", metadata={"plan": "pro"})


def answer(
    method: str, path: str, name: str, status: int = 200, **headers: str,
) -> Route:
    """Return a route serving one fixture."""
    named = {k.replace("_", "-"): v for k, v in headers.items()}
    return Route(
        method, path, status, (FIXTURES / f"{name}.json").read_bytes(),
        {"content-type": "application/json", **named},
    )


def stripe(*script: Route | Exception) -> tuple[Stripe, MockTransport]:
    """Return a client that answers from `script`, and its transport."""
    transport = MockTransport()
    transport.script(*script)
    retry = StripeRetry(base_delay=0.0)
    return Stripe(KEY, transport=transport, retry=retry), transport


@pytest.mark.parametrize("key", ["sk_live_x", "pk_test_x", "", "sk_test"])
def test_only_a_test_key_is_accepted(key):
    with pytest.raises(ConfigurationError) as caught:
        Stripe(key)
    assert not key or key == "sk_test" or key not in str(caught.value)


def test_a_customer_is_created_from_a_form():
    api, transport = stripe(answer("POST", CUSTOMERS, "customer"))
    customer = api.customers.create(
        ADA, options=RequestOptions(idempotency_key="signup-1"),
    )
    call = transport.last
    assert customer.id == "cus_example1"
    assert call.headers["Idempotency-Key"] == "signup-1"
    assert dict(parse_qsl(call.content.decode())) == {
        "email": "ada@example.com", "metadata[plan]": "pro",
    }


def test_a_list_field_is_indexed():
    api, transport = stripe(answer("POST", INTENTS, "payment_intent"))
    api.payment_intents.create(CreatePaymentIntent(
        amount=2000, currency="usd", payment_method_types=["card"],
    ))
    form = parse_qsl(transport.last.content.decode())
    assert ("payment_method_types[0]", "card") in form


def test_a_retried_creation_repeats_its_key():
    api, transport = stripe(
        TransportError("dropped"),
        answer("POST", CUSTOMERS, "invalid", 500),
        answer("POST", CUSTOMERS, "customer"),
    )
    api.customers.create(ADA)
    keys = {call.headers["Idempotency-Key"] for call in transport.calls}
    assert len(transport.calls) == 3
    assert len(keys) == 1


def test_two_creations_have_two_keys():
    api, transport = stripe(
        answer("POST", CUSTOMERS, "customer"),
        answer("POST", CUSTOMERS, "customer"),
    )
    api.customers.create(ADA)
    api.customers.create(ADA)
    first, second = transport.calls
    assert first.headers["Idempotency-Key"] != second.headers["Idempotency-Key"]


@pytest.mark.parametrize("status, verdict, calls", [
    (500, "false", 1), (409, "true", 2), (409, None, 1),
])
def test_the_retry_header_is_obeyed(status, verdict, calls):
    extra = {"stripe_should_retry": verdict} if verdict else {}
    api, transport = stripe(
        answer("POST", CUSTOMERS, "customer", status, **extra),
        answer("POST", CUSTOMERS, "customer"),
    )
    if calls == 1:
        with pytest.raises((InternalServerError, ConflictError)):
            api.customers.create(ADA)
    else:
        api.customers.create(ADA)
    assert len(transport.calls) == calls


def test_a_declined_card_is_not_retried():
    api, transport = stripe(answer("POST", INTENTS, "card_declined", 402))
    with pytest.raises(CardError, match="insufficient funds") as caught:
        api.payment_intents.create(CreatePaymentIntent(2000, "usd"))
    assert caught.value.decline_code == "insufficient_funds"
    assert len(transport.calls) == 1


@pytest.mark.parametrize("name, status, error", [
    ("invalid", 400, BadRequestError),
    ("idempotency", 400, IdempotencyError),
    ("unauthorized", 401, AuthenticationError),
])
def test_an_error_type_selects_its_exception(name, status, error):
    api, _ = stripe(answer("GET", f"{CUSTOMERS}/x", name, status))
    with pytest.raises(error) as caught:
        api.customers.retrieve("x")
    assert isinstance(caught.value, StripeError)
    assert KEY not in repr(caught.value)
    if error is BadRequestError:
        assert caught.value.param == "amount"


@pytest.mark.parametrize("status, framework", [
    (401, AuthenticationError),
    (403, ForbiddenError),
    (404, NotFoundError),
    (424, HTTPStatusError),
    (429, RateLimitError),
    (500, InternalServerError),
])
def test_every_described_failure_is_a_stripe_error(status, framework):
    said = {"error": {
        "type": "invalid_request_error", "code": "resource_missing",
        "message": "No such customer: 'x'", "param": "id",
    }}
    transport = MockTransport([
        Route.json("GET", f"{CUSTOMERS}/x", said, status),
    ])
    with pytest.raises(StripeError, match="No such customer") as caught:
        Stripe(KEY, transport=transport, retry=None).customers.retrieve("x")
    assert isinstance(caught.value, framework)
    assert caught.value.code  == "resource_missing"
    assert caught.value.param == "id"


@pytest.mark.parametrize("name, expected", [
    ("customer", Customer), ("deleted", Deleted),
])
def test_a_retrieved_customer_may_be_deleted(name, expected):
    api, _ = stripe(answer("GET", f"{CUSTOMERS}/cus_example1", name))
    found = api.customers.retrieve("cus_example1")
    assert type(found) is expected
    assert found.id == "cus_example1"


def test_an_unreadable_customer_raises_endpoints_own_error():
    api, _ = stripe(Route.json("GET", f"{CUSTOMERS}/x", {"id": "x"}))
    with pytest.raises(ResponseValidationError, match="created"):
        api.customers.retrieve("x")


CALLS = [
    pytest.param(
        "GET", CUSTOMERS, "customers_1", lambda api: api.customers.list(),
        id="customers.list",
    ),
    ("POST", CUSTOMERS, "customer", lambda api: api.customers.create(ADA)),
    ("GET", f"{CUSTOMERS}/c", "customer",
     lambda api: api.customers.retrieve("c")),
    ("POST", f"{CUSTOMERS}/c", "customer",
     lambda api: api.customers.update("c", ADA)),
    ("DELETE", f"{CUSTOMERS}/c", "deleted",
     lambda api: api.customers.delete("c")),
    ("POST", INTENTS, "payment_intent",
     lambda api: api.payment_intents.create(CreatePaymentIntent(1, "usd"))),
    ("GET", f"{INTENTS}/p", "payment_intent",
     lambda api: api.payment_intents.retrieve("p")),
]
"""A call for every operation, with its method, path and answer."""


def test_no_operation_is_left_uncalled():
    rows   = [getattr(row, "values", row) for row in CALLS]
    api, _ = stripe(*(answer(*row[:3]) for row in rows))
    for *_, call in rows:
        call(api)
    assert uncalled_operations(api) == []


@pytest.mark.parametrize("method, path, name, call", CALLS)
def test_every_operation_resolves(method, path, name, call):
    api, transport = stripe(answer(method, path, name))
    call(api)
    sent = transport.last
    assert (str(sent.method), sent.path) == (method, path)
    assert sent.headers["Stripe-Version"] == "2026-12-16.endive"


def test_pages_continue_from_the_last_customer():
    api, transport = stripe(
        answer("GET", CUSTOMERS, "customers_1"),
        answer("GET", CUSTOMERS, "customers_2"),
    )
    pages = list(api.customers.list.pages(limit=2))
    assert [c.id[-1] for page in pages for c in page.data] == ["1", "2", "3"]
    assert ("starting_after", "cus_example2") in transport.last.query


def test_every_customer_can_be_walked():
    api, _ = stripe(
        answer("GET", CUSTOMERS, "customers_1"),
        answer("GET", CUSTOMERS, "customers_2"),
    )
    found = [customer.id[-1] for customer in api.customers.list.items(limit=2)]
    assert found == ["1", "2", "3"]


def test_a_customer_is_deleted():
    api, _ = stripe(answer("DELETE", f"{CUSTOMERS}/cus_example1", "deleted"))
    assert api.customers.delete("cus_example1").deleted is True
