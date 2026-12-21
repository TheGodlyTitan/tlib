# Configuration

One model, `ScrydexConfig`, serves every client. Nothing in it is required of
the model itself; the client it is handed to is what decides which half of it
has to be filled. `Scrydex` and every client that reaches the API need
`api_key` and `team_id`. Everything else has a default that works.

```python
from scrydex import Scrydex, ScrydexConfig

client = Scrydex(ScrydexConfig(api_key="...", team_id="..."))
```

A client is constructed from a `ScrydexConfig` and from nothing else — there
are no `api_key=` or `team_id=` keywords on `Scrydex` — and `Scrydex()` with
no argument builds one from the environment. A caller who wants nothing
configured should not have to learn the configuration system; a caller who
wants everything configured should not have to pass twelve keyword
arguments.

## Sections

The credentials and the plan stay at the top level. Everything else lives in
a section for the part of the SDK it controls.

| Section | Class | Controls | Left out |
|---|---|---|---|
| `http` | `HTTPConfig` | Requests sent to the Scrydex API | Built with defaults |
| `storage` | `StorageConfig` | The local SQLite database | Built with defaults |
| `images` | `ImagesConfig` | Downloading and caching card and expansion art | Built with defaults |
| `webhook` | `WebhookConfig` | The webhook receiver | `None` — webhooks are **off** |

A section takes a mapping or its own model, so `storage={"entity_ttl":
3600}` and `storage=StorageConfig(entity_ttl=3600)` are the same call. Each
subsystem is handed only its own section.

Webhooks are the one opt-in section: `{}` enables them with every default,
and leaving the key out means the client receives no events at all.

```python
config = ScrydexConfig(
    api_key = "...",
    team_id = "...",
    storage = {"entity_ttl": "PT6H"},
    webhook = {},
)
```

`LocalScrydex` takes the same `ScrydexConfig`. It never opens a session, so
it never asks for the credentials: one configuration can be built once and
handed to either client, and the half the local client does not use is
neither read nor missed. What it does require is storage, on a database
that already exists — see [clients.md](clients.md).

Which client requires what:

| | `api_key`, `team_id` | `storage` |
|---|---|---|
| `Scrydex` and the game clients | required | optional — `enabled=False` stays in memory |
| `LocalScrydex` | ignored | `enabled` must be true, and the file must exist |

The requirement lives with the client rather than the model: `ScrydexHTTP`
calls `ScrydexConfig.credentials()`, which raises `ConfigError` naming the
variables it could not fill, and `LocalScrydex._open_storage` raises
`StorageError` when no database is there.

## Precedence

| Priority | Source |
|---|---|
| 1 | Keyword argument to `ScrydexConfig` (or an override on `from_dict` / `from_json`) |
| 2 | The mapping or JSON file, when one is given |
| 3 | `SCRYDEX_*` environment variable |
| 4 | A `.env` file in the working directory |
| 5 | Built-in default |

Resolution happens once, at construction, into a single validated
`ScrydexConfig`. Nothing re-reads the environment later, so a running client
cannot change behaviour underneath its caller.

Secrets come from the environment, never from a committed file. Levels 3 and
4 are one function — `get_env_fallback`, which reads `os.environ` and then
parses `.env` itself rather than taking a dependency on `python-dotenv`.
Nothing is written back to `os.environ`: a library that reads a value is not
a library that configures the process importing it.

| Variable | Maps to |
|---|---|
| `SCRYDEX_API_KEY` | `api_key` |
| `SCRYDEX_TEAM_ID` | `team_id` |
| `SCRYDEX_WEBHOOK_SECRET` | `webhook.secret`, when that section is given |

Those three and no others. They are secrets, and secrets are the only
values the SDK reads from outside its own arguments, because they are the
only ones that must not be written down in a file that gets committed.

`.env` is resolved against the **current working directory**, so a bare
`.env` is found only when the process was started from the directory holding
it. A service, a scheduled job or a run from anywhere else sees no file at
all and wants the variable set in the environment.

## Options

