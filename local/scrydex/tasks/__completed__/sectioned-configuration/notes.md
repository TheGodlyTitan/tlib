# Sectioned Configuration

`ScrydexConfig` is split into typed sections. The credentials and plan stay at the top level. Everything else lives in a section for the part of the SDK it controls:

| Section   | Class           | Controls                          | When left out                |
|-----------|-----------------|-----------------------------------|------------------------------|
| `http`    | `HTTPConfig`    | Requests sent to the Scrydex API  | Built with defaults          |
| `storage` | `StorageConfig` | The local sqlite database         | Built with defaults          |
| `webhook` | `WebhookConfig` | The webhook receiver              | `None`: webhooks are **off** |

Each section has its own defaults. A section is either **always on** (`http`, `storage`), where leaving it out gives you the defaults, or **opt-in** (`webhook`), where leaving it out turns the feature off.

---

## Quick start

```python
from scrydex.config import ScrydexConfig

# Everything from the environment, all defaults
config = ScrydexConfig()

# From a JSON file
config = ScrydexConfig.from_json("scrydex.json")

# From a JSON file, overriding one value
config = ScrydexConfig.from_json("scrydex.json", http={"timeout": 30})

# In code
config = ScrydexConfig(
    api_key="...",
    team_id="...",
    storage={"entity_ttl": 3600},
    webhook={},  # enable webhooks with every default
)
```

A full JSON file:

```json
{
  "api_key": "sk_...",
  "team_id": "team_...",
  "plan": null,

  "http": {
    "timeout": 10.0,
    "max_retries": 3,
    "base_url": "https://api.scrydex.com"
  },

  "storage": {
    "db_path": "~/scrydex/cards.db",
    "endpoint_ttl": null,
    "entity_ttl": "PT6H",
    "max_response_bytes": null
  },

  "webhook": {
    "secret": "whsec_...",
    "host": "127.0.0.1",
    "port": 8080,
    "path": "/scrydex"
  }
}
```

Every key is optional except the credentials, and those can come from the environment instead.

---

## Top level: `ScrydexConfig`

| Key       | Type                    | Default        | Notes                                                    |
|-----------|-------------------------|----------------|----------------------------------------------------------|
| `api_key` | `SecretStr`             | from env       | Required. Falls back to `SCRYDEX_API_KEY`.               |
| `team_id` | `SecretStr`             | from env       | Required. Falls back to `SCRYDEX_TEAM_ID`.               |
| `plan`    | `Plan \| None`          | `None`         | `None` detects the plan when the client starts.          |
| `http`    | `HTTPConfig`            | defaults       |                                                          |
| `storage` | `StorageConfig`         | defaults       |                                                          |
| `webhook` | `WebhookConfig \| None` | `None`         | `None` disables webhooks.                                |

### Credentials

`api_key` and `team_id` are looked up in this order. The first one found wins:

1. Keyword overrides passed to `from_dict` / `from_json`
2. The value in the mapping, JSON file or constructor call
3. The environment or a local `.env` file (via `get_env_fallback`)

An empty string counts as missing. If neither is found, a `ConfigError` names the environment variable to set.

Both are `SecretStr`, so they print as `**********` in reprs and logs. Use `.get_secret_value()` where the real value is needed, such as request headers.

### Plan

Left unset, the plan is derived from the account's monthly credit allowance when the client starts. That costs no credit and also proves the API key and Team ID. Set it to skip that read, to correct a wrong derivation, or to name a plan whose allowance the SDK doesn't recognise.

---

## `http`: `HTTPConfig`

| Key           | Type             | Default                   | Rule                    |
|---------------|------------------|---------------------------|-------------------------|
| `timeout`     | `Seconds`        | `10.0`                    | Finite, greater than 0  |
| `max_retries` | `NonNegativeInt` | `3`                       | `0` = one attempt only  |
| `base_url`    | `HttpUrl`        | `https://api.scrydex.com` | Must be a valid URL     |

- **`timeout`:** seconds to wait for one request. Raise it on a slow link rather than lowering it to fail faster.
- **`max_retries`:** extra attempts after the first failure, spent only on failures retrying can clear (dropped connection, read timeout, `429`). Other `4xx` and `5xx` responses raise on the first attempt.
- **`base_url`:** point it at a recording proxy or a local fake. There's no other reason to change it. `HttpUrl` stores it with a trailing slash, so strip it when joining paths.

---

## `storage`: `StorageConfig`

| Key                  | Type                    | Default                 |
|----------------------|-------------------------|-------------------------|
| `db_path`            | `Path \| None`          | per-user cache dir      |
| `endpoint_ttl`       | `TTL \| None`           | `None` (forever)        |
| `entity_ttl`         | `TTL \| None`           | `None` (forever)        |
| `max_response_bytes` | `NonNegativeInt \| None`| `None` (no cap)         |

### `db_path` has three states

| What you write             | Result                                                 |
|----------------------------|--------------------------------------------------------|
| key left out               | `scrydex.db` in the OS's per-user cache directory      |
| `"db_path": "path/to.db"`  | that file (`~` is expanded; the parent folder must exist) |
| `"db_path": null`          | no database: nothing is written to disk                |

The difference between the first and last rows is whether the key is present at all.

