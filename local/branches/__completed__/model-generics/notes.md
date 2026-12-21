# v5 - Model Generics

> The design below is sketched in `model_generics/`, two standalone files:
>
> - `sketch.py` is the design itself: the model hierarchy, an entity base,
>   two kind bases, `SharedModel`, three shared models (`CardImage`,
>   `CardPrice`, `CardVariant`), and three domains.
> - `checks.py` imports it and runs 121 checks. Every behaviour this document
>   claims is one of them. Run `python checks.py` from that folder; it exits
>   non-zero if any check fails.

## Overview

Today only domain models have a shared base: `PokemonModel`, `LorcanaModel`
and the rest each subclass `pydantic.BaseModel` directly. Every model outside
a domain, whether shared by all domains (such as `CardImage`) or belonging to
none (such as `AccountUsage`), is a plain `BaseModel`.

This upgrade gives the SDK a model hierarchy of its own, in which every model
answers two questions with `isinstance`: which domain it belongs to, and what
kind of thing it is. It also lets a shared model be scoped to a domain by
subscription: `CardImage[PokemonModel]` is a `CardImage` that is also a
`PokemonModel`, with no per-domain class written by hand.

## Current State

Each domain has its own base model:

```python
class PokemonModel(BaseModel): ...
class LorcanaModel(BaseModel): ...
# ... one per domain
```

So a domain's own models can be identified by domain:

```python
from scrydex.gundam import GundamCard, GundamModel

card = GundamCard(...)
isinstance(card, GundamModel)  # True
```

Shared models are not covered:

```python
image = pokemon_card.images[0]
isinstance(image, PokemonModel)  # False: CardImage is a plain BaseModel
isinstance(image, BaseModel)     # True, but so is every Pydantic model in the user's app
```

## Shortfalls

**S1: SDK models cannot be told apart from other Pydantic models.** Every
Scrydex model is a `BaseModel` and nothing more, so an application that uses
Pydantic elsewhere has no type to check against or annotate with.

**S2: Shared models carry no domain.** `CardImage` is used by every domain,
but an image read from a Pokemon card does not know it is a Pokemon image.
Code that receives one image has to be told the domain separately.

**S3: Nothing says what kind of thing a model is.** A `PokemonCard` and a
`LorcanaCard` share no parent that says "card", so code that works on any
domain's card, including the card contract in `core/cards.py` that all six
domains inherit, has no type to bound itself by and falls back to
`BaseModel`.

**S4: A structure shared by every domain is still written once per domain
when one of its types differs.** `PokemonCardVariant` and
`OnePieceCardVariant` have the same images, marketplaces, population reports
and prices; they differ only in the type of `name` (each domain's own
`Variant` enum) and in One Piece's extra `printings`. Today that means two
full declarations of the shared fields, which can drift apart.

## Design

### The hierarchy

```text
pydantic.BaseModel
└── ScrydexModel                 every model the SDK defines                (S1)
    ├── AccountUsage, ...        belongs to no domain
    ├── DomainModel              belongs to exactly one domain
    │   ├── PokemonModel         domain bases: the class is the domain
    │   ├── LorcanaModel
    │   └── ...                  one per Domain member
    ├── EntityModel              a top-level record, not a part of one
    │   ├── CardEntity            kind bases: what a model is               (S3)
    │   └── ExpansionEntity
    └── SharedModel              shared by every domain, scoped by subscription (S2, S4)
        ├── CardImage, CardPrice, ...    CardImage[PokemonModel]
        └── CardVariant                  CardVariant[PokemonModel, pokemon.Variant]
```

A concrete model inherits one base from each axis:

```text
CardEntity ──────┐
                ├── PokemonCard        a card, in the Pokemon domain
PokemonModel ───┘
```

```python
class ScrydexModel(BaseModel):
    """Base for every model the Scrydex SDK defines."""


class DomainModel(ScrydexModel):
    """Base for models that belong to one domain."""


class PokemonModel(DomainModel):
    """Base for every Pokemon model."""
```

**The class is the domain.** A model belongs to the Pokemon domain because it
is an instance of `PokemonModel`, and nothing else records it: no field, no
class attribute, nothing added to the JSON or the stored body.

### Kinds are a second axis

A kind base says what a model is, whatever its domain. Each concrete model
inherits one kind base and one domain base:

