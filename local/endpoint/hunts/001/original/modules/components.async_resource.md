# components.async_resource
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
Unmutated copy: 1603 passed, 1 skipped. Python 3.14, whole `tests` folder, `-x`.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 11 | `AsyncResource` extends `BaseComponent` instead of `AsyncComponent` | `tests` | caught |  |

## Considered and kept
- `ModelT` is never read. It tells a reader what the component is about, as `components/__init__.py` says. A shared generic base uses its own parameter, which `binding.generics` fills.
- The class is the same as its namespace but for where it mounts. `check_mount` needs the two to be distinct types.

## Unproven
None.
