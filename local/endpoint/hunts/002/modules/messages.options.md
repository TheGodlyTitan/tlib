# Module: messages.options

- Stage: verified
- File: endpoint/src/endpoint/messages/options.py

## messages.options-01: An empty idempotency key makes a payment repeat with no protection

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/engine/requests.py:107-114`, `build_call`; `endpoint/src/endpoint/engine/attempts.py:145`, `may_repeat`
- Files: `endpoint/src/endpoint/engine/requests.py`, `endpoint/src/endpoint/messages/options.py`, `endpoint/tests/test_reliability.py`
- Depends: none
- After: none
- Question: Refuse an empty idempotency key, which is sent today, even on a `GET` or from a blank `HEADERS` default? Recommended: Yes, since no API can recognise a repeat by it, and `None` already means "make one".
- Note: none
- Verdict: confirmed

### Problem

On a client with `IDEMPOTENCY_HEADER`, a `POST` is retried because it carries a key. An empty key counts as one, so the `POST` is sent up to three times with a blank header.

- **Actual:** Three sends with the key `''`, and no error.
- **Expected:** No repeat without a real key. `endpoint/docs/guides/reliability.md` says `POST` and `PATCH` are repeated "Only with an idempotency key, or `retry=True`".
- **Who meets it:** A caller of a client like `examples/stripe` whose key comes from a blank field or setting. Unusual use that goes wrong silently. Not `serious`: that a server treats a blank key as none, and so acts three times, was not shown.

### Evidence

```python
from endpoint import Client, EndpointError, RequestOptions, RetryPolicy
from endpoint.testing import MockTransport, Route

class Payments(Client):
    HOST = "https://a.test"
    IDEMPOTENCY_HEADER = "Idempotency-Key"

for label, extra in (
    ("no key",       {}),
    ("option empty", {"options": RequestOptions(idempotency_key="")}),
    ("header empty", {"headers": {"Idempotency-Key": ""}}),
):
    transport = MockTransport([Route.json("POST", "/pay", {}, 503)])
    api = Payments(transport=transport, retry=RetryPolicy(base_delay=0))
    try:
        api.request("POST", "/pay", dict, **extra)
    except EndpointError as error:
        keys = [call.headers["Idempotency-Key"][:6] for call in transport.calls]
        print(label, "| sent", len(keys), keys, type(error).__name__)
```

```text
no key | sent 3 ['8a11ba', '8a11ba', '8a11ba'] InternalServerError
option empty | sent 3 ['', '', ''] InternalServerError
header empty | sent 3 ['', '', ''] InternalServerError
```

Same on Python 3.12.10 and 3.14.3; the generated key differs per run.

### Cause

`build_call` tests the key with `is None` at `endpoint/src/endpoint/engine/requests.py:109`, `:111` and `:113`, so `""` is neither replaced nor refused. It becomes `Request.idempotency_key`, and `endpoint/src/endpoint/engine/attempts.py:145` asks only `is not None`.

### Context

- **Callers:** `build_call` builds every call, blocking and async, declared and imperative.
- **Same fault elsewhere:** A key from `RequestOptions`, `headers=`, `HEADERS` or a `Header` marker: all meet in `build_call`. A key of spaces is already refused as an invalid header.
- **Must keep working:** `None` keeps a key among the headers, else generates one; a key with no `IDEMPOTENCY_HEADER` is refused; `test_a_callers_own_idempotency_key_is_kept`.
- **Useful:** Known as U-02. `Response` and mocks need no change.

### Fix

Refuse it where all sources of the key have been read. Add it to the `Raises` of `build_call` and to the `idempotency_key` text of `RequestOptions`.

```python
if key == "":
    raise RequestValidationError(
        f"the idempotency key in {runtime.idempotency_header} is empty, "
        f"so no API could recognise a repeat; give one, or None",
    )
if key is not None:
    merged = ...