```python
class EntityModel(ScrydexModel):
    """Base for every top-level record: a card, an expansion, a product."""


class CardEntity(EntityModel):
    """Base for every domain's card model."""


class ExpansionEntity(EntityModel):
    """Base for every domain's expansion model."""


class PokemonCard(CardEntity, PokemonModel):
    id: str
    images: list[CardImage[PokemonModel]]


class PokemonExpansion(ExpansionEntity, PokemonModel):
    id: str
    name: str
```

The two axes are independent, and each is answered by `isinstance`:

| | `CardEntity` | `ExpansionEntity` | `PokemonModel` | `LorcanaModel` |
|---|---|---|---|---|
| `PokemonCard` | yes | | yes | |
| `LorcanaCard` | yes | | | yes |
| `PokemonExpansion` | | yes | yes | |
| `CardImage[PokemonModel]` | | | yes | |

Every row but the last is also an `EntityModel`.

**`EntityModel` groups the kinds.** Every kind base is an entity: a record
the API returns at the top level, as opposed to a part of one. A card is an
entity; its `CardImage` is not. Like the kind bases, `EntityModel` is a
marker with no fields.

**The suffix names the axis.** Every base that roots the SDK, an axis or a
domain ends in `Model`; every kind of record ends in `Entity`. So a
declaration reads without looking anything up:

| Suffix | Means | Examples |
|---|---|---|
| `...Model` | a base: the SDK root, an axis root, or a domain | `ScrydexModel`, `DomainModel`, `EntityModel`, `SharedModel`, `PokemonModel` |
| `...Entity` | a kind of record | `CardEntity`, `ExpansionEntity` |

```python
class PokemonCard(CardEntity, PokemonModel):  # a card entity, in the Pokemon domain
```

Three rules keep the axes apart:

- **Entity and kind bases sit under `ScrydexModel`, not `DomainModel`.** They
  name no domain, so they must not pass as one. A concrete card is still a
  `DomainModel`, through its domain base.
- **Kind bases carry no fields.** They are markers. A field shared by every
  domain's card could move onto `CardEntity` once the six payloads confirm it
  is identical (OQ3), but `images` never can: it would have to be typed
  `list[CardImage]`, and narrowing it per domain to
  `list[CardImage[PokemonModel]]` is an override mypy rejects, because `list`
  does not accept a narrower item type in a subclass.
- **The kind base comes first** in the class's parents. Field order is
  unchanged either way, since kind bases add no fields, but the convention
  makes the declaration read as "a card, in the Pokemon domain".

The payoff is a bound for generic code. A function or resource that works on
any domain's card is written once against the kind:

```python
def first_card[C: CardEntity](cards: list[C]) -> C: ...

class CardResource[C: CardEntity]: ...   # the core/cards.py contract
```

### Shared models are scoped by subscription

A shared model is written once, domain-neutral, as a `SharedModel`. A domain
model scopes it by subscripting it with the domain's base:

```python
class CardImage[D: DomainModel](SharedModel):
    type: ImageType | None = None
    small: HttpUrl
    medium: HttpUrl
    large: HttpUrl


class PokemonCard(PokemonModel):
    images: list[CardImage[PokemonModel]]


class LorcanaCard(LorcanaModel):
    images: list[CardImage[LorcanaModel]]
```

`CardImage[PokemonModel]` returns a class that subclasses both `CardImage` and
`PokemonModel`. It is built the first time it is used and cached, so every
later subscription returns the same class. No `PokemonCardImage` is declared
anywhere.

### Shared models with more type arguments

Some shared structures differ by domain in a type, not only in their domain.
A card variant is the case that exists today: every domain's variant has the
same images, marketplaces, population reports and prices, but `name` is each
domain's own `Variant` enum (`pokemon.Variant` is not `one_piece.Variant`).
That is a true generic, and `SharedModel` scopes it the same way:

```python
class CardVariant[D: DomainModel, V: Enum](SharedModel):
    name:           V
    images:         list[CardImage[D]]
    marketplaces:   list[CardMarketplace[D]]
    pop_reports:    list[PopulationReport[D]] = Field(default_factory=list)
    prices:         list[CardPrice[D]]


# Pokemon's variant is exactly the shared shape: an alias, no class.
PokemonCardVariant = CardVariant[PokemonModel, pokemon.Variant]


# One Piece adds a field, so it subclasses its scoped variant.
class OnePieceCardVariant(CardVariant[OnePieceModel, one_piece.Variant]):
    printings: list[str]
```

