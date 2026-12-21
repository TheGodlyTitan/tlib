# iCollect

A Discord bot that turns vintage Pokémon TCG collecting into a gacha-style
collection game. Players draw randomised cards, own individually-numbered
copies of them, and build a collection.

```bash
./.venv/Scripts/python.exe -m icollect      # run the bot
./.venv/Scripts/python.exe -m pytest        # 2,672 tests
```

## Stack

Python 3.14 · discord.py 2.7 · SQLAlchemy 2.0 async + aiosqlite · Pydantic v2 ·
Alembic

`python` is not on PATH in this environment, so call the venv interpreter
directly. There is no linter or type checker configured; `pyproject.toml`
declares `[project]` (name, dependencies, `requires-python`) and
`[build-system]` alongside its pytest settings.

Requires a `.env` with `ICOLLECT_DISCORD_TOKEN` and `ICOLLECT_DATABASE_URL`.

## Current Layout

Four strata, and they only import downward: `lib/` → Data → `api/` → `bot/`.
`api/core.py` is the seam between the last two.

```
/
├── icollect/      the one importable package       → python -m icollect
│   ├── lib/          enums, type aliases, the XP curve  → lib/README.md
│   ├── errors.py     the exception roots. Imports nothing
│   ├── logging/      handler setup and level overrides
│   ├── pydantic/     model helpers, reached from api/ and config/
│   ├── database/     models, repositories, migrations   → database/README.md
│   ├── content/      the card YAML source, and its sync → content/README.md
│   ├── cache/        read-only in-memory catalog        → cache/README.md
│   ├── pools/        weighted draw pools                → pools/README.md
│   ├── api/          thirteen services and `core.py`    → api/README.md
│   ├── config/       ICollectConfig.from_yaml
│   └── bot/          client, loader, cogs, embeds, UI   → bot/README.md
├── assets/        images the bot uploads
├── config/        every YAML config file
├── data/content/  hand-authored card YAML, game content rather than code
├── docs/          proposals, the handoff, game design notes, the TODO
└── tests/         one module per behaviour         → tests/README.md
```

## Startup

`icollect/__main__.py:startup()` is the whole boot order, and each stage's
output is the next one's input:

```
config → logging → migrations → Database → create_all → verify_schema
       → ContentManager.sync() → CacheBuilder.build() → PoolManager.build()
       → Runtime → BotClient
```

Nothing downstream reaches back. The cache is built from the database once and
is read-only thereafter; pools are built from the cache. The `Runtime` receives
config, database, cache and pools, and the client receives the `Runtime`. A
failure in any stage but the content sync aborts startup.

## Layers

| package | role |
| --- | --- |
| `icollect.lib` | enums, type aliases, the XP curve, short codes. Depends on nothing else in the project |
| `icollect.errors` | the `iCollectException` root and `ConfigError`. Imports nothing at all |
| `icollect.database` | the only place SQLAlchemy is imported |
| `icollect.content` | one-way sync of `data/content/**.yml` into the database. Writes the catalog; never read at runtime |
| `icollect.cache` | read-only denormalised catalog, built once at startup. Serves nearly all runtime catalog lookups |
| `icollect.pools` | weighted, filtered subsets of the cached catalog that draws roll against |
| `icollect.api` | the service layer. Twelve packages, each session-bound, none importing discord.py |
| `icollect.api.core` | owns config, database, cache, pools and the transaction, and hands out one provider per service |
| `icollect.bot` | discord.py client, extension loader, command syncer, the shared checks, embeds, icons and UI |
| `icollect.bot.cogs` | the features, one package per capability |

`tests/unit/test_strata.py` guards the direction, and
`tests/unit/test_api_is_client_free.py` guards the one that matters most: a
service that imported discord.py could only ever be used from a cog.

## Services

A service takes a session and nothing about Discord. Cogs reach one through an
`iCollectAPI` provider, which opens a fresh session, commits on clean exit and
rolls back on any exception:

```python
async with self._bot.api.draw() as service:
    result = await service.draw(player_id)
```

