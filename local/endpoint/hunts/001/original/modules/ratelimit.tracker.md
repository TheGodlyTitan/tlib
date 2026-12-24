# ratelimit.tracker
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## ratelimit.tracker-01: No test checks that a newer reading replaces the old one
- Verdict:   confirmed -- the mutation passes the full suite and fails the test
- Final severity: low
- Where:     `RateLimitTracker.__call__`, lines 53-54
- Type:      test
- Severity:  low
- Problem:   The class promises "the latest allowance reading". The tests give a tracker only one known reading. A tracker that kept the first one for ever passes the whole suite, and its user would never see the allowance fall.
- Evidence:  `if reading.is_known:` -> `if reading.is_known and not self.current.is_known:` survives the full `tests` folder.
- Fix:       Add to `tests/test_ratelimit.py`:
  ```python
  def test_a_later_reading_replaces_an_earlier_one():
      tracker = RateLimitTracker()
      for left in ("9", "8"):
          tracker(Response(200, {"x-ratelimit-remaining": left}))
      assert tracker.current.remaining == 8
  ```
- Trade-off: None. A test only; it passes on the snapshot.
- Test:      The test above fails on the mutation.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 34 | `limit` default -> `"x-limit"` | ratelimit, rate_retry, declarations | caught | |
| 2 | 35 | `remaining` default -> `"x-remaining"` | ratelimit, rate_retry, declarations | caught | |
| 3 | 36 | `reset` default -> `"x-reset"` | full `tests` | caught | |
| 4 | 42 | `responses` starts at 1 | ratelimit, rate_retry, declarations | caught | |
| 5 | 46 | `responses` never counts | ratelimit, rate_retry, declarations | caught | |
| 6 | 46 | only statuses below 400 counted | full `tests` | survived | The code has no status branch and the docstring says it counts responses. A test would guard only against an invented branch |
| 7 | 49 | `limit=self.limit` not passed | ratelimit, rate_retry, declarations | caught | |
| 8 | 50 | `remaining=self.remaining` not passed | ratelimit, rate_retry, declarations | caught | |
| 9 | 51 | `reset=self.reset` not passed | ratelimit, rate_retry, declarations | caught | |
| 10 | 53 | unknown readings replace known ones | ratelimit, rate_retry, declarations | caught | |
| 11 | 53 | only the first known reading kept | full `tests` | survived | ratelimit.tracker-01 |
| 12 | 57 | `current` left out of `str` | ratelimit, rate_retry, declarations | caught | |

The setup check is row 0 of ratelimit.reading.

## Considered and kept
- `tracker.remaining` is a header name while `tracker.current.remaining` is a count. `RateLimitReset` names its settings the same way, and comparing the name with a number fails loudly.
- A reading with `remaining` only replaces a fuller earlier one, so `current.limit` can become `None`. Mixing two responses would report a state no response had.
- No lock. The docstring and `docs/observers.md` say the latest to land wins.
- The text of a reading with no limit is ratelimit.reading-01.

## Unproven
None.
