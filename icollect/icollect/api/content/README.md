# Content

Both directions of the content pipeline, one subpackage each, the query value
a caller fills in to search them, and the service everything outside this
package goes through.

```
sync/      → hand-authored YAML under data/content/, validated and written
             into the database
catalog/   → those rows, read once into a denormalised snapshot and then
             read without querying
query.py   → CardQuery, a set of card filters as a user chose them
live.py    → the catalog this process serves, and the one call that
             replaces it
service.py → ContentService, the handle every caller reaches all of the
             above through
```

```python
async with bot.api.content() as content:
    report = await content.sync()

async with bot.api.content() as content:
    content.publish(await content.build())
```

Reads go the same way. `content.catalog` answers off whatever was published
last, so a caller that holds the service rather than the catalog keeps serving
the newest one.

`find_cards` and the four `require_*` lookups sit beside it, for the two reads
the presentation layer makes of the snapshot that `Catalog` alone cannot
answer: one page of a search with the total it was cut from, and an entity
resolved or a not-found saying whether the row is in the database.

## One direction, inside one package

`sync/` writes rows and reads nothing back. `catalog/` reads rows and writes
nothing. Neither half imports the other, so the pipeline still runs one way
even though both ends now live here: the database from `sync/`, the catalog
from the database, the pools from the catalog.

That is why a sync failure at startup is recoverable. Nothing downstream has
been built when it happens.

`query.py` sits beside both halves rather than in either. A `CardQuery` is a
value the caller fills in, and it imports neither direction, so a member that
is not itself a direction leaves the rule alone.

`service.py` is the one member that reaches both. It is a facade rather than a
third direction: it imports `sync/` and `catalog/`, neither of them imports it
or each other, and all it decides is which end a caller is asking for. The
write still cannot see the read. `live.py` holds the catalog the service hands
out and imports no half at all.

The admin operations panel can re-run a sync against a live bot, which is the
one time `sync/` runs outside boot. It re-runs the same one-way write, and a
catalog rebuild afterwards is what makes the result visible.

## Configuring

`config/api/content.yml`, loaded as `ContentConfig`, with one key per
direction. `sync` is required, because `SyncConfig.source` names the YAML tree
and has no default. `catalog` may be left out, because every one of its four
fields has one.

```yaml
sync:
  source: data/content
catalog:
  warn_above_mb: 10.0
```

A deployment that carries its own `config/` has to move both files here.
`ICollectConfig.from_yaml` raises `ConfigError` before the gateway connects if
it has not.

`SyncConfig` is frozen and set-backed, with `extra="forbid"` so a typo'd key is
reported at startup rather than silently ignored.

| `sync` field | effect |
| --- | --- |
| `source` | the data directory. Existence is *not* checked by the model: a config whose validity depends on the working directory is not a config, so the loader checks it and raises a typed error |
| `on_startup` | run a sync during boot |
| `dry_run` | roll everything back afterwards, validating the whole tree without writing |
| `failure_scopes` | scopes that stop the sync on first failure rather than skipping the entry |
| `excluded_series` | series to skip entirely, and everything beneath them |
| `log_scopes` | scopes that emit per-entity progress logs |
| `strict_empty` | treat an empty container as a failure rather than a warning |
| `max_failures` | abandon the sync after this many non-strict failures |

Omitted, `null` and empty are treated identically for every membership list.
No scope fails hard by default.

`CatalogConfig` carries `warn_above_mb`, `measure_size`, `check_integrity` and
`strict`. `ContentService` holds the whole `ContentConfig` and unpacks those
four into the builder's keywords, which is the only place they are unpacked.
Every builder setting past the session is keyword-only.

## Two error roots

`ContentError` is the pipeline's root, so a caller that wants any failure of
the sync or the build catches that one name. Both halves raise into it, and the
sync's branches are typed so nothing escapes as a bare `FileNotFoundError` or
`yaml.YAMLError` past the startup handler.

```
iCollectException
├── ContentError
│   ├── ContentConfigError
│   ├── ContentSourceError      the file itself
│   │   ├── SourceNotFoundError
│   │   ├── MalformedSourceError
│   │   ├── InvalidSourceShapeError
│   │   └── UnsafeSourcePathError
│   ├── EntityError             one entity inside a file
│   │   ├── EntityValidationError
│   │   ├── DuplicateEntityError
│   │   └── UndefinedCardRarityError
│   ├── ContentSyncError
│   └── CatalogBuildError
│       └── CatalogIntegrityError
└── ContentNotFoundError        a lookup that matched nothing
    ├── CategoryNotFoundError
    ├── SeriesNotFoundError
    ├── ExpansionNotFoundError
    └── CardNotFoundError
```

