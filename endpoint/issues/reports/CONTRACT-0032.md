---
id: CONTRACT-0032
title: "`RequestError` says it covers sending, but a failed send is not one"
type: contract
severity: low
status: fixed
where: "src/endpoint/errors/request.py:14"
symbol: "RequestError"
files:
  - "src/endpoint/errors/request.py"
  - "docs/reference.md"
  - "tests/test_failures.py"
depends: []
after: []
known_as:
  - "HUNT-001/errors.request-01"
question: ""
answer: ""
note: ""
commits:
  - "f49d3d6c023fe21f58240787561244557c59cea0"
duplicate_of: ""
---

## Problem

The docstring says "A request could not be built or sent." A refused connection or a timeout is a request that could not be sent. It raises `TransportError` or `EndpointTimeoutError`, which do not derive from `RequestError`. A caller who writes `except RequestError` to catch "could not be sent" misses every network failure. HTTPX, which this library sends through, does the opposite: its `RequestError` is the base of its `TransportError`. The only `RequestError` raised at send time is `RequestValidationError`, for a URL or header the transport refuses.

## Evidence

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

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/errors/request.py:13-15`:

```python
class RequestError(EndpointError):
    """A request could not be built or sent."""

```

## Context

- **Callers:** `RequestError` is used at `endpoint/src/endpoint/errors/request.py:17`, `endpoint/src/endpoint/errors/request.py:25`. Found by searching for the name.

Legacy HUNT-001/errors.request-01 · local/endpoint/hunts/001/findings.md:252 · local/endpoint/hunts/001/modules/errors.request.md:6

`endpoint/src/endpoint/errors/request.py:14`, `endpoint/docs/reference.md:136`. `RequestError` docstring, line 14; the same sentence in `docs/reference.md` line 136

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/errors.request.md:5, trace.md:163. Raised medium, verdict revised, first check passed, changes src+docs, side effect -. Converted scope is historical. Legacy commits f49d3d6.

## Fix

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

## Test

None needed for wording. `test_public_interface` already fails if the bases change. The docstring change passes `test_public_interface.py`, `test_docs.py` and `test_failures.py` on a copy (60 passed).

## Verified

revised -- a refused connection is not a `RequestError`, on 3.12 and 3.14; the text fix is right, the severity is not Severity was medium when first reported.
