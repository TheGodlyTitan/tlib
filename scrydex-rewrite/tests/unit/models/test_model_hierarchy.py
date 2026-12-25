"""The model hierarchy: two axes, answered by `isinstance`, over all six
games.

Every model the SDK defines is a `ScrydexModel`, and answers two
independent questions about itself with nothing but its classes:

    tcg     which game?      PokemonModel, LorcanaModel, ...
    kind    what thing?      CardEntity, ExpansionEntity, ...

A shared model -- `CardImage`, `CardVariant` -- is written once,
game-neutral, and scoped to a game by subscription:
``CardImage[PokemonModel]`` is a class that subclasses both, built on
first use and cached, so no `PokemonCardImage` is declared anywhere.

What is asserted here is every behaviour the v5 model-generics design
claims, run over all six games rather than over a sketch's two: that
each axis answers correctly and independently, that the subscription
guard refuses everything that is not a game base, that the game scopes
the nested shared models too, and that none of it changes a field, a
dump, a validation or a pickle.

Offline. The recorded payloads from ``payloads/``, and models built by
hand where no payload carries the shape.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import (
    TYPE_CHECKING,
    TypeVar,
)
import pickle
import copy

from pydantic import ValidationError
import pytest

from scrydex.account import AccountUsage
from scrydex.models import (
    ExpansionEntity,
    ListingEntity,
    ProductEntity,
    ScrydexModel,
    EntityModel,
    SharedModel,
    is_tcg_base,
    CardEntity,
    TCGModel,
)
from scrydex.models import (
    PopulationReport,
    CardMarketplace,
    CardVariant,
    GradeCount,
    PriceTrend,
    CardImage,
    CardPrice,
)

from scrydex import (
    one_piece,
    riftbound,
    lorcana,
    pokemon,
    gundam,
    mtg,
)

from support.cases import with_includes
from support.payloads import (
    stamped,
    payload,
)
from support.prices import POP_REPORT

if TYPE_CHECKING:
    from typing import Any
    from enum import Enum


# The six-game table


@dataclass(frozen=True)
class Case:
    """One game's bases, models, enum and recorded card."""

    name:            str
    base:            type[TCGModel]
    card_model:      type[Any]
    expansion_model: type[Any]
    variant_model:   type[Any]
    variant_enum:    type[Enum]
    payload:         str

    @property
    def card(self) -> dict:
        """Return the stamped response dictionary for the selected game."""
        return stamped(payload(self.payload))

    @property
    def priced_card(self) -> dict:
        """Return a stamped card payload with included market data."""
        return with_includes(self.card)


CASES = [
    Case(
        "pokemon", pokemon.PokemonModel, pokemon.PokemonCard,
        pokemon.PokemonExpansion, pokemon.PokemonCardVariant,
        pokemon.Variant, "card",
    ),
    Case(
        "mtg", mtg.MTGModel, mtg.MTGCard, mtg.MTGExpansion,
        mtg.MTGCardVariant, mtg.Variant, "mtg/card",
    ),
    Case(
        "gundam", gundam.GundamModel, gundam.GundamCard,
        gundam.GundamExpansion, gundam.GundamCardVariant,
        gundam.Variant, "gundam/card",
    ),
    Case(
        "one_piece", one_piece.OnePieceModel, one_piece.OnePieceCard,
        one_piece.OnePieceExpansion, one_piece.OnePieceCardVariant,
        one_piece.Variant, "one_piece/card",
    ),
    Case(
        "lorcana", lorcana.LorcanaModel, lorcana.LorcanaCard,
        lorcana.LorcanaExpansion, lorcana.LorcanaCardVariant,
        lorcana.Variant, "lorcana/card",
    ),
    Case(
        "riftbound", riftbound.RiftboundModel, riftbound.RiftboundCard,
        riftbound.RiftboundExpansion, riftbound.RiftboundCardVariant,
        riftbound.Variant, "riftbound/card",
    ),
]

BY_NAME = {case.name: case for case in CASES}

FACADES = {
    "pokemon": pokemon,
    "mtg": mtg,
    "gundam": gundam,
    "one_piece": one_piece,
    "lorcana": lorcana,
    "riftbound": riftbound,
}

every_tcg = pytest.mark.parametrize(
    "case", CASES, ids=[case.name for case in CASES],
)

TCG_BASES = tuple(case.base for case in CASES)

