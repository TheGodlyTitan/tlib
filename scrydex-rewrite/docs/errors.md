# Errors

Every error of the SDK is a `ScrydexException`, apart from the built-in ones
below.

| Error | Raised when |
|---|---|
| `ConfigError` | A setting or credential is missing. |
| `APIError` | The API failed. Base of the next rows. |
| `AuthenticationError` | 401: bad key or team ID. |
| `AuthorizationError` | 403. |
| `CreditCapError` | 403, the credit cap is reached. A kind of `AuthorizationError`. |
| `NotFoundError` | 404, or a local client does not hold the record. |
| `RateLimitError` | 429 after the retries. |
| `ServerError` | 5xx. |
| `ConnectionFailedError` | No usable response. |
| `LibraryError` | The SDK refused. Base of the next rows. |
| `PlanAccessError`, `UnknownPlanError` | The plan lacks it, or is not known. |
| `LocalOnlyError` | A local client was asked to use the API. |
| `UnsupportedLanguageError`, `UnsupportedResourceError` | The game does not have it. |
| `QueryError` | A search cannot be built. |
| `StorageError` | The database failed. Base of the next rows. |
| `StorageRequiredError` | A call needs storage, which is off. |
| `StorageMigrationError` | The database file cannot be used. It is not changed. |
| `ModelValidationError` | A response does not fit its model. A kind of `ModelError`. |
| `ImageError` | A refused image URL or a bad image answer. |
| `WebhookError`, `WebhookSignatureError` | A delivery is not an event, or not genuine. |

Invalid settings raise `pydantic.ValidationError`. Bad arguments raise
`ValueError` or `TypeError`, and file problems raise `OSError`.

```python
from scrydex import CreditCapError, NotFoundError

try:
    await client.pokemon.get_card("not-a-card")
except NotFoundError as e:
    print(e.resource, e.id)
except CreditCapError:
    print("the credit cap is reached")
```

After a `CreditCapError`, the client sends no more billed requests. Usage can
still be read.

A `ModelValidationError` keeps the payload in `raw_data`. The response is
already stored, so the credit is not lost. An unknown enum value is kept as
text, with a warning, and raises nothing.
