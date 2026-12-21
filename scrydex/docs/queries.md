# Queries

Owns the search surface: the query object, the helpers, what each renders
to, what is refused before a request is sent, and what a search costs.

`scrydex/query/` sits beside the strata, like `lib/` and `models/`, and
imports **no game namespace** — it cannot, because every game's
card model imports it. `tests/test_surface.py` holds that direction.

## The shape

A search names the fields it filters by as keywords, against the
model of the thing it searches. What those keywords build renders two
ways: to the API's `q` parameter, and to a SQLite `WHERE` fragment over
the stored payload. `local=` picks which.

```python
from scrydex.pokemon import Supertype
from scrydex.query import exact, startswith

async for card in client.pokemon.search_cards(
    name=startswith("Char"),
    supertype=Supertype.POKEMON,
    expansion={"id": exact("base1")},
):
    ...
```

sends

```text
q=!expansion.id:"base1" !supertype:Pokémon name:Char*
```

**Cards, expansions and sealed products**, on every game that serves
them: `search_cards` and `search_expansions` on all six,
`search_products` on Pokémon and One Piece. One engine, one set of
helpers, one `SearchResults`; what differs per resource is the params
`TypedDict` its keywords are checked against and what `local=None` can
prove — see [Choosing the source](#choosing-the-source).

`SearchQuery` is still the object underneath — it is what the two
renderers take — but it is **not part of the surface**. The search builds
one from the keywords it was given; `scrydex.query` does not export it,
and no caller holds one. The keywords are the only way to ask: there is
no raw `q` escape hatch, because a string the API cannot read is ignored
and billed in full.

### Why keywords rather than a query handed in

`Model.query(...)` built the object and `search_cards(query)` took it:
two calls for one question, a `SearchQuery` import at every call site,
and a class to learn before searching anything. The fields are checked
by the same `TypedDict` either way, so nothing was traded for the
shorter call.

**Keywords and not one positional mapping**, because a mapping is a
thing to open before the fields can be read: an editor completes a
signature's keywords where it does not complete a dict literal's keys,
and a caller who cannot see the fields is the one who guesses. What that
costs is fourteen **stubs**, two or three per game — the base
implements the three searches and cannot type their keywords, because
`**params: Unpack[CardParamsT]` is illegal and mypy takes no `Unpack` of
a type variable, so each game restates its own under `TYPE_CHECKING`
to name the `TypedDict` its keywords mean:

```python
class PokemonNamespace(
    Namespace[PokemonCard, PokemonExpansion, PokemonProduct]
):
    if TYPE_CHECKING:
        def search_cards(  # type: ignore[override]
            self,
            *,
            local: bool | None = None,
            limit: int | None = None,
            **params: Unpack[PokemonCardParams],
        ) -> SearchResults[PokemonCard]: ...
```

Annotation-only, so nothing is declared at runtime and both the
implementation and its documentation stay on the base. The params
`TypedDict`s are no longer type parameters of the base either, which is
why the declaration above carries models alone.

What it cost is **cross-field `OR` and `NOT`**. Combining needs two
queries to combine, so `also`, `either` and `unless` went with the
hand-built query. Single-field alternation and negation are unaffected:
`any_of` and `none_of` are terms, so they are keyword values like any
other. What has no spelling any more is one field matching *or* another
one doing. Both were local-only and neither was ever answerable by the
API, so nothing that worked against the API was lost — and `git` holds
the three methods if a probe ever makes the API form real.

### Why an object rather than a string

Each of these is a mistake the API bills for rather than reporting. A
parameter it cannot read is *ignored* and the page is served at full
cost — measured and recorded in
[api-endpoints.md](api-endpoints.md).

| Mistake | What a string does | What the object does |
|---|---|---|
| `nmae:Charizard` | buys an unfiltered page | `QueryError`, with `difflib` suggestions |
| `mtg.Rarity.COMMON` on a Pokémon query | runs, answers, bills | `QueryError` — the field's annotation *is* the enum class |
| `rarity:Rare` meaning `Rarity.RARE` | matches 44 of Pokémon's 59 rarities | an enum renders `!rarity:"Rare"`, exact |
| a field this card does not carry | buys an unfiltered page | a type error at the call site |

The third row is why an enum and a `str` render differently: `rarity:Rare`
is a substring match in this syntax. A caller holding `Rarity.RARE` means
exactly one member, so an enum gets the exact marker; a bare `str` renders
loose, because a loose search is a thing a caller legitimately wants.

## Reading the results

`SearchResults` is **read once**, and pages are bought as they are pulled.
That is the only brake on a broad query.

```python
async for card in results: ...        # one at a time, as pages arrive
cards = await results.to_list()       # all of them
card  = await results.first()         # one, and no further page bought
```

A second read of consumed results yields nothing rather than paying for
the pages again.

Four read-only attributes say where the matches came from and what they
cost. The walk fills them in as it goes, so they answer for what has
been *read* rather than for what the query might match:

| Attribute | Meaning |
|---|---|
| `source` | `Source.API` or `Source.LOCAL` — which renderer answered. `None` under `local=None` until the walk starts, because routing reads the database and `search_cards` is a `def`. |
| `total_count` | The API's own match count, from the first page envelope. `None` before the first pull, and `None` on a local search — counting the matches there is a second scan over them. |
| `as_of` | What the matches are current to: the first page's `fetched_at` on an API walk, the newest among the rows yielded on a local one. `None` before the first pull, and `None` for products, whose model carries no `fetched_at`. |
| `complete` | Whether the source is exhaustive for this query: an API walk read to its end, or a local answer a coverage row vouched for. `False` for a walk cut short by `limit` or a `break`, and `False` for every *local* expansion or product search — neither collection is one the database can claim to hold whole. |

`limit=` is the other brake, beside `break` and `first()`:

```python
results = client.pokemon.search_cards(name=startswith("Char"), limit=50)
```

Pages are bought whole, so `limit=101` buys two pages and yields 101 —
the other 99 are stored and a later walk reaching them replays the page
already paid for.

## The helpers

Every helper returns a `SearchTerm` and renders both ways. A bare value
in place of one is an exact match.

### Text

| Helper | `q` | SQL |
|---|---|---|
| a bare `str` | `name:char` | `LIKE '%char%'` |
| an enum member | `!rarity:"Rare"` | `= 'Rare'` |
| `exact(v)` | `!name:"char"` | `= 'char'` |
| `startswith(v)` | `name:char*` | `LIKE 'char%'` |
| `endswith(v)` | `name:*zard` | `LIKE '%zard'` |
| `contains(v)` | `name:*zar*` | `LIKE '%zar%'` |

A member the SDK has not catalogued renders exactly as one it has.
`ScrydexEnum` admits an unrecognised API value as a member of its own
enum rather than letting it escape as a bare `str` — see
[models.md](models.md#enums) — so `card.rarity` round-tripped back into
a query is the closed-vocabulary comparison the caller meant, whether
or not this release knows the value.

### Numbers and dates

| Helper | `q` | SQL |
|---|---|---|
| `gt(v)` | `level:{5 TO *}` | `> ?` |
| `gte(v)` | `level:[5 TO *]` | `>= ?` |
| `lt(v)` | `level:{* TO 5}` | `< ?` |
| `lte(v)` | `level:[* TO 5]` | `<= ?` |
| `between(a, b)` | `level:[5 TO 20]` | `>= ? AND <= ?` |
| `after(d)` | `release_date:{2026-01-01 TO *}` | `> ?` |
| `before(d)` | `release_date:{* TO 2026-01-01}` | `< ?` |

`after` and `before` are `gt` and `lt` named for dates; `between` serves
both. Square brackets are inclusive, curly exclusive.

### Collections and presence

| Helper | `q` | SQL |
|---|---|---|
| `any_of(*v)` | **`QueryError`** | `(… OR …)` |
| `none_of(*v)` | **`QueryError`** | `NOT (…)`, with a `NULL` allowance |
| `has_all(*v)` | **`QueryError`** | one `EXISTS` per value, ANDed |
| `exists()` | `sold_at:*` | `IS NOT NULL`, or a non-empty array |
| `missing()` | `-sold_at:*` | `IS NULL`, or `NULL`/`[]` for a list |

A list field matches when **one member** does.

`any_of`, `none_of` and `has_all` are **local-only**. For the first two
that is not by design: the API answers the grouped form `field:(a OR b)`
with a 500 and the exact negation `-!field:value` with a 400 — measured
2026-11-28 and recorded in
[api-endpoints.md](api-endpoints.md#the-q-parameter). Neither refusal
bills, but each buys an error instead of an answer, so `to_q` raises
rather than rendering them. `has_all` has no API form at all, so there
is nothing to measure.

A query carrying one therefore has **one** possible source rather than a
choice, and `local=None` sends it there — see
[Choosing the source](#choosing-the-source). That is what makes all
three usable rather than refused.

There is no `fuzzy`. It raised on both sides — the API answers
`field:value~1` with a 400 and SQLite ships no edit-distance function —
so it was a helper with no working input, and v5/003 removed it. The
nearest working term is `contains`.

### Combining

**Keywords are ANDed, and that is every shape a query has.** There is no
cross-field `OR` and no `NOT`:

```python
client.pokemon.search_cards(
    name=startswith("Char"), rarity=Rarity.RARE,   # both must match
)
```

Within one field, alternation and negation are *terms*, so they are
spelled like any other value — `any_of`, `none_of` and `has_all`, all
three local-only and all three listed above:

```python
client.pokemon.search_cards(subtypes=any_of(Subtype.BASIC, Subtype.V))
```

#### There were `also`, `either` and `unless`, and before them `&`, `|`, `~`

Until v5/003 cross-field combination was spelled with the bitwise
operators; v5/003 replaced them with three methods on the query object,
on the grounds that `~` binds more tightly than `&` and chained methods
have no precedence to remember.

Both spellings are now gone, because the query object is. A method that
combines two queries needs a caller holding two queries, and a caller
holds none: the search takes the fields. Three things made that cheap
rather than costly:

- `either` and `unless` were **local-only** — the one parenthesised form
  ever measured answered HTTP 500 — so neither was ever an API search.
- `also` was sugar: `a.also(b)` over one model is the same AND the
  keywords already spell in one call.
- Single-field `OR` and `NOT` survive as `any_of` and `none_of`, which
  is what most of the uses were.

`Op.OR` and `Op.NOT` went with them, so a tree is an AND of clauses and
both renderers say so. What would bring cross-field OR back is the probe
under [unconfirmed](#unconfirmed) plus the methods out of `git` history;
nothing is kept against that day. `tests/test_query.py` asserts the
three dunders *and* the three methods are absent, so they do not come
back by accident.

An AND nested in an AND renders **flat**, because a space is what spells
AND in this syntax and the nesting carries nothing the API reads — and
parenthesising it would send the one form measured dead.

## Fields

The field register is the model. `PokemonNamespace.search_cards` takes one
entry per field of `PokemonCard` and no others, declared as a
`TypedDict` in `scrydex/pokemon/params.py` — 255 entries across the six
games, over fourteen searchable models, so `national_pokedex_numbers`
exists on the Pokémon card and nowhere else. `tests/test_query_params.py`
asserts set equality against `model_fields` for every pair, which is what
keeps them from drifting.

The implementation carrying those entries is the base's — the three
searches on `Namespace` — and what names the `TypedDict`
is a stub per game, for the reason
[above](#why-keywords-rather-than-a-query-handed-in).

A sub-model's field is reached two ways, and they build the same tree:

```python
search_cards(expansion={"id": exact("base1")})        # checked
search_cards(**{"expansion.id": exact("base1")})      # unknown key
search_cards(**{"attacks.name": contains("Fire")})    # unknown key
```

**Nest a mapping where the type checker should see it.** A sub-model's
params `TypedDict` is the nested value's type — `expansion` on
`PokemonCardParams` is `PokemonExpansionParams | SearchTerm` — so a
misspelled inner key is an error at the call site, the same as a
misspelled top-level one. The same `tests/test_query_params.py` set
equality that holds the top level holds the ref, because the ref *is*
that sub-model's own params.

**The dotted string stays, for a path no `TypedDict` anticipates** —
`attacks.name` above reaches through a *list* of sub-models, which has
no nested spelling. A dotted key is not an identifier, so it is no
keyword and no `TypedDict` entry either: it arrives unpacked, and a type
checker reads it as an extra key (`typeddict-unknown-key`). `cast` is
how a caller who wants one silences that:

```python
dotted = cast(PokemonCardParams, {"attacks.name": contains("Fire")})
search_cards(**dotted)
```

Nothing is lost at runtime: the resolver reads a path of any depth, and
an unresolvable one raises `QueryError` with `get_close_matches`
suggestions before anything is sent.

`SearchQuery` flattens a nested mapping onto the dotted path at any
depth, so the two spellings render to one `q` string and therefore to
one cache key: a caller moving to the checked spelling does not pay
again for responses already stored. `tests/test_query.py` asserts that
equality directly.

On an identifier field, **write `exact`**. A bare string is a loose
match, `scope()` reads only `exact` and `any_of` clauses, and
`expansion.id` is the one path routing reads — so
`expansion={"id": "base1"}` bounds the query to no expansion and is
bought however much of that expansion the database holds. The SDK logs a
`WARNING` naming `exact()` where it sees one.

## What is refused

`QueryError` — a `LibraryError`, because the mistake is the caller's and
no request was sent. It carries `field`, `value`, `reason` and
`suggestions`.

1. **The field does not resolve** against the model, descending into
   sub-models and unwrapping `list[...]` and `X | None` one level.
2. **The value's enum is not the field's enum**, checked by `type` and
   never by value: every enum is a `StrEnum`, so
   `mtg.Rarity.COMMON == pokemon.Rarity.COMMON` is `True` and no
   comparison of values could tell them apart. Where the annotation is a
   shape the unwrap cannot read, the check is skipped rather than guessed.
3. **The query has no conditions at all.** It would match the whole
   collection; `get_all_cards` and `sync_cards` are how one is bought.
4. **Against the API**: `any_of`, `none_of` and `has_all` — the two
   forms the measurements say the API answers with an error, plus the
   one it has no form for at all. Listed above. Under
   the default `local=None` these are **routed**, not refused; the
   refusal is what `local=False` gets, and it is raised where `search`
   was called rather than inside the walk.
5. **An empty nested mapping**, `expansion={}`. It names no field,
   so it would AND to nothing and match the whole collection.
6. **`None` as a value**, anywhere in a term — `printed_total=None`,
   `exact(None)`, `between(1, None)`. It reads as "where the field is
   null" and is neither renderer's answer to it: `q` spelt the literal
   `printed_total:None`, which the API ignores and serves at full
   price — and the API itself writes `"None"` where it means absent,
   [DER-013](models.md) — while the SQL bound `None` to `= ?`, which no
   row satisfies. One call, two different wrong answers, one of them
   paid for. `missing()` is the term, and no params `TypedDict` entry
   admits `None` in the first place.

A `limit` below 1 raises `ValueError`, before a page is bought: a limit
of 0 would buy one and yield nothing out of it.

Nothing else is validated. A range on a field the model types as `str` is
allowed, because `PokemonCard.hp` is `str | None` — the API sends `"130"` —
and `hp:[100 TO *]` is a query a caller wants. The model is the field
*register*, not a type oracle.

Validation happens twice on purpose. The `TypedDict` is what a type
checker reads; nothing enforces it at runtime, and a `cast` or an
unpacked mapping bypasses it entirely.

## Local search

`local=True` compiles the query to SQL over the stored payload. No schema
change, no promoted column, no index: entity rows hold one JSON payload
each, and SQLite's JSON1 functions read any field of one — including
fields the SDK has never learned.

| Field shape | Compiles to |
|---|---|
| scalar | `json_extract(data, '$.name')` |
| nested | `json_extract(data, '$.expansion.id')` |
| list of scalars | `EXISTS (SELECT 1 FROM json_each(data, '$.subtypes') WHERE value = ?)` |
| list of models | `EXISTS (… json_each(data, '$.attacks') WHERE json_extract(value, '$.name') LIKE ?)` |
| a number stored as text | `CAST(… AS REAL)` |
| a date | `REPLACE(…, '/', '-')` |

Every value a caller supplies is **bound**. The only text interpolated is
a field path, and a path reaches the compiler only after it resolved
against `model_fields`, so the set of possible interpolations is closed by
the models.

### Two shapes that need the extra function

**Numbers stored as text.** `PokemonCard.hp` is `str | None`, so
`hp >= 100` compares `"90"` above `"360"` without the cast.

**Dates stored two ways.** Storage writes the payload the API sent,
*before* `ApiDate` normalises it, so a stored `release_date` holds
whichever separator arrived — and both arrive. `base1-4` is on record
sending `1999/01/09` in one recording and `1999-01-09` in another. Because
`/` is `0x2F` and `-` is `0x2D`, `'2025/01/01' > '2025-12-01'` as text, so
January sorts after December. The `REPLACE` is what stops that;
`tests/test_local_search.py` fails without it.

**Presence needs the same care in the other direction.** `ListOrEmpty`
normalises `null` to `[]` on *validation*, not on storage, so a stored list
field may be `null` or `[]` and both mean empty. `missing()` on a list
field answers for both.

### Where local and API results differ

`LIKE` folds case for ASCII only, so a local `contains("pokemon")` does
not match `"Pokémon"` the way an API search may. The API's own matching
semantics are unprobed, so the size of the gap is unknown. `source` on
the result is what marks which mode answered. Where a term cannot be
rendered faithfully both ways it refuses rather than approximating,
which is why there is no `fuzzy`.

A `LocalScrydex` searches locally whatever is passed: `_http is None` is
how every layer below tells it from a client that can pay for a miss.

## Choosing the source

`local` is three-valued. `True` is the database, `False` is the API, and
`None` lets the SDK pick — and it picks the database **only where the
two are provably the same answer**, never on a guess.

For cards, two things have to hold:

1. **Every term is mode-stable** — its two renderings ask the same
   question.
2. **Every expansion the query is confined to is held whole** —
   `SearchQuery.scope()` reads the expansion IDs off the tree,
   and `CoverageRepository.is_complete` compares the coverage row's
   count against a live count of the rows. `is_fresh` is deliberately
   *not* used: a prune that deleted the rows and left the row reads
   fresh, and `is_complete` catches that.

Anything else is bought. A query with no expansion scope is bought.
Every tree is an AND of clauses, so `scope()`
reads the `expansion.id` clauses and intersects them; there is no
alternated or negated tree for it to answer `None` for.

### A query the API cannot answer is not bought either

`any_of`, `none_of` and `has_all` have **no API form**, so a query
carrying one has one possible source rather than a choice.
`SearchQuery.local_only` is the predicate and `search` reads it before
the walk starts:

| `local` | Carries a local-only term |
|---|---|
| `None` | answered from the database, `source=LOCAL`, `complete=False` where partial |
| `True` | answered from the database, as always |
| `False` | **`QueryError`**, raised at the `search` call |

Until v5/003 the `local=None` case went to the API renderer and raised
there — *unless* a coverage row happened to vouch for the scope, in
which case it was answered for free. The same call therefore succeeded
on one machine and raised on another, depending on what a local SQLite
file held, and the error arrived several frames into the caller's
`async for` rather than at the call. Routing it to the one source it has
removes both: the answer no longer depends on what the database holds,
only its completeness does, and `complete=False` is what says so.

**The trade is a loud failure for a quiet partial answer.** A caller who
reads `complete` is strictly better off; one who does not may now take a
short answer for a whole one. It is the same contract
`search_expansions` has always had, for the same reason.

### Which terms are mode-stable

| Term | Stable? | Why |
|---|---|---|
| `exact(v)`, an enum member | yes | `!field:"v"` and `= ?` are the same question. |
| `gt`/`gte`/`lt`/`lte`/`between`/`after`/`before` | yes | Range syntax both sides, with the cast and the `REPLACE` above making the operands comparable. |
| `exists()` / `missing()` | yes | Presence both sides. |
| `any_of` / `none_of` / `has_all` | yes, **local-only** | No API form at all, so a query carrying one has exactly one possible source and cannot disagree with itself. Auto mode is what makes them usable. |
| a bare `str`, `startswith`, `endswith`, `contains` | **no** | `LIKE` folds case for ASCII only; the API's own folding has never been measured. Routed to the API. |

`scrydex.query.terms.is_mode_stable` is the predicate, and one test over
`Op` asserts every comparison is classified — a new operator nobody
classified would fall out of auto mode silently.

### Expansions and products differ

**Expansions** are never permanently complete: the API may hold a set
the database has never seen, and no row count can tell. So a free answer
is **age-bounded** — the collection's own coverage row within
`AUTO_MAX_AGE` (24 hours, a constant beside the resource) — and a local
answer reports `complete=False` however much of the match it returned.

**Products** are never complete at all: products of an expansion are
released over time, so there is nothing to prove and no age that makes
the claim safe. `local=None` always buys; `local=True` searches what has
been seen.

### Ordering is declared, not unified

An API search returns the matches in the API's own page order; a local
search returns them in expansion then set order (by id for expansions, by
expansion then id for products). **The two are different**, and `source`
on the result is how a caller learns which it got. Unifying them needs
`orderBy`, which is [unimplemented](#unconfirmed).

## What a search costs

**One credit per page of matches**, `ceil(matches / 100)`, and
`total_count` is not known until page one is paid for. That is the API's
shape, not the SDK's, but the SDK now exposes it:

- Pages are bought as they are pulled, so `break` and `first()` stop the
  spending.
- An identical query replays for free. `request_key` is the path plus
  every parameter, `q` and `page` included, so each page of a repeated
  search answers from the stored body within `storage.endpoint_ttl`.
  Clauses render in a canonical order — sorted, since space-separated
  terms are an AND and the order carries nothing the API reads — so two
  equal queries built in different orders produce one cache key rather
  than two charges.
- Cards paged through by a search are written like any other page, so
  **searching fills the database for free** and a later `local=True`
  search over those rows costs nothing.
- `local=True` costs nothing, ever, and `local=None` costs nothing where
  the database can be proved to hold the answer — see
  [Choosing the source](#choosing-the-source).
- `limit=` caps the pages bought before the walk starts, which is the
  one brake that does not need the loop written out.
- `total_count` on the result is what the rest of the walk will cost:
  page one is paid for whatever happens, so the number is already
  bought.

### A search writes no coverage row

Every `_sweep` — cards, expansions and products alike — skips its
`coverage.upsert` when a `q` is present. A search's `total_count` is the
match count, so a row under the collection's own scope would tell
`get_all_cards` that 37 matches are the whole catalogue — and it would
then serve them as such, free and wrong, forever.
`tests/test_card_search.py` and `tests/test_resource_search.py` assert
the negative directly: after a search, the collection still reads as
unheld.

Nothing reads a per-query coverage row, and a repeated search is already
free without one.

## Unconfirmed

**`q` is served, and the field spellings are the payload's.** Measured
2026-11-28 on `/pokemon/v1/cards` and recorded in
[api-endpoints.md](api-endpoints.md#the-q-parameter), which also holds the
three forms it refuses. Only that one endpoint was probed; the other five
games' card endpoints are assumed to read `q` the same way.

**Which OR form the API serves, if any.** The grouped form is measured
dead; whether the 500 is the parentheses or the `OR` was never settled,
and no clause-level form was tried. A handful of credits, the owner's to
spend. Until it is answered, `any_of` and `none_of` raise against the
API rather than buying the error, and both compile locally. An answer is
also what cross-field `OR` would need before the combining methods could
come back — see [Combining](#combining).

**How the API folds case and accents.** Unprobed, and it is the one
thing that keeps every loose text term out of auto mode: `LIKE` folds
case for ASCII only, so `contains("pokemon")` does not match `"Pokémon"`
locally, and nobody has measured whether the API's answer differs.
Measuring it is what would widen the stability table to text — which is
most of what a caller searches by.

**`order_by` and `select` are not implemented.** `orderBy` is what the API
documents while the SDK sends `page_size`, and a wrong spelling is ignored
at full cost. `scripts/probes/probe_listing_sort.py` settles the casing,
and `ListingSort` with it.

## Rules

- A query is built from the model, by the `search_*` the keywords were
  passed to, and by nothing else. `SearchQuery` is not exported and a
  caller never holds one.
- A search names its fields as keywords. Neither a second call to build
  the query nor a string is the ordinary way to ask.
- Keywords are ANDed. There is no cross-field `OR` or `NOT`; within one
  field there is `any_of` and `none_of`.
- A helper returns a `SearchTerm`, never a string: every term renders
  twice.
- `SearchResults` is read once, and buys a page per pull.
- Nothing a caller supplies is interpolated into SQL.
- A refusal is cheaper than a wrong answer that bills. Where a form
  cannot be rendered faithfully, it raises.
- Nothing is auto-routed to the database unless the two renderings are
  provably the same question *and* a coverage row vouches for the scope.
  A query the SDK cannot prove equivalent is bought, not guessed.
- Except where there is nothing to prove: a query the API has no form
  for has one source, so it is routed there rather than refused for
  want of a coverage row. `complete` is what reports the difference.
- A query is checked where it is called. A form the chosen mode cannot
  render raises at `search`, not inside the walk a caller reads frames
  later.
- A result says where it came from. `source`, `as_of` and `complete` are
  what make a free answer auditable rather than invisible.

## See also

- [resources.md](resources.md) — the retrieval contract the search sits
  beside
- [errors.md](errors.md) — `QueryError` in the hierarchy
- [usage.md](usage.md) — what a request costs, and why a 200 with the
  wrong answer is the expensive case rather than a 4xx
- [api-endpoints.md](api-endpoints.md) — what is measured and what is not