SCOPED_MODELS = (
    CardImage,
    CardMarketplace,
    PriceTrend,
    CardPrice,
    PopulationReport,
    GradeCount,
)

SHARED_MODELS = (*SCOPED_MODELS, CardVariant)

KIND_BASES = (CardEntity, ExpansionEntity, ProductEntity, ListingEntity)

URL   = "https://images.scrydex.com/x/large.png"
IMAGE = {"type": "front", "small": URL, "medium": URL, "large": URL}
MARKETPLACE = {
    "name": "tcgplayer",
    "product_id": "123456",
    "purchase_url": "https://www.tcgplayer.com/product/123456",
}


def _others(case: Case) -> list[Case]:
    """Every game but this one."""
    return [other for other in CASES if other is not case]


def _card(case: Case) -> Any:
    return case.card_model.model_validate(case.card)


def _priced_card(case: Case) -> Any:
    return case.card_model.model_validate(case.priced_card)


def _graded_card(case: Case) -> Any:
    """A card whose variants carry one of everything.

    Not a recorded shape: four of the six payloads were captured by a
    plan holding no `include`, and none records a population report or a
    marketplace. Built here so the nesting can be asserted for all six.
    """
    raw = case.priced_card
    raw["variants"] = [
        {
            **variant,
            "images": [IMAGE],
            "marketplaces": [MARKETPLACE],
            "pop_reports": [POP_REPORT],
        }
        for variant in raw["variants"]
    ]
    return case.card_model.model_validate(raw)


# The root: every SDK model is a ScrydexModel


@every_tcg
def test_every_model_a_game_exports_is_a_scrydex_model(case: Case) -> None:
    """Require every exported model to inherit the SDK base."""
    facade   = FACADES[case.name]
    exported = [getattr(facade, name) for name in facade.__all__]
    models = [
        name
        for name, value in zip(facade.__all__, exported)
        if isinstance(value, type) and issubclass(value, ScrydexModel)
    ]

    assert models
    assert all(
        issubclass(getattr(facade, name), ScrydexModel) for name in models
    )


def test_a_model_belonging_to_no_game_is_still_a_scrydex_model() -> None:
    """Parse account usage into a model outside the three axes."""
    usage = AccountUsage.model_validate(payload("usage"))

    assert isinstance(usage, ScrydexModel)
    assert not isinstance(usage, TCGModel)
    assert not isinstance(usage, EntityModel)
    assert not isinstance(usage, SharedModel)


# The game axis


@every_tcg
def test_a_card_belongs_to_its_own_game_and_no_other(case: Case) -> None:
    """Identify a card by its game base among the six games."""
    card = _card(case)

    assert isinstance(card, case.base)
    assert isinstance(card, TCGModel)
    assert isinstance(card, ScrydexModel)
    assert not any(isinstance(card, other.base) for other in _others(case))


@every_tcg
def test_an_expansion_belongs_to_its_own_game_and_no_other(
    case: Case,
) -> None:
    """Identify an expansion by its game base among the six games."""
    expansion = case.expansion_model.model_validate(case.card["expansion"])

    assert isinstance(expansion, case.base)
    assert not any(
        isinstance(expansion, other.base) for other in _others(case)
    )


@every_tcg
def test_a_card_is_not_a_shared_model(case: Case) -> None:
    """Keep card records outside the shared model hierarchy."""
    # A card is a record of its own; the shared axis is for its parts.
    assert not isinstance(_card(case), SharedModel)


@every_tcg
def test_a_game_base_is_a_direct_child_of_tcg_model(case: Case) -> None:
    """Recognize each game base as a direct child of the game marker."""
    assert TCGModel in case.base.__bases__
    assert is_tcg_base(case.base)


@every_tcg
def test_a_game_base_adds_no_fields(case: Case) -> None:
    """Represent the game through the class without adding fields."""
    # The class is the only record of the game: no field, nothing in
    # the JSON, nothing in a stored body.
    assert case.base.model_fields == {}


def test_is_tcg_base_accepts_exactly_the_six_game_bases() -> None:
    """Recognize all six game bases."""
    assert all(is_tcg_base(base) for base in TCG_BASES)


