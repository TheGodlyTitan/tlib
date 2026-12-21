"""Checks for sketch.py: every behaviour model-generics.md claims.

Run from this folder: python checks.py. Exits non-zero if any check fails.
"""

from __future__ import annotations

import copy
import pickle
import sys
from typing import Any, TypeVar

from pydantic import ValidationError

from sketch import (
    _CardVariant,
    CardEntity,
    CardImage,
    CardPrice,
    CardVariant,
    DomainModel,
    EntityModel,
    ExpansionEntity,
    LorcanaCard,
    LorcanaExpansion,
    LorcanaModel,
    OnePieceCard,
    OnePieceModel,
    OnePieceVariant,
    PokemonCard,
    PokemonExpansion,
    PokemonModel,
    PokemonVariant,
    ScrydexModel,
    SharedModel,
    is_domain_base,
)


# --- Usage: how calling code reads the two axes -------------------------------


def describe(model: ScrydexModel) -> str:
    """Name a model's kind and domain from its classes alone."""
    match model:
        case CardEntity():
            kind = "card"
        case ExpansionEntity():
            kind = "expansion"
        case _:
            kind = "other"
    match model:
        case PokemonModel():
            domain = "pokemon"
        case LorcanaModel():
            domain = "lorcana"
        case OnePieceModel():
            domain = "one piece"
        case _:
            domain = "none"
    return f"{domain} {kind}"


def first_card[C: CardEntity](cards: list[C]) -> C:
    """A function generic over any domain's card: the bound is CardEntity."""
    return cards[0]


def entity_kinds[E: EntityModel](entities: list[E]) -> list[str]:
    """A function generic over any entity of any kind and domain."""
    return [describe(entity) for entity in entities]


# --- Check helpers -----------------------------------------------------------

RESULTS: list[tuple[str, bool]] = []


def check(label: str, condition: bool) -> None:
    """Record one test. Every check is written so that True means pass."""
    RESULTS.append((label, condition))
    print(f"  [{'PASS' if condition else 'FAIL'}] {label}")


def rejects(build: Any) -> bool:
    """True if `build()` raises a ValidationError."""
    try:
        build()
    except ValidationError:
        return True
    return False


def refuses(argument: Any) -> bool:
    """True if `CardImage[argument]` raises a TypeError."""
    try:
        CardImage[argument]
    except TypeError:
        return True
    return False


def refuses_args(shared: Any, args: tuple[Any, ...]) -> bool:
    """True if `shared[args]` raises a TypeError."""
    try:
        shared[args]
    except TypeError:
        return True
    return False


def section(title: str) -> None:
    print(f"\n{title}")


URL = "https://x.io/a.png"
POKEMON_VARIANT = {
    "name": "holofoil",
    "images": [{"url": URL}],
    "prices": [{"market": 14.88}],
}
ONE_PIECE_VARIANT = {
    "name": "altArt",
    "images": [{"url": URL}],
    "prices": [],
    "printings": ["OP01"],
}
POKEMON = {"id": "base1-4", "images": [{"url": URL}], "variants": [POKEMON_VARIANT]}
ONE_PIECE = {
    "id": "OP01-001",
    "images": [{"url": URL}],
    "variants": [ONE_PIECE_VARIANT],
}
LORCANA = {"id": "1-1", "images": [{"url": URL}]}
POKEMON_SET = {"id": "base1", "name": "Base"}
LORCANA_SET = {"id": "1", "name": "The First Chapter"}

# The two scoped variant classes, named here only to keep the checks readable.
# The sketch itself names neither: each card's field uses the subscription.
PokemonScopedVariant = CardVariant[PokemonModel, PokemonVariant]
OnePieceScopedVariant = _CardVariant[OnePieceModel, OnePieceVariant]


