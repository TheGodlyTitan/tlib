# Clients

Subclass `Client` to block or `AsyncClient` to await.

```python
class Congress(AsyncClient):
    HOST         = "https://api.congress.gov"
    ADAPTER      = PydanticAdapter
    QUERY_PARAMS = {"format": "json"}
    ERRORS       = {403: ApiKeyError}

    @mount(path="/v3/bill")
    def bills(self) -> Bills: ...
```

## Class attributes

| Attribute | Default | Meaning |
|---|---|---|
| `HOST` | none, required | Scheme and host, optionally with a path prefix |
| `ADAPTER` | `StdlibAdapter` | Builds response models |
| `HEADERS` | empty | Sent with every request |
| `QUERY_PARAMS` | empty | Sent with every request Endpoint addresses; a URL an API gave, such as a next link, is sent as written. Keep an API key in `ApiKeyAuth` |
| `ERRORS` | empty | Exception per status |
| `ERROR_BASE` | none | The API's own error, which every status failure also belongs to |
| `CODECS` | empty | Codecs added to the built-in ones. `None` for a media type switches its built-in one off, and the adapter then reads the body |
| `MAX_REDIRECTS` | 0 | Redirects to follow; 0 raises on a 3xx |
| `IDEMPOTENCY_HEADER` | none | Header that carries an idempotency key |

`HEADERS`, `QUERY_PARAMS`, `ERRORS` and `CODECS` add to what a parent client
declares. An entry of the same name replaces the parent's, and nothing removes
one: `HEADERS = {}` changes nothing.

A client may also define `error_message`, which finds the API's explanation in
an error body. See [Errors](errors.md#the-apis-explanation).

## Constructor arguments

`host`, `auth`, `adapter`, `transport`, `headers`, `params`, `timeout`,
`deadline`, `retry`, `cache`, `bound`, `before_send`, `on_request`,
`on_attempt` and `on_response`.
[Reliability](reliability.md) covers the policies and
[Observers](../observers.md) covers the four hooks.

A setting that could never work raises `ConfigurationError` when the client is
made: a host that is not an `http` URL, `ERRORS` keyed by text, a time limit
that is not positive, or a name in `bound` that no path has.

## Writing a constructor

A wrapper that takes a credential or a name types the rest with
`ClientOptions`, so a type checker rejects a misspelled setting:

```python
from typing import Unpack
from endpoint import BearerAuth, Client, ClientOptions

class Blog(Client):
    HOST = "https://api.blog.test"

    def __init__(self, token: str, **options: Unpack[ClientOptions]) -> None:
        super().__init__(auth=BearerAuth(token), **options)
```

`ClientOptions` leaves out `auth` and `bound`, which a wrapper usually sets
itself. One that does not can name them as parameters.

To add to a setting, write the result back into `options`:

```python
options["headers"] = {"User-Agent": name, **(options.get("headers") or {})}
super().__init__(**options)
```

Header names merge without regard to case, so the caller's `user-agent`
replaces the wrapper's `User-Agent`.

One call can leave a default out. See
[Timeouts and deadlines](reliability.md#timeouts-and-deadlines).

## Lifetime

Use `with` or `async with`. Closing a client closes its transport. To
share a session, pass one in; Endpoint never closes a session it did not
create:

```python
session = httpx2.Client(proxy="http://proxy.internal")
api     = Blog(token, transport=HTTPXTransport(session))
```

Set a timeout or any other option on the session itself.
`HTTPXTransport(session, timeout=60)` raises `ConfigurationError`.

The session must come from `httpx2`. One from `httpx` raises
`ConfigurationError`, because its errors and its log would bypass Endpoint.

Endpoint keeps no cookie a server sets. For an API that logs in with one, pass
your own `httpx2.Client`, which keeps them. Its pages are then not cached; see
[Conditional requests](reliability.md#conditional-requests).

Certificates are checked against the operating system's list. Where it has
none, as in a minimal container, set `SSL_CERT_FILE` or `SSL_CERT_DIR`.

### One pool, many clients

An SDK acting for many accounts makes a client for each, which is cheap, and
shares one pool. Lend the same session to a transport per client:

```python
from http.cookiejar import CookieJar, DefaultCookiePolicy

no_cookies = CookieJar(DefaultCookiePolicy(allowed_domains=[]))
pool       = httpx2.Client(timeout=30, cookies=no_cookies)

def client_for(account: Account) -> Corvid:
    return Corvid(auth=account.auth, transport=HTTPXTransport(pool))
```

- Closing one of these clients leaves the others working. Close `pool` yourself,
  last.
- Do not share a transport made without a session. The first client to close
  closes it for all of them.
- Keep the empty cookie jar. A session otherwise keeps what a server sets, and
  sends one account's cookie with another's calls.

### Threads and tasks

| Shared | Safe? |
|---|---|
| A `Client` between threads | Yes, over HTTP/1.1, the default. With `http2=True`, give each thread its own client and session |
| An `AsyncClient` between tasks | Yes, in one event loop |
| An `AsyncClient` or its session between event loops | No |
| `RetryBudget`, `MemoryCache` and `SQLiteCache` | Yes, between threads and clients |
| Your hooks, and `apply` and `needs_refresh` | Called from every thread or task, so guard what they change. `refresh` runs once at a time in each client |

## Calls nothing declares

```python
item = api.request("GET", "/items/{id}", Item, {"id": 1})
page = api.follow(page.next_url, Page)
```

`request` gets the same retries, error map and codecs as a declared
operation. `follow` sends a URL exactly as the API supplied it, and
reads a relative one from the client's host. Both leave
credentials off a request to another origin.
