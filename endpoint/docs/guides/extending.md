# Extending Endpoint

Each extension point is a small protocol. Match the methods; there is
nothing to register or inherit.

| To add | Implement | Pass it as |
|---|---|---|
| A transport | `send(request) -> Response`, `close()`; optionally `stream(request)` | `transport=` |
| A model library | `decode(content, target)`, `encode(value)`; `convert(value, target)` for non-JSON | `ADAPTER` |
| A wire format | `decode(content, charset)`, `encode(value)` | `CODECS` |
| Credentials | `apply(request) -> Request`; optionally `refresh(response)` and `needs_refresh()` | `auth=` |
| A cache | `get`, `set`, `delete`, `clear` | `cache=` |
| A retry rule | Subclass `RetryPolicy` | `retry=` |
| A hook | A function of a `Request`, an `AttemptEvent` or a `Response` | `on_request=`, `on_attempt=`, `on_response=` |
| A wait before sending | A function of a `CallContext`, which may be async | `before_send=` |

## What each must uphold

**Transport.** Make one exchange: no retries, no redirects. Raise
`EndpointTimeoutError` or `TransportError` and keep the original as
`__cause__`, unless its text shows a header's value. In async mode `send` is a
coroutine function. A `Stream` passes its closer and must release the
connection when that runs. If it adds a cookie or another credential the
`Request` does not name, return a `Response` with `cacheable=False`, or the
cache may give one user's page to another. To change a request before
passing it on, use `with_headers`, `with_params` or `dataclasses.replace`. A new
`Request` built by hand loses `is_foreign`, which tells the HTTPX transport to
keep its own cookies and credentials from another host. `content` may be an open
file or an iterator of `bytes`, to be read as it is sent. A blocking `send`
should stop once `time.monotonic()` reaches `expires`; an awaited one is
cancelled then.

**Adapter.** Raise `ResponseDecodingError` for bytes that do not parse and
`ResponseValidationError` for values that do not fit. Never read headers.
`encode` returns `bytes` unchanged.

**Codec.** Return dictionaries, lists and scalars. Never build a model.

**Auth.** Return a new request; `Request` is frozen. Do no I/O in `apply` or
`needs_refresh`. A signature over the body finds a file or an iterator in
`content` where the caller passed one. With a
cache, `apply` also runs once to find the entry, and nothing is sent then.

**Hooks.** All but `before_send` run synchronously in both modes. `on_request` may raise to
refuse a call before it costs anything.

## Generating the blocking tree

Write the awaited declarations, then:

```bash
python -m endpoint.twin aio.py client.py
python -m endpoint.twin --check aio.py client.py
```

The second form exits 1 when the twin is out of date, for CI. Both refuse a
module holding something with no blocking form, such as `asyncio.sleep` or
`aclose()`, and name its line. They also refuse a string, parameter name,
keyword or annotated field holding a word that ends `_async` (but for one such
as `is_async`, which is left), a string holding `await `, `async def `,
`async with ` or `async for `, and any `bytes` they would change, since it may
name something on the wire. Docstrings and `__all__` are renamed. A call of your
own function named `aiter` or `anext` is refused too, since it would become a
call of the builtin. So is a call of the builtin `aiter` or `anext` in a module
that binds `iter` or `next` itself, in any scope, since the copy could call
that instead. A method of that name counts only for a call in its class body.

Use the builtins as plain calls, `anext(items)` and `aiter(items)`. Either name
as a value, such as `f = anext`, `(anext)(items)` or `anext (items)`, is
refused even where it is your own, or one written `anext_async`. So is
`builtins.anext`, by any name the module gives `builtins`. A method call such
as `queue.anext()` is left as it is. The converter does not see that a function
is passed `builtins` or returns it, find a name in a string, such as
`getattr(builtins, "anext")`, or read one in a class pattern, such as
`case object(anext=f)`, so the copy would keep the awaited builtin there.

`github`, `httpbin` and `minecraft` are built this way.