```

- **Tried:** Yes: both empty cases send nothing and raise; the full suite passes on 3.12 and 3.14; ruff and mypy are clean.
- **Behavior changes:** An empty key raises `RequestValidationError` before sending, on any method. A client whose `HEADERS` sets the key header to `""` then fails on every call.
- **Trade-offs:** None.
- **Rejected:** Generating a key instead: it hides the caller's mistake, and their own key would not survive a restart. A check only in `RequestOptions`: it misses the header.

### Test

In `endpoint/tests/test_reliability.py`, beside `test_a_callers_own_idempotency_key_is_kept`: an empty key by option and by header raises `RequestValidationError`, and `transport.calls` is empty.

### Verified

Reproduced on 3.12 and 3.14. A blank key in `RequestOptions(headers=)` and in the client's `HEADERS` does the same, and the fix refuses all four; a key of one space is refused already. `build_call` is the right place, the only one that sees every source. The Question now names `GET` and `HEADERS`. Not `serious`: no server was shown to act twice.

## messages.options-02: A very long time limit fails with a raw OverflowError

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/transports/httpx_messages.py:188-190`, `send_kwargs`
- Files: `endpoint/src/endpoint/transports/httpx_messages.py`, `endpoint/tests/test_transports.py`, `endpoint/tests/test_settings.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A number such as `1e9`, meant as "no limit", is accepted as a `timeout` or `deadline`. On Windows the blocking client then raises a bare `OverflowError` that `except EndpointError` does not catch. `10**400` fails on the async client too, and as a `deadline` even on the mock.

- **Actual:** `OverflowError: timeout doesn't fit into C timeval`, above 2147483.647 seconds, about 25 days, on Windows. The async client accepts the same number.
- **Expected:** A limit longer than a socket can hold acts as none, as `math.inf` does. The library's own suite holds that only Endpoint's errors escape.
- **Who meets it:** A caller who writes a huge number for "no limit", per call or on the client. Unusual, and it fails visibly.

### Evidence

```python
import asyncio, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from endpoint import *
from endpoint.testing import MockTransport, Route
print(sys.version.split()[0])
def show(label,f):
    try: r=f()
    except Exception as e: print(label,"!!",type(e).__name__,str(e)[:90],"| EndpointError:",isinstance(e,EndpointError))
    else: print(label,"->",repr(r)[:90])
class H(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Length","2"); self.end_headers(); self.wfile.write(b"{}")
srv=ThreadingHTTPServer(("127.0.0.1",0),H); threading.Thread(target=srv.serve_forever,daemon=True).start()
host=f"http://127.0.0.1:{srv.server_port}"
def sync(kw,ckw={}):
    with Client(host=host,**ckw) as c: return c.request("GET","/x",dict,options=RequestOptions(**kw))
async def go(kw):
    async with AsyncClient(host=host) as c: return await c.request("GET","/x",dict,options=RequestOptions(**kw))
for v in (1e6,2e6,4.2e6,4.3e6,1e7,1e9,1e10,1e300,10**400):
  for n in ("timeout","deadline"):
    show(f"sync {n} {str(v)[:9]}",lambda:sync({n:v}))
    show(f"async {n} {str(v)[:9]}",lambda:asyncio.run(go({n:v})))
for n in ("timeout","deadline"):
    show(f"client {n} 1e9",lambda:sync({}, {n:1e9}))
    show(f"client {n} 10**400",lambda:sync({}, {n:10**400}))
show("transport timeout 1e9",lambda:sync({}, {"transport":HTTPXTransport(timeout=1e9)}))
show("mock deadline 10**400",lambda:Client(host="https://a.test",transport=MockTransport([Route.json("GET","/x",{})])).request("GET","/x",dict,options=RequestOptions(deadline=10**400)))
show("opt -10**5000",lambda:RequestOptions(timeout=-10**5000))
show("client -10**5000",lambda:Client(host=host,timeout=-10**5000))
```

Selected lines (1e6 and 2e6 succeed everywhere; labels are cut to nine characters):

