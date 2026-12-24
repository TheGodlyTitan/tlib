# transports.log_filter
Verdict: sound
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## transports.log_filter-01: No test checks that the filter is added once
- Verdict:   confirmed -- mutation rerun: the full `tests` folder still passes, and the proposed test fails on it
- Final severity: low
- Where:     `watch_log`, line 51, and `FILTER`, line 45
- Type:      test
- Severity:  low
- Problem:   Adding `URLFilter()` instead of `FILTER` passes every test. Each new transport would then add one more filter to a process-wide logger, for good.
- Evidence:  Mutation 66 survived the full `tests` folder.
- Fix:       Add the test. No source change.
- Trade-off: None; one test, passes on the current code and fails on the mutant (run).
- Test:
  ```python
  def test_many_transports_add_one_log_filter():
      logger = logging.getLogger("httpx2")
      HTTPXTransport().close()
      before = len(logger.filters)
      HTTPXTransport().close()
      assert len(logger.filters) == before
  ```

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 60 | 34 | `'if SENDING.get() and' -> 'if'` | related | caught | - |
| 61 | 38 | `'query=None, userinfo=b""' -> 'query=None'` | related | caught | - |
| 62 | 38 | `'query=None, userinfo=b""' -> 'userinfo=b""'` | related | caught | - |
| 63 | 42 | `'return True\n' -> 'return False\n'` | related | caught | - |
| 64 | 34 | `'isinstance(record.args, tuple)' -> 'record.args'` | related, then full `tests` | survived | Differs only for a record whose one argument is a mapping. httpx2 logs none. |
| 65 | 61 | `'SENDING.reset(token)' -> 'pass'` | related | caught | - |
| 66 | 51 | `'addFilter(FILTER)' -> 'addFilter(URLFilter())'` | related, then full `tests` | survived | log_filter-01 |

"related" is `tests/test_*.py` for: transports, sessions, settings, httpx_mock, security, client, properties, failures, execution, reliability, error_base. The unmutated copy passed them (633 tests).

## Considered and kept
- The filter is on the `httpx2` logger only. httpx2 logs through that one name (`_client.py`; `alias_httpx()` does not change it).
- `httpcore` and `hpack` `DEBUG` logs can show headers. `docs/guides/authentication.md` says so.
- `hide_queries` also hides user information, though its name says queries. The module docstring says both.

## Unproven
None.
