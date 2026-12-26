# Authentication

```python
Client(auth=BearerAuth(token))
Client(auth=ApiKeyAuth(key))                          # X-Api-Key header
Client(auth=ApiKeyAuth(key, "api_key", "query"))      # ?api_key=
Client(auth=BasicAuth(user, password))
```

For optional credentials pass `auth=None`. For another scheme, write a
class with one method:

```python
@dataclass(frozen=True)
class SignedAuth:
    secret: str

    def apply(self, request: Request) -> Request:
        return request.with_headers({"X-Signature": sign(request, self.secret)})
```

`apply` runs for every attempt and every redirect, so a signature or a
refreshed token is always current. It is synchronous in both modes: do not
do I/O in it.

## Renewing a token

Add `refresh`, which runs when a signed request is answered with a 401. It may
do I/O, and returns whether to send the request again:

```python
class OAuth:
    def __init__(self, client_id: str, secret: str) -> None:
        self.client_id = client_id
        self.secret    = secret
        self.token     = ""

    def apply(self, request: Request) -> Request:
        return request.with_headers({"Authorization": f"Bearer {self.token}"})

    def refresh(self, response: Response) -> bool:
        answer = httpx2.post(TOKEN_URL, auth=(self.client_id, self.secret))
        self.token = answer.raise_for_status().json()["access_token"]
        return True
```

With an `AsyncClient`, write `async def refresh`. A plain one works but blocks
the event loop.

- Calls refused at the same time renew once, and the rest use the new token.
- Each attempt renews at most once. A second 401 raises
  `AuthenticationError`.
- A refused `POST` is sent again too, since the API did not act on it. One
  uploading an open file is not.
- This needs no retry policy and spends none of its budget. The deadline counts
  the time taken but does not interrupt `refresh`.
- A 401 from another origin renews nothing.

### Before it expires

Waiting for the 401 costs a refused request at every expiry, and at the first
call. Add `needs_refresh` to renew first, and accept a `response` of `None`:

```python
class OAuth:
    token   = ""
    expires = 0.0

    def needs_refresh(self) -> bool:
        return time.monotonic() > self.expires - 30

    def refresh(self, response: Response | None) -> bool:
        ...
```

It is asked before every signed request, so it must be quick and do no I/O.
`refresh` then runs under the rules above, once for all the calls that need it,
and before the request is sent, so an upload can still be. If it returns `False`
the request goes out with the token there is. A 401 is still renewed as before.

## Turning it off

`auth=False` on an operation, or `AUTH = False` on a component, sends no
credentials.

## What is guaranteed

- Credentials go to the client's own origin and to a `HOST` a component
  declares. A redirect or link to any other origin is sent without them.
- They stay off for the rest of a redirect chain, even if it returns.
- What you give as `HTTPXTransport(...)` options, or to the async one, stays off
  in the same places: `auth=`, every parameter in `params=`, `cookies=`
  whatever domain they name, and an `Authorization`, `Proxy-Authorization`,
  `Cookie` or `X-Api-Key` in `headers=`. Give each other host its own component
  `HOST`, and a proxy's login in `proxy=`. A client you lend the transport sends
  its own as it would itself.
- `Request`, `Response` and `Runtime` hide headers, parameters and body in
  their `repr`, and auth objects mask their secrets.
- An error about a header that cannot be sent does not show its value.
- Endpoint's log, and `httpx2`'s request log for Endpoint's calls, carry no
  queries or headers.

Two things are not covered:

- `httpcore` and `hpack` at `DEBUG` can show headers and signed URLs. Leave
  them off in production.
- A secret in the URL path is always logged. Some APIs, such as Telegram's bot
  API, put a token there.

A custom `Auth` that sets an unusual header should know that only
`Authorization`, `Proxy-Authorization`, `Cookie` and `X-Api-Key` are
stripped from headers **you** set by hand. What `apply` adds is never sent across origins,
because `apply` is not called there.
