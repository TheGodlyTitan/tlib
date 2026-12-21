"""The shared axis: one structure every game uses, scoped by
subscription.

A shared model is written once, game-neutral, and generic over its
game: ``CardImage[D: TCGModel]``. A game scopes it by subscripting it
with that game's base, and what comes back is a class that subclasses
both the shared model and the game base, so the image on a Pokemon
card is a `PokemonModel` without any `PokemonCardImage` being declared
anywhere.

A shared model may take further type arguments after the game --
``CardVariant[PokemonModel, Variant]`` -- and the game is always the
first of them, because it is how the scoping finds it.
"""
from __future__ import annotations

from typing import (
    TYPE_CHECKING,
    ClassVar,
    cast,
)

from .base import ScrydexModel
from .tcg import is_tcg_base

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "SharedModel",
)


class SharedModel(ScrydexModel):
    """Base for a model every game shares, scoped to one by
    subscription.

    `CardImage[PokemonModel]` returns a class that subclasses both
    `CardImage` and `PokemonModel`. It is built the first time the
    subscription is written and cached for the life of the process, so
    every later subscription of the same arguments returns the same
    class, and ``type(image) is CardImage[PokemonModel]`` holds.

    A nested shared model typed with the enclosing model's own type
    parameter -- ``images: list[CardImage[D]]`` -- is scoped from the
    same argument: Pydantic subscripts `CardImage` again once ``D`` is
    known, which lands back here with a game base. The game is
    therefore written once, at the top.

    A `SharedModel` built with no subscription at all is a
    `ScrydexModel` and belongs to no game, which is what it means.

    Notes
    -----
    Subscripting with anything that is not a game base raises
    `TypeError` at the line that wrote it. Pydantic does not enforce the
    ``D: TCGModel`` bound, so without the guard
    ``list[CardImage[TCGModel]]`` would quietly build images belonging
    to no game and ``list[CardImage[PokemonCard]]`` images carrying a
    card's fields, and neither would fail until far from the cause. A
    type checker catches `CardImage[ScrydexModel]` through the bound
    but not either of those, which both satisfy it.
    """

    _SCOPED: ClassVar[dict[tuple[type, tuple[Any, ...]], type]] = {}
    """Cache scoped classes by shared model and type arguments."""

    def __class_getitem__(cls, params: Any) -> Any:
        """Return the class this subscription scopes `cls` to.

        Parameters
        ----------
        params : `Any`
            The type arguments, whose first is always the game base.

        Returns
        -------
        `Any`
            A subclass of the Pydantic-parametrised `cls` and of the
            game base. For a `TypeVar` first argument, whatever
            Pydantic's own generics return.

        Raises
        ------
        `TypeError`
            If the first argument is a class that is not a game base.
        """
        args     = params if isinstance(params, tuple) else (params,)
        tcg_base = args[0]
        if not isinstance(tcg_base, type):
            # A TypeVar, e.g. `CardImage[D]` inside another generic:
            # Pydantic's own generics take it, and subscript again once
            # D is known, which lands back here with a game base.
            return super().__class_getitem__(params)
        if not is_tcg_base(tcg_base):
            raise TypeError(
                f"{cls.__name__}[...] takes a game base such as "
                f"PokemonModel first, not {tcg_base.__name__}",
            )
        key = (cls, args)
        if key not in SharedModel._SCOPED:
            parametrised = cast(type, super().__class_getitem__(params))
            name         = (
                f"{cls.__name__}["
                f"{", ".join(type_name(a) for a in args)}]"
            )
            SharedModel._SCOPED[key] = type(
                name,
                (parametrised, tcg_base),
                {
                    "__module__": cls.__module__,
                    "__qualname__": name,
                    # Dunder, so Pydantic does not read it as a field.
                    "__scope__": (cls, args),
                },
            )
        return SharedModel._SCOPED[key]

    def __reduce__(self) -> Any:
        """Return how to pickle this instance.

        Pickle saves a class by its module and name and looks it up
        again on load. A class built by subscription has no name in any
        module, so the lookup fails; saving the shared model and its
        type arguments instead lets the load rebuild the class through
        the cache, which returns the same one.

        An unscoped `SharedModel`, and a real subclass such as
        `OnePieceCardVariant`, have no `__scope__` of their own and
        pickle the ordinary way.
        """
        scope = type(self).__dict__.get("__scope__")
        if scope is None:
            return super().__reduce__()
        shared, args = scope
        return (restore_scoped, (shared, args, self.__getstate__()))


def type_name(argument: Any) -> str:
    """Return how one type argument is spelled in a generated name."""
    return getattr(argument, "__name__", repr(argument))


def restore_scoped(shared: Any, args: tuple[Any, ...], state: Any) -> Any:
    """Rebuild a scoped instance from its origin and state, on unpickling.

    Module-level, because pickle has to be able to find it by name.

    Parameters
    ----------
    shared : `Any`
        The shared model the instance's class was built from.
    args : `tuple[Any, ...]`
        The type arguments it was subscripted with.
    state : `Any`
        What `BaseModel.__getstate__` returned for the instance.

    Returns
    -------
    `Any`
        An instance of the cached class, carrying `state`.
    """
    cls      = shared[args]
    instance = cls.__new__(cls)
    instance.__setstate__(state)
    return instance
