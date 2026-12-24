# errors.transport
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 1 revised, 0 rejected

## errors.transport-01: `TransportError` docstring says no response arrived and the cause is always kept
- Verdict:   revised -- all three cases reproduced over a socket on 3.12 and 3.14; the text fix is right, the severity is not
- Final severity: low
- Correction: Severity low. The old text does not say the server never acted, and a timeout already leaves that open. No example decides a repeat from it, and the retry policy does not read it. `docs/guides/errors.md` says "No usable response arrived", which is right.
- Where:     `TransportError` docstring, lines 14-18; copied to `docs/reference.md` line 141
- Type:      contract
- Severity:  medium
- Problem:   The docstring says the call "failed before a response arrived". It is also raised after the status and headers arrived: a cut body, whole or streamed. A caller who trusts the text may think the server never acted, and send a `POST` again. The docstring also says the transport's error "stays available as `__cause__`". `translate_errors` raises `from None` for a `LocalProtocolError`, so there is no cause. `docs/guides/extending.md` already allows that for header text; the public docstring does not.
- Evidence:  Python 3.12 and 3.14, httpx2 2.18.1. Script:
  ```python
  import socket, threading, time
  from endpoint import Client, Stream

  def serve(reply, hold):
      s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen()
      def run():
          while True:
              c, _ = s.accept()
              def one(c=c):
                  c.recv(65536); c.sendall(reply); time.sleep(hold); c.close()
              threading.Thread(target=one, daemon=True).start()
      threading.Thread(target=run, daemon=True).start()
      return f"http://127.0.0.1:{s.getsockname()[1]}"

  def show(label, call):
      try:
          call(); print(label, "-> no error")
      except Exception as e:
          print(label, "->", type(e).__name__, "| cause:", type(e.__cause__).__name__, "|", e)

  with Client(host=serve(b"HTTP/1.1 200 OK\r\nContent-Length: 10\r\n\r\nabc", 0)) as api:
      show("A cut body, whole", lambda: api.request("GET", "/x", bytes))
      stream = api.request("GET", "/x", Stream)
      print("B stream head arrived: status", stream.response.status_code)
      show("B cut body, stream read", stream.read)

  with Client(host=serve(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n", 1), timeout=0.5) as api:
      show("C", lambda: api.request("GE T", "/x", bytes))
  ```
  Output (ports shortened):
  ```
  A cut body, whole -> TransportError | cause: RemoteProtocolError | GET http://127.0.0.1:N/x failed: peer closed connection without sending complete message body (received 3 bytes, expected 10)
  B stream head arrived: status 200
  B cut body, stream read -> TransportError | cause: RemoteProtocolError | GET http://127.0.0.1:N/x failed: peer closed connection without sending complete message body (received 3 bytes, expected 10)
  C -> TransportError | cause: NoneType | GE T http://127.0.0.1:N/x failed: it is not valid HTTP
  ```
- Fix:       In `errors/transport.py`:
  ```python
  class TransportError(EndpointError):
      """The request could not be sent, or its response did not fully arrive.

      The server may have acted on it, and a stream may raise this after its
      status. The underlying transport's own error is usually `__cause__`; it
      is left out where its text may quote a header.
      """
  ```
  In `docs/reference.md`, the `TransportError` row: "The request could not be sent, or its response did not fully arrive." In a copy with both edits the full suite gave 1603 passed, 1 skipped; ruff and `lint_docs.py` were clean.
- Trade-off: Text only. No change to behaviour or to the public interface.
- Test:      None needed for the wording. `tests/test_transports.py` already covers the cut-body case.

