# 003 — Pagination

Status: accepted 2026-12-21; implemented in the working tree.
Source: Congress.gov, FRED, GitHub, Stripe.

## Problem

Four schemes had, or would have had, four copies of one loop.

## Existing behavior

Issue 10 left pagination to the SDK until two SDKs wrote the same walk.

## Proposed behavior

`paginate(first, token, fetch)` and its awaited twin own the loop and its
guards. The SDK says what names the next page.

## Architectural responsibilities

The framework stops runaway walks. The SDK knows the scheme.

## Public interface changes

New: `paginate`, `paginate_async`.

## Implementation options

1. Leave it to SDKs. 2. A strategy class per scheme. 3. One function.

## Recommended implementation

Option 3. The schemes differ in two expressions, not in behaviour.

## Compatibility

None. It is additive, and reverses issue 10 on the condition that issue set.

## Testing strategy

Unit tests for the guards; every paging example.

## Acceptance criteria

- Offset, cursor, body link and header link all use it.

## Owner decision

Accepted: pagination stays in the core.