```text
sync timeout 4200000.0 !! OverflowError timeout doesn't fit into C timeval | EndpointError: False
async timeout 4200000.0 -> {}
sync deadline 4200000.0 !! OverflowError timeout doesn't fit into C timeval | EndpointError: False
sync timeout 1e+300 !! OverflowError timestamp out of range for platform time_t | EndpointError: False
async timeout 1e+300 -> {}
client timeout 1e9 !! OverflowError timeout doesn't fit into C timeval | EndpointError: False
client timeout 10**400 !! OverflowError int too large to convert to float | EndpointError: False
client deadline 1e9 !! OverflowError timeout doesn't fit into C timeval | EndpointError: False
client deadline 10**400 !! OverflowError int too large to convert to float | EndpointError: False
transport timeout 1e9 !! OverflowError timeout doesn't fit into C timeval | EndpointError: False
mock deadline 10**400 !! OverflowError int too large to convert to float | EndpointError: False
```

The same on Python 3.12.10 and 3.14.3, httpx2 2.18.1, Windows 11. Linux was not tried; there the limit should be about 292 years.

### Cause

`send_kwargs` (`endpoint/src/endpoint/transports/httpx_messages.py:190`) writes only infinity as "no limit" and passes any other number to the socket. On Windows a socket holds its timeout as 32 bits of milliseconds. `isinf(10**400)` itself overflows. A deadline arrives here too, since `limit_timeout` (`endpoint/src/endpoint/engine/hops.py:181`) turns what is left of it into a timeout.

### Context

- **Callers:** `build_call` in `endpoint/src/endpoint/transports/httpx_messages.py`, for every request of both transports, redirects and retries included.
- **Same fault elsewhere:** The client's `timeout=` and `deadline=` fail alike and are covered by the fix. `HTTPXTransport(timeout=1e9)` also fails and is not covered, since it goes straight to HTTPX.
- **Must keep working:** `math.inf` means no limit; a spent deadline raises `DeadlineExceededError`; `timeout=None` defers to the transport.
- **Useful:** Known as U-70, which named only `10**400`; the limit is really 2**31 milliseconds.

### Fix

Write a timeout longer than a socket takes as no limit, where infinity is handled already. `isinf` and its import go.

```python
LONGEST_TIMEOUT = 2_000_000
"""Seconds, 23 days. Windows counts milliseconds in 32 bits."""

# in send_kwargs
# HTTPX writes no limit as `None`, and a socket refuses infinity.
is_endless        = request.timeout > LONGEST_TIMEOUT
kwargs["timeout"] = None if is_endless else request.timeout
```

- **Tried:** Yes: every case above succeeds but `HTTPXTransport(timeout=1e9)` and `deadline=10**400`; the full suite passes on 3.12 and 3.14; ruff, mypy and pyright are clean.
- **Behavior changes:** A timeout over 23 days on one network operation is no limit, on the async client and Linux too, where it was applied before. Nothing is refused, and a long deadline is still checked between attempts.
- **Trade-offs:** `HTTPXTransport(timeout=1e9)` stays as it is.
- **Rejected:** Refusing long limits: they have a clear meaning, and work on the async client. Changing them in `build_call`: it also drops deadlines over 23 days everywhere.

### Test

In `endpoint/tests/test_transports.py`, against the loopback server in both modes: `timeout` and `deadline` of `1e10`, and `timeout` of `10**400`, per call and on the client, succeed. Add `timeout=1e9` to `test_infinity_is_no_limit_at_all` in `endpoint/tests/test_settings.py`.

### Verified

Reproduced on 3.12 and 3.14. The limit is exact: `settimeout` accepts 2147483.647 and refuses 2147483.648. CPython's `socketmodule.c` applies it only where there is no `poll`, so to Windows and not Linux. The first fix, in `build_call`, also removed deadlines over 23 days on the async client and on Linux, where they work today. Moved the fix to `send_kwargs`, which leaves deadlines alone; Files, Cause, Context and Test follow. `deadline=10**400` is now under Minor.