@pytest.mark.parametrize(
    "candidate",
    (
        TCGModel,
        ScrydexModel,
        SharedModel,
        EntityModel,
        *KIND_BASES,
        *SHARED_MODELS,
        *(case.card_model for case in CASES),
        *(case.expansion_model for case in CASES),
        int,
        "PokemonModel",
        None,
    ),
    ids=lambda c: getattr(c, "__name__", repr(c)),
)
def test_is_tcg_base_refuses_everything_else(candidate: Any) -> None:
    """Reject non-class arguments, markers and concrete models."""
    # `TCGModel` names no game, a kind base is not a `TCGModel`
    # at all, and a concrete model is a grandchild carrying fields.
    assert not is_tcg_base(candidate)


# The kind axis


@every_tcg
def test_a_card_is_a_card_entity_and_no_other_kind(case: Case) -> None:
    """Identify a card through the card and entity markers."""
    card = _card(case)

    assert isinstance(card, CardEntity)
    assert isinstance(card, EntityModel)
    assert not isinstance(card, ExpansionEntity)
    assert not isinstance(card, ProductEntity)
    assert not isinstance(card, ListingEntity)


@every_tcg
def test_an_expansion_is_an_expansion_entity_and_no_other_kind(
    case: Case,
) -> None:
    """Identify an expansion through the expansion and entity markers."""
    expansion = case.expansion_model.model_validate(case.card["expansion"])

    assert isinstance(expansion, ExpansionEntity)
    assert isinstance(expansion, EntityModel)
    assert not isinstance(expansion, CardEntity)


@pytest.mark.parametrize(
    "model, raw",
    (
        (pokemon.PokemonProduct, "product"),
        (one_piece.OnePieceProduct, "one_piece/product"),
    ),
    ids=("pokemon", "one_piece"),
)
def test_a_product_is_a_product_entity(model: type[Any], raw: str) -> None:
    """Identify a sealed product through the product and entity markers."""
    product = model.model_validate(stamped(payload(raw)))

    assert isinstance(product, ProductEntity)
    assert isinstance(product, EntityModel)
    assert not isinstance(product, CardEntity)


def test_a_listing_is_a_listing_entity() -> None:
    """Identify a Pokemon listing through its game and kind markers."""
    listing = pokemon.PokemonListing.model_validate(
        stamped(payload("listing")),
    )

    assert isinstance(listing, ListingEntity)
    assert isinstance(listing, EntityModel)
    assert isinstance(listing, pokemon.PokemonModel)
    assert not isinstance(listing, CardEntity)


@pytest.mark.parametrize("kind", KIND_BASES, ids=lambda k: k.__name__)
def test_a_kind_base_names_no_game(kind: type[EntityModel]) -> None:
    """A kind base sits under `ScrydexModel`, never under `TCGModel`.

    Otherwise a kind would be indistinguishable from a game to the
    question the subscription guard has to answer.
    """
    assert issubclass(kind, EntityModel)
    assert issubclass(kind, ScrydexModel)
    assert not issubclass(kind, TCGModel)
    assert not issubclass(kind, SharedModel)


@pytest.mark.parametrize(
    "marker", (EntityModel, *KIND_BASES), ids=lambda m: m.__name__,
)
def test_the_entity_axis_adds_no_fields(marker: type[EntityModel]) -> None:
    """Keep entity markers free of Pydantic fields."""
    assert marker.model_fields == {}


@every_tcg
def test_a_part_of_a_record_is_not_an_entity(case: Case) -> None:
    """Keep nested images, variants and prices outside the entity axis."""
    card    = _priced_card(case)
    variant = card.variants[0]

    for part in (card.images[0], variant, variant.prices[0]):
        assert not isinstance(part, EntityModel)
        assert not isinstance(part, CardEntity)


@every_tcg
def test_the_kind_base_comes_first_in_the_mro(case: Case) -> None:
    """Resolve kind markers before game markers for cards."""
    assert [cls.__name__ for cls in case.card_model.__mro__[:6]] == [
        case.card_model.__name__,
        "CardEntity",
        "EntityModel",
        case.base.__name__,
        "TCGModel",
        "ScrydexModel",
    ]


# Both axes together


@every_tcg
def test_kind_and_game_together_narrow_to_one_class(case: Case) -> None:
    """Identify one concrete card class using its kind and game."""
    models = [_card(other) for other in CASES] + [
        other.expansion_model.model_validate(other.card["expansion"])
        for other in CASES
    ]

    matched = [
        type(model)
        for model in models
        if isinstance(model, CardEntity) and isinstance(model, case.base)
    ]
    assert matched == [case.card_model]


