# HTTP transport

One transport per client, built on `httpx.AsyncClient`. Resources never
construct one and never import `httpx`.

Centralising it is what makes authentication, retries, timeouts, rate-limit
handling and error translation uniform across every game instead of
whatever each resource remembered to do.

## Responsibilities

| Responsibility | Detail |
|---|---|
| Authentication | Credential headers on every request |
| Requests | Async GET against the API base URL |
| Connection pooling | One pool, reused, closed with the client |
| Timeouts | Configurable, with a sane default |
| Status validation | Status to exception, per [errors.md](errors.md) |
| Retries | Transient failures only |
| Rate limits | Respect `Retry-After` and back off |
| Instrumentation | Log every attempt. Reporting one to a usage tracker is not built — see [What shipped](#what-shipped) |

Not its responsibility: deciding whether a request should happen. The cache
and the usage manager answer that before the transport is reached. The
transport sends what it is given, and reports what came back.

## Authentication

```python
headers = {
    "X-Api-Key": api_key.get_secret_value(),
    "X-Team-ID": team_id.get_secret_value(),
    "Accept": "application/json",
}
```

Base URL: `https://api.scrydex.com`.

Both credentials are demanded here, by `ScrydexConfig.credentials()`, which
raises `ConfigError` naming the variables it could not fill. Opening a
session is the only thing that asks: the configuration holds them
optionally, so one model also serves `LocalScrydex`. Neither ever appears in
an exception message, a log record, or a usage report.

## Retries

Retry only what is worth retrying.

| Condition | Behaviour |
|---|---|
| Connection error, read timeout | Retry with exponential backoff |
| 429, rate limited | Honour `Retry-After`, then retry |
| 403 with `error.code == "CREDIT_CAP_HIT"` | Raise `CreditCapError`. Never retry |
| 500, 502, 503, 504 | Raise `ServerError` immediately |
| Every other 4xx | Raise immediately |

**The 5xx row changed on 2026-11-28**, when proposal
[001](../proposals/v5/complete/001-restore-the-transport-contract.md)
restored this table into code. It read *retry with backoff* until then, and
it was never implemented that way. A 5xx is the API failing on its own
side: the same request cannot fix it, the failure is not bounded by
anything the SDK can see, and a loop inside `get_all_cards` would hold a
caller for the length of its backoff schedule on every page of a 482-credit
sweep. Raising hands that decision to the caller, who can see the sweep and
the clock. The retry budget is spent only on failures where sending again
is the known remedy: a connection that dropped, a read that timed out, and
a rate limit that says *wait*.

The cap row is the one that needs care, and it is checked before the plain
403 mapping. An account credit cap is reached rather than exceeded
momentarily, so **retrying cannot succeed**, which is why the row is never
retried. A capped rejection is in fact free: measured 2026-11-12, see
[usage.md](usage.md).

A capped rejection also latches. The first `CreditCapError` is kept, and
every later request on that transport raises it again without sending,
because the cap is an account setting that cannot clear itself mid-process.
Clearing it means a new client. See
[usage.md](usage.md#creditcaperror).

The latch has exactly one exemption, added in stage 5:
`GET /account/v1/usage`. Measured 2026-11-11, the cap does not block the
account endpoint, and [usage.md](usage.md) relies on that — enforcement has
to be able to read the account while every other request is being refused.
A latch over every path would have left a capped client unable to
synchronise at all.

Retries are bounded and configurable. A retry is a new request, so it is
tracked — but it is not a credit: a failed attempt does not bill, recorded
2026-11-28 in [usage.md](usage.md). So the retry budget costs time and
nothing else, and `max_retries` can default to 3 without that being a
decision about money.

Idempotency is not a concern: every endpoint in the API is a GET.

## Response shapes

Three things observed on 2026-11-11 that the transport has to handle, none
of them guessable from the documentation.

**The `error` field is polymorphic.** A 404 returns a string; the capped
403 returns an object:

```json
{"error": "Card not found", "_cache_metadata": {…}}
{"error": {"message": "Credit cap enforced.", "code": "CREDIT_CAP_HIT"}}
```

So error parsing accepts both: a string is the message and carries no code,
an object yields `message` and `code`. A parser that assumes either shape
alone will raise its own exception while trying to report the API one,
which is the worst available outcome.

**Responses carry `_cache_metadata`.** Single-record and error responses
include it; the collection response did not:

```json
"_cache_metadata": {
    "source": "api",
    "timestamp": "2026-11-11T05:38:07Z",
    "key": "/pokemon/v1/cards/probe-does-not-exist-00000"
}
```

Scrydex has its own cache in front of the data, and says so. The field is
not card data, and **the transport does not touch it**: `get()` returns the
decoded body whole, the cache stores what the account paid for, and the
layer that validates a payload into a model is the one that strips the
field — after the cache write, not before it. Stripping it in the transport
would discard, before anything could keep it, a `timestamp` useful for
drift detection and a `source` field that is still an open research
question in [usage.md](usage.md): whether `source: "cache"` bills
differently is what the capture sweep is meant to answer by watching it.

**The collection envelope is `page`, `page_size`, `count`, `total_count`
and `data`.** Confirmed, along with a default page size of 100. See
[api-endpoints.md](api-endpoints.md). `ScrydexResponse` decodes a body
into that shape once, at construction, and `data` and `total_count` read
off the result -- so a page a walk reads six times is parsed once.

## Rate limits against credit limits

Two different things, and conflating them produces a limiter that does the
wrong thing.

| | Rate limit | Credit limit |
|---|---|---|
| Enforced by | Scrydex, per interval | The SDK, per billing period |
| Signalled by | HTTP 429 | Nothing; it is a budget |
| SDK response | Back off and retry | Refuse to send |
| Exception | `RateLimitError`, after retries | `UsageLimitError`, before sending |

The transport owns the first. The usage manager owns the second.

## Configuration

| Option | Default | Effect |
|---|---|---|
| `http.timeout` | 10.0 | Seconds per request |
| `http.max_retries` | 3 | Further attempts after a *retryable* failure |
| `http.base_url` | `https://api.scrydex.com` | Override for testing |

The three are the `HTTPConfig` section described in
[config.md](config.md#sections), resolved once; the transport takes a
`ScrydexConfig` and declares no defaults of its own.

The backoff schedule is not configurable, and the numbers were **chosen,
not measured** — stage 3 picked them because this document had none:

| | Value |
|---|---|
| Base | 0.5s |
| Growth | `0.5 × 2 ** attempt`, with full jitter |
| Ceiling | 8.0s, which is also the `Retry-After` clamp |

`Retry-After` is read on a 429 and only there, which is now the only
retried status: a 5xx raises on the first attempt, so a `Retry-After` on
one is read by nothing. It parses as either seconds or an HTTP-date, and an
unparseable header counts as absent, so the schedule above takes over. A
value above the 8-second ceiling raises `RateLimitError` immediately rather
than blocking the caller for as long as the header asked, which is the one
case where the SDK declines to wait — and the header's value is on the
exception's `retry_after`, so the caller can make the wait itself. Neither
a 429 nor a `Retry-After` has ever been observed from this API, so this row
is designed against the HTTP specification alone.

Because the loop is `for attempt in range(1 + max_retries)`, one `get()`
sends at most `1 + max_retries` requests arithmetically rather than by
convention. None of the extra ones bills.

## Lifecycle

- Built once per client, in `__init__`, without performing I/O.
- `close()` closes the pool and is idempotent.
- Requests after close raise rather than reopening.
- The transport is also an async context manager, so it can be used
  directly in tests without a client.

## What shipped

`src/scrydex/api/http.py`, restored there on 2026-11-28 by proposal
[001](../proposals/v5/complete/001-restore-the-transport-contract.md). One
file: the headers above are three lines imported once, so an `auth.py`
would have held nothing else — the API has two static headers, no refresh,
no expiry, no signing and no rotation.

| Piece | Where |
|---|---|
| `ScrydexHTTP(config, *, transport=None)` | `http.py` |
| The account endpoint, and the latch's one exemption | `USAGE_PATH`, in `account/namespace.py` |
| The table above | `ScrydexHTTP._raise_for_status` |
| Both error-body shapes | `error_detail`, which cannot raise |
| The schedule and the clamp | `backoff`, `retry_after` |
| The retried statuses, as one expression | `RETRY_STATUSES` |

`transport=` exists for tests, so a scripted `httpx.MockTransport` can be
injected without patching `httpx` or reassigning the session. Every row of
the retry table is a test in `tests/test_transport.py`, each asserting the
number of requests the scripted transport actually saw.

`get()` returns a `ScrydexResponse` — the body as text, the path, the
canonicalised parameters and the moment it was fetched — rather than a
decoded payload, because the layer above stores exactly those four fields
and the one above that is where a payload becomes a model. `_cache_metadata`
is left in place for the same reason: it is a field the account paid for,
and the layer that validates is the layer that strips it.

Two pieces of the original deliverable are deliberately **not** here:

- **`AttemptReporter`**, the instrumentation seam, and with it the
  `Instrumentation` row of the responsibilities table. It reported each
  attempt to a usage reservation, and there is no `usage/` package in the
  SDK any more — one `Protocol` with no implementation is scaffolding. It
  comes back with whatever reserves credits.
- **A class per remaining 4xx status.** The table asks only that they raise
  immediately, and one `APIError` carrying `status_code` does that. Six
  classes for statuses this API has never been observed to send would be
  speculative.