## messages.options-03: A time limit that is an enormous number or a deeply nested list fails with a raw Python error

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/options.py:86`, `RequestOptions.__post_init__`
- Files: `endpoint/src/endpoint/messages/options.py`, `endpoint/src/endpoint/clients/checks.py`, `endpoint/src/endpoint/clients/base.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_client.py`
- Depends: none
- After: messages.options-02
- Question: none
- Note: Keep `timeout=10**400` working: the test of messages.options-02 asks for it.
- Verdict: confirmed

### Problem

A caller gives a timeout or deadline no clock can use.

- **Actual:** a raw `ValueError`, `RecursionError` or `OverflowError`.
- **Expected:** `RequestValidationError` for an option and `ConfigurationError` for a client setting, which `Raises` names in both places. A huge deadline is no limit, as `math.inf` is.
- **Who meets it:** nobody realistic: the number needs more than 308 digits. It fails visibly.

### Evidence

```python
from endpoint import Client, RequestOptions, Response
from endpoint.testing import MockTransport

def send(**settings):
    wire = MockTransport(fallback=lambda request: Response(200, {}, b"", request))
    Client("https://h.test", transport=wire, **settings).request("GET", "/x", None)

deep = []
for _ in range(100_000): deep = [deep]

for label, call in {
    "RequestOptions(timeout=-10**5000)": lambda: RequestOptions(timeout=-10**5000),
    "RequestOptions(timeout=<deep list>)": lambda: RequestOptions(timeout=deep),
    "Client(timeout=-10**5000)": lambda: Client("https://h.test", timeout=-10**5000),
    "Client(deadline=10**400), one call": lambda: send(deadline=10**400),
}.items():
    try: call()
    except Exception as exc: print(label, "->", type(exc).__name__)
```

```text
RequestOptions(timeout=-10**5000) -> ValueError
RequestOptions(timeout=<deep list>) -> RecursionError
Client(timeout=-10**5000) -> ValueError
Client(deadline=10**400), one call -> OverflowError
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

Two faults. The refusal prints the value with `!r`, and Python will not write an `int` of over 4,300 digits or a list 100,000 deep. And an `int` too large for a `float` passes as a positive number, then fails at `started + call.deadline` (`engine/attempts.py:65`).

### Context

- **Callers:** `check_seconds` at `clients/base.py:157` and `:158`; `read_seconds` for each option
- **Same fault elsewhere:** `RetryBudget(capacity=-10**5000)` and `RetryPolicy(base_delay=10**400)` raise `OverflowError` from `isfinite`. This fix does not reach them.
- **Must keep working:** `timeout=-1` still shows `-1`; a spent deadline is still accepted; `math.inf` still works
- **Useful:** `reprlib.repr` shortens a list. On 3.12 it cannot shorten the number, so the number needs its own message.

### Fix

Read a whole number no `float` holds as infinity, and print a refused value with `reprlib.repr`. `check_seconds` does the same and returns the number, which `clients/base.py` then keeps.

```python
    # read_seconds, and the same in check_seconds
    if isinstance(value, (int, float)):
        try:
            float(value)
        except OverflowError:
            # A whole number no float holds, and no clock needs.
            return math.inf if value > 0 else -math.inf
        return value

    # both refusals; -10 ** 5000 is shown as -inf
    shown = seconds if math.isinf(seconds) else reprlib.repr(given)

    # clients/base.py
    timeout  = check_seconds("timeout", timeout)
    deadline = check_seconds("deadline", deadline)
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of these errors, a number too large for a `float` is no limit, and a long wrong value is shown shortened
- **Trade-offs:** none
- **Rejected:** refusing a number that is too large: messages.options-02 makes such a timeout work as no limit

### Test

In `endpoint/tests/test_core.py` and `test_client.py`: the first three values of the script raise the documented error, and `deadline=10**400` works for a client and for one call.

### Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- The first fix refused a number too large for a `float`. That contradicts messages.options-02, whose fix and test make `timeout=10**400` work as no limit, and it would refuse a timeout the mock transport accepts today. Rewrote it: such a number is now read as infinity, so both findings can be fixed.
- Tried it together with the fix of messages.options-02: the first three lines give the documented error, `deadline=10**400` works for a client and for one call, and `deadline=-10**400` raises `DeadlineExceededError`. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Ran the case Context had left open: `RetryBudget(capacity=-10**5000)` and `RetryPolicy(base_delay=10**400)` raise `OverflowError`.

## Checked

- Every problem looked at here became a finding or proved wrong.
