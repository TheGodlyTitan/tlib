# components.async_component
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
Unmutated copy: 1603 passed, 1 skipped. Python 3.14, whole `tests` folder, `-x`.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 91 | `path_params` not passed on | `tests` | caught |  |
| 2 | 91 | `params` not passed on | `tests` | survived | components.component-01 |
| 3 | 91 | `headers` not passed on | `tests` | survived | components.component-01 |
| 4 | 91 | `body` not passed on | `tests` | survived | components.component-01 |
| 5 | 92 | `media_type` replaced by JSON | `tests` | survived | components.component-01 |
| 6 | 92 | `options` not passed on | `tests` | survived | components.component-01 |
| 7 | 95 | `decode_result` gets no error map | `tests` | survived | components.component-01 |

## Considered and kept
- The survivors are one test gap with the blocking class. components.component-01 owns it, and its test runs both modes.
- `request` repeats the blocking class. Known: components are written per mode (I-034).

## Unproven
None.
