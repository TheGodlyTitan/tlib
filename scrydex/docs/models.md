# Models and enums

The SDK returns objects, not dictionaries. Everything the API sends is
validated into a Pydantic model, and every classification field it sends is
backed by an enum the caller can import and match against.

This is also how the SDK improves: validating every response is what
surfaces the fields and values the models do not yet know about.

## The model hierarchy

Every model inherits `ScrydexModel`.

```python
from scrydex import ScrydexModel
```

It provides:

- A single `isinstance` check that identifies anything from this SDK.
- Shared Pydantic configuration, applied in one place.
- Serialisation, inherited from Pydantic and not wrapped:
  ```python
  data = card.model_dump()
  text = card.model_dump_json()
  ```

There is no `get_json()` or `to_dict()`. Pydantic already has those methods,
and adding synonyms means two ways to do one thing and two places for a bug.

Three axes hang off it, and every model answers the ones that apply to it
with `isinstance` and nothing else -- no field, no class attribute, nothing
in the JSON or in a stored body:

```text
pydantic.BaseModel
+-- ScrydexModel                 every model the SDK defines
    +-- AccountUsage, Event, ... belongs to no game and is no kind
    +-- TCGModel                 belongs to exactly one game
    |   +-- PokemonModel         game bases: the class is the game
    |   +-- LorcanaModel
    |   +-- ...                  one per TCG member
    +-- EntityModel              a top-level record, not a part of one
    |   +-- CardEntity           kind bases: what a model is
    |   +-- ExpansionEntity
    |   +-- ProductEntity
    |   +-- ListingEntity
    +-- SharedModel              shared by every game, scoped by subscription
        +-- CardImage, CardPrice, ...   CardImage[PokemonModel]
        +-- CardVariant                 CardVariant[PokemonModel, Variant]
```

A concrete record inherits one base from each of the first two axes, kind
first, so the declaration reads as "a card, in the Pokemon game":

```python
class PokemonCard(CardEntity, PokemonModel):
    images: list[CardImage[PokemonModel]]
```

**The suffix names the axis.** Every base that roots the SDK, an axis or a
game ends in `Model`; every kind of record ends in `Entity`.

| Suffix | Means | Examples |
|---|---|---|
| `...Model` | a base: the SDK root, an axis root, or a game | `ScrydexModel`, `TCGModel`, `EntityModel`, `SharedModel`, `PokemonModel` |
| `...Entity` | a kind of record | `CardEntity`, `ExpansionEntity`, `ProductEntity`, `ListingEntity` |

**A game base is a direct child of `TCGModel`, exactly.** That one test
-- `is_tcg_base` -- is what the subscription guard below answers with, and
it is why the kind bases sit under `ScrydexModel` rather than under
`TCGModel`: a kind names no game, so it must not pass as one. A concrete
card is still a `TCGModel`, through its game base.

What the two axes buy a caller is one question each, and a bound for code
that works on any game's card:

```python
isinstance(card, CardEntity)                                     # any game's card
isinstance(card, CardEntity) and isinstance(card, PokemonModel)  # a Pokemon one
isinstance(image, PokemonModel)                                  # a Pokemon card's image

class CardsResource[CardT: CardEntity]: ...                      # the core/ contract
```

## No shared card parent

`PokemonCard` and `MTGCard` both have `id`, `name` and `rarity`. They do not
inherit them from a common card model.

The games are independent schemas that happen to overlap today. A shared
parent turns any divergence into either a breaking change for every game
or a field that is optional everywhere to stay true somewhere. Each game's
model states its own fields and its own validators, and the duplication is
the cost of the games being able to change independently.

Two exceptions, where the shape genuinely is one shape:

- Leaf shapes the API sends identically to every game, defined once in
  `scrydex.models` and imported by each: `CardImage`, `CardPrice`,
  `CardMarketplace`, `PriceTrend`, `PopulationReport`, `GradeCount`, and
  `CardVariant`, which nests the first four.
- Structural models with no game content: the response envelopes,
  which are not pydantic models at all — see below.

`CardEntity` and its siblings are not a shared card parent either, and the
reason this section gives is why: **a kind base carries no fields.** It says
what a model is and nothing about its shape, so a game never inherits a
field it would have to widen or narrow. `images` in particular can never
move onto `CardEntity`: it would have to be typed `list[CardImage]`, and
narrowing that to `list[CardImage[PokemonModel]]` in a subclass is an
override a type checker rejects.

For code that accepts cards from several games, the union is the answer
rather than a parent — a type alias, not a base class, so callers get a
single annotation without the SDK promising the games share a schema:

```python
from scrydex.models import Card  # not in v1.0

def describe(card: Card) -> str:
    return card.name
```

