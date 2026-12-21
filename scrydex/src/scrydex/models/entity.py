"""The kind axis: what sort of record a model is, whatever its game."""
from __future__ import annotations

from .base import ScrydexModel


__all__ = (
    "EntityModel",
    "CardEntity",
    "ExpansionEntity",
    "ProductEntity",
    "ListingEntity",
)


class EntityModel(ScrydexModel):
    """Base for every top-level record the API returns.

    An entity is a record with an identity of its own, as opposed to a
    part of one: a card is an entity and the `CardImage` on it is not.
    Each kind of entity declares one child of this, and a concrete model
    inherits that child plus its game base.

    Under `ScrydexModel` rather than `TCGModel`, because a kind names
    no game and so must not pass as one -- which is the question
    `is_tcg_base` has to answer. A concrete card is still a `TCGModel`,
    through its game base.

    A marker: no fields, and none can be added that a game would have
    to narrow. See `docs/models.md`.
    """
    pass


class CardEntity(EntityModel):
    """Base for every game's card model."""
    pass


class ExpansionEntity(EntityModel):
    """Base for every game's expansion model."""
    pass


class ProductEntity(EntityModel):
    """Base for every game's sealed product model."""
    pass


class ListingEntity(EntityModel):
    """Base for every game's completed-sale listing model."""
    pass