@every_tcg
def test_a_kind_bound_generic_accepts_any_games_card(case: Case) -> None:
    """Preserve the concrete card when a generic accepts its kind."""
    def first_card[C: CardEntity](cards: list[C]) -> C:
        return cards[0]

    card = _card(case)
    assert first_card([card]) is card


@every_tcg
def test_match_reads_both_axes(case: Case) -> None:
    """Match a card by entity kind and recover its game by type."""
    card = _card(case)

    match card:
        case CardEntity():
            kind = "card"
        case ExpansionEntity():
            kind = "expansion"
        case _:
            kind = "other"

    assert kind == "card"
    assert isinstance(card, case.base)


# The shared axis: subscription


@every_tcg
@pytest.mark.parametrize("shared", SCOPED_MODELS, ids=lambda s: s.__name__)
def test_a_subscription_is_cached(case: Case, shared: type[Any]) -> None:
    """Reuse the generated class across identical subscriptions."""
    assert shared[case.base] is shared[case.base]


@every_tcg
def test_a_subscription_subclasses_the_shared_model_and_its_game(
    case: Case,
) -> None:
    """Inherit both the shared model and the selected game base."""
    scoped = CardImage[case.base]

    assert issubclass(scoped, CardImage)
    assert issubclass(scoped, SharedModel)
    assert issubclass(scoped, case.base)
    assert issubclass(scoped, TCGModel)
    assert not any(issubclass(scoped, other.base) for other in _others(case))


@every_tcg
def test_each_game_gets_its_own_class(case: Case) -> None:
    """Build a distinct image class for each game."""
    assert all(
        CardImage[case.base] is not CardImage[other.base]
        for other in _others(case)
    )


@every_tcg
def test_a_subscription_is_named_after_its_arguments(case: Case) -> None:
    """Spell generated image and variant names using their arguments."""
    assert CardImage[case.base].__name__ == f"CardImage[{case.base.__name__}]"
    assert (
        CardVariant[case.base, case.variant_enum].__name__
        == f"CardVariant[{case.base.__name__}, Variant]"
    )


def test_an_unscoped_shared_model_belongs_to_no_game() -> None:
    """Keep a plain image in the shared axis alone."""
    plain = CardImage(**IMAGE)

    assert isinstance(plain, ScrydexModel)
    assert isinstance(plain, SharedModel)
    assert not isinstance(plain, TCGModel)
    assert not any(isinstance(plain, base) for base in TCG_BASES)


@pytest.mark.parametrize("shared", SHARED_MODELS, ids=lambda s: s.__name__)
@pytest.mark.parametrize(
    "first",
    (
        TCGModel,
        ScrydexModel,
        SharedModel,
        EntityModel,
        *KIND_BASES,
        pokemon.PokemonCard,
        pokemon.PokemonExpansion,
        pokemon.Variant,
        int,
    ),
    ids=lambda f: f.__name__,
)
def test_a_subscription_that_does_not_name_a_game_is_refused(
    shared: type[Any],
    first:  Any,
) -> None:
    """The guard, which is what fails at the line that wrote the typo.

    Pydantic does not enforce the `D: TCGModel` bound, so without it
    `CardImage[TCGModel]` would quietly build images belonging to no
    game and `CardImage[PokemonCard]` images carrying a card's fields,
    and neither would fail until far from the cause.
    """
    args = (first, pokemon.Variant) if shared is CardVariant else first

    with pytest.raises(TypeError):
        shared[args]


def test_the_game_must_be_the_first_argument() -> None:
    """Require the variant subscription to start with a game base."""
    with pytest.raises(TypeError):
        CardVariant[pokemon.Variant, pokemon.PokemonModel]


def test_a_subclass_of_a_scoped_shared_model_inherits_the_guard() -> None:
    """Apply the subscription guard to concrete variant subclasses."""
    with pytest.raises(TypeError):
        one_piece.OnePieceCardVariant[pokemon.Variant]


def test_a_type_variable_falls_through_to_pydantics_own_generics() -> None:
    """`CardImage[D]` inside another generic has to keep working.

    It is how `CardVariant` scopes its nested images: pydantic takes the
    parameter, and subscripts again once `D` is known, which lands back
    in the guard with a game base.
    """
    D = TypeVar("D", bound=TCGModel)

    assert CardImage[D] is not None  # type: ignore[valid-type]


