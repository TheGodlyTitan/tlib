# Database

The persistence layer. Owns the async engine, the SQLAlchemy models, the
repositories that read and write them, and the Alembic migrations that
shape the schema.

```python
from icollect.database import Database

database = Database(config.database)
await database.start()

async with database.get_session() as session:
    card = await CardRepository(session).get("base1-4", load=["prints", "set"])
```

Nothing above this package touches SQLAlchemy directly. Services take an
`AsyncSession` and build repositories over it; most catalog lookups at
runtime are served by `cache/` rather than from here at all.

## Layout

```
database/
├── engine.py        Database — engine + sessionmaker as one unit
├── schema.py        compare_schema — models vs. the live schema
├── config.py        DatabaseConfig (config/database.yml + ICOLLECT_DATABASE_URL)
├── errors.py        the exception hierarchy
├── types.py         session/engine aliases and the load= literals
├── models/          the mapped classes
│   ├── declarative.py   Base
│   ├── mixins/          TimestampMixin, SoftDeleteMixin
│   ├── columns/         TypeDecorators for enum columns
│   └── history/         append-only event logs
├── repositories/
│   ├── repository.py    the base tiers
│   ├── content/         catalog + copies
│   ├── players/         player, balances, levels, pity, bans
│   └── history/         the event logs
└── migrations/      Alembic env, run_migrations(), versions/
```

## Startup

`Database` is the whole connection story in one object. Construct it with
config, then `start()` builds the engine, proves the database is
reachable with a `SELECT 1`, and prepares the session factory — so a
malformed URL, a missing driver or an unreachable host fails at startup
with `InvalidDatabaseURL`, `MissingDatabaseDriver` or
`DatabaseConnectionError`, rather than at the first query inside a
command handler.

`start()` also registers a `connect` listener that issues
`PRAGMA foreign_keys=ON`. SQLite ignores foreign keys per *connection*
unless told otherwise, and the pool opens new connections for the life of
the process — so the pragma belongs on the event, not on a one-off
statement after connecting.

`get_session()` exists so callers never name the sessionmaker:

```python
async with database.get_session() as session:
    ...
```

`url` comes from `ICOLLECT_DATABASE_URL` in `.env` because it carries credentials;
everything structural (`pool_size`, `echo`, `auto_migrate`) lives in
`config/database.yml`.

## Models

`Base` is bare — no shared columns, no naming convention. What is shared
comes from mixins, so a model opts into exactly what it needs:

- `TimestampMixin` — `created_at` set once on insert, `updated_at`
  refreshed on every update, both `server_default=now()`.
- `SoftDeleteMixin` — a nullable `deleted_at` plus an `is_deleted`
  property. `None` means active.

Enum columns go through the `TypeDecorator`s in `models/columns/`:
`StringEnum` for `StrEnum`, `IntegerEnum` and `FloatEnum` for the scalar
enums, and `FlagEnum` for `IntFlag` bitmasks stored as `BigInteger`. They
exist to make a bad round trip loud: an unexpected Python type raises
`DatabaseEncodeError` on write, and a value the enum does not recognise
raises `DatabaseDecodeError` on read — the signal for a missing migration
or hand-edited data, rather than something to pass through silently as a
string. `FlagEnum` treats `None` as the zero flag rather than NULL, so a
bitmask column is never in two states for "nothing set".

### The catalog

Five levels, each owning the next, top to bottom:

```
SeriesRow → ExpansionRow → SetRow → CardRow → PrintRow → CardCopy
 series     expansions      sets    cards     prints      copies
```

`CardRow` holds the identity and metadata shared across every print of a
card; `PrintRow` holds what differs per variant. A card's *primary*
print is the one whose `id` equals its `card_id` exactly — because `id`
is the primary key, a card structurally cannot have two.
`PokedexNumber` hangs off a card (several rows for TAG TEAM cards) and
`SetRarity` off a set, carrying that set's per-rarity draw chance.

