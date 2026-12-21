from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar

from endpoint.errors import (
    ConfigurationError,
    DefinitionError,
)
from endpoint.messages import (
    encode_segment,
    PathTemplate,
    check_fixed,
)

from .declaration import Declaration

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any
    from endpoint.errors import ErrorRule
    from endpoint.engine import Runtime


__all__ = (
    "BaseComponent",
)


class BaseComponent:
    """Shared declaration state for a namespace or a resource.

    A subclass declares its path, its default model, its error map and
    whether its operations need credentials. Instances of it are created
    by the mount descriptor, never by an SDK directly.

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
    """

    PATH:   ClassVar[str]                     = "/"
    MODEL:  ClassVar[Any]                     = None
    ERRORS: ClassVar[Mapping[int, ErrorRule]] = {}
    AUTH:   ClassVar[bool | None]             = None
    HOST:   ClassVar[str | None]              = None

    def __init__(
        self,
        runtime: Runtime | None                          = None,
        prefix:  PathTemplate | None                     = None,
        bound:   Mapping[str, object] | None             = None,
        fixed:   frozenset[str]                          = frozenset(),
        lineage: tuple[type[BaseComponent], ...] | None  = None,
    ) -> None:
        self.runtime = runtime
        self.prefix  = prefix if prefix is not None else PathTemplate.parse("/")
        self.bound: dict[str, object] = dict(bound or {})
        self.fixed   = fixed
        self.lineage = lineage or (type(self),)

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
        if cls in seen:
            return frozenset()
        names: set[str] = set()
        for klass in cls.__mro__:
            for value in vars(klass).values():
                if isinstance(value, Declaration):
                    names |= value.placeholders(seen | {cls})
        return frozenset(names)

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
            if encode_segment(params[name]) != encode_segment(self.bound[name]):
                raise DefinitionError(
                    f"{type(self).__name__}.{name} is fixed to "
                    f"{self.bound[name]!r} by its mount and cannot be bound "
                    f"to {params[name]!r}",
                )

        clone = type(self)(
            self.runtime,
            self.prefix,
            {**self.bound, **params},
            self.fixed,
            self.lineage,
        )
        return clone

    # ── Runtime ──────────────────────────────────────────────────────────────

    def attach(
        self,
        runtime: Runtime,
        prefix:  PathTemplate,
        bound:   Mapping[str, object],
        fixed:   frozenset[str]                  = frozenset(),
        lineage: tuple[type[BaseComponent], ...] = (),
    ) -> None:
        """Give this component the runtime and mount context of its parent.

        Called by the mount descriptor. An SDK never calls it.

        Parameters
        ----------
        fixed
            Names in `bound` a mount set, which nothing may rebind.
        lineage
            The component classes above this one, outermost first.
        """
        self.runtime = runtime
        self.prefix  = prefix
        self.bound   = dict(bound)
        self.fixed   = fixed
        self.lineage = (*lineage, type(self))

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
                f"it with @namespace or @resource rather than constructing "
                f"it directly",
            )
        return self.runtime

    def url_for(self, path: str, values: Mapping[str, object]) -> str:
        """Return the absolute URL of one path beneath this component.

        Raises
        ------
        `RequestValidationError`
            If `values` contradicts one a mount fixed.
        """
        runtime = self.require_runtime()
        for name in self.fixed & set(values):
            check_fixed(name, self.bound[name], values[name])

        full = self.prefix.join(PathTemplate.parse(path))
        host = self.declared_host() or runtime.base_url
        return f"{host}{full.render({**self.bound, **values})}"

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
