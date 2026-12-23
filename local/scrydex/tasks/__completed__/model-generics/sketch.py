"""Model generics sketch: domain bases, kind bases, and scoped shared models.

Every model answers two questions with isinstance, on two independent axes:

    domain  which game?      PokemonModel, LorcanaModel     (children of DomainModel)
    kind    what thing?      CardEntity, ExpansionEntity    (children of EntityModel)

EntityModel marks a top-level record, as opposed to a part of one such as a
CardImage. It is a marker only: no fields.

A concrete model inherits one of each: PokemonCard(CardEntity, PokemonModel).

Shared models are scoped by subscription: CardImage[PokemonModel] returns a
subclass of both CardImage and PokemonModel, built on first use and cached, so
the same subscription always gives the same class. A shared model can take more
type arguments after the domain: CardVariant[PokemonModel, PokemonVariant].

The design only. checks.py imports it and proves each behaviour.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, ClassVar, cast

from pydantic import BaseModel, Field


class ScrydexModel(BaseModel):
    pass


class DomainModel(ScrydexModel):
    pass


class PokemonModel(DomainModel):
    pass


class LorcanaModel(DomainModel):
    pass


class OnePieceModel(DomainModel):
    pass


# Entities and kinds: what a model is, whatever its domain. Under ScrydexModel,
# not DomainModel: an entity or a kind names no domain, so neither may pass as
# a domain base.


class EntityModel(ScrydexModel):
    """Base for every top-level record: a card, an expansion, a product.

    A marker. A part of a record, such as a CardImage, is not an entity.
    """


class CardEntity(EntityModel):
    """Base for every domain's card model."""


class ExpansionEntity(EntityModel):
    """Base for every domain's expansion model."""


def is_domain_base(candidate: Any) -> bool:
    """True for PokemonModel, LorcanaModel, ...: a direct child of DomainModel.

    Not DomainModel itself (no domain), not a kind base (not a DomainModel),
    and not a concrete model such as PokemonCard (a grandchild, with fields).
    """
    return isinstance(candidate, type) and DomainModel in candidate.__bases__


class SharedModel(ScrydexModel):
    """A model shared by every domain, scoped by subscription.

    The first type argument is always a domain base; any others are ordinary
    type arguments. CardImage[PokemonModel] and
    CardVariant[PokemonModel, PokemonVariant] are both scoped the same way:
    Pydantic parametrises the class, filling in every field, and the domain base
    is added as a second parent.
    """

    _scoped: ClassVar[dict[tuple[type, tuple[Any, ...]], type]] = {}

    def __class_getitem__(cls, params: Any) -> Any:
        args = params if isinstance(params, tuple) else (params,)
        domain = args[0]
        if not isinstance(domain, type):
            # A TypeVar, e.g. CardImage[D] inside another generic: Pydantic's own
            # generics. Pydantic subscripts again once D is known, which lands
            # back here with a domain base.
            return super().__class_getitem__(params)
        if not is_domain_base(domain):
            raise TypeError(
                f"{cls.__name__}[...] takes a domain base such as PokemonModel "
                f"first, not {domain.__name__}"
            )
        key = (cls, args)
        if key not in SharedModel._scoped:
            parametrised = cast(type, super().__class_getitem__(params))
            name = f"{cls.__name__}[{', '.join(_type_name(a) for a in args)}]"
            SharedModel._scoped[key] = type(
                name,
                (parametrised, domain),
                {
                    "__module__": cls.__module__,
                    "__qualname__": name,
                    "__scope__": (cls, args),
                },
            )
        return SharedModel._scoped[key]

    def __reduce__(self) -> Any:
        """Pickle a scoped instance as "subscript again, then restore the state".

        Pickle saves a class by its module and name and looks it up again on
        load. A class built by subscription has no name in any module, so the
        lookup fails. Saving the shared model and its type arguments instead
        lets the load rebuild the class through the cache, which returns the
        same one.
        """
        scope = type(self).__dict__.get("__scope__")
        if scope is None:
            return super().__reduce__()  # a plain or subclassed model pickles normally
        shared, args = scope
        return (_restore_scoped, (shared, args, self.__getstate__()))


def _type_name(argument: Any) -> str:
    return getattr(argument, "__name__", repr(argument))


def _restore_scoped(shared: Any, args: tuple[Any, ...], state: Any) -> Any:
    """Rebuild a scoped instance from its shared model, type arguments and state."""
    cls = shared[args]
    instance = cls.__new__(cls)
    instance.__setstate__(state)
    return instance


class CardImage[D: DomainModel](SharedModel):
    url: str


class CardPrice[D: DomainModel](SharedModel):
    market: float


# Each domain has its own Variant enum. In the SDK both are called `Variant`, in
# their own modules; here they share one module, so they are named apart.


class PokemonVariant(Enum):
    NORMAL = "normal"
    HOLOFOIL = "holofoil"


class OnePieceVariant(Enum):
    NORMAL = "normal"
    ALT_ART = "altArt"


class CardVariant[D: DomainModel, V: Enum](SharedModel):
    """A card variant, shared by every domain: generic over its domain and its enum.

    D scopes the nested shared models as well: in CardVariant[PokemonModel, ...]
    the images are CardImage[PokemonModel] and the prices CardPrice[PokemonModel].
    """

    name: V
    images: list[CardImage[D]]
    prices: list[CardPrice[D]] = Field(default_factory=list)


class PokemonCard(CardEntity, PokemonModel):
    id: str
    images: list[CardImage[PokemonModel]]
    variants: list[CardVariant[PokemonModel, PokemonVariant]]


# Special case for one_piece domain.
# should be located with OnePieceCard model with the name CardVariant just
# adding the additional attribute without interfering with the model heirarchy
# handling.
class _CardVariant[D: DomainModel, V: Enum](CardVariant[D, V]):
    """One Piece's variant: the shared variant, plus the sets it was printed in.

    Declares D and V again and passes them to CardVariant, so it is generic to
    a type checker as well as at runtime, and is scoped the same way:
    _CardVariant[OnePieceModel, OnePieceVariant]. Written as
    `class _CardVariant(CardVariant)`, Pydantic would still carry the
    parameters over at runtime, but mypy would see a non-generic class and
    reject every subscription of it.
    """

    printings: list[str]


class OnePieceCard(CardEntity, OnePieceModel):
    id: str
    images: list[CardImage[OnePieceModel]]
    variants: list[_CardVariant[OnePieceModel, OnePieceVariant]]


class LorcanaCard(CardEntity, LorcanaModel):
    id: str
    images: list[CardImage[LorcanaModel]]


class PokemonExpansion(ExpansionEntity, PokemonModel):
    id: str
    name: str


class LorcanaExpansion(ExpansionEntity, LorcanaModel):
    id: str
    name: str