from __future__ import annotations
from typing import TYPE_CHECKING, overload, cast
from inspect import iscoroutinefunction

from endpoint.errors import DefinitionError
from endpoint.components import (
    AsyncComponent,
    SyncComponent,
)

from .awaited import AsyncCaller
from .blocking import Caller
from .base import BaseOperation

if TYPE_CHECKING:
    from typing import Any
    from endpoint.components import BaseComponent
    from .async_paged_call import AsyncPagedCall
    from .paged_call import PagedCall


__all__ = (
    "Operation",
)


class Operation[OwnerT: BaseComponent, **P, T](BaseOperation[OwnerT, P, T]):
    """One declared API call, run in the mode of the component it is on."""

    def __set_name__(self, owner: type[OwnerT], name: str) -> None:
        """Record where this is declared.

        Raises
        ------
        `DefinitionError`
            If an ``async def`` is declared on a blocking component, whose
            calls cannot be awaited.
        """
        super().__set_name__(owner, name)
        if issubclass(owner, SyncComponent) and iscoroutinefunction(self.fn):
            raise DefinitionError(
                f"{owner.__name__}.{name} is declared `async def` on a "
                f"blocking component; write `def`, or declare the component "
                f"as AsyncNamespace/AsyncResource",
            )

    @overload
    def __get__(
        self, obj: None, owner: type[Any],
    ) -> Operation[OwnerT, P, T]: ...
    @overload
    def __get__(
        self, obj: AsyncComponent, owner: type[Any],
    ) -> AsyncPagedCall[P, T]: ...
    @overload
    def __get__(
        self, obj: SyncComponent, owner: type[Any],
    ) -> PagedCall[P, T]: ...
    def __get__(
        self,
        obj:   BaseComponent | None,
        owner: type[Any],
    ) -> Operation[OwnerT, P, T] | PagedCall[P, T] | AsyncPagedCall[P, T]:
        """Return the descriptor on the class, a bound call on an instance."""
        if obj is None:
            return self
        if isinstance(obj, AsyncComponent):
            return AsyncCaller(self, obj).bound_call()
        return Caller(self, cast("SyncComponent", obj)).bound_call()
