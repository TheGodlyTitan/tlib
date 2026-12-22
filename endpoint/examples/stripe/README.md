# Stripe

A blocking client for customers and payment intents in the
[Stripe API](https://docs.stripe.com/api). It works in test mode only, so it
cannot move real money.

## Setup

From the workspace root:

```bash
pip install -e "./endpoint[msgspec]"
PYTHONPATH=endpoint/examples python your_script.py
```

Use a test-mode key, which begins `sk_test_` or `rk_test_`. Any other key raises
`ConfigurationError` before a request is built. This package is imported as
`stripe` and hides Stripe's own SDK, so the two cannot be used together.

## Usage

```python
from stripe import CreateCustomer, CreatePaymentIntent, Stripe

with Stripe(api_key=key) as api:
    ada = api.customers.create(
        CreateCustomer(email="ada@example.com", metadata={"plan": "pro"}),
    )
    api.payment_intents.create(
        CreatePaymentIntent(amount=2000, currency="usd", customer=ada.id),
    )
    for customer in api.customers.list.items(limit=100):
        print(customer.id, customer.email)
```

`amount` is in the currency's smallest unit, so 2000 is 20 US dollars.

## Operations

| Call | Returns |
|---|---|
| `customers.list(limit, starting_after)` | `ListObject[Customer]` |
| `customers.retrieve(customer_id)` | `Customer`, or `Deleted` if it was deleted |
| `customers.create(body, options)` | `Customer` |
| `customers.update(customer_id, body, options)` | `Customer` |
| `customers.delete(customer_id)` | `Deleted` |
| `customers.read(customer_id)` | The undecoded response |
| `payment_intents.create(body, options)` | `PaymentIntent` |
| `payment_intents.retrieve(intent_id)` | `PaymentIntent` |

`customers.list.pages(...)` yields every page and `.items(...)` every customer.

## Retries

The client retries by default. Every `POST` carries an `Idempotency-Key`, which stays
the same across its retries, so Stripe applies it once. Name the key yourself to make
your own repeated calls safe too:

```python
from endpoint import RequestOptions

api.customers.create(
    CreateCustomer(email="ada@example.com"),
    options=RequestOptions(idempotency_key="signup-42"),
)
```

When Stripe says whether to retry, in `Stripe-Should-Retry`, its answer wins over
the status. Pass `retry=` to the client to replace the policy.

## Errors

Every failure the API answers with is a `StripeError`, and also Endpoint's
exception for its status. `code` and `param` are Stripe's own.

| Exception | When |
|---|---|
| `CardError` | The card was refused. `decline_code` may say why |
| `IdempotencyError` | A key was reused with different parameters |
| `StripeError` | Any other failure |

## Version

Requests pin `Stripe-Version` to `API_VERSION` in `client.py`, the version the models
follow. The account's default is not used.

## Tests

From `endpoint/`:

```bash
pytest examples/stripe/tests              # no network
pytest live/test_stripe_live.py           # needs STRIPE_API_KEY, a test-mode key
```

The live checks delete the customers they create.
