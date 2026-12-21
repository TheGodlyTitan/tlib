# Stripe — Retrospective

## Summary

Mutations that can be retried without being applied twice.

## Infrastructure Reused

- Bearer auth, `paginate`, error rules, component errors

## Infrastructure Introduced

- `RetryPolicy`, `RetryBudget`, `RequestOptions`
- Idempotency keys
- `FormCodec`
- `MockTransport.script`

## Infrastructure Improved

- A call, an attempt and a hop are now distinct
- Credentials are applied per hop

## Architectural Findings

- Whether a request may be repeated is a fact about the request. Whether it is worth repeating is the policy's judgement. Splitting them made both small.
- `retry=False` had been accepted and ignored since the first version.

## Developer Experience

A subclass with one method covers `Stripe-Should-Retry`. The key guard is five
lines and belongs in the example, not the framework.

## Regression Findings

- No earlier example gained retries, since none asked for them.

## Proposed Improvements

- Read a date-form `Retry-After`. Low; [backlog](../../development/backlog.md) B-08.

## Unresolved Questions

- None.

## Next Actions

- Run against a Stripe sandbox if the owner supplies a test key.