| package | version | role |
| --- | --- | --- |
| [`accounts`](icollect/api/accounts/README.md) | v1.0.0 | account lifecycle and the status cache |
| `analytics` | v1.0.0 | admin-panel figures, and the pool simulator |
| `catalog` | v1.0.0 | catalog reads over the cache |
| `collection` | v1.0.0 | what a player owns |
| `draw` | v2.0.0 | the draw itself: roller, rewards, rules, detector |
| [`economy`](icollect/api/economy/README.md) | v1.0.0 | currency movement and the write buffer |
| [`leveling`](icollect/api/leveling/README.md) | v2.0.0 | the XP curve, the unlock curve, progression |
| `moderation` | v1.0.0 | bans, deletions and balance adjustments |
| `payments` | v3.0.0 | player-to-player transfers |
| `profiles` | v1.0.0 | a player's standing in one read |
| `settings` | v2.0.0 | player settings and notification preferences |
| `wishlist` | v1.0.0 | cards a player wants |

`icollect.api.versions` reads each package's `__version__` into one summary
object. `icollect/api/README.md` is the layer's own guide.

`icollect/api/achievements/` is a thirteenth directory and not yet a package.
It holds a README and `comparison.py`, no `__init__.py`, and nothing imports
it; `config/game/achievements.yml` is likewise unread by `icollect.yml`.

## Cogs

A cog package is any immediate subpackage of a configured package exposing
`async def setup(bot)`. `ExtensionLoader` discovers them by walking packages;
`config/discord/bot.yml` controls exclusions and load order. A failed cog is
logged and skipped, not fatal.

| cog | version | what it does |
| --- | --- | --- |
| [`accounts`](icollect/bot/cogs/accounts/README.md) | v3.0 | `/start`, `/restore`, the deletion confirmation, and the retention sweep |
| [`catalog`](icollect/bot/cogs/catalog/README.md) | v2.0 | browse categories, series, expansions, sets and cards |
| [`binder`](icollect/bot/cogs/binder/README.md) | v1.0 | `/binder`: the cards you own, down to the copies held of each print |
| [`draw`](icollect/bot/cogs/draw/README.md) | v2.0 | the core card-pulling loop |
| [`admin`](icollect/bot/cogs/admin/README.md) | v2.0 | the `/admin` panel: analytics, cog switches, moderation, pipeline reruns, draw simulation |
| [`levels`](icollect/bot/cogs/levels/README.md) | v2.0 | `/level`: the XP bar, the unlock curve, and the level-up announcement |
| [`payments`](icollect/bot/cogs/payments/README.md) | v3.0 | `/pay` and the transaction history, bounded by a whitelist, a range and two spam windows |
| [`profile`](icollect/bot/cogs/profile/README.md) | v1.0 | `/me` and `/profile`: a player's standing, and the private profile hub |
| `settings` | v2.0 | `/settings`: one page per part of the game, behind a navigation select |
| `wishlist` | v1.0 | `/wishlist`: the prints a player is looking for |
| [`economy`](icollect/bot/cogs/economy/README.md) | v1.0 | the task that drains the buffered currency movements. No commands |

Each cog's README opens with the same schema block, so what it exports to the
rest of the bot is answerable without reading its source. `settings` and
`wishlist` have none yet.

Two cogs still import another cog. `draw` takes `LevelUpEmbed` from `levels`,
and eight of them take `resolve_error_embed` from `accounts`; the second is the
last cross-cog coupling worth removing, and `docs/handoff.md` says why a move
alone does not fix it. Everything else a cog shares now lives under `bot/`:
the account and unlock gates are `bot.checks`, the shared refusals are
`bot.embeds`, and the paging every browser uses is `bot.ui`.

Currency is the exception to that shape, and it is not a cog at all. Anything
that moves a balance records it through `icollect.api.economy`, and the
`economy` cog is only the task that drains its buffer.

The established shape is `commands.py` (the cog) plus `embeds/` and a
`config` module, with the session-bound logic in the matching `api/` package.
A role spelled as a module becomes a directory of the same name once a reader
would have to scroll past unrelated members to find one, which is why `draw`
has `config/` and `settings` has `config.py`.

## Config

`ICollectConfig.from_yaml(config/icollect.yml)` composes everything.
`icollect.yml` maps each domain to either one file or a nested map of files, by
shape, and `from_yaml` substitutes the parsed contents in place. Every domain
config stays a plain Pydantic model that knows nothing about files.

```
config/
├── icollect.yml   the composition root
├── game/          the rules every client honours, one file per feature
├── api/           the rules the service layer reads, one file per feature
├── discord/       how this client draws them, plus bot.yml
└── icons/         emoji registries
```

