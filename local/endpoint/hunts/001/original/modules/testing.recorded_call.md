# testing.recorded_call
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

None.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 42 | `grouped.setdefault(key, []).append(value)` to `grouped[key] = [value]` | related | caught |  |
| 2 | 47 | `if not self.content:` to `if self.content is None:` | related, then full `tests` | survived | Only `b""` content, where the mutant raises loudly. It cannot make a test pass wrongly. |
| 3 | 52 | `f"{self.method} {self.path}"` to `f"{self.method} {self.url}"` | related | caught |  |

The unmutated copy passed. `related` is test_testing, test_inventory, test_execution, test_client, test_declarations and examples/minecraft/tests.

## Considered and kept
- `json()` on a form or binary body raises `JSONDecodeError`. It is a test helper and the failure is loud.
- The case-sensitive `headers` is a real fault, fixed where the mapping is built: testing.router-02.
- `timeout` is recorded, not applied. A test asserts it directly.

## Unproven
None.
