from __future__ import annotations

from typing import TYPE_CHECKING

from .base import ScrydexModel

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "TCGModel",
    "is_tcg_base",
)


class TCGModel(ScrydexModel):
    """Base for a model that belongs to exactly one game.

    Never subclassed directly by a concrete model. Each game declares
    one direct child of this -- `PokemonModel`, `LorcanaModel`, one per
    `TCG` member -- and the class is the only record of the game: no
    field, no class attribute, nothing added to the JSON or to a stored
    body.
    """
    pass


def is_tcg_base(candidate: Any) -> bool:
    """Return whether `candidate` is one game's base model.

    A game base is defined exactly: a direct child of `TCGModel`. That
    one test refuses `TCGModel` itself, which names no game; every kind
    base, which is not a `TCGModel` at all; and every concrete model
    such as `PokemonCard`, which is a grandchild and carries fields of
    its own.

    Parameters
    ----------
    candidate : `Any`
        The object to test. Anything that is not a class is `False`.

    Returns
    -------
    `bool`
        `True` for `PokemonModel`, `LorcanaModel` and the other four,
        and `False` for everything else.
    """
    return isinstance(candidate, type) and TCGModel in candidate.__bases__
