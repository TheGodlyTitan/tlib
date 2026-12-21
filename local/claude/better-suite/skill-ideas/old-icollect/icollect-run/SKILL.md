---
name: icollect-run
description: > 
  Build, run and drive the iCollect Discord bot — boot 
  the real startup pipeline (content sync, catalog, pools) 
  against a throwaway database, then run real account/draw 
  commands through it, without connecting to Discord or 
  touching the production database. Use to run, start, smoke-test, 
  or verify the bot works after a code change; to screenshot is 
  not applicable (no GUI) — use this instead to prove a change 
  works end-to-end.
---

Paths below are relative to the repo root, not to this skill directory,
unless stated otherwise.

iCollect is a Discord bot (discord.py 2.7, SQLAlchemy async, Pydantic v2) with
**no other user-facing surface** — there is nothing to click or curl. Driving
it live would mean connecting `bot/client.py:BotClient` to the real Discord
gateway with the token in `.env`, which makes the bot visibly online in
whatever real server(s) it's in and syncs live slash commands — **do not do
that from this skill.** Drive it instead through the flow tier,
`tests/flows/`, which runs the *actual* startup pipeline and the *actual*
command/service code against a scratch SQLite file in `tmp_path`, using the
Discord doubles the test suite already carries in
`tests/bot/cogs/accounts/conftest.py`.

This used to be a standalone `driver.py` in this directory. It printed and
asserted nothing, `.gitignore` kept it off every other machine, and three of
its four steps had rotted against production signatures without anyone
finding out. It is now 28 tests that fail the suite when a boot, an account
lifecycle or a draw breaks.

## Prerequisites

Nothing to install — the venv at `.venv/` already has everything
(`discord.py`, SQLAlchemy, aiosqlite, Pydantic, PyYAML). `python` is not on
PATH in this environment; always call `./.venv/Scripts/python.exe` directly.

## Build

Nothing to build — it's a pure-Python project, no bundling step.

## Run (agent path)

```bash
./.venv/Scripts/python.exe -m pytest -q tests/flows/
```

About 30 seconds, nearly all of it the one content sync every test shares.
Add `-s` to see the sync's own log lines, or `-k` to pick a subject:

| Target | What it drives |
|---|---|
| `tests/flows/test_boot.py` | The real pipeline: `Database.create_all()` + `verify_schema()`, `ContentSync.sync()` over `data/content/**.yml`, `CatalogBuilder.build()`, `PoolManager.build()` — the sequence `__main__.py:startup()` runs, minus Alembic and the bot itself. Then the catalog and pools it produced |
| `tests/flows/test_accounts.py` | `/start`, the Delete Account button and its modal, `/restore`, through the real `AccountCommands` the extension's own `setup()` registered |
| `tests/flows/test_draw.py` | Three real seeded `DrawService.draw()` calls, the `DrawFlushJob` that writes their log rows, and `/level` through the real `LevelingCommands` |

Every run is offline and throwaway: the sync writes one SQLite file under
pytest's session temp directory, each test copies it into its own
`tmp_path`, and `iCollect.db` is never opened.

### Driving a different extension or command

`tests/flows/conftest.py` is where to start. The `env` fixture hands you a
real `Database` over your own copy of the synced catalog, plus the real
`iCollectAPI` carrying the booted `Catalog` and `PoolManager` — reuse it
rather than booting your own. To exercise another cog, copy
`test_accounts.py`:

1. `load(<cog package>, bot)` registers it through its own `setup(bot)`, so
   the cog is wired the way `ExtensionLoader` wires it rather than the way a
   test guessed.
2. `run(Cog.command, cog, interaction)` calls the command body directly,
   which bypasses `@app_commands.checks` and `@defer` — the checks have
   their own suite in `tests/bot/cogs/`.
3. Read the reply off `interaction.followup.sent` if the command deferred
   and sent through the followup, or `interaction.response.sent` if it
   answered directly through `respond`. `/start` is the first;
   `/level` is the second.