Four rules:

- **The domain base is always the first type argument.** It is how
  `SharedModel` finds the domain, and the guard refuses a subscription whose
  first argument is not one: `CardVariant[pokemon.Variant, PokemonModel]` is a
  `TypeError`.
- **`D` scopes the nested shared models too.** Pydantic fills in
  `list[CardImage[D]]` by subscripting `CardImage` again once `D` is known, so
  a Pokemon variant's images are `CardImage[PokemonModel]` and its prices
  `CardPrice[PokemonModel]`, the same cached classes as anywhere else. The
  domain is written once, at the top.
- **Alias when a domain's shape is exactly the shared one; subclass only when
  the domain adds fields.** `PokemonCardVariant` is the generated class under
  its existing public name. `OnePieceCardVariant` is a real class because One
  Piece has `printings`; it is not an empty wrapper, and it is still a
  `OnePieceModel` and a `CardVariant`.
- **Every shared model nested inside one that takes `D` must itself take
  `D`.** That is the price of the automatic scoping, and it is one type
  parameter per shared model.

mypy follows the substitution: on a `PokemonCardVariant`, `name` is
`pokemon.Variant` and `images` is `list[CardImage[PokemonModel]]`.

### How `SharedModel` does it

`SharedModel` overrides `__class_getitem__`, the method Python calls for
`CardImage[...]`. It looks at the first type argument, and has three branches:

| First argument | Result |
|---|---|
| A domain base (`PokemonModel`, `LorcanaModel`, ...) | Pydantic parametrises the class with all the arguments, filling in every field; then a subclass of that and the domain base is built, cached and returned |
| A `TypeVar` | passed through to Pydantic's own generics, so `CardImage[D]` works inside another generic such as `CardVariant`; Pydantic subscripts again once `D` is known, which lands in the first branch |
| Anything else (`DomainModel`, a kind base, a concrete model, an enum, `ScrydexModel`, `int`, ...) | `TypeError` at import |

The third branch is a guard. Pydantic does not enforce the `D: DomainModel`
bound, so without it `list[CardImage[DomainModel]]` would quietly build images
that belong to no domain, and `list[CardImage[PokemonCard]]` images carrying a
card's fields, and nothing would fail until much later, far from the cause.
With it, the typo fails when the module is imported, at the line that made
it. A type checker catches `CardImage[ScrydexModel]` and
`CardImage[CardEntity]` through the bound, but not `CardImage[DomainModel]` or
`CardImage[PokemonCard]`, which both satisfy it; only the runtime guard
does.

A **domain base** is defined exactly: a direct child of `DomainModel`.

```python
def is_domain_base(candidate: Any) -> bool:
    return isinstance(candidate, type) and DomainModel in candidate.__bases__
```

That one test refuses `DomainModel` itself (no domain), every kind base (not a
`DomainModel` at all), and every concrete model such as `PokemonCard` (a
grandchild). The last case is not hypothetical. An earlier version of the
guard accepted any subclass of `DomainModel`, and `CardImage[PokemonCard]`
built an image class that inherited the card's `id` and `images` fields.

Each generated class records its origin in a `__scope__` class attribute:
the shared model and its type arguments, such as
`(CardVariant, (PokemonModel, pokemon.Variant))`. Pydantic ignores dunder names, so it is not a
field. `SharedModel.__reduce__` uses it so that pickling works:

- Pickle saves a class by its module and name and looks it up on load. A class
  built by subscription has no name in any module, so by default the lookup
  fails.
- `__reduce__` saves the shared model, its type arguments and the instance's
  state instead. A module-level `_restore_scoped` subscripts again on load,
  which returns the same cached class, and restores the state into it.
- An unscoped `CardImage`, and a real subclass such as `OnePieceCardVariant`,
  have no `__scope__` of their own and pickle the normal way.

The generated class is named after its subscription, so a repr reads
`CardImage[PokemonModel](url=...)` or
`CardVariant[PokemonModel, Variant](name=...)`.

### Usage

