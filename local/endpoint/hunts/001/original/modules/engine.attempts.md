# engine.attempts
Verdict: minor changes
Verified: 2026-12-23, 0 confirmed, 1 revised, 0 rejected

## engine.attempts-01: A deadline that cuts short the reading of a rejected stream raises `EndpointTimeoutError`
- Verdict:   revised -- reproduced on 3.12 and 3.14, over a mock and a real socket; a smaller fix gives the same result
- Final severity: low
- Correction: The fix repeats the message and the deadline test. Let the failure fall into the check that follows instead. In `open_attempts`:
  ```python
  if reply is not None and head is not None:
      if (isinstance(reply, Response)
              or call.accepts(head.status_code)):
          return reply
      try:
          return (yield reply.read)  # type: ignore[no-any-return]
      except TransportError as exc:
          failure = exc
          now     = time.monotonic()
  ```
  `TransportError`, not only the timeout, so a stream follows the same rule as a whole response: any failure once the deadline has passed is a `DeadlineExceededError`. A shorter `timeout`, or no deadline, still gives `EndpointTimeoutError`. Tested alone: `tests` and `examples` pass.
- Where:     `open_attempts`, lines 109-113
- Type:      bug
- Severity:  low
- Problem:   From errors.transport-E2. `yield reply.read` for a rejected stream is outside the deadline check. A stalled error body raises `EndpointTimeoutError`, though `docs/guides/reliability.md` and the docstring say a deadline that passes raises `DeadlineExceededError`.
- Evidence:
  ```python
  import httpx2
  from endpoint import Client, RequestOptions, Stream
  from endpoint.transports import HTTPXTransport

  class Body(httpx2.SyncByteStream):
      def __iter__(self):
          raise httpx2.ReadTimeout("stalled")
          yield

  class Api(Client): HOST = "https://api.test"
  api = Api(transport=HTTPXTransport(client=httpx2.Client(
      transport=httpx2.MockTransport(lambda r: httpx2.Response(500, stream=Body())))))
  for kind in (Stream, dict):
      try: api.request("GET", "/x", kind, options=RequestOptions(deadline=5))
      except Exception as exc: print(kind.__name__, type(exc).__name__)
  ```
  ```
  Stream EndpointTimeoutError
  dict DeadlineExceededError
  ```
- Fix:
  ```python
                      try:
                          return (yield reply.read)  # type: ignore[no-any-return]
                      except EndpointTimeoutError as exc:
                          if expires is None or not (
                              is_cut or time.monotonic() >= expires
                          ):
                              raise
                          raise DeadlineExceededError(
                              f"{call.request} did not finish within "
                              f"{call.deadline}s, after {attempt} attempt(s)",
                          ) from exc
  ```
  Tested: full suite, ruff, mypy pass. Both lines of the script then say `DeadlineExceededError`.
- Trade-off: Code that catches `TransportError` no longer catches this case, as for every other deadline. Without a deadline, or with a shorter `timeout`, nothing changes. Runs only for a rejected stream.
- Test:      The script above as a test, in both modes.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 69 | `attempt` never grows | tests (all) | caught (suite hangs) | - |
| 2 | 75 | `is_cut` always True with a deadline | tests (all) | caught | - |
| 3 | 86 | never earn budget | tests (all) | caught | - |
| 4 | 87 | retry without `may_repeat` | tests (all) | caught | - |
| 5 | 91 | rules read an undecoded body | tests (all) | caught | - |
| 6 | 101 | `now >= expires` for the wait | tests (all) | caught | - |
| 7 | 104 | never spend budget | tests (all) | caught | - |
| 8 | 112 | return a rejected stream unread | tests (all) | caught | - |
| 9 | 116 | any timeout is the deadline | tests (all) | caught | - |
| 10 | 115 | drop `now >= expires` | tests (all) | caught | - |
| 11 | 126 | do not close a retried stream | tests (all) | caught | - |
| 12 | 136 | repeat an unreplayable body | tests (all) | caught | - |
| 13 | 138 | ignore `call.retry` | tests (all) | caught | - |
| 14 | 140 | ignore the idempotency key | tests (all) | caught | - |

## Considered and kept
- errors.transport-E2: confirmed, it is engine.attempts-01.
- A rejected stream whose body fails in transit after the last attempt raises `TransportError` and not the status error. A whole response that fails mid-body does the same.
- The retry policy asks with a stream's body unread. Known, recorded in the decisions.
- `DeadlineExceededError` is not a `TransportError`, so one raised by `limit_timeout` on a later hop is not retried.

## Unproven
None.
