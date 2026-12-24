# engine.runtime
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

None.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 159 | join a complete URL to the host | tests (all) | caught | - |
| 2 | 170 | `is_own_origin` by prefix | tests (all) | caught | - |
| 3 | 113 | show `base_url` in `repr` | tests (all) | caught | - |
| 4 | 117 | show `headers` in `repr` | tests (all) | caught | - |
| 5 | 120 | show `query_params` in `repr` | tests (all) | caught | - |
| 6 | 136 | one `Renewal` shared by all runtimes | tests (all) | caught | Caught by the recorded public interface |

## Considered and kept
- `plans: dict[Any, Any]` is loose on purpose, to avoid an import loop (decisions).
- The class docstring leaves `adapter`, `auth`, `headers` and `timeout` out of Attributes. Their names and types say what they are.
- `renewal` defaults to a thread lock. Only the clients build a `Runtime`, and the async one passes its own.

## Unproven
None.
