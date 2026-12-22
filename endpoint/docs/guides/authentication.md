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

## Turning it off

`auth=False` on an operation, or `AUTH = False` on a component, sends no
credentials.

## What is guaranteed

- Credentials go to the client's own origin and to a `HOST` a component
  declares. A redirect or link to any other origin is sent without them.
- They stay off for the rest of a redirect chain, even if it returns.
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
