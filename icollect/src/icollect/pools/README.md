# Pools

Draw pools: every system-defined, filtered and weighted subset of the catalog
that a draw can roll against.

```python
manager = PoolManager.build(catalog, config.pools)
print_id, odds = manager.get_pool("drawpool").roll()
```

Built at startup, one `PrintPool` per `PoolDefinition` in `config/pools.yml`.
Reads `api/content/` and nothing else; nothing here touches the database.

## The one upward import

`api/content/` is on the Service stratum and this package is on Data, so
naming a content model here imports upward. That is the only exception to the
project's downward-only rule, and it holds only while every site stays an
annotation: `manager.py`, `config/filter.py` and `rates/walker.py` each name
`api.content` under `TYPE_CHECKING` and nowhere else. Promoting one of them to
a runtime import puts Data on top of Service. If this package ever needs a
content object at runtime, move `pools/` under `api/` instead.

## `rebuild` keeps the old catalog; `build` takes a new one

A manager holds the `Catalog` it was built from, and `rebuild(pool_id)`
re-runs the definitions against that same store. It is the right call after a
config edit and the wrong one after a catalog rebuild, because the store the
manager remembers is then the replaced one.

The admin operations panel always goes back through `PoolManager.build` for
exactly that reason. A manager left holding a stale catalog resolves prints the
live catalog no longer has, and `DrawRoller` raises
`DrawPoolInconsistencyError` when it does.

## Pipeline

One direction. Nothing downstream reaches back.

```
PoolDefinition ──► RateWalker ──► WalkResult ──┬──► PoolBuilder ──► PrintPool
   (filters)        (one walk)    (rates)      └──► PoolReporter ──► tables
```

| module | role |
| --- | --- |
| `config/` | the loaded YAML — definitions and filters |
| `rates/` | one walk of the catalog, and the rate breakdown it yields |
| `reports/` | the plain-text sets/prints tables derived from a walk |
| `pool.py` | the rollable end product |
| `builder.py` / `manager.py` | assembly, and the only public entry point |

A walk produces rates; the builder turns rates into a pool; the reporter turns
the *same* rates into tables. Building no longer reports, so the reporter's
branch runs only when an admin asks for a report — one extra walk, on demand.

## Deriving Odds

Two stages, compounded. A print's final odds are the product of every weight
above it:

```
series.weight → expansion.weight → set.weight → rarity chance → card.weight → print.chance
```

`RateWalker` does that once per pool, level by level, pruning whole subtrees a
filter excludes rather than walking them and discarding. `PrintPool` holds
only the final result — nothing about rolling needs to know how a print's odds
were derived, only what they are.

### Zero Odds

A print with zero odds is **held but not drawable**. `prune_zeros` controls
whether it is listed at all — visibility, never behaviour.

The roll table admits only positive weights, so `is_empty` means "nothing can
be rolled" rather than "nothing is listed". v1 conflated the two: a pool whose
every print had zero odds reported itself non-empty, passed the build-time
empty check, satisfied `DrawService`'s fallback test, and then raised
`ValueError: Total of weights must be greater than zero` from inside
`random.choices` on the first draw.

Two distinct routes to zero, and both have to be handled: the print's own
`chance` is zero, or its card carries no `weight`.

## Filtering

A `PoolFilter` is a set of optional fields. **Fields AND together; values
within a field OR together.**

```yaml
include:
  rarities: [tcg_rare, pkt_rare]     # rare OR pkt_rare
  series_ids: [tcg_base]             # AND in this series
exclude:
  flags: [promo]                     # never a promo print
```

`include` absent starts from the whole catalog; `include` present starts from
nothing and only matches get in. `exclude` is always active and subtracts from
whatever `include` produced.

Filterable: `series_ids`, `expansion_ids`, `set_ids`, `card_ids`, `print_ids`,
`is_secret`, `rarities`, `artists`, `pokedex`, `supertypes`, `subtypes`,
`energies`, `variants`, `flags`.

A definition whose `include` block populates no fields is rejected at load —
an empty include would silently admit everything, which is the opposite of
what writing one means.

## Rolling

The roll table — drawable ids and their running cumulative weights — is built
**once, at construction**, and a roll is a single `bisect` into it.

That matters because this is the hottest path in the application: once per
draw, up to `recency.max_attempts` times when a recency window rejects a
repeat. v1 rebuilt two full lists from the odds mapping on *every* `roll()`,
which on a catalog-wide pool is two lists of tens of thousands of entries
built and thrown away per roll.

`roll(rng)` takes an optional `Random`, so a test or a simulation can
reproduce a sequence. v1 reached for the module directly, so neither was
possible without patching it.

## Error Handling

```
PoolError
├── PoolConfigError
│   ├── DuplicatePoolIDError
│   ├── EmptyPoolFilterError
│   └── PoolFilterOverlapError
├── EmptyPoolError            nothing rollable
└── UnknownPoolError          no such pool id
```

`EmptyPoolError` names the pool. v1 raised whatever `random.choices` happened
to raise — `IndexError` for an empty pool, `ValueError` for an all-zero one —
neither of which named the pool or was catchable as a pool error.

## Configuring

`config/pools.yml`.

| field | effect |
| --- | --- |
| `prune_zeros` | drop zero-odds prints from the built pool. True in production to save memory; False keeps everything visible for calibration. |
| `strict_validation` | a pool with nothing rollable raises at build time rather than warning |
| `warn_odds_deviation` | warn when a pool's odds sum strays further than this from 1.0 |
| `definitions` | the pools themselves |

Pool ids referenced elsewhere are validated against this file by
`ICollectConfig`'s cross-domain validator, so `draw.pool_id` naming a pool
that does not exist fails at startup rather than on the first draw.

## Reporting

`PoolReporter` renders a walk as plain-text sets and prints tables — the
audit trail for "why did this card come up". On demand only, via
`PoolManager.generate_report(pool_id)`, which returns the two tables as text.

Nothing here writes to disk. v2 wrote both files under
`output/pools/<pool_id>/` during startup, which spent a second walk per
reporting pool on every boot to produce files only someone with shell access
to the host could read. The one consumer is the admin panel's Operations page,
which attaches the tables and sends them to the admin who asked.

## Testing

`tests/pools/` holds 216 tests over a real `Catalog` built from a small
catalog whose weights are chosen so **every odds figure is an exact fraction**
checkable by hand, and the unfiltered pool totals exactly 1.0. The derivation
is written out as a table in the conftest; `ODDS` and `SET_ODDS` are imported
by the tests rather than restated in them.

Two of the eight prints are deliberately undrawable, one by each route to zero.

`test_walker.py` ends with a property rather than an example:
`test_pruning_admits_exactly_what_matching_admits` runs every filter shape
twice — once through the walker, which decides eligibility level by level on
the way down and skips whole subtrees, and once through `PoolFilter.matches`
over every print in the catalog. A subtree wrongly skipped is the one way the
pruning could be wrong while every other test still passed.