# The shared axis: an image from a card


@every_tcg
def test_an_image_on_a_card_belongs_to_that_cards_game(case: Case) -> None:
    """Recognize a card image as a shared model scoped to its game."""
    image = _card(case).images[0]

    assert isinstance(image, case.base)
    assert isinstance(image, CardImage)
    assert isinstance(image, SharedModel)
    assert isinstance(image, TCGModel)
    assert isinstance(image, ScrydexModel)
    assert not any(isinstance(image, other.base) for other in _others(case))


@every_tcg
def test_an_images_class_is_exactly_the_subscription(case: Case) -> None:
    """Use the cached image class for validated images."""
    assert type(_card(case).images[0]) is CardImage[case.base]


@pytest.mark.parametrize(
    "model, raw, base",
    (
        (pokemon.PokemonProduct, "product", pokemon.PokemonModel),
        (
            one_piece.OnePieceProduct,
            "one_piece/product",
            one_piece.OnePieceModel,
        ),
    ),
    ids=("pokemon", "one_piece"),
)
def test_a_products_images_are_scoped_too(
    model: type[Any],
    raw:   str,
    base:  type[TCGModel],
) -> None:
    """Scope product images to their product game."""
    product = model.model_validate(stamped(payload(raw)))

    assert type(product.images[0]) is CardImage[base]


# The shared axis: CardVariant, and what the game scopes


@every_tcg
def test_a_variant_is_a_card_variant_in_its_own_game(case: Case) -> None:
    """Recognize a card variant by its shared and game markers."""
    variant = _card(case).variants[0]

    assert isinstance(variant, CardVariant)
    assert isinstance(variant, SharedModel)
    assert isinstance(variant, case.base)
    assert not any(isinstance(variant, other.base) for other in _others(case))


@every_tcg
def test_a_variants_class_is_its_games_public_name(case: Case) -> None:
    """Use the class exported by the game for a validated variant."""
    assert type(_card(case).variants[0]) is case.variant_model


@every_tcg
def test_each_games_variant_is_its_own_class(case: Case) -> None:
    """Use a distinct variant class in each game."""
    assert all(
        case.variant_model is not other.variant_model
        for other in _others(case)
    )


@every_tcg
def test_a_variant_name_validates_into_its_own_games_enum(
    case: Case,
) -> None:
    """Resolve the printing name through the game variant enum."""
    name = _card(case).variants[0].name

    assert isinstance(name, case.variant_enum)
    assert name == case.card["variants"][0]["name"]


@every_tcg
def test_the_game_scopes_the_models_nested_in_a_variant(case: Case) -> None:
    """D is written once, at the top, and reaches every nested model.

    Pydantic fills in `list[CardImage[D]]` by subscripting `CardImage`
    again once D is known, so these are the same cached classes as a
    direct subscription anywhere else.
    """
    variant = _graded_card(case).variants[0]
    report  = variant.pop_reports[0]

    assert type(variant.images[0]) is CardImage[case.base]
    assert type(variant.marketplaces[0]) is CardMarketplace[case.base]
    assert type(variant.prices[0]) is CardPrice[case.base]
    assert type(report) is PopulationReport[case.base]
    # Two levels down: a report's grades, and a price's trends.
    assert type(report.grades[0]) is GradeCount[case.base]
    assert type(variant.prices[0].trends["days_1"]) is PriceTrend[case.base]


@every_tcg
def test_a_nested_model_is_the_same_class_as_one_scoped_directly(
    case: Case,
) -> None:
    """Reuse the game image class in both card and variant payloads."""
    card = _graded_card(case)

    assert type(card.variants[0].images[0]) is type(card.images[0])


@every_tcg
def test_a_variants_market_data_belongs_to_the_cards_game(
    case: Case,
) -> None:
    """Scope the variant market models to the same game as the card."""
    variant = _graded_card(case).variants[0]

    for part in (
        variant.images[0],
        variant.marketplaces[0],
        variant.prices[0],
        variant.pop_reports[0],
        variant.pop_reports[0].grades[0],
    ):
        assert isinstance(part, case.base)
        assert not any(isinstance(part, other.base) for other in _others(case))