`ContentError` also inherits `ValueError`, so a subclass raised inside a
Pydantic validator is wrapped into a `ValidationError` rather than escaping the
validation machinery. The catalog errors inherit that by joining the tree.
Nothing catches `ValueError` around a build, so it costs nothing.

`ContentNotFoundError` is a sibling rather than a subclass, for two reasons. A
lookup that matched nothing is not a failure of the pipeline, and it has no
business inheriting the `ValueError` the paragraph above explains.
`ContentService.require_*` raises the four leaves and
`bot/embeds/resolver.py` matches the base, reading `label`, `entity_id` and
`in_database` off whichever leaf arrived.

Every `EntityError` is routed through one policy function, which is what makes
`failure_scopes` mean the same thing everywhere.

## The one upward import

`icollect/pools/` sits on the Data stratum and this package sits on the Service
stratum, so a pool module naming `Catalog`, `Card`, `Print`, `Set`, `Expansion`
or `Series` imports upward. That is the only exception to the downward-only
rule in the project, and it holds only while every site is an annotation. Three
modules name `api.content`, each under `TYPE_CHECKING` and nowhere else:

| module | names |
| --- | --- |
| `pools/manager.py` | `Catalog` |
| `pools/config/filter.py` | the five content models |
| `pools/rates/walker.py` | `Catalog` and the five content models |

Promoting any of them to a runtime import puts Data on top of Service, which is
the arrangement the strata exist to prevent. `pools/README.md` records the same
exception from the other side.

# sync/

## Source

Five levels, each a directory or a file under the level above:

```
data/content/
├── series.yml                → every series, in one file
└── 1 - Original/             → one directory per series
    ├── expansions.yml        → that series' expansions
    └── cards/
        └── 1_base_set.yml    → one file per set: the set, its cards, their prints
```

A set names its own file through `cards_file`, so the filename is data rather
than convention. A card's prints live inside the card that owns them, and a
set's cards inside the set. The nesting is the ownership, so an orphan is not
expressible in the source, only in the database, which is what the sync exists
to prevent.

## Syncing

`ContentSync.sync()` walks the tree and upserts every entity it finds,
returning a `SyncReport`.

Five scopes, in `ContentScope`: `SERIES`, `EXPANSION`, `SET`, `CARD`, `PRINT`.
They are the unit of almost every decision the sync makes: what to log, what to
fail on, what to attribute a failure to.

**Failures are attributed to the smallest entity responsible.** A card with an
undefined rarity costs you that card, not its whole set; a malformed set does
not fail its expansion and all its siblings. That is the difference between a
sync you can run against a half-authored catalog and one you cannot.

**Prefetched, not probed.** Existing rows are read in five queries before the
walk, and each card's prints in one. v1 probed per entity, which on a real
catalog is tens of thousands of round trips.

## Reporting

`SyncReport` carries per-scope `ScopeStats`, created, updated, skipped and
failed, plus every failure and every warning, each naming the file it came
from.

Warnings and failures are **always** logged. `log_scopes` gates only per-entity
progress chatter, because v1 gated the lot: a set with no cards could vanish
without a trace.

## Raw models

`sync/models/` holds the `Raw*` shapes, `RawSeries`, `RawExpansion`, `RawSet`,
`RawCard` and `RawPrint`: the parsed form of the YAML, before anything is
written. Separate from `database/models/` on purpose, because the source shape
is nested and the stored shape is normalised, and conflating them is how a
denormalised field goes stale.

Unknown YAML keys are **kept and reported** rather than dropped. That is how
`is_secret` went missing on 47 cards under v1.

# catalog/

A catalog is never mutated, but it is not permanent either. The admin
operations panel builds a new one and publishes it, so nothing may hold its own
reference: read it off a `ContentService` at the point of use. Pools are
rebuilt with it, because a pool resolves prints against the catalog it was
built from.

`docs/ideas/CACHE_V3.md` records architectural changes considered and
deliberately not made in v2, partial rebuild first among them.

## The division of labour

The database is normalised for storage: a card row holds a `set_id` and nothing
more, and reaching its series means three joins. This half is the opposite. It
denormalises for *access*. Everything is resolved once at build time so that at
read time nothing is.

## Two access routes

**By ID**, one flat map per level, O(1):

```python
catalog.card("base1-4")          catalog.set("base_set")
catalog.series_by_id("tcg_base") catalog.expansion("base1")
catalog.print("base1-4a")        catalog.category(SeriesCategory.OFFICIAL)
```