## Elsewhere
### errors.transport-E1: A wrong `Content-Length` header lets a raw `h11` error escape
- Verdict:   confirmed -- a raw `h11` error for both lengths, on 3.12 and 3.14; already covered
- Final severity: low
- Owner: transports.httpx_messages-02
- Module:    transports.httpx_messages
- Severity:  low
- Problem:   `translate_errors` catches `httpx2` errors, but a body that does not match a caller's `Content-Length` header raises `h11._util.LocalProtocolError`, which is not one. It reaches the caller of `Client.request` and is not an `EndpointError`. `except EndpointError` misses it.
- Evidence:  Python 3.12 and 3.14, httpx2 2.18.1. `serve` is the helper in errors.transport-01.
  ```python
  url = serve(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n", 1)
  for n in ("1", "100"):
      with Client(host=url, timeout=0.5) as api:
          try:
              api.request("POST", "/x", bytes, body=b"abcdef",
                          options=RequestOptions(headers={"Content-Length": n}))
          except Exception as e:
              print(n, type(e).__module__, type(e).__name__, isinstance(e, EndpointError), e)
  ```
  ```
  1 h11._util LocalProtocolError False Too much data for declared Content-Length
  100 h11._util LocalProtocolError False Too little data for declared Content-Length
  ```

### errors.transport-E2: A deadline that cuts short the reading of a rejected stream raises `EndpointTimeoutError`
- Verdict:   confirmed -- reproduced over a socket on 3.12 and 3.14; already covered
- Final severity: low
- Owner: engine.attempts-01
- Module:    engine.attempts
- Severity:  low
- Problem:   `docs/guides/reliability.md` says an attempt the deadline cut short raises `DeadlineExceededError`. For a stream with a rejected status, `open_attempts` reads the error body with `yield reply.read`, outside the `except TransportError` and the `is_cut` check. A stalled body then raises `EndpointTimeoutError`, and the status error is lost.
- Evidence:  `serve` is the helper in errors.transport-01. No `timeout` is set, so only the deadline limits the call.
  ```python
  url = serve(b"HTTP/1.1 500 Oops\r\nContent-Length: 10\r\n\r\nabc", 3)
  with Client(host=url) as api:
      show("D", lambda: api.request("GET", "/x", Stream, options=RequestOptions(deadline=0.5)))
  ```
  ```
  D -> EndpointTimeoutError | cause: ReadTimeout | GET http://127.0.0.1:N/x timed out
  ```

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 13 | `TransportError` base to `Exception` | full `tests` | caught (1 failed: public interface) | |
| 2 | 13 | `TransportError` bases to `(EndpointError, OSError)` | full `tests` | caught (1 failed: public interface) | |
| 3 | 21 | `EndpointTimeoutError` base to `EndpointError` | full `tests` | caught (9 failed) | |
| 4 | 21 | `EndpointTimeoutError` also extends `TimeoutError` | full `tests` | caught (1 failed: public interface) | |
| 5 | 25 | `DeadlineExceededError` base to `Exception` | full `tests` | caught (1 failed: public interface) | |
| 6 | 25 | `DeadlineExceededError` base to `TransportError` | full `tests` | caught (5 failed) | |
| 7 | 25 | `DeadlineExceededError` base to `EndpointTimeoutError` | full `tests` | caught (5 failed) | |
| 8 | 7 | drop `DeadlineExceededError` from `__all__` | full `tests` | survived | Does not matter: `errors/__init__.py` imports the name explicitly and nothing star-imports this module. |
| 9 | 8 | drop `EndpointTimeoutError` from `__all__` | full `tests` | survived | Same reason as 8. |
| 10 | 9 | drop `TransportError` from `__all__` | full `tests` | survived | Same reason as 8. |

## Considered and kept
- `DeadlineExceededError` is not a `TransportError`. It covers the whole call, waits included, and can be raised before anything is sent (`limit_timeout`). The retry loop catches `TransportError`, so the split also stops a spent deadline from being retried. The docstring and tests state it.
- `EndpointTimeoutError` does not extend the builtin `TimeoutError`. No caller or document expects that, and adding it would also make it an `OSError`.
- The name `EndpointTimeoutError` carries a prefix the other two do not need for the same reason: a plain `TimeoutError` would hide the builtin.
- "A single network call exceeded its timeout": HTTPX applies the timeout to each network operation, which `limit_timeout`'s notes already say. The sentence does not promise a total per call.
- No elsewhere.md entry names this module.

## Unproven
- httpx2 2.0.0, the oldest supported version, was not tried: both environments hold 2.18.1. Running the scripts above against 2.0.0 would settle whether E1 and the causes are the same there.
