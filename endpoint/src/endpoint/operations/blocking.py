from __future__ import annotations
from typing import TYPE_CHECKING, overload
from functools import update_wrapper

from endpoint.errors import DefinitionError
from endpoint.runtime import AsyncComponent
from endpoint.pipeline import process_response
from endpoint.execution import run_sync

from .base import BaseOperation

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any
    from endpoint.execution import Reply
    from endpoint.runtime import SyncComponent


__all__ = (
    "Operation",
)


class Operation[OwnerT: SyncComponent, **P, T](BaseOperation[OwnerT, P, T]):
    """One declared API call that blocks until its response arrives."""

    def check_owner(self, owner: type[Any]) -> None:
        """Raise if declared on an async component."""
        if issubclass(owner, AsyncComponent):
            raise DefinitionError(
                f"{owner.__name__}.{self.name} uses @operation on an async "
                f"component; use @async_operation, or declare the component "
                f"as Namespace/Resource rather than AsyncNamespace/"
                f"AsyncResource",
            )

    @overload
    def __get__(
        self, obj: None, owner: type[OwnerT],
    ) -> Operation[OwnerT, P, T]: ...
    @overload
    def __get__(self, obj: OwnerT, owner: type[OwnerT]) -> Callable[P, T]: ...
    def __get__(
        self,
        obj:   OwnerT | None,
        owner: type[OwnerT],
    ) -> Operation[OwnerT, P, T] | Callable[P, T]:
        """Return the descriptor on the class, a bound call on an instance."""
        if obj is None:
            return self

        def call(*args: P.args, **kwargs: P.kwargs) -> T:
            plan, runtime, sent = self.prepare(obj, args, kwargs)
            reply: Reply = run_sync(runtime, sent)
            return process_response(plan, runtime, reply)  # type: ignore[no-any-return]

        update_wrapper(call, self.fn)
        return call
