# Architecture

## The pieces

| Component | Owns | Never does |
|---|---|---|
| Client | Host, credentials, transport, adapter, policies, lifetime | Build URLs or decode bodies |
| Resource | A path, its children, inherited settings | Send anything |
| Operation | One call's signature, path and contract | Hold state between calls |
| Binding | A signature to an argument plan | Read an argument's value |
| Engine | Attempts, redirects, deadline, cache, signing, encoding and decoding bodies | Know which operation it serves |
| Transport | One HTTP exchange | Retry, redirect or interpret a status |
| Codec | Bytes to plain values, per media type | Know about models |
| Adapter | JSON or plain values to models | Negotiate content |

`@mount` places a resource on a client or on another resource.

## One call

```text
operation(args)
  plan_call        bind arguments, encode path, query, headers and body
  exchange         one logical call, under one deadline
    attempt          repeated by the retry policy
      hop              repeated by a redirect
        before_send -> renew early -> on_request -> sign
          -> transport -> on_attempt -> on_response
  process_response judge the status, pick a codec, build the model
```

- The deadline covers the call, waits included. The timeout covers one
  attempt.
- Credentials are applied afresh at every hop and dropped for good at the
  first hop to another origin.
- `on_request` sees each request before it is signed, so a hook never
  holds a credential.

## Two modes, one engine

The engine is a generator that yields steps. `run_sync` calls each step
and `run_async` also awaits it, so no execution rule is written twice.
Only drivers, transports, streams and declarations come in pairs;
[Execution modes](execution.md) explains why declarations must.

## Configuration precedence

The first one that applies wins:

| Setting | Order |
|---|---|
| Header | `RequestOptions`, argument, operation `headers=`, operation `media_type=`, client `headers=`, client `HEADERS` |
| `Content-Type` of a JSON body | `RequestOptions`, argument, operation `headers=`, client `headers=`, client `HEADERS`, `media_type=` |
| Query parameter | argument, client `params=`, client `QUERY_PARAMS` |
| Timeout, deadline | `RequestOptions`, client |
| Credentials on or off | operation `auth=`, nearest component `AUTH`, on |
| Host | nearest component `HOST`, client `host=`, client `HOST` |
| Error for a status | operation, nearest component, client, framework |
| Response model | `response=`, return annotation, component `MODEL` |

## Packages

A package holds one subject and a module holds one class or one job.
`errors/` is the exception: its classes are grouped by what failed. A
package imports only from packages in the layers above it, never from one
in its own layer:

| Layer | Packages |
|---|---|
| 1 | `errors` |
| 2 | `messages`: requests, responses, streams, and values as text |
| 3 | `params`, `adapters`, `auth`, `cache`, `codecs`, `transports`, `retry`, `ratelimit`, `pagination` |
| 4 | `engine`, `binding` |
| 5 | `clients`, `components` |
| 6 | `mounts`, `operations` |
| 7 | `testing`, which reads a client's declarations |

One annotation crosses the order: `errors` names `Response`, because an
`HTTPStatusError` carries one. `tests/test_layers.py` enforces the table
and the one-class rule.

A package's `__init__.py` lists what other packages may use. SDKs import
from `endpoint` and `endpoint.testing` alone.

Model libraries are imported only inside the adapter that needs them, and
`httpx2` only inside a transport.

## Known limitations

| Limitation | Consequence |
|---|---|
| Components are written per mode | `python -m endpoint.twin` generates the second tree |
| XML cannot be encoded | Pass the body as bytes |
| `CSVCodec` returns text | Convert columns in the SDK |
| Caching is revalidation only | Every call still sends a request; use `hishel` for RFC 9111 |
| An upload is sent once | A file or an iterator is not retried; resume it in the SDK |
| No rate limiter | `RateLimitTracker` reports a budget; enforce one with `before_send` |
| A blocking read cannot be interrupted | A `Client` may pass its deadline by one network wait; see [Reliability](guides/reliability.md#timeouts-and-deadlines) |
