# binding.argument
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/argument.py`.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 46 | `is Parameter.empty` to `is not Parameter.empty` | related | caught | - |
| 2 | 19 | `frozen=True,` to (removed) | related, then `tests` | survived | Nothing assigns to a spec. Freezing is a guard, not behaviour. |

## Considered and kept
- `wire` is filled for a body spec, though no body name is sent. One shape for every location is simpler than a second class.
- `location` repeats `marker.location`. `plan.py`, `resolve.py` and `operations/arguments.py` read it, and it keeps the marker out of most of them.

## Unproven
None.
