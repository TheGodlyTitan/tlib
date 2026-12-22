"""Holds the Stripe client: form bodies, idempotency keys and retries.

It accepts test-mode keys only, so nothing here can move real money.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Annotated, Any

from endpoint import (
    ConfigurationError,
    MsgspecAdapter,
    RequestOptions,
    RetryPolicy,
    BearerAuth,
    FORM_MEDIA,
    namespace,
    operation,
    Namespace,
    Response,
    Client,
    Query,
    Body,
)

from .errors import STATUS_ERRORS, StripeError
from .models import (
    CreatePaymentIntent,
    CreateCustomer,
    PaymentIntent,
    ListObject,
    Customer,
    Deleted,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Unpack

    from endpoint import ClientOptions


__all__ = (
    "PaymentIntents",
    "TEST_PREFIXES",
    "API_VERSION",
    "StripeRetry",
    "Customers",
    "Stripe",
)


API_VERSION = "2026-12-16.endive"
"""The version the models follow. Without it Stripe uses the account's."""

TEST_PREFIXES = ("sk_test_", "rk_test_")
"""How a test-mode key begins. Live keys carry ``live`` instead."""


class StripeRetry(RetryPolicy):
    """Obeys ``Stripe-Should-Retry``, and judges by status without it."""

    def should_retry(self, response: Response) -> bool:
        """Return Stripe's own verdict, where it gave one."""
        verdict = response.headers.get("stripe-should-retry")
        if verdict is not None:
            return verdict == "true"
        return super().should_retry(response)


def next_customers(
    page: ListObject[Customer], sent: Mapping[str, Any],
) -> dict[str, object] | None:
    """Return the cursor after this page, or `None` on the last."""
    return {"starting_after": page.data[-1].id} if page.has_more else None


class Customers(Namespace[Customer]):
    """Customers."""

    PATH = "/customers"

    @operation.get("/", next_page=next_customers)
    def list(
        self,
        limit:          Annotated[int, Query()]        = 10,
        starting_after: Annotated[str | None, Query()] = None,
    ) -> ListObject[Customer]: ...

    @operation.get("/{customer_id}")
    def read(self, customer_id: str) -> Response:
        """Return the raw answer, which has one of two shapes."""
        ...

    def retrieve(self, customer_id: str) -> Customer | Deleted:
        """Return the customer, or `Deleted` if it no longer exists.

        msgspec cannot tell two structs apart by a boolean field, so the
        choice is made here.
        """
        answer = self.read(customer_id)
        body   = answer.json()
        gone   = isinstance(body, dict) and body.get("deleted") is True
        found: Customer | Deleted = MsgspecAdapter().decode(
            answer.content, Deleted if gone else Customer,
        )
        return found

    @operation.post("/")
    def create(
        self,
        body:    Annotated[CreateCustomer, Body(media_type=FORM_MEDIA)],
        options: RequestOptions | None = None,
    ) -> Customer: ...

    @operation.post("/{customer_id}")
    def update(
        self,
        customer_id: str,
        body:        Annotated[CreateCustomer, Body(media_type=FORM_MEDIA)],
        options:     RequestOptions | None = None,
    ) -> Customer: ...

    @operation.delete("/{customer_id}")
    def delete(self, customer_id: str) -> Deleted: ...


class PaymentIntents(Namespace[PaymentIntent]):
    """Payments being collected."""

    PATH = "/payment_intents"

    @operation.get("/{intent_id}")
    def retrieve(self, intent_id: str) -> PaymentIntent: ...

    @operation.post("/")
    def create(
        self,
        body:    Annotated[CreatePaymentIntent, Body(media_type=FORM_MEDIA)],
        options: RequestOptions | None = None,
    ) -> PaymentIntent: ...


class Stripe(Client):
    """The Stripe API in test mode, blocking.

    Every POST carries an idempotency key, generated where the caller
    names none, so a retried one is applied once.

    Raises
    ------
    `ConfigurationError`
        If `api_key` is not a test-mode key.

    Examples
    --------
    .. code-block:: python

        with Stripe(api_key=os.environ["STRIPE_TEST_KEY"]) as api:
            api.customers.create(
                CreateCustomer(email="ada@example.com"),
                options=RequestOptions(idempotency_key="signup-42"),
            )
    """

    HOST               = "https://api.stripe.com/v1"
    ADAPTER            = MsgspecAdapter
    IDEMPOTENCY_HEADER = "Idempotency-Key"
    ERRORS             = STATUS_ERRORS
    ERROR_BASE         = StripeError
    HEADERS            = {"Stripe-Version": API_VERSION}

    def __init__(
        self, api_key: str, **options: Unpack[ClientOptions],
    ) -> None:
        if not api_key.startswith(TEST_PREFIXES):
            raise ConfigurationError(
                "this example accepts only Stripe test-mode keys, which "
                "begin sk_test_ or rk_test_",
            )
        options.setdefault("retry", StripeRetry())
        super().__init__(auth=BearerAuth(api_key), **options)

    @staticmethod
    def error_message(body: Any) -> str | None:
        """Return the message the API puts on an error body."""
        message: str = body["error"]["message"]
        return message

    @namespace()
    def customers(self) -> Customers: ...

    @namespace()
    def payment_intents(self) -> PaymentIntents: ...