if __name__ == "__main__":
    pokemon_card = PokemonCard.model_validate(POKEMON)
    one_piece_card = OnePieceCard.model_validate(ONE_PIECE)
    lorcana_card = LorcanaCard.model_validate(LORCANA)
    pokemon_image = pokemon_card.images[0]
    lorcana_image = lorcana_card.images[0]
    plain_image: CardImage[Any] = CardImage(url=URL)
    pokemon_set = PokemonExpansion.model_validate(POKEMON_SET)
    lorcana_set = LorcanaExpansion.model_validate(LORCANA_SET)

    section("Cards belong to their own domain, and only that one")
    check("PokemonCard is a PokemonModel", isinstance(pokemon_card, PokemonModel))
    check(
        "PokemonCard is not a LorcanaModel", not isinstance(pokemon_card, LorcanaModel)
    )
    check("LorcanaCard is a LorcanaModel", isinstance(lorcana_card, LorcanaModel))
    check(
        "LorcanaCard is not a PokemonModel", not isinstance(lorcana_card, PokemonModel)
    )
    check(
        "cards are DomainModels",
        isinstance(pokemon_card, DomainModel) and isinstance(lorcana_card, DomainModel),
    )
    check(
        "cards are ScrydexModels",
        isinstance(pokemon_card, ScrydexModel)
        and isinstance(lorcana_card, ScrydexModel),
    )
    check("cards are not shared models", not isinstance(pokemon_card, SharedModel))

    section("Kinds: what a model is, on its own axis")
    check(
        "cards are CardEntity instances",
        isinstance(pokemon_card, CardEntity) and isinstance(lorcana_card, CardEntity),
    )
    check(
        "cards are not ExpansionEntity instances",
        not isinstance(pokemon_card, ExpansionEntity),
    )
    check(
        "expansions are ExpansionEntity instances",
        isinstance(pokemon_set, ExpansionEntity)
        and isinstance(lorcana_set, ExpansionEntity),
    )
    check(
        "expansions are not CardEntity instances",
        not isinstance(pokemon_set, CardEntity),
    )
    check(
        "expansions belong to their domain",
        isinstance(pokemon_set, PokemonModel)
        and not isinstance(pokemon_set, LorcanaModel),
    )
    check(
        "expansions are DomainModels and ScrydexModels",
        isinstance(pokemon_set, DomainModel) and isinstance(pokemon_set, ScrydexModel),
    )
    check(
        "a scoped image is not a CardEntity", not isinstance(pokemon_image, CardEntity)
    )
    check("a plain image is not a CardEntity", not isinstance(plain_image, CardEntity))
    check(
        "CardEntity and ExpansionEntity are EntityModels",
        issubclass(CardEntity, EntityModel)
        and issubclass(ExpansionEntity, EntityModel),
    )
    check(
        "CardEntity and ExpansionEntity are ScrydexModels",
        issubclass(CardEntity, ScrydexModel)
        and issubclass(ExpansionEntity, ScrydexModel),
    )
    check(
        "kind bases are not DomainModels: they name no domain",
        not issubclass(CardEntity, DomainModel)
        and not issubclass(ExpansionEntity, DomainModel),
    )
    check(
        "kind bases add no fields",
        CardEntity.model_fields == {} and ExpansionEntity.model_fields == {},
    )
    check(
        "is_domain_base: PokemonModel and LorcanaModel only",
        [
            is_domain_base(t)
            for t in (
                PokemonModel,
                LorcanaModel,
                DomainModel,
                EntityModel,
                CardEntity,
                PokemonCard,
                ScrydexModel,
            )
        ]
        == [True, True, False, False, False, False, False],
    )

    section("Entities: a record, as opposed to a part of one")
    check(
        "cards are EntityModels",
        isinstance(pokemon_card, EntityModel) and isinstance(lorcana_card, EntityModel),
    )
    check(
        "expansions are EntityModels",
        isinstance(pokemon_set, EntityModel) and isinstance(lorcana_set, EntityModel),
    )
    check(
        "a scoped image is not an EntityModel",
        not isinstance(pokemon_image, EntityModel),
    )
    check(
        "a plain image is not an EntityModel", not isinstance(plain_image, EntityModel)
    )
    check("EntityModel is a ScrydexModel", issubclass(EntityModel, ScrydexModel))
    check(
        "EntityModel is not a DomainModel: it names no domain",
        not issubclass(EntityModel, DomainModel),
    )
    check(
        "EntityModel is not a SharedModel, and SharedModel is not an EntityModel",
        not issubclass(EntityModel, SharedModel)
        and not issubclass(SharedModel, EntityModel),
    )
    check("EntityModel adds no fields", EntityModel.model_fields == {})
    check(
        "an entity's fields are its own, unchanged",
        list(PokemonCard.model_fields) == ["id", "images", "variants"]
        and list(PokemonExpansion.model_fields) == ["id", "name"],
    )
    check(
        "an EntityModel-bound generic accepts any kind from any domain",
        entity_kinds([pokemon_card, lorcana_set])
        == ["pokemon card", "lorcana expansion"],
    )
    check(
        "the MRO reads kind, entity, then domain",
        [c.__name__ for c in PokemonCard.__mro__[:5]]
        == ["PokemonCard", "CardEntity", "EntityModel", "PokemonModel", "DomainModel"],
    )

    section("Both axes together")
    check("describe(Pokemon card)", describe(pokemon_card) == "pokemon card")
    check("describe(Lorcana card)", describe(lorcana_card) == "lorcana card")
    check("describe(Pokemon expansion)", describe(pokemon_set) == "pokemon expansion")
    check("describe(Lorcana expansion)", describe(lorcana_set) == "lorcana expansion")
    check(
        "describe(scoped image): a domain, no kind",
        describe(pokemon_image) == "pokemon other",
    )
    check("describe(plain image): neither", describe(plain_image) == "none other")
    check(
        "domain and kind narrow to exactly one class",
        [
            type(m).__name__
            for m in (pokemon_card, lorcana_card, pokemon_set, lorcana_set)
            if isinstance(m, CardEntity) and isinstance(m, PokemonModel)
        ]
        == ["PokemonCard"],
    )
    check(
        "a CardEntity-bound generic accepts any domain's cards",
        first_card([pokemon_card]) is pokemon_card
        and first_card([lorcana_card]) is lorcana_card,
    )
    check(
        "field order is unchanged by the kind base",
        list(PokemonCard.model_fields) == ["id", "images", "variants"],
    )
    check(
        "an expansion dumps exactly its input", pokemon_set.model_dump() == POKEMON_SET
    )
    check(
        "an expansion survives pickling",
        pickle.loads(pickle.dumps(pokemon_set)) == pokemon_set,
    )

    section("An image from a card belongs to that card's domain")
    check("Pokemon image is a PokemonModel", isinstance(pokemon_image, PokemonModel))
    check(
        "Pokemon image is not a LorcanaModel",
        not isinstance(pokemon_image, LorcanaModel),
    )
    check("Lorcana image is a LorcanaModel", isinstance(lorcana_image, LorcanaModel))
    check(
        "Lorcana image is not a PokemonModel",
        not isinstance(lorcana_image, PokemonModel),
    )
    check(
        "images are still CardImages",
        isinstance(pokemon_image, CardImage) and isinstance(lorcana_image, CardImage),
    )
    check("images are SharedModels", isinstance(pokemon_image, SharedModel))
    check("images are DomainModels", isinstance(pokemon_image, DomainModel))
    check("images are ScrydexModels", isinstance(pokemon_image, ScrydexModel))
    check(
        "image's class is exactly CardImage[PokemonModel]",
        type(pokemon_image) is CardImage[PokemonModel],
    )

    section("Subscription builds one class per domain, and reuses it")
    check(
        "CardImage[PokemonModel] is the same class every time",
        CardImage[PokemonModel] is CardImage[PokemonModel],
    )
    check(
        "Pokemon and Lorcana variants are different classes",
        CardImage[PokemonModel] is not CardImage[LorcanaModel],
    )
    check(
        "the variant subclasses CardImage",
        issubclass(CardImage[PokemonModel], CardImage),
    )
    check(
        "the variant subclasses PokemonModel",
        issubclass(CardImage[PokemonModel], PokemonModel),
    )
    check(
        "the variant does not subclass LorcanaModel",
        not issubclass(CardImage[PokemonModel], LorcanaModel),
    )
    check(
        "the variant is named CardImage[PokemonModel]",
        CardImage[PokemonModel].__name__ == "CardImage[PokemonModel]",
    )

    section("An unscoped CardImage belongs to no domain")
    check("plain CardImage is a ScrydexModel", isinstance(plain_image, ScrydexModel))
    check(
        "plain CardImage is not a DomainModel", not isinstance(plain_image, DomainModel)
    )
    check(
        "plain CardImage is not a PokemonModel",
        not isinstance(plain_image, PokemonModel),
    )

    section("Subscripting with something that is not a concrete domain")
    check("CardImage[DomainModel] is refused: it names no domain", refuses(DomainModel))
    check(
        "CardImage[ScrydexModel] is refused: not a domain base", refuses(ScrydexModel)
    )
    check("CardImage[int] is refused", refuses(int))
    check(
        "CardImage[CardEntity] is refused: a kind names no domain", refuses(CardEntity)
    )
    check(
        "CardImage[ExpansionEntity] is refused: a kind names no domain",
        refuses(ExpansionEntity),
    )
    check(
        "CardImage[EntityModel] is refused: an entity names no domain",
        refuses(EntityModel),
    )
    check(
        "CardImage[PokemonCard] is refused: a card is not a domain base",
        refuses(PokemonCard),
    )
    check(
        "CardImage[PokemonExpansion] is refused: nor is an expansion",
        refuses(PokemonExpansion),
    )
    U = TypeVar("U", bound=DomainModel)
    check(
        "CardImage[TypeVar] still works (falls through to Pydantic)",
        CardImage[U] is not None,  # type: ignore[valid-type]
    )

    section("Shared models with more type arguments: CardVariant")
    pokemon_variant = pokemon_card.variants[0]
    one_piece_variant = one_piece_card.variants[0]
    check(
        "a Pokemon card's variant is CardVariant[PokemonModel, PokemonVariant]",
        type(pokemon_variant) is CardVariant[PokemonModel, PokemonVariant],
    )
    check(
        "the subscription is cached: the same class every time",
        CardVariant[PokemonModel, PokemonVariant]
        is CardVariant[PokemonModel, PokemonVariant],
    )
    check(
        "the generated class is named after both arguments",
        PokemonScopedVariant.__name__ == "CardVariant[PokemonModel, PokemonVariant]",
    )
    check(
        "Pokemon and One Piece variants are different classes",
        type(pokemon_variant) is not type(one_piece_variant),
    )
    check(
        "a Pokemon variant is a PokemonModel, not a OnePieceModel",
        isinstance(pokemon_variant, PokemonModel)
        and not isinstance(pokemon_variant, OnePieceModel),
    )
    check(
        "a Pokemon variant is a CardVariant and a SharedModel",
        isinstance(pokemon_variant, CardVariant)
        and isinstance(pokemon_variant, SharedModel),
    )
    check(
        "a variant is not an entity: it is part of a card",
        not isinstance(pokemon_variant, EntityModel),
    )
    check(
        "name validates into the domain's own enum",
        pokemon_variant.name is PokemonVariant.HOLOFOIL
        and one_piece_variant.name is OnePieceVariant.ALT_ART,
    )
    check(
        "a One Piece variant name is rejected inside a Pokemon card",
        rejects(
            lambda: PokemonCard.model_validate(
                {**POKEMON, "variants": [{**POKEMON_VARIANT, "name": "altArt"}]}
            )
        ),
    )
    check(
        "a Pokemon variant name is rejected inside a One Piece card",
        rejects(
            lambda: OnePieceCard.model_validate(
                {**ONE_PIECE, "variants": [{**ONE_PIECE_VARIANT, "name": "holofoil"}]}
            )
        ),
    )
    check(
        "nested images are scoped from the variant's domain",
        type(pokemon_variant.images[0]) is CardImage[PokemonModel]
        and type(one_piece_variant.images[0]) is CardImage[OnePieceModel],
    )
    check(
        "nested prices are scoped from the variant's domain",
        type(pokemon_variant.prices[0]) is CardPrice[PokemonModel],
    )
    check(
        "a nested image is the same class as one scoped directly",
        type(pokemon_variant.images[0]) is type(pokemon_image),
    )
    check(
        "prices default to an empty list",
        PokemonScopedVariant.model_validate({"name": "normal", "images": []}).prices
        == [],
    )
    check(
        "a card with no variants is accepted",
        PokemonCard.model_validate({**POKEMON, "variants": []}).variants == [],
    )

    section("A domain that adds fields: One Piece's _CardVariant")
    check(
        "a One Piece card's variant is _CardVariant[OnePieceModel, OnePieceVariant]",
        type(one_piece_variant) is _CardVariant[OnePieceModel, OnePieceVariant],
    )
    check(
        "_CardVariant keeps both type parameters from CardVariant",
        len(_CardVariant.__pydantic_generic_metadata__["parameters"]) == 2,
    )
    check(
        "a One Piece variant is a OnePieceModel, not a PokemonModel",
        isinstance(one_piece_variant, OnePieceModel)
        and not isinstance(one_piece_variant, PokemonModel),
    )
    check(
        "a One Piece variant is a _CardVariant and a CardVariant",
        isinstance(one_piece_variant, _CardVariant)
        and isinstance(one_piece_variant, CardVariant),
    )
    check(
        "a Pokemon variant is not a _CardVariant",
        not isinstance(pokemon_variant, _CardVariant),
    )
    check(
        "_CardVariant[...] is not the plain CardVariant[...] for the same arguments",
        _CardVariant[OnePieceModel, OnePieceVariant]
        is not CardVariant[OnePieceModel, OnePieceVariant],
    )
    check(
        "the two-axis check works for any variant: CardVariant and a domain base",
        isinstance(pokemon_variant, CardVariant)
        and isinstance(pokemon_variant, PokemonModel)
        and isinstance(one_piece_variant, CardVariant)
        and isinstance(one_piece_variant, OnePieceModel),
    )
    check(
        "its fields are the shared ones plus printings, in that order",
        list(OnePieceScopedVariant.model_fields)
        == ["name", "images", "prices", "printings"],
    )
    check(
        "the Pokemon variant has the shared fields only",
        list(PokemonScopedVariant.model_fields) == ["name", "images", "prices"],
    )
    check(
        "printings is required",
        rejects(
            lambda: OnePieceCard.model_validate(
                {
                    **ONE_PIECE,
                    "variants": [
                        {k: v for k, v in ONE_PIECE_VARIANT.items() if k != "printings"}
                    ],
                }
            )
        ),
    )
    check(
        "a One Piece card is a CardEntity and a OnePieceModel",
        isinstance(one_piece_card, CardEntity)
        and isinstance(one_piece_card, OnePieceModel),
    )
    check("describe(One Piece card)", describe(one_piece_card) == "one piece card")

    section("Variants: refused subscriptions, serialisation and pickling")
    check(
        "CardVariant[DomainModel, ...] is refused: it names no domain",
        refuses_args(CardVariant, (DomainModel, PokemonVariant)),
    )
    check(
        "the domain must come first: CardVariant[PokemonVariant, PokemonModel]",
        refuses_args(CardVariant, (PokemonVariant, PokemonModel)),
    )
    check(
        "CardVariant[PokemonCard, ...] is refused: a card is not a domain base",
        refuses_args(CardVariant, (PokemonCard, PokemonVariant)),
    )
    check(
        "the subclass inherits the guard: _CardVariant[OnePieceVariant, ...]",
        refuses_args(_CardVariant, (OnePieceVariant, OnePieceModel)),
    )
    check(
        "a Pokemon variant dumps exactly its input",
        pokemon_variant.model_dump(mode="json") == POKEMON_VARIANT,
    )
    check(
        "a One Piece variant dumps exactly its input",
        one_piece_variant.model_dump(mode="json") == ONE_PIECE_VARIANT,
    )
    check(
        "a One Piece card dumps exactly its input",
        one_piece_card.model_dump(mode="json") == ONE_PIECE,
    )
    round_tripped = OnePieceCard.model_validate_json(one_piece_card.model_dump_json())
    check(
        "a JSON round trip keeps the variant's class and its images' domain",
        type(round_tripped.variants[0]) is OnePieceScopedVariant
        and isinstance(round_tripped.variants[0].images[0], OnePieceModel),
    )
    check(
        "a Pokemon variant survives pickling, with its class",
        type(pickle.loads(pickle.dumps(pokemon_variant))) is PokemonScopedVariant
        and pickle.loads(pickle.dumps(pokemon_variant)) == pokemon_variant,
    )
    check(
        "a One Piece variant survives pickling, with its class",
        type(pickle.loads(pickle.dumps(one_piece_variant))) is OnePieceScopedVariant
        and pickle.loads(pickle.dumps(one_piece_variant)) == one_piece_variant,
    )
    check(
        "a One Piece card survives pickling, variants included",
        pickle.loads(pickle.dumps(one_piece_card)) == one_piece_card,
    )

    section("Validation")
    check(
        "a dict validates into the scoped image",
        type(PokemonCard.model_validate(POKEMON).images[0]) is CardImage[PokemonModel],
    )
    check(
        "an already-scoped Pokemon image is accepted",
        not rejects(
            lambda: PokemonCard(
                id="x", images=[CardImage[PokemonModel](url=URL)], variants=[]
            )
        ),
    )
    check(
        "a plain CardImage instance is rejected (breaking change)",
        rejects(lambda: PokemonCard(id="x", images=[CardImage(url=URL)], variants=[])),
    )
    check(
        "a Lorcana image is rejected by a Pokemon card",
        # Deliberately the wrong domain: mypy flags this line too, hence the ignore.
        rejects(
            lambda: PokemonCard(
                id="x",
                images=[CardImage[LorcanaModel](url=URL)],  # type: ignore[list-item]
                variants=[],
            )
        ),
    )
    check(
        "an image with no url is rejected",
        rejects(
            lambda: PokemonCard.model_validate(
                {"id": "x", "images": [{}], "variants": []}
            )
        ),
    )
    check(
        "a card with no images field is rejected",
        rejects(lambda: PokemonCard.model_validate({"id": "x", "variants": []})),
    )
    check(
        "an empty image list is accepted",
        PokemonCard.model_validate({"id": "x", "images": [], "variants": []}).images
        == [],
    )

    section("Serialisation is unchanged by scoping")
    check(
        "model_dump matches the input", pokemon_card.model_dump(mode="json") == POKEMON
    )
    check(
        "a scoped and a plain image dump the same",
        pokemon_image.model_dump() == plain_image.model_dump(),
    )
    check(
        "Pokemon and Lorcana images dump the same",
        pokemon_image.model_dump_json() == lorcana_image.model_dump_json(),
    )
    round_trip = PokemonCard.model_validate_json(pokemon_card.model_dump_json())
    check("a JSON round trip gives an equal card", round_trip == pokemon_card)
    check(
        "a JSON round trip keeps the image's domain",
        isinstance(round_trip.images[0], PokemonModel),
    )

    section("Equality and copying")
    check(
        "same domain, same fields: equal",
        CardImage[PokemonModel](url=URL) == CardImage[PokemonModel](url=URL),
    )
    check("different domains, same fields: not equal", pokemon_image != lorcana_image)
    check("scoped and plain, same fields: not equal", pokemon_image != plain_image)
    check(
        "model_copy keeps the class",
        type(pokemon_image.model_copy()) is CardImage[PokemonModel],
    )
    check(
        "copy.deepcopy keeps the class",
        type(copy.deepcopy(pokemon_image)) is CardImage[PokemonModel],
    )

    section("Pattern matching")
    match pokemon_image:
        case LorcanaModel():
            matched = "lorcana"
        case PokemonModel():
            matched = "pokemon"
        case _:
            matched = "none"
    check("match picks the Pokemon case for a Pokemon image", matched == "pokemon")
    match plain_image:
        case DomainModel():
            matched = "domain"
        case _:
            matched = "none"
    check("match finds no domain for a plain image", matched == "none")

    section("Pickling")
    unpickled_image = pickle.loads(pickle.dumps(pokemon_image))
    check("a scoped image survives pickling", unpickled_image == pokemon_image)
    check(
        "an unpickled image keeps its exact class",
        type(unpickled_image) is CardImage[PokemonModel],
    )
    check(
        "an unpickled image keeps its domain", isinstance(unpickled_image, PokemonModel)
    )
    unpickled_card = pickle.loads(pickle.dumps(pokemon_card))
    check(
        "a whole card survives pickling, images included",
        unpickled_card == pokemon_card,
    )
    check(
        "a plain CardImage still pickles normally",
        pickle.loads(pickle.dumps(plain_image)) == plain_image,
    )

    failed = [label for label, ok in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} passed")
    for label in failed:
        print(f"  FAILED: {label}")
    sys.exit(1 if failed else 0)