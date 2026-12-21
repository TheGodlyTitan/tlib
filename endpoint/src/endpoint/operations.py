"""Holds the descriptors an SDK declares its API with.

Four decorators, and they split on execution mode rather than on what
they describe:

| Declares           | Blocking            | Awaited                  |
|--------------------|---------------------|--------------------------|
| An API call        | `@operation`        | `@async_operation`       |
| A namespace mount  | `@namespace`        | `@namespace`             |
| A resource mount   | `@resource`         | `@resource`              |

A mount needs no mode of its own: it returns a component, and that
component's own operations decide whether they block.

The mode split exists because Python has no conditional type. One
declaration cannot type as `Page[Card]` under a blocking client and
`Coroutine[Any, Any, Page[Card]]` under an async one, so the two trees
are declared separately. ``docs/execution.md`` records what that costs
and how a generated twin avoids writing it twice.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Concatenate, Protocol, overload, cast
from functools import update_wrapper

from .errors import DefinitionError
from .messages import (
    PathTemplate,
    AsyncStream,
    Stream,
)
from .binding import (
    plan_binding,
    type_hints,
)
from .runtime import (
    AsyncComponent,
    SyncComponent,
    Declaration,
)
from .pipeline import (
    process_response,
    RequestPlan,
    plan_call,
)
from .execution import (
    run_async,
    run_sync,
)

if TYPE_CHECKING:
    from collections.abc import Coroutine, Callable, Mapping
    from typing import Any
    from .errors import ErrorRule
    from .messages import OpMethod
    from .runtime import (
        BaseComponent,
        Runtime,
    )
    from .execution import (
        Reply,
        Call,
    )


__all__ = (
    "AsyncDeclarator",
    "async_operation",
    "AsyncOperation",
    "BaseOperation",
    "Operation",
    "operation",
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
        cached  = runtime.plans.get(key)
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


def operation[OwnerT: SyncComponent, **P, T](
    method:     str | OpMethod,
    path:       str                                     = "/",
    response:   Any                                     = None,
    status:     int | None                              = None,
    errors:     Mapping[int, ErrorRule]                 = {},
    auth:       bool | None                             = None,
    media_type: str | None                              = None,
    retry:      bool | None                             = None,
) -> Callable[
    [Callable[Concatenate[OwnerT, P], T]],
    Operation[OwnerT, P, T],
]:
    """Declare one blocking API call on a namespace or resource.

    The decorated function's body is never executed. Its signature says
    what the caller passes, its return annotation says what comes back,
    and both are read once when the operation is first used.

    Parameters
    ----------
    path
        The operation's path relative to its component's. Defaults to
        the component's own path.
    response
        The response model, where it differs from the return
        annotation. `None` reads the annotation, then the component's
        `MODEL`.
    status
        The single status treated as success. `None` accepts any 2xx,
        which is what a read operation usually wants.
    errors
        Status-to-exception overrides for this operation alone. These
        win over the component's own map.
    auth
        Whether to send credentials. `None` inherits the component's
        `AUTH`, and a component declaring none sends them.
    media_type
        The response media type to ask for, sent as ``Accept``. A body
        labelled as another type raises `ResponseDecodingError`.
    retry
        Whether the client's retry policy may repeat this call. `None`
        allows it for an idempotent method, or any method carrying an
        idempotency key.

    Examples
    --------
    .. code-block:: python

        class Servers(Namespace[Server]):
            PATH = "/servers"

            @operation(OpMethod.GET, "/{server_id}")
            def retrieve(self, server_id: str) -> Server: ...
    """
    def decorate(
        fn: Callable[Concatenate[OwnerT, P], T],
    ) -> Operation[OwnerT, P, T]:
        return Operation(
            method     = method,
            path       = path,
            fn         = fn,
            response   = response,
            status     = status,
            errors     = errors,
            auth       = auth,
            media_type = media_type,
            retry      = retry,
        )
    return decorate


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


def async_operation(
    method:     str | OpMethod,
    path:       str                                     = "/",
    response:   Any                                     = None,
    status:     int | None                              = None,
    errors:     Mapping[int, ErrorRule]                 = {},
    auth:       bool | None                             = None,
    media_type: str | None                              = None,
    retry:      bool | None                             = None,
) -> AsyncDeclarator:
    """Declare one awaited API call on an async namespace or resource.

    Takes the same arguments as `operation` and differs only in that the
    call it produces must be awaited. The declaration may be written
    ``def`` or ``async def``.

    Examples
    --------
    .. code-block:: python

        class Servers(AsyncNamespace[Server]):
            PATH = "/servers"

            @async_operation(OpMethod.GET, "/{server_id}")
            def retrieve(self, server_id: str) -> Server: ...
    """
    def decorate(fn: Callable[..., Any]) -> AsyncOperation[Any, ..., Any]:
        return AsyncOperation(
            method     = method,
            path       = path,
            fn         = fn,
            response   = response,
            status     = status,
            errors     = errors,
            auth       = auth,
            media_type = media_type,
            retry      = retry,
        )
    return cast("AsyncDeclarator", decorate)
