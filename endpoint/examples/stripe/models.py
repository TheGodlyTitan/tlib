"""Holds the Stripe models, as msgspec structs."""
from __future__ import annotations

from msgspec import Struct


__all__ = (
    "CreatePaymentIntent",
    "CreateCustomer",
    "PaymentIntent",
    "ListObject",
    "Customer",
    "Deleted",
)


class Customer(Struct):
    """One customer."""

    id:       str
    created:  int
    livemode: bool
    metadata: dict[str, str]
    email:    str | None = None
    name:     str | None = None


class CreateCustomer(Struct, omit_defaults=True):
    """A customer to create or change. A field left alone is not sent."""

    email:    str | None      = None
    name:     str | None      = None
    metadata: dict[str, str]  = {}


class Deleted(Struct):
    """What Stripe answers a deletion with."""

    id:      str
    deleted: bool


class PaymentIntent(Struct):
    """One attempt to collect a payment. `amount` is in minor units."""

    id:       str
    amount:   int
    currency: str
    status:   str
    livemode: bool
    customer: str | None = None


class CreatePaymentIntent(Struct, omit_defaults=True):
    """A payment to collect, in the currency's minor units."""

    amount:               int
    currency:             str
    customer:             str | None = None
    payment_method_types: list[str]  = []


class ListObject[T](Struct):
    """One page of a listing. The last item's ID is the next cursor."""

    data:     list[T]
    has_more: bool

    @property
    def items(self) -> list[T]:
        """Return this page's items, for ``.items()`` to walk."""
        return self.data
