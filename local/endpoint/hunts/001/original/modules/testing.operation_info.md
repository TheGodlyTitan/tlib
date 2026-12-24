# testing.operation_info
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

None.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 10 | `@dataclass(frozen=True, slots=True)` to `@dataclass(slots=True)` | related, then full `tests` | survived | testing.inventory-01 |

The unmutated copy passed. `related` is test_testing, test_inventory, test_execution, test_client, test_declarations and examples/minecraft/tests.

## Considered and kept
- `Attributes` does not describe `method`; the name says it.
- The hashability test gap is testing.inventory-01.

## Unproven
None.
