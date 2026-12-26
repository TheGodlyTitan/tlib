# Structure

For maintainers. One rule: **Endpoint sends, scrydex remembers.**

```text
client.pokemon.get_card(id)
  clients/     Scrydex, LocalScrydex, one client per game, shared Runtime
  resources/   Namespace (public methods), Resource (storage first, then fetch)
  fetch/       Fetcher (stored body, plan check, send, save), PageWalk
  api/         Endpoint declarations, auth, retries, errors, credit cap
  storage/     response bodies, rows, coverage, marks, management
```

| Folder | Holds |
|---|---|
| `account/` | Plans, features and usage. |
| `config/` | `ScrydexConfig` and its sections. |
| `events/` | Signature, listener, event models, handlers. |
| `images/` | Image session and disk cache. |
| `lib/`, `models/` | Shared types and models. |
| `query/` | Search terms, their `q` text and their SQL. |
| `utils/` | Logging, shared calls, validation. |
| `vision/` | Models for card identification responses. |
| `pokemon/` and the other games | Enums, models, search params, namespace, client. |
| `errors.py` | Every exception. |

Rules:

- One class or responsibility per module.
- A response body is stored before any model reads it.
- The shared layer imports no game, and only the clients, `account`, `events`
  and `images` may import `clients`.
- A workaround for a missing Endpoint feature carries a `GAP-NN` comment.
- Every public name is in an `__all__`. `tests/unit/test_surface.py` holds the
  root list.
- Tests are offline. `tests/support/fake_api.py` answers as the API would, and
  `tests/unit/test_examples.py` runs every example.
