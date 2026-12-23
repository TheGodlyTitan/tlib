# Configuration JSON

## Overview

`ScrydexConfig` can be loaded from JSON (`ScrydexConfig.from_json`), but users
have no easy way to find out what that file should contain. They would have to
read the config classes and reproduce the nesting of the sub-configs
(`StorageConfig`, `HTTPConfig`, `ImagesConfig`, `WebhookConfig`) by hand.

The config should be able to write a JSON template for the user to start
from:

- It shows every key, with its sub-configs nested correctly.
- It fills in the values a config already has, so a running setup can be
  saved to a file.
- It never writes secrets.
- **Loading the template back with `from_json` gives the same config it was
  written from.**

That last point is the main design constraint, and most of this doc follows
from it.

## Secrets

These are always written as `null`, whatever their value:

| Field            | Environment variable       |
|------------------|----------------------------|
| `api_key`        | `SCRYDEX_API_KEY`          |
| `team_id`        | `SCRYDEX_TEAM_ID`          |
| webhook `secret` | `SCRYDEX_WEBHOOK_SECRET`   |

Writing them as `null` changes what `null` has to mean when a secret is
loaded. Secrets are resolved in order: param/JSON, then local `.env`, then
the OS environment. A `null` in the JSON must therefore mean "not set here,
keep looking". It must not mean "explicitly empty", which would override the
environment. Otherwise a user who generates a template and keeps their key in
`.env` would load a config with no key.

**Rule:** for secret fields, JSON `null` and a missing key are the same thing,
and both fall through to `.env` and the environment.

**This already held.** `ScrydexConfig._fill_credentials` resolved each
credential as `given or get_env_fallback(env)`, and
`WebhookConfig._secret_from_env` keyed on `data.get("secret") is None`, so
`null` and a missing key were already indistinguishable for all three
secrets. No validator was touched; the behaviour is now pinned by tests in
`tests/unit/config/test_generate_json.py` (environment and `.env` each
covered), so a later change cannot quietly break it.

## `null` vs. missing

The draft writes every value that wasn't given as `null`. That breaks the
round-trip whenever `null` and a missing key mean different things. The SDK
had three such cases: `storage.db_path`, `images.directory`, and the
optional `webhook` section.

**Rule:** `null` always means "use the default". A different behaviour gets
its own field or value, never the difference between `null` and a missing
key.

### `storage.db_path`

`db_path` used to carry two jobs at once, and which one applied depended on
whether the key was present at all — a missing key reached a
`default_factory`, an explicit `None` did not. A template that wrote `null`
for an unset `db_path` would therefore have silently turned storage off.
Writing the resolved platform folder instead would have kept the round-trip
correct, but would have fixed a machine-specific path into the file: copied
to another machine or OS, the template points at a folder that is not there.

**How it works now.** `StorageConfig` has two fields with one job each:

```python
class StorageConfig(...):
    enabled: bool = True          # the only switch for storage
    db_path: Path | None = None   # only *where* the database goes
```

| Storage config                       | Meaning                                       |
|--------------------------------------|-----------------------------------------------|
| `{}` or `{"db_path": null}`          | Database in the platform cache folder.        |
| `{"db_path": "<path>"}`              | Database at that path.                        |
| `{"enabled": false}`                 | Nothing written to disk; an in-memory database. |
| `{"enabled": false, "db_path": "…"}` | Validation error: the two contradict.         |

- **`enabled`** is the only thing that turns storage on or off.
- **`db_path`** only says *where* the database goes: a path, or `null` for
  the default folder. It no longer has a third "don't use a database"
  meaning.
- The platform folder is resolved by **`StorageConfig.resolve_db_path()`**
  when the database is opened, not when the configuration is built. The
  field itself stays `None`, which is what keeps the written template free
  of one machine's absolute path.
- **`enabled=False` is an in-memory database, not the absence of one.**
  `BaseClient._open_storage` opens `":memory:"`, so every write below that
  line stays unconditional and no call has to branch. Nothing reaches disk,
  nothing survives the client, and a call whose whole purpose is the
  database — a `sync_`, a `refresh_`, a `discover_` — raises
  `StorageRequiredError` rather than filling rows nothing will read.
- `LocalScrydex` reads the database and nothing else, so it raises
  `ConfigError` at construction when storage is disabled.