`DrawCommands` itself is *not* driven here — it needs a real `IconRegistry`
(loads real icon YAML and assets) plus `DrawView.get_file()`, which
generates an image. The flow drives `DrawService` instead, which is where
the roll, the pity, the rewards and the six writes live; the cog above it is
presentation. If a future task needs that cog layer, build a real
`IconRegistry` (`bot/icons/`, `IconRegistry(bot).load()`) rather than faking
it — faking image generation isn't worth it.

## Run (human path)

There isn't a meaningfully different one — running
`./.venv/Scripts/python.exe -m icollect` *is* the human path, and it does
the thing this skill deliberately avoids: connects to Discord with the real
token in `.env` and makes the bot come online. Only do this yourself,
deliberately, outside an agent session.

## Test

```bash
./.venv/Scripts/python.exe -m pytest -q          # 4127 passed, 10 skipped, ~300s
./.venv/Scripts/python.exe -m pytest -q -m unit  # the fast tier, no database
```

Confirmed passing as of 2026-11-04. `tests/flows/` is part of that run, so
the full suite is also the end-to-end check — there is no second thing to
run any more.

## Gotchas

- **The content tree syncs clean** — 0 failures, 0 warnings, as of
  2026-11-04, and `test_the_boot_syncs_the_shipped_catalog_without_a_failure`
  is now what keeps it that way. The flow deliberately does *not* call
  `SyncReport.raise_for_failures()`, because production startup
  (`__main__.py:_sync_content`) doesn't either; it logs and continues. The
  assertion lives in the test rather than in the pipeline, so the test can
  be stricter than the app without the app changing.
- **A draw's log row is buffered, not written.** `DrawService.draw()`
  appends to a `DrawBuffer` and `DrawFlushJob` drains it on an interval, so
  `draw_history` is empty until something flushes. `Env.flush_draws()` runs
  the real job once. The buffer `draw_buffer()` shares is a process
  singleton whose only reset lives in the draw cog's conftest, which is why
  `Env` carries a buffer of its own.
- **`series_list`, `card_list`, `print_list` on `Catalog` are
  properties, not methods**. Write `catalog.card_list`, not
  `catalog.card_list()`. Easy to get wrong since most of the codebase's
  other collections are called.
- **`Print` has no `rarity` field** — rarity lives on `Card`
  (`result.card.rarity`, not `result.print.rarity`). `DrawResult.print` and
  `.card` are both one-hop properties (see `api/draw/types/result.py`) and
  it's easy to reach for the wrong one.
- **Deletion is a button and a modal**, not a command. `cog.open_delete`
  answers the click with `DeleteAccountModal`, which the flow submits by
  writing `DELETE` into `modal.confirm.component._value` and calling
  `modal.on_submit`. Anything else in that field deletes nothing
  (`DeletionCancelledEmbed`), and `/restore` on an account that was never
  deleted raises `AlreadyRegisteredError`. The result arrives through
  `response.edit_message`, so it lands in `interaction.response.edits`.
- **`AccountCommands` takes the whole `AccountsAPIConfig`** as its third
  argument, not one section of it. The old driver passed
  `accounts_api_config.auto_purge` and died in the constructor. Let the
  extension's `setup()` do the wiring instead, which is what `load()` is
  for.
- **`SyncConfig.source` must be an absolute path.**
  `config/api/content.yml` ships `sync.source: data/content`, relative to
  whatever the process's CWD happens to be. The `shipped` fixture overrides
  it to an absolute path before validating, which it reaches as
  `config.api.content.sync`.
- **`compose_yaml` reads two environment variables**,
  `ICOLLECT_DISCORD_TOKEN` and `ICOLLECT_DATABASE_URL`, because each embeds
  a secret. The `shipped` fixture sets both through a `MonkeyPatch`
  context — as much to displace the URL in `.env`, which names the live
  database file, as to satisfy the lookup.
- **Set `PYTHONIOENCODING=utf-8`** if you run with `-s`. The content-sync
  log lines carry em dashes (`—`), and this box's default stdout encoding
  is cp1252, which raises `UnicodeEncodeError` on them.
