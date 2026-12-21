# Response observers

A client may be given one `on_response` callable. It is handed every
response the transport returns, before the status is judged.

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
type ResponseObserver = Callable[[Response], None]
```

| Property | Rule |
|---|---|
| Timing | Called before the status is judged, so a 4xx or 5xx is seen too |
| Modes | Called synchronously in both; it must not block or await |
| Return | Ignored. An observer cannot replace a response |
| Raising | An exception propagates to the caller, masking the real result |
| Scope | One per client, reached by every operation beneath it |

It also fires for a URL followed through `follow`, which has no
declaration behind it.

## What it is for

A response carries two things an operation's return value does not: the
status and the headers. An operation declaring `-> Page[Bill]` has
discarded both by the time a caller sees the result, and declaring
`-> Response` keeps them at the cost of the model.

The observer is the way to have both:

- **Rate-limit budgets.** `examples/congress/ratelimit.py` tracks
  `X-RateLimit-Remaining` across every call. The API allows 5,000
  requests an hour and sends no `Retry-After`, so watching the number
  fall is the only warning available.
- **Request counting and spend.** An API charging per call is metered the
  same way.
- **Logging and timing.** `Response.elapsed` and `Response.status_code`
  on every call, with no change to any declaration.

## What it is not for

It **observes**; it does not intercept. It cannot:

- replace or rewrite a response,
- retry a request,
- stop a status from being judged,
- serve a cached response instead of sending one,
- modify an outgoing request.

Each of those needs a middleware pipeline that wraps the call rather than
watching it, with an ordering contract and a defined error behaviour.
`ISSUES.md` issue 8 tracks that. Keeping this hook observe-only is what
made it shippable before that design exists: there is no ordering
question when nothing in the chain can change anything.

**Why it exists now.** Two independent integrations asked for the same
seam — Scrydex for credit metering, Congress.gov for a rate-limit budget.
One consumer would have been a reason to wait; two agreeing on the shape
is what the deferral in issue 8 was waiting for.

## Keeping it safe

**Do not raise.** An observer's exception reaches the caller in place of
the real result, which turns a logging bug into a request failure. Catch
inside the observer, or do nothing that can fail.

**Do not block.** The call is synchronous in both modes, so sleeping or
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

`examples/congress/ratelimit.py` is the reference implementation. The
shape worth copying:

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
