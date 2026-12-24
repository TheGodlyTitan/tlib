# Module: errors.request

- Stage: verified
- File: endpoint/src/endpoint/errors/request.py

## errors.request-01: `RequestError` says it covers sending, but a failed send is not one

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/errors/request.py:14`, `endpoint/docs/reference.md:136`. `RequestError` docstring, line 14; the same sentence in `docs/reference.md` line 136
- Files: `endpoint/src/endpoint/errors/request.py`, `endpoint/docs/reference.md`, `endpoint/tests/test_failures.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The docstring says "A request could not be built or sent." A refused connection or a timeout is a request that could not be sent. It raises `TransportError` or `EndpointTimeoutError`, which do not derive from `RequestError`. A caller who writes `except RequestError` to catch "could not be sent" misses every network failure. HTTPX, which this library sends through, does the opposite: its `RequestError` is the base of its `TransportError`. The only `RequestError` raised at send time is `RequestValidationError`, for a URL or header the transport refuses.

### Evidence

Script, same output on 3.12 and 3.14:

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

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/errors/request.py:13-15`:

```python
class RequestError(EndpointError):
    """A request could not be built or sent."""

```

### Context

- **Callers:** `RequestError` is used at `endpoint/src/endpoint/errors/request.py:17`, `endpoint/src/endpoint/errors/request.py:25`. Found by searching for the name.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Severity low. No example or guide catches `RequestError`, and `docs/guides/errors.md` already separates the two cases correctly. Only one sentence is loose.

**First proposal:**

Change the words, not the hierarchy.

    class RequestError(EndpointError):
        """A request could not be built, or cannot be sent as it is.

        A network failure is a `TransportError`, which is not a `RequestError`.
        """

In `docs/reference.md`:

    | `RequestError` | A request could not be built, or cannot be sent as it is. |

**Trade-offs and behavior changes:**

Text only. No public API change. Making `TransportError` derive from `RequestError` instead would change what existing `except` clauses catch.

### Test

None needed for wording. `test_public_interface` already fails if the bases change. The docstring change passes `test_public_interface.py`, `test_docs.py` and `test_failures.py` on a copy (60 passed).

### Verified

revised -- a refused connection is not a `RequestError`, on 3.12 and 3.14; the text fix is right, the severity is not Severity was medium when first reported.

## Considered

- `RequestValidationError` says "a request that fails this way never leaves the process". It is true of the request that failed. A later page or a retry can fail this way after earlier requests were sent, but the failing one is still not sent. The redirect case, where this misleads about a mutation, is `errors.request-E1 (now engine.hops-02)` and belongs in `engine.hops`.
- `RequestValidationError` says "Supplied arguments do not satisfy an operation's declaration". It is also raised for a header or URL the transport refuses, for `client.request` with no declared operation, and for an idempotency key with no `IDEMPOTENCY_HEADER`. All are bad arguments from the caller, so the summary does not mislead.
- `RequestEncodingError` says "A request body". Every raise site is a body or a multipart part (`engine/bodies.py`, `engine/parts.py`, the codecs and adapters). `form_codec` and `parts` turn a `RequestValidationError` into it on purpose.
- `RequestError` is never raised itself. It is the shared base and is exported so that callers can catch both.

Every mutation tried is in `../original/modules/errors.request.md`.

## Minor

- none

## Unproven

- none
