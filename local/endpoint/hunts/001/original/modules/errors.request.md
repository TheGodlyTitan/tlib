# errors.request
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 1 revised, 0 rejected

## errors.request-01: `RequestError` says it covers sending, but a failed send is not one
- Verdict:   revised -- a refused connection is not a `RequestError`, on 3.12 and 3.14; the text fix is right, the severity is not
- Final severity: low
- Correction: Severity low. No example or guide catches `RequestError`, and `docs/guides/errors.md` already separates the two cases correctly. Only one sentence is loose.
- Where:     `RequestError` docstring, line 14; the same sentence in `docs/reference.md` line 136
- Type:      contract
- Severity:  medium
- Problem:   The docstring says "A request could not be built or sent." A refused connection or a timeout is a request that could not be sent. It raises `TransportError` or `EndpointTimeoutError`, which do not derive from `RequestError`. A caller who writes `except RequestError` to catch "could not be sent" misses every network failure. HTTPX, which this library sends through, does the opposite: its `RequestError` is the base of its `TransportError`. The only `RequestError` raised at send time is `RequestValidationError`, for a URL or header the transport refuses.
- Evidence:  Script, same output on 3.12 and 3.14:

      import httpx2
      from endpoint import Client, RequestError, TransportError
      from endpoint.transports import HTTPXTransport

      def refuse(request):
          raise httpx2.ConnectError("connection refused", request=request)

      class Api(Client):
          HOST = "https://api.test"

      api = Api(transport=HTTPXTransport(client=httpx2.Client(transport=httpx2.MockTransport(refuse))))
      try:
          try:
              api.request("GET", "/x", dict)
          except RequestError:
              print("caught as RequestError")
      except Exception as exc:
          print("not caught:", type(exc).__mro__[:3])
      print(issubclass(TransportError, RequestError), issubclass(httpx2.ConnectError, httpx2.RequestError))

  Output:

      not caught: (<class 'endpoint.errors.transport.TransportError'>, <class 'endpoint.errors.base.EndpointError'>, <class 'Exception'>)
      False True

  `docs/guides/errors.md` already separates the two: "Before sending: the arguments or body are wrong" and "No usable response arrived". The hierarchy is recorded in `tests/public_interface.txt`, so it reads as intended. Only the sentence is wrong.
- Fix:       Change the words, not the hierarchy.

      class RequestError(EndpointError):
          """A request could not be built, or cannot be sent as it is.

          A network failure is a `TransportError`, which is not a `RequestError`.
          """

  In `docs/reference.md`:

      | `RequestError` | A request could not be built, or cannot be sent as it is. |

- Trade-off: Text only. No public API change. Making `TransportError` derive from `RequestError` instead would change what existing `except` clauses catch.
- Test:      None needed for wording. `test_public_interface` already fails if the bases change. The docstring change passes `test_public_interface.py`, `test_docs.py` and `test_failures.py` on a copy (60 passed).

## Elsewhere
### errors.request-E1: A redirect to a bad port raises `RequestValidationError` after the request was sent
- Verdict:   confirmed -- reproduced on 3.12 and 3.14; already covered
- Final severity: low
- Owner: engine.hops-02
- Module:    engine.hops
- Severity:  low
- Problem:   With `MAX_REDIRECTS` above 0, a server can answer with a `Location` whose port is not a number. `redirect_request` follows it, and the transport refuses it. The caller gets `RequestValidationError`, which `errors.request` documents as "never leaves the process and never costs quota". The first request did leave. On a 303 the `POST` has already been made, so a caller who trusts the message may repeat it. The docstring of `redirect_request` also says "A malformed address is not followed."
- Evidence:  Script, same output on 3.12 and 3.14:

      import httpx2
      from endpoint import Client, RequestValidationError
      from endpoint.transports import HTTPXTransport

      sent = []
      def handler(request):
          sent.append(f"{request.method} {request.url}")
          return httpx2.Response(int(status), headers={"location": location})

      class Api(Client):
          HOST = "https://api.test"
          MAX_REDIRECTS = 3

      api = Api(transport=HTTPXTransport(client=httpx2.Client(transport=httpx2.MockTransport(handler))))
      for method, status, location in [
          ("GET", 302, "https://other.test:notaport/"),
          ("POST", 303, "https://other.test:notaport/"),
      ]:
          sent.clear()
          try:
              api.request(method, "/x", dict)
          except RequestValidationError as exc:
              print("RequestValidationError:", exc, "| already sent:", sent)

  Output:

      RequestValidationError: GET https://other.test:notaport/ is not sendable: Invalid port: 'notaport' | already sent: ['GET https://api.test/x']
      RequestValidationError: GET https://other.test:notaport/ is not sendable: Invalid port: 'notaport' | already sent: ['POST https://api.test/x']

