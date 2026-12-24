# engine.log
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 10 | `getLogger("endpoint")` to `getLogger("endpoint.engine")` | full `tests` | survived | No effect for users: a child logger uses the handlers and level set on `endpoint`. |

## Considered and kept
- No `NullHandler` is added to the logger. The Python logging HOWTO suggests one for libraries, but it would hide the warnings `exchange` logs when a cache fails, in an application that configured no logging.

## Unproven
None.
