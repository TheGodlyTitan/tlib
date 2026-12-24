# engine.steps
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|

None tried: the module is two type aliases with no runtime behavior.

## Considered and kept
- `Step` and `Steps` sit in their own module. `exchange`, `attempts`, `hops` and `renewal` all type against them, so no other home avoids an import between those.
- `Steps[T]` sends and receives `Any`. Each step returns a different type, so a narrower type would need a cast at every `yield`.

## Unproven
None.
