# engine.reply
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 25 | `return reply if isinstance(reply, Response) else reply.response` to `return reply` | full `tests` | caught |  |

## Considered and kept
- `head_of` asks `isinstance(reply, Response)`, not for the two stream classes. There are three kinds of reply, and two share `.response`.

## Unproven
None.
