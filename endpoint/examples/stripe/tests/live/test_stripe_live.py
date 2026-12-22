"""Checks the Stripe client against test mode, deleting what it creates.

A payment intent cannot be deleted, so none is created: the checks send
one Stripe rejects and ask for one that does not exist.
"""
from __future__ import annotations
from itertools import islice
from uuid import uuid4

import pytest

from endpoint import (
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    RequestOptions,
)
from stripe import (
    CreatePaymentIntent,
    IdempotencyError,
    CreateCustomer,
    Customer,
    Deleted,
    Stripe,
)


@pytest.fixture(scope="module")
def api(stripe_key):
    with Stripe(stripe_key) as client:
        yield client


@pytest.fixture(scope="module")
def customers(api):
    """Three customers, deleted when the checks are done."""
    made = []
    try:
        for number in range(3):
            made.append(api.customers.create(
                CreateCustomer(name=f"Check {number}", metadata={"by": "endpoint"}),
            ))
        yield made
    finally:
        for customer in made:
            api.customers.delete(customer.id)


def test_an_active_customer_is_changed_and_retrieved(api, customers):
    first = customers[0]
    assert (first.livemode, first.metadata) == (False, {"by": "endpoint"})
    api.customers.update(first.id, CreateCustomer(email="ada@example.com"))
    found = api.customers.retrieve(first.id)
    assert type(found) is Customer
    assert (found.name, found.email) == ("Check 0", "ada@example.com")


def test_a_deleted_customer_is_retrieved_as_one(api):
    made = api.customers.create(CreateCustomer(name="Check deleted"))
    assert api.customers.delete(made.id).deleted
    found = api.customers.retrieve(made.id)
    assert type(found) is Deleted
    assert found.id == made.id


def test_an_idempotency_key_names_one_creation(api):
    options = RequestOptions(idempotency_key=f"endpoint-{uuid4().hex}")
    made    = api.customers.create(CreateCustomer(name="Check key"), options)
    try:
        again = api.customers.create(CreateCustomer(name="Check key"), options)
        assert again.id == made.id
        with pytest.raises(IdempotencyError, match="same parameters"):
            api.customers.create(CreateCustomer(name="Other"), options)
    finally:
        api.customers.delete(made.id)


def test_pages_do_not_repeat(api, customers):
    found = islice(api.customers.list.items(limit=1), 3)
    assert len({item.id for item in found}) == 3


def test_a_failure_is_explained(api):
    with pytest.raises(NotFoundError, match="No such customer") as caught:
        api.customers.retrieve("cus_doesnotexist")
    assert (caught.value.code, caught.value.param) == ("resource_missing", "id")
    with pytest.raises(NotFoundError, match="No such payment_intent"):
        api.payment_intents.retrieve("pi_doesnotexist")
    with pytest.raises(BadRequestError) as caught:
        api.payment_intents.create(CreatePaymentIntent(-1, "usd"))
    assert caught.value.param == "amount"
    with Stripe("sk_test_" + "0" * 24) as refused:
        with pytest.raises(AuthenticationError, match="Invalid API Key"):
            refused.customers.list(limit=1)