**`Card` is not in v1.0.** A union over every game's card model is a union
of one while Pokémon is the only game that ships, and `PokemonCard` is
the better annotation for that: the alias would widen in the release that
adds a second game, which means every caller who annotated against it
would silently start accepting a type their code cannot read. It arrives
with the second game, which is the first release where it says anything.
Nothing shared annotates "any card" in v1.0.

## Where a model lives

A model goes in `models/common/` when its payload shape is identical across
every game that serves it, and in `<game>/models/` otherwise.
"Identical" means field-for-field **including optionality** — a game that
needs one field narrower gets its own model, not a widened shared one.

**Every shared model carries exactly one game type parameter, and it is
the first.** That is not the `[DomainT]` proposal 005 removed, which varied
nothing and which four of six games never supplied: this parameter is
bounded on `TCGModel`, and it is what scopes the shape to a game. The
subsection below is the mechanism.

The rule exists because the alternative was tried and produced a defect.
`CardPrice` and a `PokemonCardPrice` copy of it were both written; the
shared one won in the code, the copy was left behind unreferenced, and the
two disagreed about whether `condition` could be `null`. One of them was
wrong about the API and nothing said which, because the dead one never ran.
`CardMarketplace` carried a `[DomainT]` parameter its body never used, and
four of six games did not supply it. Both are resolved — see
[proposal 005](../proposals/v4/complete/005-resolve-duplicate-and-dead-models.md).

What the rule decides, on the models that exist:

| Model | Where | Why |
|---|---|---|
| `CardImage`, `CardPrice`, `CardMarketplace`, `PriceTrend`, `PopulationReport`, `GradeCount` | `models/common/` | One shape, served by all six games |
| `CardVariant` | `models/common/` | One shape, differing only in each game's own `Variant` enum and in the field two games add |
| `PokemonCardVariant`, `LorcanaCardVariant`, `RiftboundCardVariant` | `<game>/models/`, as an alias | Exactly the shared shape: the public name *is* `CardVariant[D, Variant]` |
| `OnePieceCardVariant`, `GundamCardVariant`, `MTGCardVariant` | `<game>/models/`, as a subclass | The first two add `printings`; MTG defaults three lists the others require |
| `PokemonProductPrice`, `OnePieceProductPrice` | `<game>/models/` | Independent schemas, like the cards |
| `PokemonCard`, `MTGCard`, ... | `<game>/models/` | Independent schemas; see above |

### A shared model is scoped by subscription

A shared model is written once, game-neutral, and generic over its game.
`CardImage[PokemonModel]` returns a class that subclasses **both**
`CardImage` and `PokemonModel`, built on first use and cached, so the same
subscription always gives the same class and no `PokemonCardImage` is
declared anywhere.

```python
class CardImage[D: TCGModel](SharedModel):
    type:   ImageType | None = None
    small:  HttpUrl
    medium: HttpUrl
    large:  HttpUrl
```

A shared model may take further arguments after the game, and the game is
always first, because it is how the scoping finds it. `D` reaches the nested
shared models too, so the game is written once, at the top:

```python
class CardVariant[D: TCGModel, V: ScrydexEnum](SharedModel):
    name:           V
    images:         list[CardImage[D]]
    marketplaces:   list[CardMarketplace[D]]
    pop_reports:    list[PopulationReport[D]] = Field(default_factory=list)
    prices:         list[CardPrice[D]]

# Alias where the shape is exactly the shared one:
PokemonCardVariant = CardVariant[PokemonModel, Variant]

# Subclass only where the game carries something of its own:
class OnePieceCardVariant(CardVariant[OnePieceModel, Variant]):
    printings: list[str]
```

Subscripting with anything that is not a game base raises `TypeError` at
the line that wrote it. The guard is not decoration: Pydantic does not
enforce the `D: TCGModel` bound, so without it `CardImage[TCGModel]`
would quietly build images belonging to no game and
`CardImage[PokemonCard]` images carrying a card's fields, and a type checker
catches neither, because both satisfy the bound.

Four consequences worth knowing:

- **Serialised output is unchanged**, so no stored body or cached response
  needs migrating.
- **`isinstance(x, CardImage)` and annotations using `CardImage` keep
  working**: every scoped class is a subclass.
- **Equality narrowed.** Pydantic compares model types, so a Pokemon image
  and a Lorcana image with identical fields are no longer equal, and neither
  equals an unscoped `CardImage`. That is the intended meaning of the scope,
  and it is a change.
- **Building a card by hand now has to scope its parts.**
  `PokemonCard(images=[CardImage(...)])` must become
  `PokemonCard(images=[CardImage[PokemonModel](...)])`. Dicts still
  validate, so the SDK's own parsing is untouched; only a caller
  constructing models in code is affected.

