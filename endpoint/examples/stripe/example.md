# Stripe — Example specification

Customers and payment intents, in test mode only.

| | |
|---|---|
| Host | `https://api.stripe.com/v1` |
| Authentication | Bearer token, which must be a test-mode key |

## Structure

```text
Stripe
├── customers         list, retrieve, create, update, delete, pages
└── payment_intents   retrieve, create
```

## Contracts

- A live-mode key is refused before any request is built.
- Bodies are form-encoded: `metadata[plan]=pro`.
- Every `POST` carries an `Idempotency-Key`, kept across its retries.
- `Stripe-Should-Retry` overrides the status when deciding to retry.
- The error's `type` selects the exception.
- The next page starts after the last item's ID.

## Usage

```python
with Stripe(api_key=os.environ["STRIPE_TEST_KEY"]) as api:
    api.customers.create(
        body    = CreateCustomer(email="ada@example.com"),
        options = RequestOptions(idempotency_key="signup-42"),
    )
```

## Concepts explored

Safe mutation: idempotency, replayability, retry policy and structured
errors.

## Tests

`tests/test_stripe.py`, over fixtures written from the documentation. Stripe itself was never called with a key.