Everything down to `PrintRow` is written once by the content sync from
YAML and never updated at runtime. The relationships up and down the
catalog are `viewonly=True` deliberately: rows are written through
repositories and the sync pipeline, never by ORM cascade.

### Player state

`Player` owns `CardCopy` rows plus a one-to-one `PlayerLevel` and
`PlayerPity`, and one `PlayerBalance` per currency they actually hold.
`PlayerRepository.register` writes the level and pity rows during
onboarding; balance rows arrive on the first write that needs one. Several
models are shaped by what has to survive a deletion:

- `BannedPlayer` has no foreign key to `Player` at all, so a player's
  data can be purged entirely while the ban record stands. Re-registering
  under the same Discord ID does not circumvent it.
- `PlayerLevel` stores `total_xp` only. Level is derived from it, so the
  two cannot drift apart.
- `PrintSequence` is a per-print counter that only ever goes up, so no
  two copies of a print ever share a sequence number, even after one is
  deleted.

### History

`models/history/` holds the append-only event logs, kept apart from the
rest because they answer to a different set of rules. `HistoryLog` states
them once: an autoincrementing surrogate key so insertion order is
recoverable, no `ForeignKey` and no `relationship` on any column, and
neither timestamp mixin — there is no `updated_at` for a row that is never
updated, and no `deleted_at` for one that is never deleted.

The no-foreign-keys rule is the load-bearing one. A draw happened whether
or not the copy it produced still exists or the player who made it still
has an account, so `DrawHistory` holds plain IDs: the log cannot be
removed by cascade, cannot block deleting a player, and cannot be joined
to a row that may be gone. Each log names its own timestamp after its
event, `drawn_at` and `paid_at`, rather than sharing a generic one.

`PaymentHistory` is the second log, one row per movement of currency into
or out of a balance. `PaymentType` names why it moved and the sign of
`amount` carries the direction, so a transfer is two rows typed
`TRANSFER` rather than one row plus a convention about which column is
the payer. It also records the resulting `balance`, because the log
begins the day the table was created and replaying it forwards would
only reproduce a balance for an account that had none before then.

Every write that moves a balance records its own row, the way
`DrawService` already records its draw: `draw` pays, `accounts` grants a
starting balance, and the admin panel adjusts one. The repository
deliberately does not do it for them, because `type` and `reference` are
facts only the calling service holds.

## Repositories

Six tiers in `repositories/repository.py`, composed rather than stacked,
plus one local to `players/`:

| tier | adds |
| --- | --- |
| `Repository[Model]` | the query primitives — `_select`, `_fetch_one`, `_fetch_all`, `_fetch_where`, `_count`, plus `_eq` / `_is` / `_overlaps` for optional filters and `_paginated` for windowing |
| `CrudRepository[Model, Key]` | `create`, `get`, `get_all`, `update`, `delete`, `count` |
| `SoftDeleteRepository` | `soft_delete`, `restore`, `get_deleted`, `get_all_deleted`, `count_deleted` |
| `SearchableRepository` | `search` over declared text columns |
| `OwnedRowsRepository` | child rows with no independent existence — `_add_owned`, `_replace_owned`, `get_owned`, and a `_before_delete` that sweeps them up |
| `AppendOnlyRepository` | write-once logs: `create`, `get`, `get_all`, `get_latest`, `count`, and deliberately no update or delete |
| `PlayerStateRepository` | `players/repository.py` — per-player state keyed on `player_id` rather than an `id`: `_upsert`, `_fetch_fresh`, `_get_for`, `exists`, `count_for`, `clear` |

A concrete repository declares what it maps and inherits the lifecycle,
adding only its own filters:

```python
class SeriesRepository(
    SoftDeleteRepository[SeriesRow, "SeriesID"],
    SearchableRepository[SeriesRow],
):
    MODEL         = SeriesRow
    ENTITY        = "series"           # appears in error messages
    RESTRICTED_BY = "expansions"       # what blocks a hard delete
    ORDER_BY      = ("release_date",)  # default order of multi-row reads
    SEARCH_FIELDS = ("name", "id")
    RELATIONS     = {"expansions": lambda: selectinload(SeriesRow.expansions)}
```

