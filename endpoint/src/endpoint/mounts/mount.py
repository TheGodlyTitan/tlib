from __future__ import annotations
from typing import TYPE_CHECKING, get_origin, overload, cast
from types import new_class

from endpoint.errors import DefinitionError
from endpoint.messages import (
    same_segment,
    PathTemplate,
)
from endpoint.binding import (
    written_annotations,
    open_parameters,
    Declaration,
    check_name,
    type_hints,
)
from endpoint.clients import (
    CLIENT_NAMES,
    AsyncClient,
    BaseClient,
)
from endpoint.components import (
    COMPONENT_NAMES,
    AsyncComponent,
    BaseComponent,
    SyncComponent,
)

from .rules import check_mount

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any


__all__ = (
    "Mount",
)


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
        self.owner: type[Any] | None   = None
        self.child: type[CompT] | None = None

    def __set_name__(self, owner: type[Any], name: str) -> None:
        """Record the declared name and check the mount is legal here."""
        self.name  = name
        self.owner = owner
        check_mount(self.kind, owner, name)
        on_client = self.kind == "namespace"
        check_name(owner, name, CLIENT_NAMES if on_client else COMPONENT_NAMES)

    def resolve_child(self) -> type[CompT]:
        """Return the component class this mount yields.

        Read from the declaration's return annotation, since the body is
        never called. A generic component named with its arguments, such
        as ``Listing[ActionsPage]``, is given a subclass of its own.

        Raises
        ------
        `DefinitionError`
            If the return annotation is missing, cannot be resolved, is
            not a component, or names a type parameter.
        """
        if self.child is not None:
            return self.child

        hints      = type_hints(self.fn, self.owner)
        annotation = hints.get("return")

        written = written_annotations(self.fn).get("return")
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
        origin = get_origin(annotation)
        named  = annotation if origin is None else origin
        if not (isinstance(named, type) and issubclass(named, BaseComponent)):
            raise DefinitionError(
                f"@{self.kind} {self.name!r} returns {annotation!r}, which is "
                f"not a Namespace or Resource subclass",
            )

        if origin is not None:
            listed = ", ".join(open_parameters(annotation, ()))
            if listed:
                raise DefinitionError(
                    f"@{self.kind} {self.name!r} mounts {named.__name__} with "
                    f"{listed} left open; name a model for it",
                )
            annotation = new_class(named.__name__, (annotation,))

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
        """Return the descriptor on the class, a mounted child otherwise.

        Raises
        ------
        `DefinitionError`
            If the mount is not legal on `obj`, which may inherit it from
            a mixin, or fixes a value already bound to another.
        """
        if obj is None:
            return self

        check_mount(self.kind, type(obj), self.name)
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
        self.check_mode(type(obj), child)

        prefix  = parent.join(self.template())
        unknown = self.statics.keys() - prefix.params
        if unknown and (unknown := unknown - child.declared_params()):
            raise DefinitionError(
                f"@{self.kind} {self.name!r} fixes {sorted(unknown)}, which "
                f"no path beneath it names",
            )
        for name, value in self.statics.items():
            if name in bound and not same_segment(bound[name], value):
                raise DefinitionError(
                    f"@{self.kind} {self.name!r} fixes {name} to {value!r}, "
                    f"but {bound[name]!r} is already bound above it",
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

    def check_mode(self, parent: type[Any], child: type[CompT]) -> None:
        """Raise if one of the two blocks and the other is awaited."""
        awaited = issubclass(parent, (AsyncClient, AsyncComponent))
        if issubclass(child, SyncComponent if awaited else AsyncComponent):
            kinds = ("awaited", "blocking")
            above, below = kinds if awaited else reversed(kinds)
            raise DefinitionError(
                f"@{self.kind} {self.name!r} mounts {child.__name__}, whose "
                f"calls are {below}, on {parent.__name__}, whose calls are "
                f"{above}",
            )

    def __repr__(self) -> str:
        return f"<Mount {self.kind} {self.name} {self.declared}>"
