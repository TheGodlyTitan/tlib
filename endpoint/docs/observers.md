# Observers

A client takes four hooks. Each runs for every attempt, every redirect, and the
resend after credentials are renewed, in this order:

| Hook | Given | For |
|---|---|---|
| `before_send` | A `CallContext` | Waiting, or refusing the request |
| `on_request` | The `Request`, not yet signed | Refusing the request |
| `on_attempt` | An `AttemptEvent` | Metrics and tracing, failures included |
| `on_response` | The `Response`, not yet judged | Reading headers |

Only `before_send` may wait.

## Measuring every attempt

`on_attempt` reports how each request ended. It is the only hook that sees a
timeout or a lost connection:

```python
from endpoint import AttemptEvent

def record(event: AttemptEvent) -> None:
    outcome = event.status or type(event.error).__name__
    metrics.observe(event.call.operation, outcome, event.elapsed)

client = Corvid(on_attempt=record)
```

`event.call` says which call the request belongs to:

| Field | Example |
|---|---|
| `operation` | `shipments.retrieve`, the name `list_operations` gives. An operation's `formats` share its name |
| `template` | `/shipments/{shipment_id}`, which makes one metric of every ID |
| `call_id` | The same for every request of one call |
| `attempt` | 1, 2, 3. A redirect or a resend after a 401 keeps its attempt's number |
| `request` | The request, without the client's credentials |

`operation` and `template` are `None` for `request` and `follow`. A request that
was refused, or cancelled along with its task, is not reported, and neither is a
stream that breaks after it was handed over.

## Waiting before a request

`before_send` may wait, which is where a rate limiter goes. Write it with
`async def` for an `AsyncClient`:

```python
from endpoint import CallContext

async def admit(call: CallContext) -> None:
    await limiter.acquire(call.request.headers.get("Corvid-Account"))

client = AsyncCorvid(before_send=admit, deadline=10)
```

The wait counts towards the deadline, and an awaited one is cancelled there. A
blocking client cannot interrupt its hook, but sends nothing once the deadline
has passed. `call.request.expires` is that time on the clock of
`time.monotonic`, or `None`. Raising refuses the request, except that a
`TransportError` counts as a failed attempt, which a retry policy may repeat.

## Adding a header to every request

No hook can change a request. To add a tracing header, use HTTPX's own request
hook, which runs last. The cache still works, since Endpoint's key does not
include the header:

```python
def inject(request: httpx2.Request) -> None:
    request.headers["traceparent"] = current_traceparent()

client = Corvid(transport=HTTPXTransport(event_hooks={"request": [inject]}))
```

`AsyncHTTPXTransport` needs an `async def` hook. The header also goes to another
origin that a redirect or a link leads to, so put no secret in it.

## Refusing a request

`on_request` may raise, and then nothing is sent. That is how a spending
cap is enforced:

```python
def enforce_cap(request: Request) -> None:
    if meter.spent >= CAP:
        raise BudgetExceeded(meter.spent)

client = Scrydex(on_request=enforce_cap)
```

The request it receives carries no credentials. It cannot be changed.

## Reading responses

```python
from endpoint import AsyncClient, Response

def log_rate_limit(response: Response) -> None:
    remaining = response.headers.get("x-ratelimit-remaining")
    if remaining is not None:
        print(f"{remaining} requests left")

client = Congress(api_key=key, on_response=log_rate_limit)
```

## The contract

```python
type RequestObserver  = Callable[[Request], None]
type ResponseObserver = Callable[[Response], None]
type AttemptObserver  = Callable[[AttemptEvent], None]
type BeforeSend       = Callable[[CallContext], Awaitable[None] | None]
```

These rules are for the three observers. `before_send` is described above.

| Property | Rule |
|---|---|
| Timing | Called before the status is judged, so a 4xx or 5xx is seen too |
| Modes | Called synchronously in both; it must not block or await |
| Return | Ignored. An observer cannot replace a response |
| Raising | From `on_request`, refuses the call. From `on_response` or `on_attempt`, an exception propagates to the caller, masking the real result |
| Scope | One per client, reached by every operation beneath it |

It also fires for a URL followed through `follow`, which has no
declaration behind it.

## What it is for

A response carries two things an operation's return value does not: the
status and the headers. An operation declaring `-> Page[Bill]` has
discarded both by the time a caller sees the result, and declaring
`-> Response` keeps them at the cost of the model.

The observer is the way to have both:

- **Rate-limit budgets.** `RateLimitTracker` tracks
  `X-RateLimit-Remaining` across every call. The API allows 5,000
  requests an hour and sends no `Retry-After`, so watching the number
  fall is the only warning available. Pass `limit=`, `remaining=` and
  `reset=` for an API that names its headers differently.
- **Request counting and spend.** An API charging per call is metered the
  same way.
- **Logging and timing.** `Response.elapsed` and `Response.status_code`
  on every call, with no change to any declaration.

## What they are not for

None can replace or rewrite anything. Retrying is a `RetryPolicy`,
serving a stored body is a `Cache`, and signing is an `Auth`: each has a
defined place in the call, so there is no middleware order to get wrong.
See [Reliability](guides/reliability.md).

## Keeping it safe

**Do not raise from `on_response` or `on_attempt`.** An observer's exception reaches the caller in place of
the real result, which turns a logging bug into a request failure. Catch
inside the observer, or do nothing that can fail.

**Do not block in an observer.** The call is synchronous in both modes, so sleeping or
doing I/O inside one stalls an async event loop. Record what happened and
let something else act on it.

**Do not hold the response.** Keeping every `Response` retains every body
in memory. Read what is needed and drop the rest, as `RateLimitTracker`
keeps one reading rather than a history.

**Mind concurrency.** One client shared by several tasks calls one
observer from all of them. A counter incremented without a lock may
undercount; a stored "latest" reading is whichever landed last, not
whichever was most recent.

## A worked example

`endpoint.RateLimitTracker` is one. The shape worth copying:

```python
class RateLimitTracker:
    def __init__(self) -> None:
        self.current   = RateLimit()
        self.responses = 0

    def __call__(self, response: Response) -> None:
        self.responses += 1
        reading = RateLimit.read(response)
        if reading.is_known:
            self.current = reading
```

An absent header reads as unknown rather than as zero, so a mocked or
cached response does not look like an exhausted budget. That distinction
is the only subtle part: `is_exhausted` is false when the reading is
unknown, because an absent header is not evidence.
