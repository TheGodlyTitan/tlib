# engine.entries
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 20 | `if k != "set-cookie"` to `if True` | full `tests` | caught |  |
| 2 | 40 | `b64decode(entry["content"], validate=True)` to `b64decode(entry["content"])` | full `tests` | caught |  |
| 3 | 33 | `if stored is None: /         return None` to `if stored is None: /         pass` | full `tests` | survived | No effect: `json.loads(None)` raises `TypeError`, which is caught and gives `None`. |
| 4 | 42 | `except (ValueError, KeyError, TypeError):` to `except ZeroDivisionError:` | full `tests` | caught |  |
| 5 | 44 | `return response if response.etag else None` to `return response` | full `tests` | caught |  |
| 6 | 39 | `headers     = dict(entry["headers"]),` to `headers     = {},` | full `tests` | caught |  |

## Considered and kept
- `write_entry` stores no status. Only a 200 is ever stored, and `read_entry` gives it back as one.
- `Set-Cookie` alone is dropped. The docstring gives the reason: a session must not reach the store.
- `read_entry` does not catch every error a hostile entry could cause, such as `RecursionError`. `exchange` catches and logs anything it raises.
- An entry without an ETag reads as absent, since it cannot be revalidated.

## Unproven
None.