A type checker sees `CardImage[PokemonModel]` as a `CardImage` and not as a
`PokemonModel` -- at runtime it is both -- and rejects a subscription, or an
alias for one, inside `isinstance`. So "is this a Pokemon variant?" is asked
as `isinstance(v, CardVariant) and isinstance(v, PokemonModel)` rather than
against `PokemonCardVariant`.

A shared model is also not the place for a shape nothing fetches yet. The
project does not write a table ahead of the code that reads it --
`src/scrydex/storage/schema/pokemon.sql` had the price-history tables
declared and indexed for code nobody had written, and they were dropped
-- and the same holds for a model a caller can import: the price-history
models were deleted rather than kept as a declared return type, and come
back with the resource that fetches one, written against a captured
payload.

## Model design

- Annotate every field. A field the API may omit is `T | None` with a
  default, not an untyped optional.
- Validate the shape, not the content. Reject a missing `id`; do not reject
  an `hp` of 999 because no card has one today.
- Nest models for nested JSON. A price block is a model, not a `dict`.
- Name fields as the API names them. Alias only where the API name is not a
  valid Python identifier or shadows a builtin.
- Unknown extra fields are ignored, not rejected. A new API field must not
  break the caller, and the cache holds the raw response for anyone who
  needs it.
- `_cache_metadata` is not model data. It is Scrydex reporting its own
  cache, it appears on single-record and error responses, and it is
  dropped before validation while staying in the cached raw response. See
  [http.md](http.md).
- **The collection envelope is not a model.** `page`, `page_size`,
  `count`, `total_count` and `data` are the confirmed shape, and they are
  read off the parsed body as a `TypedDict` — `Envelope` in
  `scrydex/api/response.py`, parsed once per response, specified in
  [http.md](http.md). The `PaginatedResponse[T]` this bullet once named
  was deleted in v4: nothing validated the envelope into a model, so
  the model was a second description of it.
- Known classification fields are enums. Free text stays `str`.

Recorded responses for every game live in [../json/](../json/), and seed
the fixture corpus these models are tested against. See
[testing.md](testing.md).

### The storage projection