```python
image = some_card.images[0]

isinstance(image, CardImage)      # True: still the shared type
isinstance(image, PokemonModel)   # True: and a Pokemon one
isinstance(image, ScrydexModel)   # True: and an SDK model
isinstance(image, CardEntity)     # False: an image is not a card

isinstance(card, CardEntity)                                   # any domain's card
isinstance(card, CardEntity) and isinstance(card, PokemonModel)  # a Pokemon card

isinstance(variant, CardVariant) and isinstance(variant, PokemonModel)  # a Pokemon variant

match model:
    case CardEntity():
        ...
    case ExpansionEntity():
        ...
```

Code that does not care about the domain keeps annotating with `CardImage`,
and every scoped version is accepted. A `CardImage` built directly, with no
subscription, is a `ScrydexModel` and belongs to no domain.

To ask "is this a Pokemon variant?", combine the shared model with the domain
base, as above, rather than testing against `PokemonCardVariant`: both work at
runtime, but mypy rejects a subscription, or an alias for one, inside
`isinstance` (see Limitations).

## Verified

`checks.py` runs 121 checks against `sketch.py` on Pydantic 2.13.5, all
passing, and `mypy` reports no issues on either file.

| Section | What it establishes |
|---|---|
| Cards | each card belongs to its own domain and no other; cards are `DomainModel`s and `ScrydexModel`s, not shared models |
| Kinds | cards are `CardEntity` instances and not `ExpansionEntity` instances, and the reverse for expansions; expansions belong to their domain; images are not cards; kind bases are `ScrydexModel`s, not `DomainModel`s, and add no fields; `is_domain_base` accepts only `PokemonModel` and `LorcanaModel` |
| Entities | cards and expansions are `EntityModel`s and images are not; `EntityModel` is a `ScrydexModel`, not a `DomainModel` or `SharedModel`, and adds no fields; an entity's fields are unchanged; an `EntityModel`-bound generic accepts any kind from any domain; the MRO reads kind, entity, then domain |
| Both axes together | kind and domain are named correctly for cards, expansions, scoped and plain images; the two checks together narrow to exactly one class; a `CardEntity`-bound generic accepts any domain's cards; field order, dumps and pickling are unaffected by the kind base |
| Images from cards | an image is an instance of its card's domain and no other, and is still a `CardImage`, `SharedModel`, `DomainModel` and `ScrydexModel` |
| Subscription | one cached class per domain; Pokemon and Lorcana get different classes; each subclasses `CardImage` and its domain only |
| Unscoped `CardImage` | a `ScrydexModel`, not a `DomainModel` |
| Variants | the Pokemon alias is the cached class and is named after both arguments; Pokemon and One Piece variants are different classes; a variant belongs to its domain only, is a `CardVariant` and `SharedModel`, and is not an entity; `name` validates into the domain's own enum and the other domain's values are rejected; nested images and prices are scoped from the variant's domain, to the same cached classes as anywhere else; `prices` defaults to empty |
| A domain that adds fields | `OnePieceCardVariant` is a `OnePieceModel` and not a `PokemonModel`, has its scoped variant in its MRO, is a `CardVariant`; its fields are the shared ones plus `printings`, in order, while Pokemon's are the shared ones only; `printings` is required; the two-axis check (shared model and domain base) works for both |
| Variants: refusals and round trips | `CardVariant[DomainModel, ...]`, a card as the first argument, and the enum first and the domain second are all refused; both variants dump exactly their input; a JSON round trip keeps the class and the images' domain; both pickle, the scoped one into a fresh process |
| Bad subscriptions | `DomainModel`, `ScrydexModel`, `int`, `EntityModel`, `CardEntity`, `ExpansionEntity`, `PokemonCard` and `PokemonExpansion` raise `TypeError`; a `TypeVar` still works |
| Validation | a dict validates into the scoped class; a scoped instance is accepted; a plain `CardImage`, another domain's image, a missing `url` and a missing `images` field are rejected; an empty list is accepted |
| Serialisation | the dump matches the input; scoped, plain and other-domain images dump identically; a JSON round trip keeps the domain |
| Equality and copying | equal only within a domain; `model_copy` and `deepcopy` keep the class |
| Pattern matching | `match` picks the right domain; a plain image matches none |
| Pickling | a scoped image and a whole card round-trip with class and domain intact, including into a fresh process; a plain image pickles normally |