### errors.request-E2: A very deeply nested JSON body raises a bare `RecursionError`
- Verdict:   confirmed -- reproduced on 3.12 and 3.14 for the standard library and Pydantic adapters; `MsgspecAdapter` raises `RequestEncodingError`; already covered
- Final severity: low
- Owner: adapters.stdlib-02 (and adapters.dictionary-02, adapters.pydantic-06, for their own `except`)
- Module:    adapters.stdlib (`adapters.dictionary` and `adapters.pydantic` catch the same pair)
- Severity:  low
- Problem:   `encode` catches `TypeError` and `ValueError` only. A body nested too deeply for `json.dumps` escapes as `RecursionError`, not `RequestEncodingError`, so `except EndpointError` misses it. `adapters.msgspec` line 78 already catches `RecursionError`.
- Evidence:  Script, output `builtins RecursionError` on 3.12 and 3.14 (stdlib adapter; the other two were read, not run):

      import httpx2
      from endpoint import Client
      from endpoint.transports import HTTPXTransport

      class Api(Client):
          HOST = "https://api.test"

      api = Api(transport=HTTPXTransport(client=httpx2.Client(transport=httpx2.MockTransport(lambda r: httpx2.Response(200, json={})))))
      body = []
      for _ in range(100_000):
          body = [body]
      try:
          api.request("POST", "/x", dict, body=body)
      except Exception as exc:
          print(type(exc).__module__, type(exc).__name__)

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| M1 | 13 | `RequestError` derives from `Exception` | `tests` | caught (`test_public_interface`) | |
| M2 | 17 | `RequestValidationError` derives from `EndpointError` | `tests` | caught (`test_public_interface`) | |
| M3 | 25 | `RequestEncodingError` derives from `EndpointError` | `tests` | caught (`test_public_interface`) | |
| M4 | 25 | `RequestEncodingError` derives from `RequestValidationError` | `tests` | caught (`test_public_interface`) | |
| M5 | 27 | Add `RequestEncodingError = RequestValidationError` after the class | `tests` | survived | No test tells the two classes apart when the bases still read the same. An alias like this is not a plausible edit. |
| M6 | 17 | `RequestValidationError` also derives from `ValueError` | `tests` | caught (`test_public_interface`) | |
| M7 | 9 | Drop `"RequestError"` from `__all__` | `tests` | survived | `errors/__init__.py` imports each name explicitly, so nothing reads this tuple. |

The unmutated copy passed: 1603 passed, 1 skipped (Python 3.14).

## Considered and kept
- `RequestValidationError` says "a request that fails this way never leaves the process". It is true of the request that failed. A later page or a retry can fail this way after earlier requests were sent, but the failing one is still not sent. The redirect case, where this misleads about a mutation, is `errors.request-E1` and belongs in `engine.hops`.
- `RequestValidationError` says "Supplied arguments do not satisfy an operation's declaration". It is also raised for a header or URL the transport refuses, for `client.request` with no declared operation, and for an idempotency key with no `IDEMPOTENCY_HEADER`. All are bad arguments from the caller, so the summary does not mislead.
- `RequestEncodingError` says "A request body". Every raise site is a body or a multipart part (`engine/bodies.py`, `engine/parts.py`, the codecs and adapters). `form_codec` and `parts` turn a `RequestValidationError` into it on purpose.
- `RequestError` is never raised itself. It is the shared base and is exported so that callers can catch both.

## Unproven
None.
