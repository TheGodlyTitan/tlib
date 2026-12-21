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
- `Request` hides headers, parameters and body in its `repr`, auth objects
  mask their secrets, and logs carry neither queries nor headers.

A custom `Auth` that sets an unusual header should know that only
`Authorization`, `Proxy-Authorization`, `Cookie` and `X-Api-Key` are
stripped from headers **you** set by hand. What `apply` adds is never sent across origins,
because `apply` is not called there.
