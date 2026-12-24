# mounts.rules
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 35 | 34 | namespace-on-component refusal -> `if False:` | test_core, test_declarations, test_binding, test_generics, test_inventory | caught | |
| 36 | 40 | resource-on-client refusal -> `if False:` | same | caught | |
| 37 | 34 | `issubclass(owner, BaseComponent)` -> `not on_client` (refuses mixins) | same | caught (test classes fail at collection) | |
| 38 | 40 | `on_client` -> `not issubclass(owner, BaseComponent)` (refuses mixins) | same | caught (test classes fail at collection) | |

## Considered and kept
- `check_mount` runs on every mount read as well as at class definition. A mixin is neither kind, so only the read can judge it (I-050, `test_a_mixin_is_judged_by_the_class_that_inherits_it`).
- A `@namespace` on a plain class passes here. `Mount.__get__` refuses it on first read.

## Unproven
None.