Turning storage off was always a deliberate choice, so it now gets a
deliberate field instead of depending on whether a key is present.

### `images.directory`

`ImagesConfig` had exactly the same shape and gets exactly the same split:

```python
class ImagesConfig(...):
    enabled: bool = True            # the only switch for the image cache
    directory: Path | None = None   # only *where* the folder goes
```

- `null` and a missing `directory` both give `images` under the per-user
  cache directory, resolved by **`ImagesConfig.resolve_directory()`** when
  `ImageClient` is built.
- `enabled=False` together with a `directory` is a validation error.
- The one difference from storage: **there is no in-memory image cache.**
  `enabled=False` downloads every time and writes nothing. `ImageClient`
  keeps `self._directory = None` as its internal "no cache" sentinel; only
  its source changed, from `config.directory is not None` to
  `config.enabled`.

With both fields defaulting to `null`, a template generated from a default
config contains **no absolute path at all** and is portable between machines
and operating systems.

### Optional sub-configs (`webhook`)

A missing `WebhookConfig` means webhooks are unsupported, and using them
raises an error. If the template wrote out the full webhook block with `null`
fields to show its shape, loading the template would turn webhooks on.

**Rule:** an optional sub-config that isn't set is written as a single `null`
(`"webhook": null`), not as an object full of `null` fields.

The template shows values, not the full shape of everything that could be
set. The shape comes from the schema file (below).

## Template and schema

The draft's two goals are better served by two files:

| File                    | Holds                        | Generated from                                    |
|-------------------------|------------------------------|---------------------------------------------------|
| `scrydex.json`          | Values: the actual config    | `ScrydexConfig` instance, dumped with `mode="json"` |
| `scrydex.schema.json`   | Shape: every key, type, default and description | `ScrydexConfig.model_json_schema()` |

Pydantic already generates the JSON Schema, so no hand-written schema is
needed. The template points to the schema file:

```json
{
  "$schema": "./scrydex.schema.json",
  "api_key": null,
  "team_id": null,
  "plan": null,
  "http": { "...": "..." },
  "storage": {
    "enabled": true,
    "db_path": null,
    "endpoint_ttl": null,
    "entity_ttl": null,
    "max_response_bytes": null
  },
  "images": {
    "enabled": true,
    "directory": null,
    "ttl": null,
    "max_cache_bytes": null,
    "timeout": 30.0
  },
  "webhook": null
}
```

With the `$schema` key, editors such as VS Code autocomplete keys, show the
field descriptions as hover text, and flag wrong types. That covers the
"unknown keys" problem better than `null` placeholders can, since JSON has
no comments to explain them.

`from_json` must accept and ignore the `$schema` key.

Field descriptions come from `Field(description=...)` on the config models,
so writing those descriptions is part of this work.

### `$schema` vs. `additionalProperties: false`

These two collide, and the collision was not in the draft. `ConfigModel`
sets `extra="forbid"`, which pydantic emits as
`"additionalProperties": false`, so a template carrying `$schema` would fail
the very schema it points at.

**Fix:** `ScrydexConfig` declares the key on the model, through a callable
`json_schema_extra` (`declare_schema_key` in `config/scrydex.py`) that adds
`$schema` to the generated schema's `properties`. A callable rather than a
dict because pydantic merges a dict with `dict.update`, which would replace
`properties` wholesale.

Declaring it on the model, rather than injecting it in `generate_json`,
means `ScrydexConfig.model_json_schema()` genuinely allows the key and
`generate_json` writes the schema verbatim. On the way in,
`_fill_credentials` pops `$schema` before validation; nothing in the
configuration holds it, so it never affects equality or a round trip.

### Defaults are written as values

The template writes whatever the config holds, defaults included — so a
default config writes `"base_url": "https://api.scrydex.com/"`,
`"timeout": 10.0` and so on, rather than omitting them.

**Trade-off, accepted:** a generated template keeps the defaults it was
generated with. If a later release changes an SDK default, a file generated
before that release keeps the old value, silently, because the key is
present and present keys win. The alternative — omitting defaults — would
make the template useless as documentation of what can be set, which is its
main job. A user who wants a new default deletes the key or regenerates the
file.

### Line endings

`generate_json` writes with `newline="\n"` on every platform, so a generated
file checked into a repository is the same bytes wherever it was generated.

## API

