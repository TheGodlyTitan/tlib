# Errors

Every exception derives from `EndpointError`.

| Raised | When |
|---|---|
| `DefinitionError` | A declaration is wrong |
| `ConfigurationError` | A client cannot serve requests as configured |
| `RequestValidationError`, `RequestEncodingError` | The arguments or body are wrong; found before sending, except, over HTTP/1.1, a `Content-Length` that does not match the body |
| `TransportError`, `EndpointTimeoutError` | No usable response arrived. Over HTTP/2 that includes a `Content-Length` that does not match the body, where the server refuses it |
| `DeadlineExceededError` | The whole call ran out of time |
| `HTTPStatusError` and its subclasses | The status was not accepted |
| `ResponseDecodingError` | The body is not valid in its format, is the wrong format, or does not match its `Content-Encoding`. It is not asked for again |
| `ResponseValidationError` | The body does not fit the model |
| `PaginationError` | A page walk could not continue |

A status error holds its `response`, `status_code`, decoded `body` and
`detail`. The body is read as JSON whatever its label says, then through the
client's codecs, and is `None` if neither works.

## The API's explanation

`error_message` says where an API puts its explanation. It receives the
decoded body:

```python
class Blog(Client):
    @staticmethod
    def error_message(body: Any) -> str | None:
        message: str = body["error"]["message"]
        return message
```

The text becomes the exception's `detail` and ends its message:
`GET https://api.blog.test/posts/9 returned 404: No such post`.

A body of another shape needs no guard. If the function raises, or returns
anything but non-empty text, `detail` is `None`. The exception's type is
logged at `DEBUG`. The function is not called for a body that did not decode.

The text comes from the API and may hold user data. It reaches any log that
prints the exception. Endpoint's own log leaves it out.

## One error for the whole API

`ERROR_BASE` names the API's own error. Every status failure is then an
instance of it and of Endpoint's class for the status, so a caller may catch
either:

```python
class BlogError(HTTPStatusError):
    @property
    def code(self) -> str | None:
        return self.body["error"]["code"]

class Blog(Client):
    ERROR_BASE = BlogError

try:
    blog.posts.retrieve(9)
except NotFoundError: ...           # or `except BlogError`
```

Endpoint builds the combined class, here `BlogError[NotFoundError]`. A status
with no class of its own raises `BlogError` itself.

## Exceptions for one status

`ERRORS` chooses another class for a status, Endpoint's or the SDK's. It is
combined with `ERROR_BASE` too, unless it already extends it:

```python
class ServerNotFound(NotFoundError): ...

class Servers(Resource[Server]):
    ERRORS = {404: ServerNotFound}
```

Maps apply on a client, a component and an operation, the nearest winning.
Any 5xx without an entry is an `InternalServerError`. An entry of `None` goes
back to Endpoint's own class, where a parent class or an outer map set another.

Where one status means several things, map it to a function of the
response. Returning `None` keeps the framework's own class:

```python
def classify_forbidden(response: Response) -> type[HTTPStatusError] | None:
    if integer_header(response, "x-ratelimit-remaining") == 0:
        return RateLimitError
    return None

class GitHub(Client):
    ERRORS = {403: classify_forbidden}
```

A function that needs the error body reads `response.error_body`. It is decoded
like the exception's `body`, so it works for XML too, and is `None` if the body
did not decode:

```python
def classify_rejected(response: Response) -> type[HTTPStatusError] | None:
    body = response.error_body
    code = body.get("code") if isinstance(body, dict) else None
    return RateLimitError if code == "busy" else None
```

`examples/stripe/errors.py` selects by a field in the error body.
