# Errors

Every exception derives from `EndpointError`.

| Raised | When |
|---|---|
| `DefinitionError` | A declaration is wrong |
| `ConfigurationError` | A client cannot serve requests as configured |
| `RequestValidationError`, `RequestEncodingError` | Before sending: the arguments or body are wrong |
| `TransportError`, `EndpointTimeoutError` | No usable response arrived |
| `DeadlineExceededError` | The whole call ran out of time |
| `HTTPStatusError` and its subclasses | The status was not accepted |
| `ResponseDecodingError` | The body is not valid in its format, or is the wrong format |
| `ResponseValidationError` | The body does not fit the model |
| `PaginationError` | A page walk could not continue |

A status error holds its `response`, `status_code` and decoded `body`.

## An API's own exceptions

Extend the framework's class so a caller can catch either:

```python
class ServerNotFound(NotFoundError): ...

class Servers(Namespace[Server]):
    ERRORS = {404: ServerNotFound}
```

Maps apply on a client, a component and an operation, the nearest winning.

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

`examples/stripe/errors.py` selects by a field in the error body.