**A model declares nothing about how it is stored.** The five dunder
attributes this section specified — `__table__`, `__key__`, `__columns__`,
`__references__` and `__indexes__` — exist on no model and are read by no
layer; the shape lives in SQL instead, in `storage/schema/entities.sql`,
rendered once per `TCG` from a `{prefix}` placeholder. Corrected
2026-11-23 against [cache.md](cache.md#entity-rows), which is where the
built design is documented.

What survived the change is the property the dunders were there for:
**storage imports no game package.** The write path needs a table prefix
and no model, so the SDK can store a Pokémon card by its id without
`storage/` knowing that Pokémon exists — and a column added to the card
shape is one edit to one SQL file rather than six model edits.

The table layout mirrors the model layout, which is the same rule as "no
shared card parent" applied to tables: a table exists where a game's model
exists, and a shared table exists only where a shared structural model
does. `scrydex_pokemon_cards`, never `scrydex_cards`.

## Enums

Per game, built on `StrEnum`, so an enum member is usable anywhere its
string is.

```python
from scrydex.pokemon import PokemonCard, CardSupertype

def check(card: PokemonCard) -> None:
    match card.supertype:
        case CardSupertype.POKEMON:
            ...
        case CardSupertype.TRAINER:
            ...
        case CardSupertype.ENERGY:
            ...
```

### An uncatalogued value is still a member

The API will send a classification this release does not know, and
losing a paid-for record over one field it may not even read is the
wrong trade. So `ScrydexEnum._missing_` **admits** an unrecognised
string as a member of that enum, built on first sight and interned, the
way `enum` builds a member for a flag combination it was never declared
with.

What that buys is an annotation that tells the truth: `card.rarity` is
declared `Rarity | None` and holds a `Rarity` whichever value arrived.
The SDK ships `py.typed`, so that annotation is a promise to the
caller's own type checker.

| | |
|---|---|
| `isinstance(card.rarity, Rarity)` | `True` |
| `card.rarity == "SomeNewRarity"` | `True` |
| `card.rarity.value`, `.name` | the raw string |
| `card.rarity.unknown` | **`True`** — how a caller tells it apart |
| `card.rarity in list(Rarity)` | `False` — it is not in the catalogue |
| `"SomeNewRarity" in Rarity.__members__` | `False`, for the same reason |

`unknown` is the only way to detect one, and it is checked by identity
rather than by name: an uncatalogued *value* may spell a catalogued
member's *name*.

Two bounds keep the mechanism honest:

- **Only a string is tolerated.** Anything else is the wrong shape
  rather than an unknown member, and fails validation as it always did.
  A missing field or a sub-model that does not fit still fails too —
  the tolerance is the enum's alone.
- **1024 distinct unknown values per enum**, matching the cache that
  bounds the `WARNING` log. Past it the value is kept as the raw `str`
  the SDK kept before, so a broken API sending a fresh classification
  per record degrades to an untyped value instead of an unbounded
  member table.

Each distinct value is logged once at `WARNING`, with the model and
field that carried it, which is the feed `scripts/harvest_enums.py`
reads to grow the enums. Serialisation is unchanged: `model_dump_json`
writes the raw string, and a stored payload validates back into the same
member.

`__aliases__` is the related but separate case — a value the API also
uses for a member it already has, which is how the Japanese printing of
a closed vocabulary resolves to the same member and a caller never
branches on `language_code`.

**Before v5/008 such a value escaped the enum as a bare `str`.** The
tolerance is unchanged; what changed is that the annotation stopped
lying about it, across 94 enum-typed fields on 44 public models. A
caller who detected one with
`isinstance(value, str) and not isinstance(value, Rarity)` should use
`value.unknown` — the old check does not raise, it silently stops
firing. One further consequence is in
[queries.md](queries.md#the-helpers): such a value round-tripped into a
query now renders as the exact, closed-vocabulary comparison the caller
meant, where it previously rendered loose.

Enum names repeat across games on purpose: `CardSupertype` is a Pokémon
type and an MTG type and they are not interchangeable. Callers working
across games alias them, as shown in
[architecture.md](architecture.md).

Known enum families, one module per enum under `<game>/enums/`:

| Game | Enums |
|---|---|
| Pokémon | Supertype, Subtype, CardType, Rarity, RegulationMark |
| MTG | Color, CardType, Supertype, Rarity |
| Lorcana | InkType, Supertype, Rarity |
| One Piece | Color, Attribute, Rarity |
| Riftbound | Domain, CardType, Rarity, Variant, Language |
| Gundam | Color, CardType, Rarity |
| Shared | Language, Condition, Currency |

## Known models

| Game | Models |
|---|---|
| Pokémon | `PokemonCard`, `PokemonExpansion`, `PokemonProduct`, `PokemonListing` |
| MTG | `MTGCard`, `MTGExpansion` |
| Lorcana | `LorcanaCard`, `LorcanaExpansion` |
| One Piece | `OnePieceCard`, `OnePieceExpansion`, `OnePieceProduct` |
| Riftbound | `RiftboundCard`, `RiftboundExpansion`, `RiftboundProduct` |
| Gundam | `GundamCard` |
| Shared | `CardImage`, `CardPrice`, `CardMarketplace`, `PriceTrend`, `PopulationReport` |

Only the Pokémon models and their enums ship in v1.0, and only three of
the four Pokémon models have ever met a real response. `PokemonListing` is
the exception: nothing the API serves carries a listing identifier, so no
listing has been captured and its fields are the SDK's own notes rather
than an observation. The model says so in its own docstring. There is no
price-history model at all, for the related reason: the endpoint needs
Growth (D-12), so no payload has ever been captured to write one against.

## When validation fails

The API will eventually return something the models do not expect. That must
never cost the caller the response.

```python
from scrydex.errors import ModelValidationError

async with PokemonClient(api_key, team_id) as client:
    try:
        card = await client.cards.get("me2-125")
    except ModelValidationError as exc:
        print(exc.validation_error)   # the original pydantic ValidationError
        print(exc.model)              # the model class that failed
        raw = exc.raw_data            # the unmodified API response
```

| Attribute | Holds |
|---|---|
| `raw_data` | The unmodified API response |
| `validation_error` | The original Pydantic `ValidationError` |
| `model` | The model class that failed |

Guarantees:

- The raw response is written to the cache **before** validation is
  attempted, so a failure never loses data that was paid for. A later `get()`
  reads it from the cache and fails the same way, without a second request.
- The original `ValidationError` is attached, never replaced with a summary.
  The field and the reason have to survive.
- Every game raises the same exception with the same attributes.
- A caller can parse `raw_data` themselves and keep working while the SDK
  catches up.

Future work, not v1.0: custom model adapters and per-field validation
overrides, so a caller can patch a model without waiting for a release.

## Using failures as development input

Every validation failure is a finding. The workflow this project runs during
development:

1. Fetch responses and let everything validate.
2. Catch `ModelValidationError` and record the raw payload.
3. Read the offending value out of the cache, add the enum member or the
   field, and add the response to the fixtures.
4. Re-run against the cache. No credits are spent on a retry.

This is the reason the cache stores raw responses rather than serialised
models, and it is why development against a populated cache costs nothing.
See [cache.md](cache.md), and [testing.md](testing.md) for the script that
does the harvesting.
