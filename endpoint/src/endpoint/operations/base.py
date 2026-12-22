from __future__ import annotations
from typing import TYPE_CHECKING, Concatenate, Self
from copy import copy

from endpoint.errors import (
    ResponseValidationError,
    DefinitionError,
    EndpointError,
)
from endpoint.messages import (
    PathTemplate,
    merge_headers,
    AsyncStream,
    Stream,
)
from endpoint.binding import (
    fill_parameters,
    open_parameters,
    type_arguments,
    own_parameters,
    plan_binding,
    type_hints,
)
from endpoint.components import (
    AsyncComponent,
    Declaration,
)
from endpoint.pagination import PageGuard

from .plan import RequestPlan
from .arguments import plan_call
from .pages import (
    forget_key,
    page_token,
    url_call,
)

if TYPE_CHECKING:
    from collections.abc import Generator, Callable, Mapping
    from typing import Any
    from endpoint.errors import ErrorRule
    from endpoint.engine import (
        Runtime,
        Call,
    )
    from endpoint.components import BaseComponent
    from .format import Format
    from .pages import NextPage


__all__ = (
    "BaseOperation",
)


class BaseOperation[OwnerT: BaseComponent, **P, T](Declaration):
    """One declared API call, apart from how it is sent.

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
        unwrap:     Callable[[Any], Any] | None,
        status:     int | None,
        errors:     Mapping[int, ErrorRule],
        auth:       bool | None,
        media_type: str | None,
        headers:    Mapping[str, str],
        retry:      bool | None,
        next_page:  NextPage | None,
        page_limit: int,
        formats:    tuple[Format[Any], ...],
    ) -> None:
        self.method     = str(method)
        self.declared   = PathTemplate.parse(path)
        self.fn         = fn
        self.response   = response
        self.unwrap     = unwrap
        self.status     = status
        self.errors     = dict(errors)
        self.auth       = auth
        self.media_type = media_type
        self.headers    = dict(headers)
        self.retry      = retry
        self.next_page  = next_page
        self.page_limit = page_limit
        self.formats    = formats
        self.name       = fn.__name__
        self.owner: type[Any] | None = None
        self.others: dict[Format[Any], Self] = {}

        # Copied rather than via update_wrapper, which types its target as
        # a callable and a descriptor is not one.
        self.__doc__      = fn.__doc__
        self.__name__     = fn.__name__
        self.__qualname__ = fn.__qualname__

        if unwrap is not None and response in (None, Stream, AsyncStream):
            raise DefinitionError(
                f"{fn.__qualname__!r} declares unwrap= and no envelope to "
                f"open; name its model with response=",
            )

    def __set_name__(self, owner: type[OwnerT], name: str) -> None:
        """Record the declared name and the component it is declared on."""
        self.name  = name
        self.owner = owner

    def placeholders(self, seen: frozenset[type]) -> frozenset[str]:
        """Return the path parameters this operation's own path names."""
        return self.declared.params

    def resolve_response(self) -> Any:
        """Return the response model this operation decodes into.

        An explicit `response=` wins; otherwise the declaration's return
        annotation is used.

        Returns
        -------
        `Any`
            The model, or `None` where nothing is declared. A declared
            ``-> None`` gives `NoneType`.

        Raises
        ------
        `DefinitionError`
            If the return annotation cannot be resolved at runtime, which
            would otherwise discard the body in silence.
        """
        if self.response is not None:
            return self.response

        hints   = type_hints(self.fn, self.owner)
        written = self.fn.__annotations__.get("return")
        if written is not None and "return" not in hints:
            raise DefinitionError(
                f"{self.fn.__qualname__!r} returns {written!r}, which cannot "
                f"be resolved at runtime; import it outside TYPE_CHECKING",
            )
        return hints.get("return")

    def fill_response(self, model: Any, component: type[Any]) -> Any:
        """Return `model` with the parameters `component` fills replaced.

        Raises
        ------
        `DefinitionError`
            If it still names a type parameter, which would otherwise
            decode as untyped data.
        """
        if self.owner is None:
            return model
        model = fill_parameters(model, type_arguments(component, self.owner))
        names = open_parameters(model, own_parameters(self.owner))
        if names:
            listed = ", ".join(dict.fromkeys(names))
            raise DefinitionError(
                f"{self.fn.__qualname__!r} returns {listed}, which "
                f"{component.__name__} does not fill; name a model for it "
                f"where the class is subclassed, or Any for untyped data",
            )
        return model

    def in_format(self, form: Format[Any]) -> Self:
        """Return this operation as it answers in one of its `formats`.

        Made once for each, because a client keeps a plan per operation.

        Raises
        ------
        `DefinitionError`
            If the operation does not list `form`.
        """
        if form not in self.formats:
            raise DefinitionError(
                f"{self.fn.__qualname__!r} does not list {form.accept} with "
                f"that model in formats=",
            )
        if form not in self.others:
            other            = copy(self)
            other.response   = form.model
            other.unwrap     = None
            other.next_page  = None
            other.formats    = ()
            other.media_type = form.label or form.accept
            other.headers    = merge_headers(
                self.headers, {"Accept": form.accept},
            )
            self.others.setdefault(form, other)
        return self.others[form]

    def call_key(
        self,
        prefix:  PathTemplate,
        lineage: tuple[type[BaseComponent], ...],
    ) -> tuple[object, ...]:
        """Return what tells this operation from any other of a client."""
        return (self, prefix.template, lineage)

    def plan_for(self, component: BaseComponent) -> RequestPlan:
        """Return the resolved plan for this operation under `component`.

        Cached on the client's runtime, per mount path and per chain of
        components above it, since each contributes to the plan.

        Raises
        ------
        `DefinitionError`
            If neither the declaration nor the component's `MODEL` names
            a response model, if the declaration names a type parameter
            the component does not fill, or if it names the other mode's
            stream type.
        """
        runtime = component.require_runtime()
        key     = self.call_key(component.prefix, component.lineage)
        cached: RequestPlan | None = runtime.plans.get(key)
        if cached is not None:
            return cached

        full     = component.prefix.join(self.declared)
        declared = self.resolve_response()
        model    = declared if declared is not None else type(component).MODEL
        if model is None:
            raise DefinitionError(
                f"{self.fn.__qualname__!r} declares no response model; "
                f"annotate its return, with -> None if it returns nothing, "
                f"or set MODEL on {type(component).__name__}",
            )
        model = self.fill_response(model, type(component))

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
            binding    = plan_binding(self.fn, full, self.owner),
            response   = model,
            status     = self.status,
            errors     = errors,
            auth       = auth,
            media_type = self.media_type,
            headers    = self.headers,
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
        runtime.called.add(self.call_key(component.prefix, component.lineage))
        return plan, runtime, call

    def page_calls(
        self,
        component: BaseComponent,
        args:      tuple[object, ...],
        kwargs:    Mapping[str, object],
    ) -> Generator[tuple[RequestPlan, Runtime, Call], Any, None]:
        """Yield the call for each page, and be sent the page it returned.

        Raises
        ------
        `DefinitionError`
            If the operation declares no `next_page`.
        `PaginationError`
            If a page names one already visited, or `page_limit` is
            reached.
        """
        if self.next_page is None:
            raise DefinitionError(
                f"{self.fn.__qualname__!r} declares no next_page=, so it has "
                f"no pages to walk",
            )
        plan, runtime, first = self.prepare(component, args, kwargs)

        header = runtime.idempotency_header
        guard  = PageGuard(self.page_limit)
        sent   = {
            name: forget_key(value) for name, value
            in plan.binding.arguments(args, kwargs, component.bound).items()
        }
        page = yield plan, runtime, first
        while page is not None:
            following = self.next_page(page, sent)
            if following is None or following == "":
                return
            if isinstance(following, str):
                call = url_call(first, following, header)
            else:
                sent = {**sent, **following}
                call = self.prepare(component, (), sent)[2]
            guard.admit(page_token(call.request, header))
            page = yield plan, runtime, call

    def open_result(self, decoded: Any) -> Any:
        """Return what a call returns, given the model its body became.

        Raises
        ------
        `ResponseValidationError`
            If `unwrap` could not read the model. An Endpoint exception
            it raises itself is left as it is.
        """
        if self.unwrap is None or decoded is None:
            return decoded
        try:
            return self.unwrap(decoded)
        except EndpointError:
            raise
        except Exception as exc:
            raise ResponseValidationError(
                f"{self.fn.__qualname__!r} could not unwrap its response: "
                f"{type(exc).__name__}",
            ) from exc

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.method} {self.declared}>"
