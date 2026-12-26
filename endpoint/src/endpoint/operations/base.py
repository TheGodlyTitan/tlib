from __future__ import annotations
from typing import TYPE_CHECKING, Concatenate, Self
from collections.abc import Iterator, Mapping
from copy import copy
from dataclasses import replace
from inspect import getgeneratorstate, GEN_CLOSED
from urllib.parse import urljoin

from endpoint.errors import (
    ResponseValidationError,
    DefinitionError,
    PaginationError,
    EndpointError,
    RequestValidationError,
    HTTPStatusError,
    check_errors,
)
from endpoint.messages import (
    PathTemplate,
    encode_segment,
    merge_headers,
    AsyncStream,
    Stream,
)
from endpoint.engine import check_response, plain_model
from endpoint.binding import (
    written_annotations,
    fill_parameters,
    open_parameters,
    type_arguments,
    own_parameters,
    bind_defaults,
    plan_binding,
    Declaration,
    check_name,
    type_hints,
)
from endpoint.components import (
    COMPONENT_NAMES,
    AsyncComponent,
    BaseComponent,
)
from endpoint.clients import BaseClient
from endpoint.pagination import PageGuard

from .plan import RequestPlan
from .arguments import plan_call
from .pages import (
    open_generators,
    restore_headers,
    used_headers,
    page_token,
    renew_key,
    url_call,
    tracked,
)

if TYPE_CHECKING:
    from collections.abc import Generator, Callable
    from typing import Any
    from endpoint.errors import ErrorRule
    from endpoint.engine import (
        Runtime,
        Call,
    )
    from .format import Format
    from .pages import NextPage


