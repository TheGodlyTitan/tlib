# 007 — Error resolution

Status: implemented in the working tree, awaiting owner review.
Source: GitHub, Stripe, Minecraft.

## Problem

One status can mean several failures, and nested components lost their parent's
errors.

## Existing behavior

A status mapped to one class. A component's map did not reach its children.

## Proposed behavior

A rule may be a function of the response. Maps merge from client to operation.

## Architectural responsibilities

The SDK interprets its API. The framework finds the nearest rule.

## Public interface changes

`ERRORS` values may be functions; new `ErrorRule` type.

## Implementation options

1. A field-matching mini-language. 2. A function.

## Recommended implementation

Option 2. It is smaller and can read anything.

## Compatibility

Children now raise their parent's exceptions, as documented. Issue 21 deferred
this until a second API needed it; GitHub and Stripe both do.

## Testing strategy

GitHub's 403 and Stripe's `type` tests.

## Acceptance criteria

- Two errors under one status are told apart.

## Owner decision

None needed.
