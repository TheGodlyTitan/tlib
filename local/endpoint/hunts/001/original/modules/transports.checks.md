# transports.checks
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## transports.checks-01: A transport class passed instead of an instance is accepted
- Verdict:   confirmed -- raw `TypeError` in both modes on httpx2 2.0.0 and 2.18.1; with the fix both are refused when the client is made
- Final severity: low
- Correction: None to the code. It stays apart from clients.checks-02: transports sits below clients and cannot import `check_object`.
- Where:     `require_sync` line 41 and `require_async` line 65
- Type:      bug
- Severity:  low
- Problem:   `Client(transport=HTTPXTransport)`, without the parentheses, is accepted. The class has `send` and `close`, so `isinstance` passes. The first call then fails with a raw `TypeError` that does not name the mistake.
- Evidence:  Python 3.14, httpx2 2.18.1 and 2.0.0.
  ```python
  for cls, kind in ((Client, HTTPXTransport), (AsyncClient, AsyncHTTPXTransport)):
      api = cls(host=url, transport=kind)          # accepted
      api.request("GET", "/get", dict)             # (awaited for AsyncClient)
  ```
  ```
  TypeError HTTPXTransport.send() missing 1 required positional argument: 'request'
  TypeError AsyncHTTPXTransport.send() missing 1 required positional argument: 'request'
  ```
- Fix:       In both functions, before the `isinstance` test:
  ```python
  if isinstance(transport, type):
      raise ConfigurationError(
          f"{transport.__name__} is a class; pass an instance of it",
      )
  ```
- Trade-off: A class whose `send` and `close` are static or class methods would now be refused. None exists in `src`, `tests` or `examples` (grep for `transport=`). Full `tests` and `examples`, ruff and mypy pass with the fix. It runs once per client.
- Test:
  ```python
  @pytest.mark.parametrize("client, kind", [(BLOCKING, HTTPXTransport), (AWAITED, AsyncHTTPXTransport)])
  def test_a_transport_class_is_refused(client, kind):
      with pytest.raises(ConfigurationError, match="is a class"):
          client.client(host="https://a.test", transport=kind)
  ```

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 70 | 26 | `'if send is None:\n        return False' -> 'if send is None:\n        return True'` | related, then full `tests` | survived | Not reachable from callers: both `require_*` check `isinstance` first, and `clients/base.py` calls `sends_coroutine` only on a checked transport. `iscoroutinefunction(None)` is False, so the two lines are also redundant. Too small to report. |
| 71 | 28 | `'return iscoroutinefunction(send)' -> 'return False'` | related | caught | - |
| 72 | 41 | `'if not isinstance(transport, SyncTransport):' -> 'if False:'` | related | caught | - |
| 73 | 46 | `'if sends_coroutine(transport):\n' -> 'if False:\n'` | related | caught | - |
| 74 | 65 | `'if not isinstance(transport, AsyncTransport):' -> 'if False:'` | related | caught | - |
| 75 | 70 | `'if not sends_coroutine(transport):\n' -> 'if False:\n'` | related | caught | - |

"related" is `tests/test_*.py` for: transports, sessions, settings, httpx_mock, security, client, properties, failures, execution, reliability, error_base. The unmutated copy passed them (633 tests).

## Considered and kept
- Only `send` is checked for being awaitable, not `close` or `stream`. A wrong one fails with a `TypeError` that names it, or a `RuntimeWarning`, and the protocols declare the right form.
- A sync wrapper that returns a coroutine is refused by `AsyncClient`. The message and `docs/guides/extending.md` both say `send` must be a coroutine function.

## Unproven
None.
