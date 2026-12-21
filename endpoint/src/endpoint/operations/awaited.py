from __future__ import annotations
from typing import TYPE_CHECKING, overload
from functools import update_wrapper

from endpoint.errors import DefinitionError
from endpoint.runtime import SyncComponent
from endpoint.pipeline import process_response
from endpoint.execution import run_async

from .base import BaseOperation

if TYPE_CHECKING:
    from collections.abc import Coroutine, Callable
    from typing import Any
    from endpoint.runtime import AsyncComponent
    from endpoint.execution import Reply


__all__ = (
    "AsyncOperation",
)


class AsyncOperation[OwnerT: AsyncComponent, **P, T](BaseOperation[OwnerT, P, T]):
    """One declared API call that is awaited."""

    def check_owner(self, owner: type[Any]) -> None:
        """Raise if declared on a blocking component."""
        if issubclass(owner, SyncComponent):
            raise DefinitionError(
                f"{owner.__name__}.{self.name} uses @async_operation on a "
                f"blocking component; use @operation, or declare the "
                f"component as AsyncNamespace/AsyncResource",
            )

    @overload
    def __get__(
        self, obj: None, owner: type[OwnerT],
    ) -> AsyncOperation[OwnerT, P, T]: ...
    @overload
    def __get__(
        self, obj: OwnerT, owner: type[OwnerT],
    ) -> Callable[P, Coroutine[Any, Any, T]]: ...
    def __get__(
        self,
        obj:   OwnerT | None,
        owner: type[OwnerT],
    ) -> AsyncOperation[OwnerT, P, T] | Callable[P, Coroutine[Any, Any, T]]:
        """Return the descriptor on the class, a bound call on an instance."""
        if obj is None:
            return self

        async def call(*args: P.args, **kwargs: P.kwargs) -> T:
            plan, runtime, sent = self.prepare(obj, args, kwargs)
            reply: Reply = await run_async(runtime, sent)
            return process_response(plan, runtime, reply)  # type: ignore[no-any-return]

        update_wrapper(call, self.fn)
        return call
