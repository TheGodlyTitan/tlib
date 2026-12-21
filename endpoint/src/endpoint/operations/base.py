from __future__ import annotations
from typing import TYPE_CHECKING, Concatenate

from endpoint.errors import DefinitionError
from endpoint.messages import (
    PathTemplate,
    AsyncStream,
    Stream,
)
from endpoint.binding import (
    plan_binding,
    type_hints,
)
from endpoint.components import (
    AsyncComponent,
    Declaration,
)

from .plan import RequestPlan
from .arguments import plan_call

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any
    from endpoint.errors import ErrorRule
    from endpoint.engine import (
        Runtime,
        Call,
    )
    from endpoint.components import BaseComponent


__all__ = (
    "BaseOperation",
)


class BaseOperation[OwnerT: BaseComponent, **P, T](Declaration):
    """One declared API call, shared by both execution modes.

    Holds the declaration and resolves it to a `RequestPlan` the first
    time it is reached through a given mount point. The plan cannot be
    built at decoration time: a path parameter may be declared by a
    parent's mount path, which is unknown until the mount happens.
    """

    def __init__(
        self,
        method:     str,
        path:       str,
        fn:         Callable[Concatenate[OwnerT, P], T],
        response:   Any,
        status:     int | None,
        errors:     Mapping[int, ErrorRule],
        auth:       bool | None,
        media_type: str | None,
        retry:      bool | None,
    ) -> None:
        self.method     = str(method)
        self.declared   = PathTemplate.parse(path)
        self.fn         = fn
        self.response   = response
        self.status     = status
        self.errors     = dict(errors)
        self.auth       = auth
        self.media_type = media_type
        self.retry      = retry
        self.name       = fn.__name__

        # Copied rather than via update_wrapper, which types its target as
        # a callable and a descriptor is not one.
        self.__doc__      = fn.__doc__
        self.__name__     = fn.__name__
        self.__qualname__ = fn.__qualname__

    def __set_name__(self, owner: type[OwnerT], name: str) -> None:
        """Record the declared name and reject a mode mismatch."""
        self.name = name
        self.check_owner(owner)

    def check_owner(self, owner: type[Any]) -> None:
        """Raise if this operation is declared on the wrong kind of class.

        Overridden by each mode so a blocking operation on an async
        component is caught while the class is being defined rather than
        on the first call.
        """

    def placeholders(self, seen: frozenset[type]) -> frozenset[str]:
        """Return the path parameters this operation's own path names."""
        return self.declared.params

    def resolve_response(self) -> Any:
        """Return the response model this operation decodes into.

        An explicit `response=` wins; otherwise the declaration's return
        annotation is used, and `None` falls back to the component's
        `MODEL`.

        Raises
        ------
        `DefinitionError`
            If the return annotation cannot be resolved at runtime, which
            would otherwise discard the body in silence.
        """
        if self.response is not None:
            return self.response

        hints   = type_hints(self.fn)
        written = self.fn.__annotations__.get("return")
        if written is not None and "return" not in hints:
            raise DefinitionError(
                f"{self.fn.__qualname__!r} returns {written!r}, which cannot "
                f"be resolved at runtime; import it outside TYPE_CHECKING",
            )
        return hints.get("return")

    def plan_for(self, component: BaseComponent) -> RequestPlan:
        """Return the resolved plan for this operation under `component`.

        Cached on the client's runtime, per mount path and per chain of
        components above it, since each contributes to the plan.

        Raises
        ------
        `DefinitionError`
            If the declaration names the other mode's stream type.
        """
        runtime = component.require_runtime()
        key     = (self, component.prefix.template, component.lineage)
        cached: RequestPlan | None = runtime.plans.get(key)
        if cached is not None:
            return cached

        full     = component.prefix.join(self.declared)
        declared = self.resolve_response()
        model    = declared if declared is not None else type(component).MODEL

        is_async = isinstance(component, AsyncComponent)
        if model is (Stream if is_async else AsyncStream):
            expected = "AsyncStream" if is_async else "Stream"
            raise DefinitionError(
                f"{self.fn.__qualname__!r} returns {model.__name__}, which "
                f"belongs to the other execution mode; use {expected}",
            )

        # Most specific last: the client's map is the base, each component
        # overrides the one above it, and this operation overrides all.
        errors = component.merged_errors()
        errors.update(self.errors)

        auth = component.sends_auth() if self.auth is None else self.auth

        plan = RequestPlan(
            method     = self.method,
            path       = full,
            binding    = plan_binding(self.fn, full),
            response   = model,
            status     = self.status,
            errors     = errors,
            auth       = auth,
            media_type = self.media_type,
            retry      = self.retry,
            host       = component.declared_host(),
        )
        runtime.plans[key] = plan
        return plan

    def prepare(
        self,
        component: BaseComponent,
        args:      tuple[object, ...],
        kwargs:    Mapping[str, object],
    ) -> tuple[RequestPlan, Runtime, Call]:
        """Return everything one call needs before anything is sent."""
        plan    = self.plan_for(component)
        runtime = component.require_runtime()
        call    = plan_call(
            plan, runtime, component.bound, component.fixed, args, kwargs,
        )
        return plan, runtime, call

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.method} {self.declared}>"
