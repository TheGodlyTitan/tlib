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
    OpMethod,
    paginate,
    Client,
    Query,
    Body,
)

from .errors import classify_error
from .models import (
    CreatePaymentIntent,
    CreateCustomer,
    PaymentIntent,
    ListObject,
    Customer,
    Deleted,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from endpoint import Response


__all__ = (
    "PaymentIntents",
    "TEST_PREFIXES",
    "StripeRetry",
    "Customers",
    "Stripe",
)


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


class Customers(Namespace[Customer]):
    """Customers."""

    PATH = "/customers"

    @operation(OpMethod.GET, "/")
    def list(
        self,
        limit:          Annotated[int, Query()]        = 10,
        starting_after: Annotated[str | None, Query()] = None,
    ) -> ListObject[Customer]: ...

    @operation(OpMethod.GET, "/{customer_id}")
    def retrieve(self, customer_id: str) -> Customer: ...

    @operation(OpMethod.POST, "/")
    def create(
        self,
        body:    Annotated[CreateCustomer, Body(media_type=FORM_MEDIA)],
        options: RequestOptions | None = None,
    ) -> Customer: ...

    @operation(OpMethod.POST, "/{customer_id}")
    def update(
        self,
        customer_id: str,
        body:        Annotated[CreateCustomer, Body(media_type=FORM_MEDIA)],
        options:     RequestOptions | None = None,
    ) -> Customer: ...

    @operation(OpMethod.DELETE, "/{customer_id}")
    def delete(self, customer_id: str) -> Deleted: ...

    def pages(self, limit: int = 100) -> Iterator[ListObject[Customer]]:
        """Yield every page of customers, newest first."""
        return paginate(
            first = self.list(limit=limit),
            token = lambda page: page.data[-1].id if page.has_more else None,
            fetch = lambda last: self.list(limit=limit, starting_after=last),
        )


class PaymentIntents(Namespace[PaymentIntent]):
    """Payments being collected."""

    PATH = "/payment_intents"

    @operation(OpMethod.GET, "/{intent_id}")
    def retrieve(self, intent_id: str) -> PaymentIntent: ...

    @operation(OpMethod.POST, "/")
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
    ERRORS             = dict.fromkeys((400, 402, 409), classify_error)

    def __init__(self, api_key: str, **settings: Any) -> None:
        if not api_key.startswith(TEST_PREFIXES):
            raise ConfigurationError(
                "this example accepts only Stripe test-mode keys, which "
                "begin sk_test_ or rk_test_",
            )
        settings.setdefault("retry", StripeRetry())
        super().__init__(auth=BearerAuth(api_key), **settings)

    @namespace()
    def customers(self) -> Customers: ...

    @namespace()
    def payment_intents(self) -> PaymentIntents: ...
