from __future__ import annotations

from pydantic import BaseModel


__all__ = (
    "ScrydexModel",
)


class ScrydexModel(BaseModel):
    """Base for every model the Scrydex SDK defines.

    The root of the model hierarchy, and what tells an SDK model from
    any other Pydantic model in a caller's application. Carries no
    fields and no shared behaviour.

    Three axes hang off it, and a concrete model inherits one base from
    each it answers to:

    * `TCGModel`, through a game base such as `PokemonModel`:
      which game the model belongs to.
    * `EntityModel`, through a kind base such as `CardEntity`: what
      kind of record the model is.
    * `SharedModel`: a structure every game shares, scoped to one by
      subscription.

    A model that answers to none of them -- `AccountUsage`, an `Event`
    -- subclasses this directly.
    """
    pass
