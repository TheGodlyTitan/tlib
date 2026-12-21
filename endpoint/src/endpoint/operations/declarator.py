from __future__ import annotations
from typing import TYPE_CHECKING, Concatenate, Protocol, overload

if TYPE_CHECKING:
    from collections.abc import Coroutine, Callable
    from typing import Any
    from endpoint.components import AsyncComponent
    from .awaited import AsyncOperation


__all__ = (
    "AsyncDeclarator",
)


class AsyncDeclarator(Protocol):
    """Types the decorator `async_operation` returns.

    A declaration may be written ``def`` or ``async def``. Both give an
    operation awaited once, so the coroutine an ``async def`` adds is
    unwrapped here.
    """

    @overload
    def __call__[OwnerT: AsyncComponent, **P, T](
        self,
        fn: Callable[Concatenate[OwnerT, P], Coroutine[Any, Any, T]],
        /,
    ) -> AsyncOperation[OwnerT, P, T]: ...

    @overload
    def __call__[OwnerT: AsyncComponent, **P, T](
        self,
        fn: Callable[Concatenate[OwnerT, P], T],
        /,
    ) -> AsyncOperation[OwnerT, P, T]: ...
