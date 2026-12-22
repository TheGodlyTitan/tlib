# Reliability

Nothing here is on by default.

## Timeouts and deadlines

`timeout=` limits one attempt. `deadline=` limits the whole call, retries
and waits included. An operation that declares
`options: RequestOptions | None = None` lets a caller set either per call.

## Retries

```python
Client(retry=RetryPolicy(max_attempts=4, base_delay=0.5))
```

A policy repeats lost connections, timeouts, and 408, 429, 500, 502, 503
and 504, waiting a random time under a doubling ceiling. `Retry-After` is
honoured; one longer than `max_delay` ends the call.

What may be repeated is decided before the policy is asked:

| Request | Repeated? |
|---|---|
| `GET`, `HEAD`, `PUT`, `DELETE`, `OPTIONS` | Yes |
| `POST`, `PATCH` | Only with an idempotency key, or `retry=True` on the operation |
| Any with `retry=False` on the operation | Never |
| Any uploading an open file | Never, since the file is already read |

Subclass `RetryPolicy` and override `should_retry` to read an API's own
signal, as `examples/stripe` does. Pass one `RetryBudget` to several
clients to stop them multiplying traffic during an outage.

## Idempotency keys

Set `IDEMPOTENCY_HEADER` and every `POST` and `PATCH` carries a key. One
call keeps its key across retries. Supply your own to survive a restart:

```python
api.customers.create(
    CreateCustomer(email="ada@example.com"),
    options=RequestOptions(idempotency_key="signup-42"),
)
```

## Redirects

Off by default. With `MAX_REDIRECTS` set, `GET` and `HEAD` follow any
redirect. Other methods follow only a 303, which becomes a `GET`, so a
mutation is never sent twice.

## Conditional requests

Pass `cache=MemoryCache()` or `SQLiteCache(path)`. A `GET` whose response
has an `ETag` is revalidated with `If-None-Match`, and a 304 returns the
stored body. A stored body is never used without asking the API.

Entries are kept apart by every header and parameter sent, credentials
included, so clients for different users may share a store. A header that
changes on each call, such as a trace ID, prevents any reuse. Endpoint
cannot see credentials set on an `httpx2` session you pass in: give each
such client its own store.

## Streams

The caller owns a `Stream`. Reading to the end closes it and so does
leaving its `with` block. A stream is retried only before its first byte
is handed over.
