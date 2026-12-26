# Reliability

Nothing here is on by default.

## Timeouts and deadlines

`timeout=` limits one attempt. `deadline=` limits the whole call, retries
and waits included. An operation that declares
`options: RequestOptions | None = None` lets a caller set either per call.

Leave a setting out to use the client's. An explicit `None` turns it off for
that call:

```python
RequestOptions(deadline=None, headers={"X-Team": None}, params={"page": None})
```

`timeout=None` leaves the limit to the transport, which has 30 seconds by
default. `timeout=math.inf` sets no limit. A number over 25 days counts as no
limit too, since a Windows socket cannot hold it.

An attempt that ran out of its own `timeout` raises `EndpointTimeoutError`.
One the deadline cut short raises `DeadlineExceededError`.

`timeout` limits each network operation, such as one read, so a server that
keeps sending a little at a time never reaches it. Set a `deadline` to limit
the whole call:

- An `AsyncClient` stops at the deadline, whatever the server is doing and
  whichever transport sends.
- A blocking `Client` cannot interrupt a read. It checks as each part of a body
  arrives or is sent, so it may end late by one network wait, which is never
  longer than what was left when the attempt began. Response headers that
  trickle in are not checked. A transport of your own has to check
  `request.expires` itself.
- Renewing a token is not interrupted, and neither is a call waiting for
  another to renew it. Neither is a cache.
- An operation that returns a stream is limited until the stream is handed over.
  Reading it is not.

## Retries

```python
Client(retry=RetryPolicy(max_attempts=4, base_delay=0.5))
```

A policy repeats lost connections, timeouts, and 408, 429, 500, 502, 503
and 504, waiting a random time under a doubling ceiling. `Retry-After` is
honoured as a number or a date; one longer than `max_delay` ends the call.

A status that `ERRORS` reads as a `RateLimitError` is repeated like a 429, so
an API that answers a spent allowance with 403 needs only its error rule. A
rule that reads the body cannot classify a rejected stream, whose body is not
read until the last attempt.

Many APIs send no `Retry-After` and report when the allowance resets. Pass
`reset_after` to wait for it, with `max_delay` still the limit:

```python
RetryPolicy(max_delay=120, reset_after=RateLimitReset())

# Other header names, and a number of seconds instead of a timestamp:
RateLimitReset("RateLimit-Remaining", "RateLimit-Reset", in_seconds=True)
```

Any function of the response that returns seconds or `None` works too.

What may be repeated is decided before the policy is asked:

| Request | Repeated? |
|---|---|
| `GET`, `HEAD`, `PUT`, `DELETE`, `OPTIONS`, `QUERY` | Yes |
| `POST`, `PATCH` | Only with an idempotency key, or `retry=True` on the operation |
| Any with `retry=False` on the operation | Not by a policy |
| Any uploading an open file or an iterator | Never, since it is already read |

A 401 is separate: see [Renewing a token](authentication.md#renewing-a-token).

Subclass `RetryPolicy` and override `should_retry` to read an API's own
signal, as `examples/stripe` does. While `statuses` holds 429, `False` does
not stop the repeat of a `RateLimitError` that `ERRORS` reads from another
status; override `should_retry_error` as well. Pass one `RetryBudget` to
several clients to stop them multiplying traffic during an outage.

## Idempotency keys

Set `IDEMPOTENCY_HEADER` and every `POST` and `PATCH` carries a key. One
call keeps its key across retries. Supply your own to survive a restart:

```python
api.customers.create(
    CreateCustomer(email="ada@example.com"),
    options=RequestOptions(idempotency_key="signup-42"),
)
```

A key sent as a header in any other way is kept too.

## Redirects

Off by default. With `MAX_REDIRECTS` set, `GET` and `HEAD` follow any
redirect. Other methods follow only a 303, which becomes a `GET`, so a
mutation is never sent twice. An operation declaring `status=302` is given that
response, not what it leads to.

A `GET` or `HEAD` that uploads from a reader that can be read only once is not
sent again, so it fails with the redirect's status. So does one whose whole
body is a file or an iterator. A redirect to another
origin leaves out a `Host` header you set.

This setting alone decides. An `httpx2` client you pass in keeps its own
`follow_redirects` for your other uses, but Endpoint's requests ignore it.

## Conditional requests

Pass `cache=MemoryCache()` or `SQLiteCache(path)`. A `GET` whose response
has an `ETag` is revalidated with `If-None-Match`, and a 304 returns the
stored body. A stored body is never used without asking the API. A store that
raises is logged and treated as empty, so it cannot lose a response.

Entries are kept apart by every header and parameter sent, credentials
included, so clients for different users may share a store. A header that
changes on each call, such as a trace ID, prevents any reuse. So does a
signature that covers `If-None-Match`: each 304 is then followed by a second,
plain request.

An `httpx2` client you pass in may add what Endpoint did not choose. So may
options given to `HTTPXTransport(...)` or `AsyncHTTPXTransport(...)`:

- **A cookie or a login.** A response to a request that was given a `Cookie`,
  `Authorization`, `Proxy-Authorization` or `X-Api-Key` header this way, by
  `auth=` too, is not stored, and a stored body is not used for it. Pass the
  credential to Endpoint instead: it is then part of the key, and the response
  is cached.
- **A key in any other header, or in `params=`,** is not seen, so one user can
  be given another's page. Pass it to Endpoint instead, or give each such
  client its own store.

## Streams

The caller owns a `Stream`. Reading to the end closes it and so does
leaving its `with` block or a loop over `iter_lines()`. Breaking out of a
loop over its chunks does not, so the rest can still be read. A stream is
retried only before its first byte is handed over.
