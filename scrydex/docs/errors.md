# Errors

One hierarchy, so a caller can catch at whatever level they care about and
never has to read a status code.

Everything lives in `scrydex/errors.py`, which imports nothing from the rest
of the package. Any stratum can raise from it without creating a cycle.

## Hierarchy

Six bases, one per stratum, and `ScrydexException` over all of them. A
caller catches the base that matches how much it cares.

```text
ScrydexException            the package catch-all
│
├── ConfigError             configuration could not be loaded
│
├── APIError                the API answered, and the answer was a failure
│   ├── NotFoundError        404, no such resource
│   ├── AuthenticationError  401, bad key or team
│   ├── AuthorizationError   403, valid credentials, no access
│   │   └── CreditCapError   the account credit cap stopped it, see usage.md
│   ├── ServerError          5xx
│   └── RateLimitError       429, and retrying did not clear it, see http.md
│
├── StorageError            local storage failure
│   └── StorageRequiredError a client with no database was asked to use one
│
├── ModelError
│   └── ModelValidationError a response the model could not parse
│
└── LibraryError            a refusal scrydex.lib decided, not the API
    ├── PlanAccessError      the plan does not include the feature
    ├── UnknownPlanError     the allowance names no plan, so nothing gates
    ├── LocalOnlyError       a local client was asked to reach the API
    ├── UnsupportedLanguageError  the game serves no path for that language
    ├── UnsupportedResourceError  the game's API serves no such endpoint family
    └── QueryError           a search query could not be built, see queries.md
```

A request that never completed at all is the underlying `httpx` exception,
unwrapped. `APIError` means the API answered; everything else means it was
not involved.

`LibraryError` is the refusals decided locally, before a request is sent.
They are the cases where no credit was spent, which is usually the
distinction that matters to the caller.

### Not found is always the API

A lookup can only finally fail at the API, so `NotFoundError` is an
`APIError` and nothing else raises it.

Storage never does. A repository answers `None` for a row it does not
hold, and all that absence means is that the resource has never been
fetched — so the client's answer is to ask the API. If the API does not
have it either, that is the 404.

It carries the `tcg`, the `resource` and the `id`, so a caller narrows
a catch by reading attributes rather than needing a class per game and
resource:

```python
except NotFoundError as exc:
    if exc.tcg == "pokemon" and exc.resource == "cards":
        ...                          # exc.id is the ID that found nothing
```

`tcg` is the API's own path segment, which for Magic is
`magicthegathering` rather than `mtg` — see `scrydex.lib.TCG`. The three
are read off the request path by `path_parts` in [http.md](http.md).
It is a plain `str` and not a `TCG`, because a 404 on any path reaches
here: `/account/v1/usage` puts `account` there, and that is no game.

### Why a client's `get_*` raises

A `get_*` on a client or a namespace is a promise: the caller names a
specific resource by ID, and the method returns it. When the resource is
missing, the promise is broken, so the method raises instead of returning
a placeholder.

A repository's `get_*` promises less — it reports whether a row is there —
so it answers `None` and leaves the meaning to its caller.

**Failures surface where they happen.** A `None` return travels on until
something like `card.name` fails with an `AttributeError` several calls
later, far from the bad ID. A `NotFoundError` stops at the lookup and says
which game, resource and ID could not be found.

**Return types stay honest.** `get_card` returns `PokemonCard`, not
`PokemonCard | None`, so callers do not need a `None` check after every
call and type checkers can trust the result.

This is the boundary: `client.pokemon.get_card("nope")` raises
`NotFoundError`, while `client.pokemon.repository.get_card("nope")`
returns `None`.

## Where each comes from

| Exception | Raised by | Carries |
|---|---|---|
| `APIError` and subclasses | transport, on status | `path`, `status_code`, the API `message` |
| `NotFoundError` | transport, on a 404 | `tcg`, `resource`, `id` |
| `AuthenticationError` | transport, on a 401 | `path`, `status_code`, the API `message` |
| `CreditCapError` | transport, on a 403 carrying `CREDIT_CAP_HIT` | the above, plus `code` |
| `RateLimitError` | transport, on a 429 that outlasted the retry budget | `path`, `status_code`, the API `message`, `retry_after` |
| `StorageError` | storage, on a database it cannot read | what it found |
| `ModelValidationError` | resource, after the body is stored | `model`, `raw_data`, `validation_error` |
| `PlanAccessError` | the client, before sending | `features`, `plan` |
| `UnknownPlanError` | client startup, before anything is served | `monthly_credits` |
| `UnsupportedLanguageError` | the `sync_*` call, before sending | `language`, `tcg`, `supported` |
| `UnsupportedResourceError` | the namespace call, before sending | `tcg`, `resource` |
| `QueryError` | the `search_*` call, before sending | `field`, `value`, `reason`, `suggestions` |
| `ConfigError` | config loading | the offending value |

`ModelValidationError` is specified in [models.md](models.md), and the
credit rules in [usage.md](usage.md).

## Catching

```python
from scrydex.errors import (
    ScrydexException,
    APIError,
    NotFoundError,
    PlanAccessError,
    ModelValidationError,
)

try:
    card = await client.pokemon.get_card("sv1-1")

except NotFoundError:
    ...                              # no such card; a 404, and free

except PlanAccessError as exc:
    ...                              # exc.plan does not reach exc.features

except ModelValidationError as exc:
    ...                              # the response is in exc.raw_data

except APIError as exc:
    print(exc.status_code)

except ScrydexException:
    ...                              # anything else from the SDK
```

## Rules

- Every exception the SDK raises inherits `ScrydexException`. A caller
  catching it catches everything, including configuration and validation
  failures.
- Credentials never appear in a message. Not the key, not the team ID, not
  the request headers.
- The original exception is preserved with `raise ... from exc`, so the
  traceback keeps the `httpx` or Pydantic cause.
- API failures and local failures are distinguishable without inspecting
  the message. `APIError` means the API answered; `StorageError`,
  `ModelError`, `LibraryError` and `ConfigError` mean it was not involved.
- Messages name the thing that failed. "Resource not found" is not as
  useful as the resource and the identifier that produced it.
- The API error body comes in two shapes, a bare string and an object with
  `message` and `code`, so the parser handles both. See
  [http.md](http.md). An exception raised while trying to report an
  exception is the worst available outcome.
- No bare `Exception` catches in the SDK. A caught exception is re-raised
  as a `ScrydexException` with its cause attached, or it is not caught.
- `ValueError` stays `ValueError` for straightforward programmer errors,
  such as a `limit` below 1, where a custom exception adds nothing. A
  field pydantic itself rejects stays a `pydantic.ValidationError`;
  `ConfigError` is for the loading around the model.
