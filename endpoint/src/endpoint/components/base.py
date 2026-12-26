from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar
from dataclasses import replace
from copy import copy

from endpoint.errors import (
    RequestValidationError,
    ConfigurationError,
    DefinitionError,
    HTTPStatusError,
    check_errors,
)
from endpoint.messages import (
    check_late_password,
    hide_credentials,
    same_segment,
    fill_address,
    PathTemplate,
    check_fixed,
    is_complete,
    is_sendable,
    ROOT_PATH,
)
from endpoint.binding import declared_params
from endpoint.engine import direct_call

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any
    from endpoint.errors import ErrorRule
    from endpoint.messages import RequestOptions
    from endpoint.engine import (
        Runtime,
        Call,
    )


__all__ = (
    "COMPONENT_NAMES",
    "BaseComponent",
)


class BaseComponent:
    """Shared declaration state for a component.

    A subclass declares its path, its default model, its error map and
    whether its operations need credentials. Instances of it are created
    by the mount descriptor, never by an SDK directly. A mounted component
    is made afresh each time it is read, so state set on one does not last.

    Attributes
    ----------
    PATH : `ClassVar[str]`
        This component's path relative to whatever it is mounted on.
    MODEL : `ClassVar[Any]`
        The response model its operations use when they declare none of
        their own. `None` leaves every operation to declare its own.
    ERRORS : `ClassVar[Mapping[int, ErrorRule]]`
        Status-to-exception overrides applying to every operation
        beneath this component, those of mounted children included.
    AUTH : `ClassVar[bool | None]`
        Whether operations here send credentials. `None` inherits from
        the parent, which is what a component declaring nothing does.
    HOST : `ClassVar[str | None]`
        The host this component and its children are served from, where
        an API splits itself over several. `None` inherits. Credentials
        are sent to it, since the SDK named it.

    Raises
    ------
    `ConfigurationError`
        When a subclass is defined, if its `ERRORS` is keyed by anything
        but integers or names something that cannot be called. A value of
        `None` restores the framework's own class for that status. Also if
        its `HOST` is not an ``http`` or ``https`` URL, names a port that is
        not a number up to 65535, has a space in its host name or at an
        end, or a control character, has a query or a fragment, or may hold
        a password with an unencoded ``/``.
    """

    PATH:   ClassVar[str]                     = "/"
    MODEL:  ClassVar[Any]                     = None
    ERRORS: ClassVar[Mapping[int, ErrorRule]] = {}
    AUTH:   ClassVar[bool | None]             = None
    HOST:   ClassVar[str | None]              = None

    def __init_subclass__(cls, **kwargs: object) -> None:
        """Refuse a class setting that could never work."""
        super().__init_subclass__(**kwargs)
        check_errors({
            status: HTTPStatusError if rule is None else rule
            for status, rule in cls.error_map().items()
        })
        host = cls.HOST
        if host is not None:
            check_late_password(f"{cls.__name__}.HOST", host)
        if host is not None and (
            not is_sendable(host) or "?" in host or "#" in host
        ):
            raise ConfigurationError(
                f"{cls.__name__}.HOST {hide_credentials(host)!r} is not a URL "
                f"such as https://api.example.com, without a query",
            )

    def __init__(
        self,
        runtime: Runtime | None                          = None,
        prefix:  PathTemplate | None                     = None,
        bound:   Mapping[str, object] | None             = None,
        fixed:   frozenset[str]                          = frozenset(),
        lineage: tuple[type[BaseComponent], ...]         = (),
    ) -> None:
        self.runtime = runtime
        self.prefix  = prefix if prefix is not None else ROOT_PATH
        self.bound: dict[str, object] = dict(bound or {})
        self.fixed   = fixed
        self.lineage = (*lineage, type(self))
        # The attribute path from the client, for a hook to read.
        self.mount_name = ""

    # ── Declaration ──────────────────────────────────────────────────────────

    @classmethod
    def path_template(cls) -> PathTemplate:
        """Return this component's own declared path, parsed."""
        return PathTemplate.parse(cls.PATH)

    @classmethod
    def declared_params(
        cls,
        seen: frozenset[type] = frozenset(),
    ) -> frozenset[str]:
        """Return path parameters named by operations and mounts here."""
        return declared_params(cls, seen)

    @property
    def unbound(self) -> frozenset[str]:
        """Return the placeholder names still needing a value."""
        declared = self.prefix.params
        return frozenset(declared) - frozenset(self.bound)

    @property
    def is_ready(self) -> bool:
        """Return whether every placeholder in the mount path has a value.

        An operation of its own may still supply the rest, so a component
        that is not ready is not necessarily unusable.
        """
        return not self.unbound

    # ── Binding ──────────────────────────────────────────────────────────────

    def bind[SelfT: BaseComponent](self: SelfT, **params: object) -> SelfT:
        """Return a copy of this component with `params` fixed.

        Makes no request and does not mutate the receiver, so one bound
        context can be reused and several can coexist.

        Raises
        ------
        `DefinitionError`
            If a name is a placeholder neither in this component's mount
            path nor in anything declared beneath it, or if it was fixed
            by a mount to a different value.
        """
        accepted = self.prefix.params | type(self).declared_params()
        unknown  = sorted(set(params) - set(accepted))
        if unknown:
            listed   = ", ".join(unknown)
            declared = ", ".join(sorted(accepted)) or "none"
            raise DefinitionError(
                f"{type(self).__name__} has no path parameter(s) {listed}; "
                f"it declares: {declared}",
            )

        for name in self.fixed & set(params):
            try:
                same = same_segment(params[name], self.bound[name])
            except RequestValidationError:  # It has no text to compare.
                same = False
            if not same:
                raise DefinitionError(
                    f"{type(self).__name__}.{name} is fixed to "
                    f"{self.bound[name]!r} by its mount and cannot be bound "
                    f"to {params[name]!r}",
                )

        clone       = copy(self)
        clone.bound = {**self.bound, **params}
        return clone

    # ── Runtime ──────────────────────────────────────────────────────────────

    def attach(
        self,
        runtime: Runtime,
        prefix:  PathTemplate,
        bound:   Mapping[str, object],
        fixed:   frozenset[str]                  = frozenset(),
        lineage: tuple[type[BaseComponent], ...] = (),
        name:    str                             = "",
    ) -> None:
        """Give this component the runtime and mount context of its parent.

        Called by the mount descriptor. An SDK never calls it.

        Parameters
        ----------
        fixed
            Names in `bound` a mount set, which nothing may rebind.
        lineage
            The component classes above this one, outermost first.
        name
            The attribute path that leads here from the client.
        """
        self.runtime = runtime
        self.prefix  = prefix
        self.bound   = dict(bound)
        self.fixed   = fixed
        self.lineage = (*lineage, type(self))

        self.mount_name = name

    def require_runtime(self) -> Runtime:
        """Return this component's runtime.

        Raises
        ------
        `ConfigurationError`
            If the component was constructed outside a client, which
            leaves it with no transport to send through.
        """
        if self.runtime is None:
            raise ConfigurationError(
                f"{type(self).__name__} is not mounted on a client; declare "
                f"it with @mount rather than constructing it directly",
            )
        return self.runtime

    def url_for(self, path: str, values: Mapping[str, object]) -> str:
        """Return the absolute URL of one path beneath this component.

        A complete URL is filled in and not joined to this component's. Only
        what comes before the query or fragment is filled in.

        Raises
        ------
        `DefinitionError`
            If that part of `path` has a malformed or repeated placeholder.
            Also if `path` is relative and has one in its query or fragment,
            or one the mount path has too.
        `RequestValidationError`
            If `values` contradicts one a mount fixed or names no
            placeholder of the URL's filled part, a placeholder has no
            value, or a value cannot be written in a path.
        `ConfigurationError`
            If the component is not mounted on a client.
        """
        runtime = self.require_runtime()
        for name in self.fixed & set(values):
            check_fixed(name, self.bound[name], values[name])

        full = fill_address(self.prefix, path, self.bound, values)
        if is_complete(full):
            return full
        host = self.declared_host() or runtime.base_url
        return f"{host}{full}"

    def _direct_call(
        self,
        method:      str,
        path:        str,
        response:    Any,
        path_params: Mapping[str, object] | None,
        params:      Mapping[str, object] | None,
        headers:     Mapping[str, str | None] | None,
        body:        object,
        media_type:  str,
        options:     RequestOptions | None,
    ) -> tuple[Runtime, Call, dict[int, ErrorRule]]:
        """Return what sends one undeclared request, and its error map."""
        runtime = self.require_runtime()
        url     = self.url_for(path, path_params or {})
        host    = self.declared_host()
        scoped  = runtime if host is None else replace(runtime, base_url=host)
        errors  = self.merged_errors()
        call    = direct_call(
            scoped, method, url, response, params, headers, body, media_type,
            options, self.sends_auth(), errors,
        )
        return scoped, call, errors

    def declared_host(self) -> str | None:
        """Return the nearest `HOST` declared in this component's lineage."""
        for klass in reversed(self.lineage):
            if klass.HOST is not None:
                return klass.HOST.rstrip("/")
        return None

    def sends_auth(self) -> bool:
        """Return the nearest `AUTH` in the lineage, True where none is."""
        for klass in reversed(self.lineage):
            if klass.AUTH is not None:
                return klass.AUTH
        return True

    def merged_errors(self) -> dict[int, ErrorRule]:
        """Return the client's error map with each component's over it."""
        merged = dict(self.require_runtime().errors)
        for klass in self.lineage:
            merged.update(klass.error_map())
        return merged

    @classmethod
    def error_map(cls) -> dict[int, ErrorRule]:
        """Return the status overrides this class declares itself.

        Walks the MRO from the base down, so a subclass override wins
        over the class it inherited from.
        """
        merged: dict[int, ErrorRule] = {}
        for klass in reversed(cls.__mro__):
            declared = klass.__dict__.get("ERRORS")
            if declared:
                merged.update(declared)
        return merged

    def __repr__(self) -> str:
        state = "ready" if self.is_ready else f"unbound={sorted(self.unbound)}"
        return f"<{type(self).__name__} {self.prefix.template} {state}>"


COMPONENT_NAMES: frozenset[str] = frozenset(
    name for name in (*dir(BaseComponent), *vars(BaseComponent()), "request")
    if not name.startswith("__")
)
"""Names no operation or mount may take, since Endpoint uses each."""