The `game:`, `api:` and `discord:` blocks each become their own domain, so a
cog reads its rules as `bot.app_config.game.levels` and its presentation as
`bot.app_config.discord.levels`. That split is what lets `BotConfig` stay
ignorant of every feature's own config class, and what would let a second
client draw the same rules differently. Draw is the far end of it: every rule
it has is the service layer's, in `config/api/draw.yml`, so `config/discord/`
holds its whole client half — the switch included.

A cog finds its own switch through `extension_name(type(self).__module__)`,
which indexes the segment after `cogs`, and the discovery walks both the
`game` and `discord` namespaces so the switch can sit on either half. A
section with no `enabled` field is always enabled: absence of a switch is not
a disabled switch.

Secrets come from env, never YAML: `ICOLLECT_DISCORD_TOKEN` → `bot.token`,
`ICOLLECT_DATABASE_URL` → `database.url`.

Cross-domain validation lives in `ICollectConfig`'s `@model_validator`: pool
ids referenced by `draw` must exist in `pools.yml`.

## Schema changes

`create_all` and Alembic are both in use, and the split matters:

- **`Database.create_all()`** builds tables from `Base.metadata`. It only ever
  *creates*. An existing table is never altered, so a column added to a model
  after the database was built never arrives.
- **Alembic** closes that gap. Migrations run **before** `create_all`, so on a
  fresh install every revision executes against an empty database. **Guard
  each step on the current schema**
  (`sa.inspect(op.get_bind()).has_table(...)`) or first launch dies.
- **`Database.verify_schema()`** runs after `create_all` and raises
  `SchemaDriftError` naming every missing table, missing column and wrong
  `ON DELETE` action at once.

Any model change needs a revision even though `create_all` makes it work on a
fresh database. That is exactly how the drift `verify_schema` now catches was
introduced. Always test a migration against a copy of `iCollect.db` first.

`icollect/database/README.md` has the SQLite-specific traps: batch rebuilds
dropping indexes, `ADD COLUMN` refusing non-constant defaults, foreign keys
being off inside migrations.

> `iCollect.db` sits inside a OneDrive-synced folder, which is a known hazard
> for SQLite. Sync can interfere with the file and its `-wal`/`-journal`
> sidecars while it is open. It was truncated to 0 bytes once during a session.

## The `vN` archive convention

A rewrite moves the old code to `.archive/` and the live package keeps the
plain name. `.archive/` is dead code kept for reference. **Do not add imports
to it**, and do not edit it.

`.archive/v1/` holds the whole project as it stood before the service-layer
rebuild, committed once as a baseline: `icollect/extensions/` with its feature
packages, the superseded `cache/`, `pools/` and `database/` versions, and the
`assets/`, `config/`, `data/` and `docs/` that went with them. Its own README
describes the earlier per-domain layout, which is what the tree under it uses.

## Testing

```bash
./.venv/Scripts/python.exe -m pytest                           # everything
./.venv/Scripts/python.exe -m pytest tests/unit/bot/cogs/draw   # one suite
./.venv/Scripts/python.exe -m pytest -k "pity"                 # one behaviour
```

**2,672 passing, 6 skipped, 0 failing.** `asyncio_mode = "auto"`, so
`async def` tests need no marker. `xfail_strict` is on: an xfail that starts
passing fails the run until its marker is removed. The six skips are
`contracts.py` deviations, each recording a known bug or a deliberate
difference, and `-ra` prints their reasons.

`tests/README.md` documents the factories, row makers and contract suites.
Read it before adding database tests.

The tree does not mirror `icollect/` yet. `tests/unit/api/` holds only
`accounts`, `economy` and `levels`; every other service is still tested from
`tests/unit/bot/cogs/<name>/`, where it lived before the rebuild moved it.

Most tests build the schema with `create_all` on in-memory SQLite, which by
construction can never catch model-vs-database drift.
`tests/unit/database/test_migrations.py` is the exception: it drives the real
Alembic environment against throwaway file databases, and its tests are
**synchronous** because `env.py` calls `asyncio.run`.

## Known issues

The SQLite-on-OneDrive hazard above is the standing one. `docs/handoff.md`
carries the rest, with the rebuild's open smells in its final sections.

`icollect/database/models/__init__.py` does not follow import standards.
`icollect/lib/enums/card/rarity.py` does not follow property v. method
standards.

## Licensing

iCollect is currently proprietary software under active development. The repository may be publicly visible for transparency and development purposes, but reuse, modification, and redistribution are not permitted without prior authorization.

An open-source release may be considered once the API is stable and ready for public use. Until then, all rights are reserved by DevTommy.
