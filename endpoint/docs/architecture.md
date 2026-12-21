# Architecture

## The pieces

| Component | Owns | Never does |
|---|---|---|
| Client | Host, credentials, transport, adapter, policies, lifetime | Build URLs or decode bodies |
| Namespace, Resource | A path, its children, inherited settings | Send anything |
| Operation | One call's signature, path and contract | Hold state between calls |
| Pipeline (`pipeline.py`) | Arguments to request; reply to result | Block, await or retry |
| Engine (`execution.py`) | Attempts, redirects, deadline, cache, signing | Know about models |
| Transport | One HTTP exchange | Retry, redirect or interpret a status |
| Codec | Bytes to plain values, per media type | Know about models |
| Adapter | JSON or plain values to models | Negotiate content |

A namespace mounts on a client and a resource mounts beneath a component.
Nothing else differs between them.

## One call

```text
operation(args)
  plan_call        bind arguments, encode path, query, headers and body
  exchange         one logical call, under one deadline
    attempt          repeated by the retry policy
      hop              repeated by a redirect
        on_request -> sign -> transport -> on_response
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
| Header | `RequestOptions`, argument, client `headers=`, client `HEADERS` |
| Query parameter | argument, client `params=`, client `QUERY_PARAMS` |
| Timeout, deadline | `RequestOptions`, client |
| Credentials on or off | operation `auth=`, nearest component `AUTH`, on |
| Host | nearest component `HOST`, client `host=`, client `HOST` |
| Error for a status | operation, nearest component, client, framework |
| Response model | `response=`, return annotation, component `MODEL` |

## Dependency direction

`errors`, `paths` and `params` import nothing above them. The pipeline and
engine sit on those. Declarations sit on the pipeline, and clients on
declarations. Model libraries are imported only inside the adapter that
needs them, and `httpx` only inside a transport.

## Known limitations

| Limitation | Consequence |
|---|---|
| Declarations are written per mode | `python -m endpoint.twin` generates the second tree |
| A date-form `Retry-After` is not read | The policy's own backoff applies |
| XML cannot be encoded | Pass the body as bytes |
| `CSVCodec` returns text | Convert columns in the SDK |
| Caching is revalidation only | Every call still sends a request; use `hishel` for RFC 9111 |
| Multipart bodies are built in memory | Very large uploads need a presigned URL and `httpx` |
| No proactive throttling | `RateLimitTracker` reports a budget and does not enforce it |
