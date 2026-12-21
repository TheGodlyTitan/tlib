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
from .binding import (
    plan_binding,
    type_hints,
)
from .runtime import (
    AsyncComponent,
    BaseComponent,
    SyncComponent,
    Declaration,
)
from .streaming import (
    AsyncStream,
    Stream,
)
from .paths import PathTemplate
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
    from .execution import (
        Reply,
        Call,
    )
    from .request import OpMethod
    from .runtime import Runtime


__all__ = (
    "AsyncDeclarator",
    "async_operation",
    "AsyncOperation",
    "BaseOperation",
    "check_mount",
    "Operation",
    "namespace",
    "operation",
    "resource",
    "Mount",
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


class Mount[CompT: BaseComponent](Declaration):
    """One child component declared on a client, namespace or resource.

    Resolves its child's mount path by joining the declared path beneath
    its parent's, then hands the child the parent's runtime and bound
    values. A static binding supplied at declaration time is fixed: a
    later `bind` or argument naming a different value is rejected rather
    than silently replacing it.

    Attributes
    ----------
    kind : `str`
        Either ``namespace`` or ``resource``, which decides where this
        mount is legal.
    """

    def __init__(
        self,
        path:    str | None,
        kind:    str,
        fn:      Callable[..., CompT],
        statics: Mapping[str, object],
    ) -> None:
        self.declared = path
        self.kind     = kind
        self.fn       = fn
        self.statics  = dict(statics)
        self.name     = fn.__name__
        self.child: type[CompT] | None = None

    def __set_name__(self, owner: type[Any], name: str) -> None:
        """Record the declared name and check the mount is legal here."""
        self.name = name
        check_mount(self.kind, owner, name)

    def resolve_child(self) -> type[CompT]:
        """Return the component class this mount yields.

        Read from the declaration's return annotation, since the body is
        never called.

        Raises
        ------
        `DefinitionError`
            If the return annotation is missing, cannot be resolved, or is
            not a component.
        """
        if self.child is not None:
            return self.child

        hints      = type_hints(self.fn)
        annotation = hints.get("return")

        written = self.fn.__annotations__.get("return")
        if annotation is None and written is not None:
            raise DefinitionError(
                f"@{self.kind} {self.name!r} returns {written!r}, which cannot "
                f"be resolved at runtime; declare the component at module "
                f"level and import it outside TYPE_CHECKING",
            )
        if annotation is None:
            raise DefinitionError(
                f"@{self.kind} {self.name!r} has no return annotation; it "
                f"must name the component class it mounts",
            )
        if not (isinstance(annotation, type)
                and issubclass(annotation, BaseComponent)):
            raise DefinitionError(
                f"@{self.kind} {self.name!r} returns {annotation!r}, which is "
                f"not a Namespace or Resource subclass",
            )

        child      = cast("type[CompT]", annotation)
        self.child = child
        return child

    def template(self) -> PathTemplate:
        """Return the path this mount declares, or its child's own."""
        child = self.resolve_child()
        if self.declared is not None:
            return PathTemplate.parse(self.declared)
        return child.path_template()

    def placeholders(self, seen: frozenset[type]) -> frozenset[str]:
        """Return the path parameters of this mount and all beneath it."""
        child = self.resolve_child()
        return self.template().params | child.declared_params(seen)

    @overload
    def __get__(self, obj: None, owner: type[Any]) -> Mount[CompT]: ...
    @overload
    def __get__(self, obj: object, owner: type[Any]) -> CompT: ...
    def __get__(
        self,
        obj:   object | None,
        owner: type[Any],
    ) -> Mount[CompT] | CompT:
        """Return the descriptor on the class, a mounted child otherwise."""
        if obj is None:
            return self

        from .client import BaseClient

        child = self.resolve_child()

        if isinstance(obj, BaseClient):
            runtime = obj.require_runtime()
            parent  = PathTemplate.parse("/")
            bound: dict[str, object] = dict(obj.bound)
            fixed:   frozenset[str]                  = frozenset()
            lineage: tuple[type[BaseComponent], ...] = ()
        elif isinstance(obj, BaseComponent):
            runtime = obj.require_runtime()
            parent  = obj.prefix
            bound   = dict(obj.bound)
            fixed   = obj.fixed
            lineage = obj.lineage
        else:
            raise DefinitionError(
                f"@{self.kind} {self.name!r} is declared on "
                f"{type(obj).__name__}, which is neither a client nor a "
                f"component",
            )

        prefix  = parent.join(self.template())
        unknown = self.statics.keys() - prefix.params
        if unknown and (unknown := unknown - child.declared_params()):
            raise DefinitionError(
                f"@{self.kind} {self.name!r} fixes {sorted(unknown)}, which "
                f"no path beneath it names",
            )

        instance = child()
        instance.attach(
            runtime = runtime,
            prefix  = prefix,
            bound   = {**bound, **self.statics},
            fixed   = fixed | self.statics.keys(),
            lineage = lineage,
        )
        return instance

    def __repr__(self) -> str:
        return f"<Mount {self.kind} {self.name} {self.declared}>"


def check_mount(kind: str, owner: type[Any], name: str) -> None:
    """Raise if a mount of `kind` is not legal on `owner`.

    Enforces the rule separating the two component kinds: a namespace is
    reachable directly from a client, a resource is not. Checked while
    the class is being defined, so the rule never becomes a question
    about which one to use.

    Raises
    ------
    `DefinitionError`
        If a namespace is mounted on a component, or a resource on a
        client.
    """
    from .client import BaseClient

    on_client = issubclass(owner, BaseClient)

    if kind == "namespace" and not on_client:
        raise DefinitionError(
            f"{owner.__name__}.{name} is declared with @namespace but "
            f"{owner.__name__} is not a Client; a namespace mounts on a "
            f"client and a resource mounts on a namespace or resource",
        )
    if kind == "resource" and on_client:
        raise DefinitionError(
            f"{owner.__name__}.{name} is declared with @resource but "
            f"{owner.__name__} is a Client; use @namespace for a component "
            f"reachable directly from the client",
        )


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


def namespace[CompT: BaseComponent](
    path: str | None = None,
    **statics: object,
) -> Callable[[Callable[..., CompT]], Mount[CompT]]:
    """Mount a namespace on a client, at `path`.

    Keyword arguments beyond `path` are static bindings: path parameters
    fixed at declaration time, which the caller never supplies.

    Parameters
    ----------
    path
        Where to mount, relative to the client's host. `None` uses the
        component's own `PATH`.

    Examples
    --------
    .. code-block:: python

        class Congress(Client):
            HOST = "https://api.congress.gov"

            @namespace(path="/{version}/bill", version="v3")
            def bills(self) -> Bills: ...
    """
    def decorate(fn: Callable[..., CompT]) -> Mount[CompT]:
        return Mount(path=path, kind="namespace", fn=fn, statics=statics)
    return decorate


def resource[CompT: BaseComponent](
    path: str | None = None,
    **statics: object,
) -> Callable[[Callable[..., CompT]], Mount[CompT]]:
    """Mount a resource beneath a namespace or another resource.

    Takes the same arguments as `namespace`. The two differ only in
    where they are legal, which `check_mount` enforces while the class
    is being defined.

    Examples
    --------
    .. code-block:: python

        class Bills(Namespace[Bill]):
            @resource(path="/{congress}/{bill_type}/{bill_number}/actions")
            def actions(self) -> Actions: ...
    """
    def decorate(fn: Callable[..., CompT]) -> Mount[CompT]:
        return Mount(path=path, kind="resource", fn=fn, statics=statics)
    return decorate
