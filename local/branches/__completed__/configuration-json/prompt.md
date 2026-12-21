# Task: Implement Configuration JSON (`ScrydexConfig.generate_json`)

Read `.local/branches/config-json/notes.md` first. It is the design for this
task. Where this prompt and the notes disagree, this prompt wins, and you
report the conflict.

## Before writing any code

Survey what exists and report back briefly before changing anything:

1. `ScrydexConfig` and its sub-configs (`StorageConfig`, `HTTPConfig`,
   `ImageCacheConfig`, `WebhookConfig`): their fields, defaults, and which
   ones are optional.
2. `ScrydexConfig.from_json`, and how secrets are resolved (param/JSON, then
   `.env`, then the OS environment) for `api_key`, `team_id`, and the
   webhook secret.
3. How `db_path` is handled today: where a missing `db_path` resolves to the
   platform cache folder, and **every place** that treats `db_path is None`
   as "no database" (storage setup, image cache, `ScrydexLocal`, tests).
4. How "a missing `WebhookConfig` means webhooks are unsupported" is
   enforced.

Don't rename existing fields. Only add or change what this task requires.

## Requirements

### 1. `StorageConfig.enabled`
- Add `enabled: bool = True`. It is the only switch for storage.
- `db_path` only says where the database goes. `null` and missing both mean
  the platform cache folder, and `db_path` no longer means "no database" in
  any form.
- Change every check of `db_path is None` that meant "storage off" (found in
  the survey) to check `enabled`.
- `enabled=False` together with a `db_path` is a validation error.
- `ScrydexLocal` refuses to start when storage is disabled, since it can
  only read from the database. Raise the SDK's existing config error type
  if there is one.

### 2. Secrets
- For the three secrets, JSON `null` and a missing key mean the same thing:
  "not set here". Both fall through to `.env` and then the OS environment.
  A `null` must never override an environment value.

### 3. `$schema`
- `from_json` accepts and ignores a top-level `"$schema"` key.

### 4. `generate_json`
Add it to `ScrydexConfig` as an instance method:

```python
def generate_json(
    self,
    path: str | os.PathLike[str],
    *,
    overwrite: bool = False,
    schema: bool = True,
) -> None: ...
```

- It writes this config's values as JSON (`model_dump(mode="json")`), with
  `"$schema"` as the first key.
- The three secrets are always written as `null`, even when they are set.
- An optional sub-config that isn't set (e.g. `webhook`) is written as a
  single `null`, never as an object of `null` fields.
- `db_path` is written as it is: `null` when unset, never the resolved
  platform folder.
- If `path` exists and `overwrite` is `False`, it raises `FileExistsError`
  and writes nothing.
- With `schema=True`, it also writes `ScrydexConfig.model_json_schema()` next
  to the template as `<stem>.schema.json` (e.g. `scrydex.schema.json`), and
  the template's `$schema` points to it by relative path. The schema file
  follows the same `overwrite` rule.
- The output is UTF-8 JSON with 2-space indentation and a trailing newline.

### 5. Field descriptions
- Add `Field(description=...)` to every config field that lacks one, so the
  schema gives editors useful hover text. Keep each one to one short
  sentence about what the field controls.

## Conventions (must follow)
- Imports from another package use the absolute path, package level
  (`from scrydex.x import Y`). Inside a package, sibling modules use
  single-dot imports. Never use `..` parent imports.
- No leading underscores on modules, classes, functions, or module constants.
  Underscores are only for class internals used solely by that class.
- No new runtime dependencies. Only `pydantic` / `pydantic_core` and the
  standard library.
- Write NumPy-style docstrings on `generate_json` and on any new or changed
  public method.

## Tests
- **Round-trip:** for a default config and a fully populated one (webhook
  set, custom `db_path`, non-default sub-config values),
  `from_json(<generated file>)` equals the original in everything except the
  secrets.
- **Secrets:** they are never in the output, even when set. A `null` secret
  in the JSON still resolves from `.env` and from the environment.
- **Storage:**
  - Missing `db_path` and `db_path: null` both resolve to the platform cache
    folder.
  - `enabled: false` uses no database.
  - `enabled: false` with a `db_path` raises a validation error.
  - `ScrydexLocal` with storage disabled refuses to start.
- **Webhooks:** a config without a webhook block writes `"webhook": null`,
  and loading it back leaves webhooks unsupported.
- **Schema:** the generated template validates against the generated schema,
  `$schema` points to the schema file, and `from_json` ignores `$schema`.
- **Overwrite:** an existing file raises `FileExistsError` and is left
  unchanged. With `overwrite=True` it is replaced.
- Run the full test suite and fix any breakage caused by the `enabled`
  change.

## Out of scope — don't do these
- A CLI command (e.g. `python -m scrydex config init`).
- Reading non-secret values from the environment.
- Renaming or restructuring existing config fields.
- Migrating or rewriting users' existing JSON files.

## When done
Report:
- every place that checked `db_path is None`, and what it checks now
- the files changed
- an example generated template and the start of its schema file
- the test results
- anything that conflicts with the notes