## Alternatives Rejected

**A plain Pydantic generic.** `CardImage[D: DomainModel]` with Pydantic's own
`__class_getitem__` is the syntax this design keeps, but on its own it does
not meet S2: parametrising a Pydantic generic builds a class whose parents are
`CardImage` and `ScrydexModel`, never the type argument. Measured:
`isinstance(CardImage[PokemonModel](...), PokemonModel)` is `False`.
`SharedModel` is what makes the type argument a parent.

**A hand-written subclass per domain** (`class PokemonCardImage(CardImage,
PokemonModel): pass`). It works and type checkers see it, but it is an empty
wrapper declared six times for every shared model, adds a public name per
pair, and makes a seventh domain a change in every shared model's file.
Subscription produces the same class with none of the declarations. A
subclass is still the answer when a domain adds fields
(`OnePieceCardVariant`), because then the class carries something of its own.

**A Pydantic generic for the enum, with the domain added by hand**
(`class PokemonCardVariant(CardVariant[pokemon.Variant], PokemonModel)`). It
works without changing `SharedModel`, but every domain names its domain twice,
once in the parents and once implicitly in what the nested models should be,
and the nested images and prices are not scoped unless each is retyped by
hand. Putting the domain first in the one subscription scopes everything from
a single argument.

**A `domain` attribute on the model**, either a `ClassVar[Domain]` or an
instance field set by the parent card. The class hierarchy already says which
domain a model belongs to, and a second record of the same fact is one that
can disagree with it. An instance field would also add a key to every shared
model's JSON and stored body, and would only be set when the model was reached
through a card.

**Kind bases under `DomainModel`** (`class CardEntity(DomainModel)`). It reads
naturally, since every card belongs to some domain, and it would make
`CardEntity` imply `DomainModel` for a type checker. Rejected because it makes
a kind indistinguishable from a domain to anything that asks "is this a
`DomainModel` subclass?", which is exactly the question the subscription
guard has to answer. A concrete card is a `DomainModel` anyway, through its
domain base.

**A `Protocol` for "is a card"** (`runtime_checkable`, requiring `id` and
`images`). Structural checks pass for anything with the right attributes,
including a user's own model, which is the confusion S1 exists to end. The
kind is a fact about the class, so it is declared on the class.

## Compatibility

- **Adding the kind bases changes nothing a user can see** except
  `isinstance` gaining answers: no field, dump, equality or validation
  changes.
- **`isinstance(x, CardImage)` and annotations using `CardImage` keep
  working.** Every scoped version is a subclass.
- **Serialised output is unchanged**, so stored bodies and caches need no
  migration.
- **Equality across domains changes.** Pydantic compares model types, so a
  Pokemon image and a Lorcana image with identical fields are no longer equal,
  and neither equals a plain `CardImage`. This is the intended meaning, but it
  is a change.
- **`PokemonCardVariant` becomes an alias for a generated class.** Imports and
  annotations keep working, and so does `isinstance(x, PokemonCardVariant)` at
  runtime; mypy rejects it inside `isinstance` (see Limitations). Its repr
  changes from `PokemonCardVariant(...)` to `CardVariant[PokemonModel,
  Variant](...)`. `OnePieceCardVariant` stays a real class and does not change
  either way.
- **Building a card by hand with plain `CardImage` instances now fails
  validation.** `PokemonCard(images=[CardImage(...)])` must become
  `PokemonCard(images=[CardImage[PokemonModel](...)])`. Dicts still validate,
  so the SDK's own parsing is unaffected; only users constructing models in
  code are. This is a breaking change and belongs in the v5 changelog.

## Limitations

- **mypy sees `CardImage[PokemonModel]` as a `CardImage`, not as a
  `PokemonModel`.** Fields autocomplete and type-check, and mypy rejects a
  Lorcana image passed to a `PokemonCard`, but it cannot tell statically that
  the image is a `PokemonModel`. At runtime it is.
- **mypy rejects a subscription inside `isinstance` or `issubclass`**, and
  that includes an alias for one: `isinstance(x, CardImage[PokemonModel])` and
  `isinstance(x, PokemonCardVariant)` both raise "Parameterized generics
  cannot be used with class or instance checks", although both work at
  runtime. The domain base, an unsubscripted shared model and a real subclass
  such as `OnePieceCardVariant` are all accepted, which is why Usage combines
  `CardVariant` with `PokemonModel` instead. OQ7 asks whether that is enough.