@pytest.mark.parametrize("name", ("pokemon", "lorcana", "riftbound"))
def test_a_game_whose_variant_is_the_shared_shape_is_the_subscription(
    name: str,
) -> None:
    """Alias, not a class: the public name is the generated class itself."""
    case = BY_NAME[name]

    assert case.variant_model is CardVariant[case.base, case.variant_enum]
    fields = case.variant_model.model_fields
    assert list(fields) == [
        "name", "images", "marketplaces", "pop_reports", "prices",
    ]


@pytest.mark.parametrize("name", ("one_piece", "gundam"))
def test_a_game_that_adds_a_field_subclasses_its_scoped_variant(
    name: str,
) -> None:
    """Inherit the shared variant and append the extra field."""
    case   = BY_NAME[name]
    scoped = CardVariant[case.base, case.variant_enum]

    assert case.variant_model is not scoped
    assert issubclass(case.variant_model, scoped)
    assert issubclass(case.variant_model, CardVariant)
    assert issubclass(case.variant_model, case.base)
    fields = case.variant_model.model_fields
    assert list(fields) == [
        "name", "images", "marketplaces", "pop_reports", "prices", "printings",
    ]


@pytest.mark.parametrize("name", ("one_piece", "gundam"))
def test_the_field_a_game_adds_is_required(name: str) -> None:
    """Reject variants that omit a game-specific required field."""
    case = BY_NAME[name]
    raw  = case.card
    raw["variants"] = [
        {key: value for key, value in variant.items() if key != "printings"}
        for variant in raw["variants"]
    ]

    with pytest.raises(ValidationError):
        case.card_model.model_validate(raw)


def test_a_game_that_only_defaults_a_field_still_subclasses() -> None:
    """MTG requires none of the lists the sibling games do."""
    case   = BY_NAME["mtg"]
    scoped = CardVariant[case.base, case.variant_enum]

    assert issubclass(case.variant_model, scoped)
    fields = case.variant_model.model_fields
    assert list(fields) == [
        "name", "images", "marketplaces", "pop_reports", "prices",
    ]
    bare = case.variant_model.model_validate({"name": "normal"})
    assert (bare.images, bare.marketplaces, bare.prices, bare.pop_reports) == (
        [], [], [], [],
    )


@every_tcg
def test_pop_reports_default_to_empty(case: Case) -> None:
    """Use an empty report list when the response omits reports."""
    raw = {
        key: value
        for key, value in case.card["variants"][0].items()
        if key != "pop_reports"
    }
    assert case.variant_model.model_validate(raw).pop_reports == []


# Validation


@every_tcg
def test_a_dict_validates_into_the_scoped_class(case: Case) -> None:
    """Build the scoped image class from a response dictionary."""
    raw = {**case.card, "images": [IMAGE]}

    card = case.card_model.model_validate(raw)
    assert type(card.images[0]) is CardImage[case.base]


@every_tcg
def test_an_already_scoped_instance_is_accepted(case: Case) -> None:
    """Validate an existing image instance scoped to the card game."""
    raw = {**case.card, "images": [CardImage[case.base](**IMAGE)]}

    assert case.card_model.model_validate(raw).images


@every_tcg
def test_an_unscoped_instance_is_rejected(case: Case) -> None:
    """Require callers constructing image instances to scope them."""
    raw = {**case.card, "images": [CardImage(**IMAGE)]}

    with pytest.raises(ValidationError):
        case.card_model.model_validate(raw)


@every_tcg
def test_another_games_instance_is_rejected(case: Case) -> None:
    """Reject images already scoped to a different game."""
    other = _others(case)[0]
    raw   = {**case.card, "images": [CardImage[other.base](**IMAGE)]}

    with pytest.raises(ValidationError):
        case.card_model.model_validate(raw)


@every_tcg
def test_a_malformed_nested_model_is_still_rejected(case: Case) -> None:
    """Reject nested images with missing required URLs."""
    raw = {**case.card, "images": [{}]}

    with pytest.raises(ValidationError):
        case.card_model.model_validate(raw)


@every_tcg
def test_an_absent_list_field_is_still_rejected(case: Case) -> None:
    """Reject a card response that omits its image list."""
    raw = {key: value for key, value in case.card.items() if key != "images"}

    with pytest.raises(ValidationError):
        case.card_model.model_validate(raw)


@every_tcg
def test_an_empty_list_is_still_accepted(case: Case) -> None:
    """Accept an explicit empty image list."""
    raw = {**case.card, "images": []}

    assert case.card_model.model_validate(raw).images == []


