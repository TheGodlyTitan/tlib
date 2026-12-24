# engine.call
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 22 | `200 <= status_code < 300` to `200 <= status_code <= 300` | full `tests` | caught |  |
| 2 | 22 | `200 <= status_code < 300` to `status_code == 200` | full `tests` | caught |  |
| 3 | 49 | `signed:    bool         = True` to `signed:    bool         = False` | full `tests` | survived | No effect: `build_call`, the only builder of a `Call`, always passes `signed`. |
| 4 | 58 | `replace(self, request=bare, signed=False)` to `replace(self, request=bare)` | full `tests` | caught |  |
| 5 | 58 | `replace(self, request=bare, signed=False)` to `replace(self, signed=False)` | full `tests` | caught |  |
| 6 | 65 | `name.lower() not in CREDENTIAL_HEADERS` to `name not in CREDENTIAL_HEADERS` | full `tests` | caught |  |

## Considered and kept
- `accepts_any_2xx` repeats `Response.is_success`. A call needs a function of the status alone.
- `strip_credentials` removes only the headers in `CREDENTIAL_HEADERS`. `docs/guides/authentication.md` states this for hand-set headers.
- `without_credentials` keeps `params`. A query key is added by `Auth.apply`, which an unsigned call never runs, and `direct_call` leaves client defaults out for another origin.

## Unproven
None.