**By dimension**, indexes prepared at build time, also O(1):

```python
catalog.cards_by_rarity(CardRarity.TCG_RARE_HOLO)
catalog.cards_by_artist("Mitsuhiro Arita")
catalog.cards_by_pokedex(25)
catalog.cards_by_energy(CardEnergy.FIRE)      # dual-types appear under both
catalog.cards_by_subtype(CardSubtypes.EX)
catalog.prints_by_variant("1st Edition")
```

Anything narrower is reached through the **object graph**, not the catalog. The
catalog's job is to get you in; once you are in, you never come back out for a
lookup.

## The graph

Every cached object holds direct references up and down. No IDs to resolve, no
catalog round trip:

```python
print_.card.set.expansion.series.category    # all the way up
card.prints                                   # and down
card.primary_print
expansion.primary_set
series.cards                                  # pre-flattened at every level
category.prints
```

Descendants are flattened onto every container, so `series.cards` is a stored
tuple rather than a three-level walk. Ancestors are properties over the parent
reference, so there is exactly one source of truth for parentage. v1
denormalised `series_id`/`series_name` pairs onto each level, which is what let
its print model and its builder disagree.

## Read-only

Every model is `@dataclass(frozen=True, slots=True)`. Child collections are
tuples; `rarities` and the catalog's flat maps are `MappingProxyType`. Nothing
in the catalog can be mutated after the build returns.

`slots=True` also means no per-instance `__dict__`, which matters at catalog
scale. It is affordable precisely because everything derived is computed at
build time rather than lazily cached per instance.

## Stats vs. lists

Counts are precomputed per container; filtered lists are produced on demand.

```python
set_.card_stats.rare          # an int, computed at build
set_.rare_cards               # a tuple, scanned now
set_.print_stats.chase
```

Counts are what callers overwhelmingly want and they are just integers. Lists
are bigger and wanted less often, so scanning a container's own tuple, a few
hundred cards for a set, is the right trade. Genuinely catalog-wide questions
go through the catalog's indexes instead.

`CardCollection` states all of this once for all four container levels. v1
wrote it out four times.

## Search

Every searchable level has a prepared index. Names are folded once at build
time, lowercased and accent-stripped, and results are ranked exact, then
prefix, then substring:

```python
catalog.search_cards("charizard")     # exact match first
catalog.search_series("oríginal")     # accents ignored
catalog.search_expansions("base", limit=10)
```

## Build-time validation

The catalog is trusted for the whole process lifetime, so a broken graph fails
at startup rather than surfacing as an `AttributeError` in a command handler.
Every problem is collected in one pass:

- a print referencing an unknown card
- a card referencing an unknown set, or with no prints at all
- a card whose prints are all variants, so no primary
- a set holding cards at rarities it configures no chance for
- an expansion made entirely of subsets, so no primary set

`CatalogConfig(strict=False)` logs them and returns the catalog anyway, which
is useful while a catalog is still being authored. `check_integrity=False`
skips the checks.

## Queries

Six, total: one `get_all()` per level, plus the set rarities. v1 walked the
hierarchy issuing a query per node, which is roughly 20k round trips on a real
catalog. That count is the reason a full rebuild is affordable enough that
partial rebuilds stay in `docs/ideas/CACHE_V3.md`.

# Testing

`tests/api/content/` holds 170 tests. 87 cover the catalog under `catalog/`
and 7 cover the sync under `sync/`; the five modules beside them cover the
query value, the service and its lookups.

| test | pins |
| --- | --- |
| `catalog/test_graph.py` | that every object rejects mutation, children are tuples, and ancestry resolves at every level |
| `catalog/test_integrity.py` | each validation failure individually, that all of them are reported in one pass, and that `strict=False` still returns a catalog |
| `catalog/test_queries.py` | every dimension index, including a dual-energy card appearing under both types, and that an unknown key returns empty rather than raising |
| `sync/test_sync.py` | the walk, the attribution and the report, against a catalog written into `tmp_path` |
| `test_query.py` | what `CardQuery` renders, and what it refuses to drop |
| `test_service.py` | what the service publishes, and what it hands the builder and the sync |
| `test_lookup_errors.py` | where each not-found error sits in the tree, and what it carries to the embed |
| `test_find.py` | the page, the total and the filter translation, against a catalog the real builder assembled |
| `test_require.py` | each resolve-or-raise lookup, with a stale row and without one |

The immutability tests are the load-bearing ones. Everything else in `catalog/`
depends on a built catalog being safe to share for the whole of its life, and
that guarantee is only as good as the dataclass flags asserting it.