```python
def generate_json(
    self,
    path: str | os.PathLike[str],
    *,
    overwrite: bool = False,
    schema: bool = True,
) -> None: ...
```

```python
config = ScrydexConfig(...)
config.generate_json("scrydex.json")           # from this config

ScrydexConfig().generate_json("scrydex.json")  # the defaults
```

- It is an instance method, because it writes the values of a specific
  config. A template of the defaults comes from a default config.
- The options are keyword-only (after `*`), not `*options`. Named
  options are clearer at the call site, type-check, and can be added
  later without breaking existing calls.
- It writes the config with the three secrets as `null` and unset optional
  sub-configs as `null`, and adds `$schema` as the first key.
- `schema=True` also writes the schema next to the template, named
  `<stem>.schema.json` (e.g. `scrydex.schema.json`). The template points at
  that name either way, since a user may already keep one there.
- It refuses to overwrite an existing file unless `overwrite=True`, because
  the file may hold settings the user edited by hand. Both files are checked
  before either is opened, so a refusal leaves nothing half-written.

### Environment values

The three secrets are the only values that come from the environment. Every
other value is either given in code/JSON or defaulted, so the template
writes it as it is.

## Tests

- **Round-trip:** for a default config and a fully populated one,
  `from_json(write_json(config))` equals `config` in everything except the
  secrets.
- **Secrets:** they are never in the output, even when set. A `null`
  secret in the JSON still resolves from `.env` and the environment.
- **Storage:** `db_path: null` and a missing `db_path` both resolve to the
  platform cache folder. `enabled: false` writes nothing to disk.
  `enabled: false` with a `db_path` is a validation error.
  `LocalScrydex` with storage disabled refuses to start.
- **Images:** the same four, plus a default template containing no absolute
  path at all.
- **Webhooks:** a config without a webhook block writes `"webhook": null`,
  and loading it back leaves webhooks unsupported.
- **Schema:** the template validates against the generated schema. Checked
  structurally rather than with `jsonschema`, which is not a dependency —
  every key in the template must be declared in the schema, recursing into
  the sections through their `$ref`s. That is exactly what catches the
  `additionalProperties: false` collision above.

### The test bug that justifies `enabled`

Changing `db_path: None` from "no database" to "the default folder" broke
two tests in `tests/unit/core/test_client.py`, and the breakage is the
argument for the whole change. Those tests built a client with
`storage={"db_path": None}` meaning "no database", and after the change the
path resolved to the developer's **real** per-user `scrydex.db`. The card
request they expected to reach the fake transport was served out of that
real database instead, and the assertions failed with an empty request log.

A user writing `"db_path": null` in a config file meaning "off" would have
hit the same thing, silently: no error, no empty database, just a run
reading and writing a file they did not mean to touch. A deliberate choice
needs a deliberate field. Seven other test call sites that used
`db_path: None` to mean "off" now say `enabled: false`; the image tests'
`client(None, ...)` helper was changed for the same reason.

## Decisions

- Add `StorageConfig.enabled: bool = True`. It is the only switch for
  storage: `enabled = False` replaces `db_path: None` as the way to store
  nothing on disk, and opens an in-memory database rather than no database.
- Add `ImagesConfig.enabled: bool = True` on the same terms. The image
  cache has no in-memory equivalent: off means every call downloads.
- Neither `db_path` nor `directory` has an "off" option any more. `null`
  and missing both mean the platform cache folder, resolved by
  `resolve_db_path()` / `resolve_directory()` when the database or the
  cache opens, so the written template carries no absolute path.
- The field is named `enabled`, not `persist`, on both sections.
- Any code that checked `db_path is None` or `directory is None` to mean
  "off" checks `enabled`. `ImageClient._directory` keeps `None` as its
  internal sentinel; only its source changed.
- The generator is `ScrydexConfig.generate_json(path, *, overwrite, schema)`.
- `$schema` is declared on `ScrydexConfig` through a callable
  `json_schema_extra`, and dropped in `_fill_credentials` on the way in.
- Generated files use `\n` line endings on every platform.
- The template writes defaults as values, accepting that a file keeps the
  defaults it was generated with.
- Only the three secrets come from the environment, and the template never
  writes them. Their `null`-is-missing handling already worked and is now
  covered by tests.
- The real class names are `ImagesConfig` and `LocalScrydex`.

## Open Questions

None.
