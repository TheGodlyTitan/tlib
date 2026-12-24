# transports.async_httpx
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## transports.async_httpx-01: No test shows that the async transport installs the log filter
- Verdict:   confirmed -- mutation rerun: the full `tests` folder still passes, and the proposed test fails on it
- Final severity: low
- Where:     `AsyncHTTPXTransport.__init__`, line 83
- Type:      test
- Severity:  low
- Problem:   Removing `watch_log()` passes every test, because a blocking transport made earlier in the same process has already added the filter. In a program that only uses `AsyncClient`, query API keys would be logged.
- Evidence:  Mutation 22 survived the full `tests` folder.
- Fix:       Add the test. No source change.
- Trade-off: None; one test, passes on the current code and fails on the mutant (run). It removes the filter and the transport adds it back.
- Test:
  ```python
  @pytest.mark.parametrize("kind", [HTTPXTransport, AsyncHTTPXTransport])
  def test_each_transport_adds_the_log_filter(kind):
      logger = logging.getLogger("httpx2")
      logger.removeFilter(FILTER)
      transport = kind()
      assert FILTER in logger.filters
      closed = transport.close()
      if closed is not None:
          asyncio.run(closed)
  ```

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 18 | 67 | `'client is not None and not isinstance(client, httpx2.AsyncCl' -> 'False'` | related | caught | - |
| 19 | 73 | `'(timeout is not None or options)' -> '(timeout is not None)'` | related | caught | - |
| 20 | 75 | `'options["timeout"] = timeout' -> 'pass'` | related | caught | - |
| 21 | 81 | `'if client is None:\n            options' -> 'if False:\n            options'` | related | caught | - |
| 22 | 83 | `'watch_log()' -> 'pass'` | related, then full `tests` | survived | async_httpx-01 |
| 23 | 84 | `'self.owns_client = client is None' -> 'self.owns_client = True'` | related | caught | - |
| 24 | 85 | `'30.0 if' -> '31.0 if'` | related | caught | - |
| 25 | 93 | `'check_open(self.client)\n        with' -> 'with'` | related | caught | - |
| 26 | 97 | `'follow_redirects = False,\n            )\n        return' -> 'follow_redirects = True,\n            )\n '` | related | caught | - |
| 27 | 94 | `'with translate_errors(request), hide_queries():\n            ' -> 'with translate_errors(request):\n        '` | related | caught | - |
| 28 | 103 | `'check_open(self.client)\n        with translate_errors(reques' -> 'with translate_errors(request), hide_que'` | related | caught | - |
| 29 | 104 | `'with translate_errors(request), hide_queries():\n            ' -> 'with translate_errors(request):\n        '` | related, then full `tests` | survived | httpx-01 |
| 30 | 108 | `'stream           = True,\n                follow_redirects = ' -> 'stream           = True,\n               '` | related | caught | - |
| 31 | 113 | `'with translate_errors(request):\n                async for' -> 'if True:\n                async for'` | related | caught | - |
| 32 | 117 | `'chunks(), raw.aclose)' -> "chunks(), __import__('asyncio').sleep.__"` | related | caught | - |
| 33 | 121 | `'if self.owns_client:' -> 'if False:'` | related | caught | - |
| 34 | 133 | `'await self.close()' -> 'pass'` | related | caught | - |

"related" is `tests/test_*.py` for: transports, sessions, settings, httpx_mock, security, client, properties, failures, execution, reliability, error_base. The unmutated copy passed them (633 tests).

## Considered and kept
- `__init__` is nearly the same in the two transports. The client types and refusals differ, and I-034 (repeated request logic) is closed.
- `timeout=None` means 30 seconds, not no limit. The docstring says so.
- `self.client = client or ...` uses truth, not `is None`. `httpx2` clients define neither `__bool__` nor `__len__`.
- A stream read after its transport closed raises `TransportError` (checked), so it stays inside `EndpointError`.

- The dropped query with client `params` is httpx_messages-01. The missing stream log test is httpx-01.

## Unproven
None.
