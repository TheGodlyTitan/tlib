# ratelimit.reading
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## ratelimit.reading-01: A reading with no limit prints as `9/None requests remaining`
- Verdict:   confirmed -- prints `9/None requests remaining` on 3.12 and 3.14
- Final severity: low
- Where:     `RateLimit.__str__`, lines 80-83
- Type:      bug
- Severity:  low
- Problem:   `is_known` needs only `remaining`. An API that sends `remaining` and no limit gives `9/None requests remaining`. `str(RateLimitTracker())` shows the same text, because it prints `current`.
- Evidence:  `print(str(RateLimit.read(Response(200, {"x-ratelimit-remaining": "9"}))))` prints `9/None requests remaining`.
- Fix:
  ```python
          of = "" if self.limit is None else f"/{self.limit}"
          return f"{self.remaining}{of} requests remaining"
  ```
- Trade-off: The text changes only when `limit` is `None` (`9 requests remaining`). Compared with a full, an unknown and a zero reading: all the same. The full tests pass on 3.12 and 3.14; ruff and mypy pass.
- Test:      `assert str(RateLimit(remaining=9)) == "9 requests remaining"` (fails on the snapshot, passes with the fix).

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 0 | 9 | Setup check: module raises `RuntimeError` on import | ratelimit, rate_retry, declarations | caught | Proves the copy is what is tested |
| 1 | 39 | `limit` default -> `"x-limit"` | ratelimit, rate_retry, declarations | caught | |
| 2 | 40 | `remaining` default -> `"x-remaining"` | ratelimit, rate_retry, declarations | caught | |
| 3 | 41 | `reset` default -> `"x-reset"` | full `tests` | caught | |
| 4 | 53 | `reset=integer_header(...)` -> `reset=None` | ratelimit, rate_retry, declarations | caught | |
| 5 | 59 | `is_known` tests `limit`, not `remaining` | ratelimit, rate_retry, declarations | caught | |
| 6 | 64 | `used` drops the `limit is None` check | ratelimit, rate_retry, declarations | caught | |
| 7 | 66 | `limit - remaining` -> `remaining` | ratelimit, rate_retry, declarations | caught | |
| 8 | 71 | `remaining <= 0` -> `< 0` | ratelimit, rate_retry, declarations | caught | |
| 9 | 71 | unknown reading counts as exhausted | ratelimit, rate_retry, declarations | caught | |
| 10 | 78 | `< threshold` -> `<= threshold` | ratelimit, rate_retry, declarations | caught | |
| 11 | 81 | `if not self.is_known` -> `if False` | ratelimit, rate_retry, declarations | caught | |
| 12 | 83 | `remaining` and `limit` swapped in the text | ratelimit, rate_retry, declarations | caught | |
| 13 | 93 | absent header returns `0`, not `None` | ratelimit, rate_retry, declarations | caught | |
| 14 | 96 | `int(float(raw))` -> `int(raw)` | ratelimit, rate_retry, declarations | caught | |
| 15 | 97 | `OverflowError` no longer caught | ratelimit, rate_retry, declarations | caught | |
| 16 | 96 | `int(float(raw))` -> `round(float(raw))` | full `tests` | survived | No test or docstring says how `1.9` is cut. Only `600.0` is promised. The place where cutting hurts is ratelimit.reset-01 |
| 17 | 15 | dataclass no longer `frozen` | full `tests` | survived | A guard against caller mistakes. Nothing in the package writes to a reading |

## Considered and kept
- `integer_header` goes through `float`, so it rounds integers above 2**53 (`9007199254740993` reads as `...992`). It reads counts and Unix times, which are far smaller. Going through `float` is what accepts `600.0`.
- `integer_header` also takes `1_0` and ` 7 `. No API sends a wrong number this way.
- A fractional `remaining` such as `0.5` reads as `0`. Less than one request is left, so "exhausted" is right.
- `integer_header` sits in `ratelimit` though `examples/github/errors.py` and the errors guide use it in error rules. Both use it on a rate-limit header.
- `read` runs on every response through the tracker. One tracker call takes about 4 microseconds. No change needed.

## Unproven
None.
