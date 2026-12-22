# Clients

Subclass `Client` to block or `AsyncClient` to await.

```python
class Congress(AsyncClient):
    HOST         = "https://api.congress.gov"
    ADAPTER      = PydanticAdapter
    QUERY_PARAMS = {"format": "json"}
    ERRORS       = {403: ApiKeyError}

    @namespace(path="/v3/bill")
    def bills(self) -> Bills: ...
```

## Class attributes

| Attribute | Default | Meaning |
|---|---|---|
| `HOST` | none, required | Scheme and host, optionally with a path prefix |
| `ADAPTER` | `StdlibAdapter` | Builds response models |
| `HEADERS`, `QUERY_PARAMS` | empty | Sent with every request |
| `ERRORS` | empty | Exception per status |
| `CODECS` | empty | Codecs added to the built-in ones |
| `MAX_REDIRECTS` | 0 | Redirects to follow; 0 raises on a 3xx |
| `IDEMPOTENCY_HEADER` | none | Header that carries an idempotency key |

## Constructor arguments

`host`, `auth`, `adapter`, `transport`, `headers`, `params`, `timeout`,
`deadline`, `retry`, `cache`, `bound`, `on_request` and `on_response`.
[Reliability](reliability.md) covers the policies and
[Observers](../observers.md) covers the two hooks.

## Lifetime

Use `with` or `async with`. Closing a client closes its transport. To
share a session, pass one in; Endpoint never closes a session it did not
create:

```python
session = httpx2.Client(proxy="http://proxy.internal")
api     = Blog(transport=HTTPXTransport(session))
```

The session must come from `httpx2`. One from `httpx` raises
`ConfigurationError`, because its errors and its log would bypass Endpoint.

Certificates are checked against the operating system's list. Where it has
none, as in a minimal container, set `SSL_CERT_FILE` or `SSL_CERT_DIR`.

## Calls nothing declares

```python
item = api.request("GET", "/items/{id}", Item, {"id": 1})
page = api.follow(page.next_url, Page)
```

`request` gets the same retries, error map and codecs as a declared
operation. `follow` sends a URL exactly as the API supplied it. Both leave
credentials off a request to another origin.
