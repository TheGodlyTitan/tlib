# testing.definitions
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

None.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 49 | `if value.resolve_child() not in lineage:` to `if True:` | related | caught |  |
| 2 | 51 | `check_members(child, child.lineage)` to `pass` | related | caught |  |
| 3 | 53 | `(value, *map(value.in_format, value.formats))` to `(value,)` | related | caught |  |
| 4 | 55 | `each.plan_for(cast("BaseComponent", parent))` to `None` | related | caught |  |
| 5 | 47 | `declared_members(kind).values()` to `vars(kind).values()` | related, then full `tests` | caught |  |

The unmutated copy passed. `related` is test_testing, test_inventory, test_execution, test_client, test_declarations and examples/minecraft/tests.

## Considered and kept
- A response type an adapter cannot build (for example one mixing Pydantic and msgspec) raises only when a body is decoded. That is building, not resolving a declaration, and the adapter protocol has no way to ask in advance.
- A path placeholder no argument is named after (`/things/{thing_id}` with `def get(self, thing)`) passes. `bind` may supply it, so the declaration is not broken.
- A mount already in `lineage` is not entered again, which ends self-mounting components.

## Unproven
None.