Searchability and soft deletion are siblings, not parent and child, so a
model can have either, both or neither. `PrintRepository` soft-deletes
without pretending to be searchable — a print has no name of its own,
only a variant label shared across thousands of rows.

`ORDER_BY` and `SEARCH_FIELDS` name columns as strings, which would
otherwise fail with an `AttributeError` on first call — in production,
not at startup. `__init_subclass__` validates them against the model at
import time instead.

### Visibility is one seam

Every primitive runs through `_scope()`, and that is the only place a
standing restriction is stated:

```python
def _scope(self):
    return (*super()._scope(), self.MODEL.deleted_at.is_(None))
```

That single override is what keeps every inherited read, every filter a
subclass adds, and every count from seeing deleted rows — counts being
where hand-written repositories tend to drift. There is no second helper
to remember, which is the point: forgetting it is not expressible.
Deleted rows are reachable only through the `*_deleted` methods, which
step outside the scope deliberately.

Per-call filters stay per-call. `CardRepository` takes a tri-state
`secret` argument (`True`, `False`, `None` for both) rather than scoping
it, because a secret card is not hidden — just distinguished.

### Eager loading

`load=` takes relation names resolved through `RELATIONS`. A name not
declared there raises `KeyError` rather than quietly loading nothing, and
`types.py` narrows the accepted names per repository (`CardRelation`,
`SetRelation`, …) so a typo is a type error too:

```python
await cards.get_by_set("base_set", load=["prints", "pokedex"])
```

### Deleting

Two kinds, and the distinction is enforced by the database:

**Soft delete** stamps `deleted_at` and is idempotent. It is the normal
path for anything carrying ownership history — players are never
hard-deleted at all.

**Hard delete** is a bulk `DELETE`, which bypasses ORM cascades. Two
things follow. First, when a RESTRICT foreign key refuses the delete, the
`IntegrityError` becomes
`DeleteRestrictedError(entity, id, referenced_by)` — a readable "cannot
delete card `base1-4`, prints still reference it". Second, rows a model
owns but the database will not cascade have to be cleared in
`_before_delete`, which runs inside a `SAVEPOINT` alongside the delete
itself. If the parent then turns out to be restricted, the children come
back: a *refused* delete must not still have destroyed data, and rolling
back to the savepoint leaves the caller's own transaction untouched.

### Owned rows

Rows with no existence apart from their parent are never addressed on
their own. `create` and `update` take them alongside the parent's own
columns, and a hard delete takes them with it:

```python
await cards.create(id="base1-4", name="Charizard", pokedex=[6], ...)
await cards.update("base1-4", pokedex=[6])   # replaces; [] clears; None leaves alone
await sets.create(id="base_set", rarities={CardRarity.TCG_RARE: 5.0}, ...)
```

A card's Pokédex numbers and a set's rarity chances are the same pattern
twice, so the mechanics live in `OwnedRowsRepository`: a subclass declares
`CHILD` and `CHILD_KEY`, implements `_child_rows` to turn its own payload
shape into rows, and inherits the add / replace / clear / sweep-on-delete
machinery. It keeps its own `create` and `update` signatures, because the
keyword belongs to the domain — `pokedex=`, `rarities=` — and calling it
`children=` everywhere would be worse for every caller.

### Scoped reads and paging

A card knows only its set, but users think in expansions and series. The
levels between are resolved by subquery rather than by the caller
gathering IDs first:

```python
await cards.get_by_expansion("base1", limit=25, offset=50)
await cards.count_by_series("tcg_base")
```

`find` takes any combination of those dimensions plus name, artist,
rarity, supertype, energy, subtypes, Pokédex number and secrecy, and
`count_matching` runs the identical clauses so a paged read can report a
total it agrees with. A subquery rather than a join throughout, because
every read here spreads its clauses into the shared primitives and a join
would need `distinct=True` threaded through each of them to stay correct.

