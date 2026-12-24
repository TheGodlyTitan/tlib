# transports.httpx
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## transports.httpx-01: No test checks that a streamed call's query stays out of the log
- Verdict:   confirmed -- mutation rerun: the full `tests` folder still passes, and the proposed test fails on it, for each of the two transports
- Final severity: low
- Where:     `HTTPXTransport.stream`, line 102 (also `AsyncHTTPXTransport.stream`, `async_httpx.py` line 104)
- Type:      test
- Severity:  low
- Problem:   Removing `hide_queries()` from either `stream` passes every test. HTTPX would then log query API keys of streamed calls. `docs/guides/authentication.md` promises it does not.
- Evidence:  Mutations 12 and 29 survived the full `tests` folder. `test_no_log_shows_a_query_or_a_password` makes whole calls only.
- Fix:       Add the test. No source change.
- Trade-off: None; one test, passes on the current code and fails on each mutant (run).
- Test:
  ```python
  @pytest.mark.parametrize("path", ["/get", "/status/404"])
  def test_no_log_shows_the_query_of_a_stream(mode, server, caplog, path):
      async def go():
          async with AWAITED.client(host=server.url) as api:
              opened = await api.request("GET", path, AWAITED.stream, params={"private": "s3cr3t"})
              await opened.read()

      with caplog.at_level(logging.DEBUG, logger="httpx2"):
          try:
              if mode is AWAITED:
                  asyncio.run(go())
              else:
                  with BLOCKING.client(host=server.url) as api:
                      api.request("GET", path, BLOCKING.stream, params={"private": "s3cr3t"}).read()
          except HTTPStatusError:
              pass
      assert caplog.records
      assert "s3cr3t" not in caplog.text
  ```

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 68 | `'client is not None and not isinstance(client, httpx2.Client)' -> 'False'` | related | caught | - |
| 2 | 74 | `'(timeout is not None or options)' -> '(timeout is not None)'` | related | caught | - |
| 3 | 76 | `'options["timeout"] = timeout' -> 'pass'` | related | caught | - |
| 4 | 82 | `'if client is None:\n            options' -> 'if False:\n            options'` | related | caught | - |
| 5 | 84 | `'watch_log()' -> 'pass'` | related, then full `tests` | caught | - |
| 6 | 85 | `'self.owns_client = client is None' -> 'self.owns_client = True'` | related | caught | - |
| 7 | 86 | `'30.0 if' -> '31.0 if'` | related | caught | - |
| 8 | 91 | `'check_open(self.client)\n        with' -> 'with'` | related | caught | - |
| 9 | 95 | `'follow_redirects = False,\n            )\n        return' -> 'follow_redirects = True,\n            )\n '` | related | caught | - |
| 10 | 92 | `'with translate_errors(request), hide_queries():\n            ' -> 'with translate_errors(request):\n        '` | related | caught | - |
| 11 | 101 | `'check_open(self.client)\n        with translate_errors(reques' -> 'with translate_errors(request), hide_que'` | related | caught | - |
| 12 | 102 | `'with translate_errors(request), hide_queries():\n            ' -> 'with translate_errors(request):\n        '` | related, then full `tests` | survived | httpx-01 |
| 13 | 106 | `'stream           = True,\n                follow_redirects = ' -> 'stream           = True,\n               '` | related | caught | - |
| 14 | 111 | `'with translate_errors(request):\n                yield' -> 'if True:\n                yield'` | related | caught | - |
| 15 | 114 | `'chunks(), raw.close)' -> 'chunks(), lambda: None)'` | related | caught | - |
| 16 | 118 | `'if self.owns_client:' -> 'if False:'` | related | caught | - |
| 17 | 130 | `'self.close()\n' -> 'pass\n'` | related | caught | - |

"related" is `tests/test_*.py` for: transports, sessions, settings, httpx_mock, security, client, properties, failures, execution, reliability, error_base. The unmutated copy passed them (633 tests).

## Considered and kept
- `__init__` is nearly the same in the two transports. The client types and refusals differ, and I-034 (repeated request logic) is closed.
- `timeout=None` means 30 seconds, not no limit. The docstring says so.
- `self.client = client or ...` uses truth, not `is None`. `httpx2` clients define neither `__bool__` nor `__len__`.
- A stream read after its transport closed raises `TransportError` (checked), so it stays inside `EndpointError`.

- A lent client's `params` breaking the query is httpx_messages-01, and cookies reaching other hosts is sent_cookies-01.

## Unproven
None.
