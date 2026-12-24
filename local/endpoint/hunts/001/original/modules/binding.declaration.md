# binding.declaration
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/declaration.py`. No finding.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 3 | 38 | `reversed(kind.__mro__)` to `kind.__mro__` | related | caught | - |
| 4 | 38 | `reversed(kind.__mro__)` to `[kind]` | related | caught | - |
| 5 | 54 | `if kind in seen:` to `if False:` | related | caught | - |
| 6 | 59 | `seen \| {kind}` to `seen` | related | caught | - |
| 7 | 72 | `if name in reserved:` to `if False:` | related | caught | - |

## Considered and kept
- `declared_params` walks every mount again on each `bind` (`components/base.py`, `accepted = self.prefix.params | type(self).declared_params()`), with no cache. Measured on the example clients on 3.14: most mounts are under 15 µs, the largest is `AsyncCongress.bills` at 175 µs. That is small beside a network request. A cache keyed by class would keep generated generic subclasses alive and go stale if a class is patched.
- `Declaration.placeholders` raises `NotImplementedError` rather than using `abc`. Only `BaseOperation` and `Mount` subclass it, and both define it.
- `declared_members` uses `vars()` over the MRO, not `dir()`, so a descriptor is not run by reading it. `test_an_overridden_path_no_longer_counts` pins the override order.

## Unproven
None.