- **Nothing ties a variant enum to its domain.** `CardVariant[PokemonModel,
  one_piece.Variant]` is accepted. Each domain declares its own alias or
  subclass once, so the mistake has one place to happen, but no check catches
  it.
- **Generated names do not show which `Variant` enum.** Both domains' enums
  are called `Variant`, so a repr reads `CardVariant[PokemonModel, Variant]`.
  The domain keeps them apart; the enum's module does not appear.
- **The cache lives for the process.** It holds one class per shared model
  per domain, a few dozen at most, and never grows past that.

## Roadmap

1. Add `ScrydexModel` and `DomainModel`, and rebase each domain's base model
   on `DomainModel`. No behaviour change.
2. Rebase every model that belongs to no domain (`AccountUsage`, etc.) on
   `ScrydexModel`. No behaviour change.
3. Add `EntityModel` and the kind bases under it (OQ4 settles the set), and
   put one first in each concrete model's parents: `PokemonCard(CardEntity, PokemonModel)`. No
   behaviour change. Rebind the card contract in `core/cards.py` to
   `C: CardEntity`.
4. Add `SharedModel`, `is_domain_base` and `_restore_scoped` as in
   `sketch.py`, and rebase the shared models on it, declaring each as
   generic over `D: DomainModel`. No behaviour change: nothing is subscripted
   yet.
5. Retype each domain's fields to the scoped form,
   `list[CardImage[PokemonModel]]`. This step contains the breaking change.
6. Replace each domain's variant model with `CardVariant[D, V]`: an alias
   where the shape is the shared one, a subclass where the domain adds fields.
   The public names stay.
7. Export `ScrydexModel`, `DomainModel`, `EntityModel`, the kind bases and
   `SharedModel` from the public surface, and move the playground's checks into the test suite,
   run over all six domains.

## Open Questions

**OQ1: Which shared models are scoped?** `CardImage` is the example. The same
reasoning applies to every shared model that hangs off a card: prices,
marketplaces, population reports, grade counts. Every one nested inside
`CardVariant` must be scoped, since `CardVariant` passes its `D` down to them.
List them before step 4.

**OQ2: Is `SharedModel` public?** Users need `ScrydexModel`, `DomainModel`
and the kind bases for `isinstance` checks. `SharedModel` is only needed by
someone writing a shared model of their own; it can stay internal unless that
is a use case.

**OQ3: Does `CardEntity` carry any fields?** It is a marker in this design.
`id` and `name` are candidates if all six domains' recorded card payloads
carry them with the same type and meaning; `images` is ruled out (see "Kinds
are a second axis"). Check the payloads before step 3.

**OQ4: Which kinds?** `CardEntity` and `ExpansionEntity` are shown. The API
also returns sealed products and listings. A kind base for every top-level
record the API returns makes it one rule rather than a one-off, and each
follows the suffix rule: `ProductEntity`, and `ListingEntity` if a listing
turns out to be a record with an identity of its own. Settle the list before
step 3.

**OQ5: Does any existing class already use these names?** The storage layer
already speaks of entities (the entity store). Search it for a `CardEntity`,
`ExpansionEntity` or similar before step 3; a storage type and a model kind
sharing a name would be two different things under one word.

**OQ6: What bounds `V`?** The sketch uses `V: Enum`. If the SDK's `Variant`
enums subclass `ScrydexEnum` (for tolerating unknown values), bound it as
`V: ScrydexEnum` so the type checker refuses anything that is not an SDK
enum.

**OQ7: Should `PokemonCardVariant` be a real class after all?** As an alias it
is the generated class, which keeps one class per subscription, but mypy will
not accept it inside `isinstance`. Declaring it as
`class PokemonCardVariant(CardVariant[PokemonModel, pokemon.Variant]): pass`
fixes that for type checkers, at the cost of an empty subclass and a second
class alongside the subscription's own (a field typed with the subscription
would not produce `PokemonCardVariant` instances). The sketch keeps the
alias; decide before step 6, since the public name's behaviour depends on it.