Paging is `limit` / `offset` on the shared `_fetch_where`, which applies
them after `ORDER BY` — a window over an unordered select can repeat a row
on one page and skip it on the next. That is also why `CardRepository`
declares `ORDER_BY = ("id",)`.

### Issuing copies

`CardCopy` is the one content row written at runtime, and creating one is
more than an insert — it claims the print's next global sequence number
and a tag unique within its owner's collection. `issue` is the sanctioned
path; the inherited `create` remains a raw insert for tests and admin
tooling that supply every column themselves:

```python
copy = await copies.issue(
    player_id = player.id,
    print_id  = "base1-4",
    card_id   = "base1-4",
    source    = CopySource.DRAWN,
)
```

Tags are checked against every row the player owns, soft-deleted ones
included — `uq_copy_player_tag` is a plain UNIQUE constraint and does not
care that a row is deleted, so a check scoped to active copies alone
would hand back a tag the insert then rejects.

Sequence claims use `SELECT ... FOR UPDATE`, which is a no-op on SQLite;
the very first claim for a print is still a race two transactions could
both lose to a primary-key conflict. Acceptable while copies are issued
one draw at a time — the fix, if that changes, is a dialect upsert.

### Player repositories

`PlayerRepository` is the only one in `repositories/players/` on the
shared `SoftDeleteRepository` tier, because a player row is the only one
there keyed on an `id` of its own. `register` composes the player unit —
the row, its `PlayerLevel` and its `PlayerPity` — the way
`CopyRepository.issue` does for a copy; the inherited `create` remains a
raw insert.

The other four hang off `player_id` and share a seventh tier,
`PlayerStateRepository`, local to the package. `CrudRepository` is not
available to them: every method there resolves `MODEL.id`, which
`PlayerBalance` (keyed `(player_id, currency)`), `PlayerLevel`,
`PlayerPity` and `BannedPlayer` do not have — a tier that would fail with
`AttributeError` on first call rather than at import.

**Rows are created on demand.** There are nine currencies and a new
player has a real balance in one or two, so onboarding no longer writes
nine rows of which seven stay at zero for the account's life. Every write
in this tier is an upsert, with the conflict target read off the model's
own primary key. The rule that buys is one the reads have to keep: a
missing row and the zero value are the same statement, so `get_balance`
on a currency never held is `0` and `get_pity` on a player with no
counter is `0`. Lazy is still bounded — every table but `banned_players`
has a foreign key to `players`, so a row is created on demand only for a
demand a real account made.

**Upserts return columns, never rows.** `RETURNING <entity>` on an upsert
hands back whatever the session's identity map already holds for that key,
*not* what the statement just wrote — so a second `add_xp` in one session
returns the first call's total. A plain re-read has the same problem for
the same reason. So `_upsert` returns scalar columns, which bypass the
identity map, and any method owing its caller a mapped row goes through
`_fetch_fresh`, which re-reads with `populate_existing` and overwrites the
cached instance in place.

Debits are guarded rather than clamped. `ck_player_balance_non_negative`
makes an overdraft an `IntegrityError`, which is the right guarantee and
the wrong error to surface from a purchase — so `deduct_balance` carries
its own `balance >= amount` clause and reports a refusal by returning
`None`. A debit against a missing row and one beyond the funds are both
refusals, and neither is an exception the caller has to catch.

`BanRepository` is the deliberate odd one out: no foreign key, so a ban
outlives the account it was issued against and can precede one entirely.
That is what stops a purge from laundering a ban, and it is why `ban`
upserts — an admin correcting a reason should not have to unban first.

```python
await players.register(player_id)                      # + level + pity, no balances
await balances.add_balance(player_id, Currency.COIN, 100)   # creates the row
await balances.deduct_balance(player_id, Currency.COIN, 500)  # -> None, refused
await levels.add_xp(player_id, 250)                    # -> the new total
await bans.ban(player_id, reason="cheating", banned_by=admin_id)
```

### History repositories

