# 004 — Execution engine

Status: accepted 2026-12-21; implemented in the working tree.
Source: JSONPlaceholder, Stripe, GitHub.

## Problem

Retries, redirects, deadlines and caching were missing, and `retry=` and
`cache=` were accepted and ignored.

## Existing behavior

Each mode sent one request. Any rule would have been written twice.

## Proposed behavior

One generator yields each step, and a driver per mode runs them. A call holds
attempts, and an attempt holds redirects.

## Architectural responsibilities

The engine owns repetition, time and signing. Transports make one exchange.

## Public interface changes

New: `retry=`, `deadline=`, `on_request=`, `RetryPolicy`, `RetryBudget`,
`RequestOptions`, `MAX_REDIRECTS`, `IDEMPOTENCY_HEADER`, `request()`.

## Implementation options

1. Write it per mode. 2. A middleware chain. 3. A generator.

## Recommended implementation

Option 3. Middleware needs an ordering contract nobody has asked for.

## Compatibility

`cache=` now takes effect: a `GET` with an `ETag` is revalidated. This reverses
issue 9. Retries and redirects stay off by default.

## Testing strategy

`tests/test_execution.py` in both modes, and the loopback contracts.

## Acceptance criteria

- A mutation is never repeated without a key or explicit consent.
- Credentials never reach another origin.

## Owner decision

Accepted: `cache=` revalidates, and retries and redirects stay off by default.
Entries are kept apart by everything sent, credentials included (B-12).