__all__ = (
    "BaseOperation",
    "fixed_key",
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
        # Only a function, or what wraps one, has a name and a signature.
        if not callable(fn) or not hasattr(fn, "__qualname__"):
            raise DefinitionError(
                f"an operation is declared on a function, not a "
                f"{type(fn).__name__}; write a `def` for it",
            )

        self.method     = str(method).upper()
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

        # A `None` restores the framework's own class for that status.
        check_errors({
            code: HTTPStatusError if rule is None else rule
            for code, rule in self.errors.items()
        })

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
        """Record the declared name and the component it is declared on.

        Raises
        ------
        `DefinitionError`
            If it is declared on a client, or takes a name every component
            has.
        """
        if issubclass(owner, BaseClient):
            raise on_client(owner, name)
        check_name(owner, name, COMPONENT_NAMES)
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
        written = written_annotations(self.fn).get("return")
        if written is not None and "return" not in hints:
            raise DefinitionError(
                f"{self.fn.__qualname__!r} returns {written!r}, which cannot "
                f"be resolved at runtime; import it outside TYPE_CHECKING",
            )
        return hints.get("return")

    def fill_response(self, model: Any, component: type[Any]) -> Any:
        """Return `model` with the parameters `component` fills replaced.

        One it leaves open is replaced by its default.

        Raises
        ------
        `DefinitionError`
            If it still names a type parameter, which would otherwise
            decode as untyped data.
        """
        if self.owner is None:
            return model
        # One mounted as it is has nothing but its own defaults.
        own    = bind_defaults(component, own_parameters(component), ())
        filled = {
            parameter: fill_parameters(argument, own)
            for parameter, argument
            in type_arguments(component, self.owner).items()
        }
        # Filled once: a second pass would open a recursive alias again.
        model = fill_parameters(model, {**own, **filled})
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
            stream type or a `Result` that cannot be built. Also if a
            client inherits the operation from a mixin.
        """
        if not isinstance(component, BaseComponent):
            raise on_client(type(component), self.name)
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
        check_response(model)

        is_async = isinstance(component, AsyncComponent)
        plain    = plain_model(model)
        if plain is (Stream if is_async else AsyncStream):
            expected = "AsyncStream" if is_async else "Stream"
            raise DefinitionError(
                f"{self.fn.__qualname__!r} returns {plain.__name__}, which "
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
        path  = plan.path
        call  = replace(
            call,
            operation = f"{component.mount_name}.{self.name}",
            template  = path.template,
        )
        fixed = {name: component.bound[name] for name in component.fixed}
        runtime.called.add((
            self.call_key(component.prefix, component.lineage),
            fixed_key(fixed),
        ))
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
            If `next_page` fails or returns something else, a page names
            one already visited, or `page_limit` is reached.
        """
        if self.next_page is None:
            raise DefinitionError(
                f"{self.fn.__qualname__!r} declares no next_page=, so it has "
                f"no pages to walk",
            )
        # Every page is sent these, so an iterator is read once and kept.
        binding = self.plan_for(component).binding
        sent    = binding.arguments(args, kwargs, component.bound)
        for spec in binding.query:
            value = sent[spec.name]
            if isinstance(value, Iterator):
                sent[spec.name] = [*value]
        # A header's encoder is handed a generator itself, so one it reads to
        # the end for the first page has nothing left for the next.
        for spec in binding.headers:
            if spec.marker.encoder is not None:
                sent[spec.name] = tracked(sent[spec.name])
        unread  = open_generators(binding.headers, sent)
        options = sent.get(binding.options or "")
        plan, runtime, first = self.prepare(component, (), sent)
        used    = used_headers(first, unread)

        header = runtime.idempotency_header
        # A key covers the first page, so a spent one is not sent again.
        for spec, value in unread:
            if (header is not None and spec.wire.lower() == header.lower()
                    and getgeneratorstate(value) == GEN_CLOSED):
                sent[spec.name] = None

        guard  = PageGuard(self.page_limit)
        guard.start(page_token(first.request, header))
        call = replace(first, reached=[])
        page = yield plan, runtime, call
        while page is not None:
            following = self.read_next(page, sent)
            if following is None or following == "":
                return
            if isinstance(following, str):
                assert call.reached
                try:
                    # Relative to the URL that answered, which a redirect may
                    # have changed.
                    target = urljoin(call.reached[0], following)
                    call   = url_call(first, target, header)
                except ValueError:
                    raise PaginationError(
                        f"{self.fn.__qualname__!r} was given a next page "
                        f"that is not a URL",
                    ) from None
            else:
                sent = {**sent, **following}
                call = self.prepare(component, (), sent)[2]
                # Either page's options may set the header themselves.
                given = (options, sent.get(binding.options or ""))
                call  = restore_headers(call, used, sent, given)
                call  = renew_key(call, first, header)
            guard.admit(page_token(call.request, header))
            call = replace(call, reached=[])
            page = yield plan, runtime, call

    def read_next(
        self,
        page: Any,
        sent: Mapping[str, Any],
    ) -> Mapping[str, object] | str | None:
        """Return what `next_page` reads from one page.

        Raises
        ------
        `PaginationError`
            If it raises, or returns anything but a mapping, text or
            `None`. An Endpoint exception it raises is left as it is.
        """
        assert self.next_page is not None
        try:
            following: object = self.next_page(page, sent)
        except EndpointError:
            raise
        except Exception as exc:
            raise PaginationError(
                f"{self.fn.__qualname__!r} could not read its next page: "
                f"{type(exc).__name__}",
            ) from exc
        if following is None or isinstance(following, (str, Mapping)):
            return following
        raise PaginationError(
            f"{self.fn.__qualname__!r} has a next_page returning "
            f"{type(following).__name__}; return a mapping, a URL or None",
        )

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


def on_client(owner: type[Any], name: str) -> DefinitionError:
    """Return the error for an operation declared on a client."""
    return DefinitionError(
        f"{owner.__name__}.{name} is an operation on a client; declare it on "
        f"a Resource or AsyncResource and mount that with @mount",
    )


def fixed_key(fixed: Mapping[str, object]) -> frozenset[tuple[str, str]]:
    """Return what tells apart mounts that fix different values.

    Each as a path writes it, so binding one again in another form, as
    `bind` allows, changes nothing.
    """
    return frozenset((name, written(value)) for name, value in fixed.items())


def written(value: object) -> str:
    """Return a value as a path segment, or its `repr` if it cannot be one."""
    try:
        return encode_segment(value)
    except RequestValidationError:
        return repr(value)