### TTLs

- **`endpoint_ttl`:** how long a stored endpoint response stays valid before it's requested again.
- **`entity_ttl`:** how long a stored card, expansion, listing or product stays valid before a `get_` pays to fetch it again.

Both accept seconds (`3600`), an ISO 8601 duration (`"PT1H"`) or a `timedelta`. `None` (the default) means **forever**, which is what keeps a filled database free. `0` is also accepted and means forever. Prices move, so an account that follows them wants an `entity_ttl` or a `sync_` call.

### `max_response_bytes`

A size cap on stored response bodies. `None` means no cap. When set, the first connection a client opens prunes the oldest *replayable* bodies (pages whose cards are all stored as rows) until the rest fit. Nothing paid for is lost. Off by default, because an SDK built around not paying twice shouldn't delete data nobody asked it to. Use `client.storage.prune(dry_run=True)` first on a database that matters.

---

## `webhook`: `WebhookConfig`

Webhooks are **opt-in**:

```jsonc
{ }                                   // webhooks off
{ "webhook": {} }                     // on, all defaults
{ "webhook": { "port": 9000 } }       // on, custom port
```

| Key      | Type               | Default       | Rule                                     |
|----------|--------------------|---------------|------------------------------------------|
| `secret` | `SecretStr \| None`| from env      | Falls back to `SCRYDEX_WEBHOOK_SECRET`   |
| `host`   | `str`              | `"127.0.0.1"` | Bind address                             |
| `port`   | `Port`             | `8080`        | 1 to 65535                               |
| `path`   | `URLPath`          | `"/scrydex"`  | Normalised, see below                    |

- **`secret`:** the `whsec_...` signing secret from the Scrydex dashboard. The environment fallback is only checked when the `webhook` section is present. The config allows it to be unset, but the **receiver refuses to start** without one, so it never accepts unsigned POSTs.
- **`host` / `port`:** the socket `client.run()` binds. Loopback is the default because the port is a trust boundary. Use `"0.0.0.0"` in a container where the port is published. The public URL you register with Scrydex points at this port through your reverse proxy or tunnel.
- **`path`:** the one route that answers; anything else gets `404`.

---

## Constrained types

Shared aliases defined with `type` statements (Python 3.12+). Each has its own entry in the JSON schema.

| Type      | Base        | Rule                                                              |
|-----------|-------------|-------------------------------------------------------------------|
| `Seconds` | `float`     | Finite and `> 0`. `inf` and `nan` are rejected.                   |
| `TTL`     | `timedelta` | `> 0`. Accepts seconds, ISO 8601 durations, or `timedelta`.       |
| `Port`    | `int`       | `1` to `65535`. `0` (random port) is rejected.                    |
| `URLPath` | `str`       | Normalised, then checked: no whitespace, `?` or `#`.              |

`URLPath` normalisation: a missing leading `/` is added and a trailing `/` is removed, so `"scrydex"`, `"/scrydex"` and `"/scrydex/"` all become `"/scrydex"`.

---

## Loading and overrides

| Method                                  | Input                         |
|-----------------------------------------|-------------------------------|
| `ScrydexConfig(...)`                    | Keyword arguments             |
| `ScrydexConfig.from_dict(data, **kw)`   | A `dict`                      |
| `ScrydexConfig.from_json(path, **kw)`   | A JSON file containing an object |

Overrides passed to `from_dict` / `from_json` are **deep-merged**. `from_json(path, http={"timeout": 30})` changes only `http.timeout` and keeps the rest of the file's `http` section. A non-dict override (or a section model instance) replaces the value outright.

---

## Behaviour rules

- **Immutable:** every config model is `frozen`. To change a value, make a copy: `config.model_copy(update={"plan": Plan.PRO})`.
- **Strict keys:** every model uses `extra="forbid"`, so a typo such as `"timout"` is a validation error instead of being silently ignored.
- **SDK models:** every config class inherits from `ScrydexModel`, so `isinstance(config, ScrydexModel)` is true.
- **Per-subsystem:** each part of the SDK receives only its own section, e.g. `StorageManager(config.storage)`.

---

## Coming from the flat config

| Old key                | New location                 | Change                                  |
|------------------------|------------------------------|-----------------------------------------|
| `timeout`              | `http.timeout`               |                                         |
| `max_retries`          | `http.max_retries`           |                                         |
| `base_url`             | `http.base_url`              | Now `HttpUrl` (trailing slash added)    |
| `db_path`              | `storage.db_path`            |                                         |
| `endpoint_ttl_seconds` | `storage.endpoint_ttl`       | Now a duration; `None` = forever        |
| `entity_ttl_seconds`   | `storage.entity_ttl`         | Now a duration; `None` = forever        |
| `max_response_bytes`   | `storage.max_response_bytes` |                                         |
| `webhook_secret`       | `webhook.secret`             | Now `SecretStr`                         |
| `webhook_host`         | `webhook.host`               |                                         |
| `webhook_port`         | `webhook.port`               |                                         |
| `webhook_path`         | `webhook.path`               |                                         |
| `api_key`, `team_id`   | unchanged                    | Now `SecretStr`                         |

Webhooks were previously always configured. Now they're off unless a `webhook` section is given.