# Nothing a caller can already see changes


@every_tcg
def test_the_scoped_halves_of_a_card_dump_exactly_their_input(
    case: Case,
) -> None:
    """Serialised output is unchanged, so no stored body needs migrating.

    The images and the variants are what scoping touched, and `trends`
    and `grades` are two levels into them. The rest of the dump is not
    asserted here: `model_dump` normalises an `ApiDate`'s slashes and a
    datetime's offset, which it did before this change too, and
    `test_tcg_models.py` is what holds the round trip whole.
    """
    raw = case.priced_card
    raw["variants"] = [
        {**variant, "images": [IMAGE], "marketplaces": [MARKETPLACE]}
        for variant in raw["variants"]
    ]
    dumped = case.card_model.model_validate(raw).model_dump(mode="json")
    # Only the keys the variant model declares: MTG's recorded variants
    # carry a `border_color` no model has ever had, and a key the models
    # do not know has always been dropped on the way out.
    model_fields = case.variant_model.model_fields
    declared     = set(model_fields)

    assert dumped["images"] == raw["images"]
    assert dumped["variants"] == [
        {key: value for key, value in variant.items() if key in declared}
        for variant in raw["variants"]
    ]


@every_tcg
def test_scoping_does_not_change_what_a_shared_model_dumps(
    case: Case,
) -> None:
    """Serialize identical image fields the same way across scopes."""
    assert (
        CardImage[case.base](**IMAGE).model_dump()
        == CardImage(**IMAGE).model_dump()
    )
    assert all(
        CardImage[case.base](**IMAGE).model_dump_json()
        == CardImage[other.base](**IMAGE).model_dump_json()
        for other in _others(case)
    )


@every_tcg
def test_a_json_round_trip_keeps_every_class(case: Case) -> None:
    """Restore the validated card and its nested classes from JSON."""
    card  = _graded_card(case)
    again = case.card_model.model_validate_json(card.model_dump_json())

    assert again == card
    assert type(again.images[0]) is CardImage[case.base]
    assert type(again.variants[0]) is case.variant_model
    assert (
        type(again.variants[0].pop_reports[0]) is PopulationReport[case.base]
    )


@every_tcg
def test_equality_holds_within_a_game_and_not_across_one(
    case: Case,
) -> None:
    """Compare scoped images by class and field values.

    Images with identical fields compare equal within one scoped class.
    Images from different games or an unscoped class compare unequal.
    """
    mine = CardImage[case.base](**IMAGE)

    assert mine == CardImage[case.base](**IMAGE)
    assert mine != CardImage(**IMAGE)
    assert all(
        mine != CardImage[other.base](**IMAGE) for other in _others(case)
    )


@every_tcg
def test_copying_keeps_the_class(case: Case) -> None:
    """Preserve the scoped image class for model and deep copies."""
    image = _card(case).images[0]

    assert type(image.model_copy()) is CardImage[case.base]
    assert type(copy.deepcopy(image)) is CardImage[case.base]


# Pickling


@every_tcg
def test_a_scoped_instance_survives_pickling(case: Case) -> None:
    """A subscripted class has no name in any module, so pickle cannot
    look it up; `SharedModel.__reduce__` saves the subscription
    instead."""
    image = _card(case).images[0]
    again = pickle.loads(pickle.dumps(image))

    assert again == image
    assert type(again) is CardImage[case.base]
    assert isinstance(again, case.base)


@every_tcg
def test_a_whole_card_survives_pickling(case: Case) -> None:
    """Restore a card and its nested market data classes from pickle."""
    card  = _graded_card(case)
    again = pickle.loads(pickle.dumps(card))

    assert again == card
    assert type(again.variants[0]) is case.variant_model
    assert type(again.variants[0].prices[0]) is CardPrice[case.base]


@every_tcg
def test_an_expansion_survives_pickling(case: Case) -> None:
    """Restore an expansion from pickle."""
    expansion = case.expansion_model.model_validate(case.card["expansion"])

    assert pickle.loads(pickle.dumps(expansion)) == expansion


def test_an_unscoped_shared_model_pickles_the_ordinary_way() -> None:
    """Pickle and restore an image with no game scope."""
    plain = CardImage(**IMAGE)

    assert pickle.loads(pickle.dumps(plain)) == plain