`repositories/history/` reads and appends the event logs, built on
`AppendOnlyRepository` — so `DrawHistoryRepository` and
`PaymentHistoryRepository` each have `record` and a set of reads, and no
`update` or `delete` to reach for at all. Reads come back
newest-first (`ORDER_DESC = True`), which is what makes `limit` a filter
rather than an arbitrary truncation: the draw system's recency windows are
"the last n draws", and a window read in the wrong order would exclude the
wrong cards.

```python
await history.record(player_id=id, print_id=p, card_id=c, copy_id=u, pool_id="drawpool")
await history.get_history(player_id=id, limit=20)   # newest first
await history.count_by_card_for_player(player_id=id, card_id=c)
```

Counting draws is not the same as counting copies: a copy that was traded
away or deleted still counts here, which is the reason to ask the log
rather than `copies`.

```python
await payments.record(player_id=id, type=PaymentType.TRANSFER,
                      currency=Currency.COIN, amount=-100, balance=400,
                      counterparty_id=other_id)
await payments.get_history(player_id=id, type=PaymentType.PURCHASE)
```

`amount` is signed and `0` trips `ck_payment_history_amount_nonzero`, so
a caller with nothing to report writes no row rather than one claiming a
balance moved by nothing. Every balance write returns the resulting
figure, which is where `balance` comes from.

`record_many` takes a batch of those same keyword sets and sends them as
one core `insert` with a parameter set per row, rather than a mapped
instance per row the unit of work then has to track. It is what
`icollect.api.economy` drains its buffer with, and the reason the keys of
every mapping in a batch have to match.

## Errors

Everything inherits `DatabaseError` (itself an `iCollectException`), so a
caller can catch the layer wholesale — `__main__.py` does exactly that
around startup. `DatabaseEncodeError` and `DatabaseDecodeError` are the
deliberate exceptions: they subclass `TypeError` and `ValueError`,
because they signal a programming error or corrupt data rather than a
database condition worth handling.

## Migrations

`alembic.ini` lives at the project root and points here.
`migrations/env.py` reads `ICOLLECT_DATABASE_URL`, targets `Base.metadata`, and
configures `render_as_batch=True` so SQLite can alter tables at all.
Revision scripts belong in `migrations/versions/`.

Migrations run *before* `create_all` at startup, so on a fresh install
every revision executes against an empty database — each step has to be
guarded on the current schema (`sa.inspect(op.get_bind()).has_table(...)`)
or first launch fails. All three existing revisions are written that way.

```bash
python -m alembic revision --autogenerate -m "add grading slots"
python -m alembic upgrade head
```

`run_migrations(root)` is the startup path, gated on `auto_migrate` in
`config/database.yml`. It shells out to `python -m alembic upgrade head`
as a subprocess rather than driving Alembic in-process, which avoids the
event-loop conflict between Alembic's own async bridging and the bot's
already-running loop, and mirrors exactly what running it by hand does. A
non-zero exit raises.

`Database.create_all()` builds the schema straight from `Base.metadata`,
bypassing Alembic. Dev and test convenience only — it has no concept of
migration history and will not alter existing tables to match later model
changes.

That last part is the whole reason `verify_schema()` exists. `create_all`
only ever *creates*: a table already present is left exactly as it was, so
a column or an `ON DELETE` action added to a model after the database was
built never arrives, and the first read of that model fails with a bare
`no such column` from wherever it happened to run. `verify_schema()`
reflects the live schema, compares it against `Base.metadata` through
`compare_schema` in `schema.py`, and raises `SchemaDriftError` naming
every missing table, missing column and wrong delete action at once.
`__main__.py` calls it immediately after `create_all`, so the drift is a
startup failure that says what to migrate rather than a runtime surprise.

It does not check indexes, constraint bodies, or column types — the three
categories it does cover are the ones that have actually drifted.

## Testing

`tests/database/` covers the repositories; `tests/README.md` has the
factories, row makers, and the shared contract suites that run the
inherited lifecycle against every content repository.

```bash
pytest tests/database
```