| Option | Default | Owned by |
|---|---|---|
| `api_key` | `None` — required by a client that reaches the API | [http.md](http.md) |
| `team_id` | `None` — required by a client that reaches the API | [http.md](http.md) |
| `plan` | derived from the usage endpoint | [usage.md](usage.md) |
| `http.timeout` | `10.0` seconds | [http.md](http.md#configuration) |
| `http.max_retries` | `3` | [http.md](http.md#retries) |
| `http.base_url` | `https://api.scrydex.com` | [http.md](http.md#configuration) |
| `storage.enabled` | `True` | [cache.md](cache.md#storage) |
| `storage.db_path` | `None` — `scrydex.db` in the OS cache directory | [cache.md](cache.md#storage) |
| `storage.endpoint_ttl` | `None` — forever | [cache.md](cache.md#expiry) |
| `storage.entity_ttl` | `None` — forever | [cache.md](cache.md#expiry) |
| `storage.max_response_bytes` | `None` — no cap | [cache.md](cache.md#management) |
| `images.enabled` | `True` | [images.md](images.md#the-cache) |
| `images.directory` | `None` — `images` in the OS cache directory | [images.md](images.md#the-cache) |
| `images.ttl` | `None` — forever | [images.md](images.md#expiry) |
| `images.max_cache_bytes` | `None` — no cap | [images.md](images.md#the-byte-cap) |
| `images.timeout` | `30.0` seconds | [images.md](images.md#the-client) |
| `webhook.secret` | from `SCRYDEX_WEBHOOK_SECRET` | this document |
| `webhook.host` | `127.0.0.1` | this document |
| `webhook.port` | `8080` | this document |
| `webhook.path` | `/scrydex` | this document |

Each option is documented once, in the reference that owns the behaviour.
This table says only where to look. The four `webhook` fields are the
exception: no reference document owns the receiver yet, so
`WebhookConfig`'s own docstring documents them.

`ScrydexHTTP` takes the whole `ScrydexConfig` and declares no defaults of
its own, so `http` is the only place the transport's three values are
written down. `language` is still not a field: the
card endpoints ask for every `include` the API serves and no language
segment, so there is nothing for the option to carry yet. There is no
`cache` option either: `storage.enabled=False` is how a caller asks for a
database that lives in memory and dies with the client.
`max_credits` and `allow_overage` would be local credit budgeting, which is
not built — the API's own cap is what refuses an over-budget request, as
`CreditCapError`.

### Constrained types

Four aliases, each with its own entry in the JSON schema.

| Type | Base | Rule |
|---|---|---|
| `Seconds` | `float` | Finite and above `0`; `inf` and `nan` are refused |
| `TTL` | `timedelta` | Above `0`; takes seconds, an ISO 8601 duration, or a `timedelta` |
| `Port` | `int` | `1` to `65535`; `0` asks the OS for a random port no registered URL could target |
| `URLPath` | `str` | Normalised, then checked: no whitespace, `?` or `#` |

`URLPath` adds a missing leading `/` and strips a trailing one, so
`"scrydex"`, `"/scrydex"` and `"/scrydex/"` are all stored as `"/scrydex"`.

### Logging is not configurable here

A library that installs a log handler has decided how its caller's
application logs, so the SDK installs none but a `NullHandler`, and no
config field turns one on. The application configures it:
`scrydex.utils.setup_logging()` once before the client is built, or
`log_level`/`log_handler`/`root_logger` on `BaseClient.run`, which is an
entry point and so the one place in the SDK that may.

### `storage.enabled` switches, `storage.db_path` locates

Two fields, one job each. `db_path` says only *where* the database goes:

- **left out, or `null`** — `scrydex.db` in the per-user cache directory for
  the operating system. The field itself stays `None`; the folder is
  resolved by `StorageConfig.resolve_db_path()` when the database is
  opened, not when the configuration is built, which is what keeps a
  generated template free of one machine's absolute path;
- **a path** — that file, whose parent directory must already exist.

`storage.enabled` is the only switch. `False` writes nothing to disk: the
runtime opens a `:memory:` database instead, so every write below it is
still unconditional, nothing survives the client, and a call whose whole
purpose is the database raises `StorageRequiredError` — see
[cache.md](cache.md#storage).

`enabled=False` together with a `db_path` is a `ValidationError`: naming a
file and then asking for no file is two answers to one question.

`images.enabled` and `images.directory` split the same way, and the off
state is simpler: there is no in-memory image cache, so `enabled=False`
downloads every time and writes nothing — see
[images.md](images.md#the-cache).

## Files

For callers who prefer a file to arguments. JSON, or a plain dict, loaded
into the same model through stdlib `json`.

```python
config = ScrydexConfig.from_json("scrydex.json")
config = ScrydexConfig.from_dict(settings, storage={"entity_ttl": 3600})
client = Scrydex(config)
```

```json
{
  "$schema": "./scrydex.schema.json",
  "plan": "starter",

  "http": {
    "timeout": 10.0,
    "max_retries": 3,
    "base_url": "https://api.scrydex.com"
  },

  "storage": {
    "enabled": true,
    "db_path": "./data/scrydex.db",
    "endpoint_ttl": "PT1H",
    "entity_ttl": 86400,
    "max_response_bytes": null
  },

  "images": {
    "enabled": true,
    "directory": "./data/images",
    "ttl": null,
    "max_cache_bytes": null,
    "timeout": 30.0
  },

  "webhook": {
    "host": "127.0.0.1",
    "port": 8080,
    "path": "/scrydex"
  }
}
```

`"$schema"` is read by editors and ignored by `from_json`.
`ScrydexConfig.generate_json(path)` writes a file of this shape from a
configuration, along with the schema it points at, and never writes a
secret.

An override naming a section is **deep-merged** into it, so
`from_json(path, http={"timeout": 30})` changes one value and keeps the rest
of the file's `http`. A non-mapping override, a section model included,
replaces the section outright.

YAML was specified here and is not supported. It would mean a parser every
installer pays for, in return for a convenience the rules below already say
nobody needs, and three runtime dependencies is the ceiling rather than the
starting point — see [distribution.md](distribution.md). A caller who wants
YAML can parse it themselves and pass the dict to `from_dict`.

Rules:

- The file never contains `api_key` or `team_id`. Those come from the
  environment or the constructor, so a configuration file is safe to commit.
- A file that is not a JSON object is a `ConfigError` naming the path, and so
  is a `from_dict` argument that is not a `dict`. Both are raised before
  pydantic sees anything, so the message says which input was wrong rather
  than which field.
- Validation happens on load. The SDK does not start with a half-valid
  configuration.
- No configuration file is required, and none is created. The SDK works with
  two environment variables and no arguments at all.

- An unknown key is refused. Every configuration model sets
  `extra="forbid"`, so a misspelled `entity_ttl_second` is a validation
  error rather than a value silently dropped.

## Validation

Every configuration model is a Pydantic model on `ConfigModel`, so the
same validation the SDK applies to API responses applies to its own
settings. `ConfigModel` sets three things for all of them:
`frozen=True`, so a running client cannot have a value changed underneath
it and `model_copy` is how a value changes; `extra="forbid"`; and
`validate_default=True`, so a default goes through the same checks a passed
value does.

- `api_key` and `team_id` are `SecretStr`, printing as `**********` in a
  repr or a log. Use `.get_secret_value()` where the real value is needed,
  such as a request header.
- They are filled from the environment when they are not passed, and stay
  `None` when nothing supplies one. An empty string counts as missing.
  Building the configuration does not raise; `credentials()` does, when a
  client that needs them asks and names every variable it could not fill.
- **Every TTL: `0` and `None` mean forever**, stored as `None`, and a
  negative value is a validation error — both storage TTLs, and
  `images.ttl`. The repositories filter on an age in seconds, so
  `Namespace` is where forever becomes `math.inf`; the image cache
  compares `st_mtime` instead and reads `None` as no comparison at all.
- `max_response_bytes` and `images.max_cache_bytes` are `ge=0`. A cap below
  zero is not a smaller cap, it is a prune of everything prunable with
  nothing in the config saying so.
- `db_path` is expanded (`~`) and its **parent directory must exist**, which
  is the one validator that touches the disk. The default location is
  created, because that one is the SDK's own; a path the caller typed is
  not, because a directory that is not there is more often a typo than a
  request.
- `webhook.secret` falls back to `SCRYDEX_WEBHOOK_SECRET`, and the fallback
  is read only when the section is built at all — an account that receives
  no webhooks has no secret to give. `WebhookReceiver` is what refuses to
  start without one.
- `plan`, when given, must be a `Plan` member. Left unset it is derived from
  the account's allowance at startup, which costs no credit — see
  [usage.md](usage.md).
