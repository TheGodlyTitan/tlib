from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    get_origin,
    TypeVarTuple,
    overload,
    get_args,
    cast,
)
from types import new_class

from endpoint.errors import (
    RequestValidationError,
    DefinitionError,
)
from endpoint.messages import (
    same_segment,
    PathTemplate,
    ROOT_PATH,
)
from endpoint.binding import (
    written_annotations,
    fill_parameters,
    open_parameters,
    own_parameters,
    bind_defaults,
    Declaration,
    UNRESOLVED,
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

if TYPE_CHECKING:
    from collections.abc import (
        Callable,
        Mapping,
    )
    from typing import Any


__all__ = (
    "Mount",
)


class Mount[CompT: BaseComponent](Declaration):
    """One child component declared on a client or another component.

    Resolves its child's mount path by joining the declared path beneath
    its parent's, then hands the child the parent's runtime and bound
    values. A static binding supplied at declaration time is fixed: a
    later `bind` or argument naming a different value is rejected rather
    than silently replacing it.
    """

    def __init__(
        self,
        path:    str | None,
        fn:      Callable[..., CompT],
        statics: Mapping[str, object],
    ) -> None:
        # Only a function, or what wraps one, has a name of its own. So do an
        # operation, a mount and, since Python 3.13, a property.
        if not hasattr(fn, "__name__") or isinstance(fn, (Declaration, property)):
            raise DefinitionError(
                f"a mount is declared on a function, not a "
                f"{type(fn).__name__}; write a `def` for it",
            )

        self.declared = path
        self.fn       = fn
        self.statics  = dict(statics)
        self.name     = fn.__name__
        self.owner: type[Any] | None   = None
        self.child: type[CompT] | None = None
        # Parsed here, so that a malformed one fails with the class.
        self.path = None if path is None else PathTemplate.parse(path)

    def __set_name__(self, owner: type[Any], name: str) -> None:
        """Record the declared name and check Endpoint does not use it."""
        self.name  = name
        self.owner = owner
        if issubclass(owner, BaseClient):
            reserved = CLIENT_NAMES
        elif issubclass(owner, BaseComponent):
            reserved = COMPONENT_NAMES
        else:
            # Either kind may inherit a mixin, so it keeps clear of both.
            reserved = CLIENT_NAMES | COMPONENT_NAMES
        check_name(owner, name, reserved)

    def resolve_child(self) -> type[CompT]:
        """Return the component class this mount yields.

        Read from the declaration's return annotation, since the body is
        never called. A ``type`` alias is followed to what it names, unless
        it is generic. A generic component named with its arguments, such
        as ``Listing[ActionsPage]``, is given a subclass of its own.

        Raises
        ------
        `DefinitionError`
            If the return annotation is missing, cannot be resolved, is
            a generic ``type`` alias, is not a component, or names a type
            parameter.
        """
        if self.child is not None:
            return self.child

        annotation = read_annotation(self)
        target     = follow_alias(annotation, self.name)
        origin     = get_origin(target)
        named      = target if origin is None else origin
        if (
            type(named).__name__ == "TypeAliasType"
            and getattr(named, "__type_params__", None)
        ):
            raise DefinitionError(
                f"@mount {self.name!r} returns {annotation!r}, which goes "
                f"through a generic `type` alias; a mount does not follow "
                f"one, so name the component class itself",
            )
        if not (isinstance(named, type) and issubclass(named, BaseComponent)):
            raise DefinitionError(
                f"@mount {self.name!r} returns {annotation!r}, which is "
                f"not a Resource or AsyncResource subclass",
            )
        if origin is not None:
            target = close_generic(named, target, self.name)

        child      = cast("type[CompT]", target)
        self.child = child
        return child

    def template(self) -> PathTemplate:
        """Return the path this mount declares, or its child's own."""
        if self.path is None:
            self.path = self.resolve_child().path_template()
        return self.path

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

        child = self.resolve_child()

        if isinstance(obj, BaseClient):
            runtime = obj.require_runtime()
            parent  = ROOT_PATH
            bound: dict[str, object] = dict(obj.bound)
            fixed:   frozenset[str]                  = frozenset()
            lineage: tuple[type[BaseComponent], ...] = ()
            name = self.name
        elif isinstance(obj, BaseComponent):
            runtime = obj.require_runtime()
            parent  = obj.prefix
            bound   = dict(obj.bound)
            fixed   = obj.fixed
            lineage = obj.lineage
            name    = f"{obj.mount_name}.{self.name}"
        else:
            raise DefinitionError(
                f"@mount {self.name!r} is declared on "
                f"{type(obj).__name__}, which is neither a client nor a "
                f"component",
            )
        self.check_mode(type(obj), child)

        prefix = parent.join(self.template())
        check_statics(self, child, prefix, bound)

        instance = child()
        instance.attach(
            runtime = runtime,
            prefix  = prefix,
            bound   = {**bound, **self.statics},
            fixed   = fixed | self.statics.keys(),
            lineage = lineage,
            name    = name,
        )
        return instance

    def check_mode(self, parent: type[Any], child: type[CompT]) -> None:
        """Raise if one of the two blocks and the other is awaited."""
        awaited = issubclass(parent, (AsyncClient, AsyncComponent))
        if issubclass(child, SyncComponent if awaited else AsyncComponent):
            kinds = ("awaited", "blocking")
            above, below = kinds if awaited else reversed(kinds)
            raise DefinitionError(
                f"@mount {self.name!r} mounts {child.__name__}, whose "
                f"calls are {below}, on {parent.__name__}, whose calls are "
                f"{above}",
            )

    def __repr__(self) -> str:
        return f"<Mount {self.name} {self.declared}>"


def read_annotation(mount: Mount[Any]) -> Any:
    """Return the return annotation of a mount's declaration.

    Raises
    ------
    `DefinitionError`
        If it is missing or cannot be resolved.
    """
    hints      = type_hints(mount.fn, mount.owner)
    annotation = hints.get("return")
    if annotation is not None:
        return annotation

    written = written_annotations(mount.fn).get("return")
    if written is not None:
        raise DefinitionError(
            f"@mount {mount.name!r} returns {written!r}, which cannot "
            f"be resolved at runtime; declare the component at module "
            f"level and import it outside TYPE_CHECKING",
        )
    raise DefinitionError(
        f"@mount {mount.name!r} has no return annotation; it "
        f"must name the component class it mounts",
    )


def follow_alias(annotation: Any, name: str) -> Any:
    """Return what a ``type`` alias names, or `annotation` if it is none.

    A generic alias is returned as it is.

    Raises
    ------
    `DefinitionError`
        If an alias cannot be resolved.
    """
    target = annotation
    seen: set[object] = set()
    # By name, since `typing_extensions` has an alias class of its own.
    # One already seen names only itself, and is left to be refused.
    while type(target).__name__ == "TypeAliasType" and target not in seen:
        if target.__type_params__:
            break
        seen.add(target)
        try:
            target = target.__value__
        except UNRESOLVED as exc:
            raise DefinitionError(
                f"@mount {name!r} returns {annotation!r}, a `type` "
                f"alias which cannot be resolved at runtime: {exc}",
            ) from exc
    return target


def close_generic(
    named:  type[Any],
    target: Any,
    name:   str,
) -> type[Any]:
    """Return a subclass of a generic component given its arguments.

    Parameters
    ----------
    named
        The component class without them.
    name
        The mount, for the error.

    Raises
    ------
    `DefinitionError`
        If a type parameter is left open.
    """
    # An alias in the arguments may name a parameter left open.
    target = fill_parameters(target, {})
    # Written again only for a default, since a component may give
    # ``[]`` a meaning of its own.
    if open_parameters(target, ()):
        target = fill_defaults(named, get_args(target))
    names = open_parameters(target, ())
    if names:
        listed = ", ".join(dict.fromkeys(names))
        raise DefinitionError(
            f"@mount {name!r} mounts {named.__name__} with "
            f"{listed} left open; name a model for it",
        )
    return new_class(named.__name__, (target,))


def check_statics(
    mount:  Mount[Any],
    child:  type[BaseComponent],
    prefix: PathTemplate,
    bound:  Mapping[str, object],
) -> None:
    """Raise if a value a mount fixes fills nothing, or is taken.

    Parameters
    ----------
    prefix
        The path that leads to `child`, its own included.
    bound
        The values bound above this mount.

    Raises
    ------
    `DefinitionError`
        If no path beneath names one, or another value is bound to it.
    """
    unknown = mount.statics.keys() - prefix.params
    if unknown and (unknown := unknown - child.declared_params()):
        raise DefinitionError(
            f"@mount {mount.name!r} fixes {sorted(unknown)}, which "
            f"no path beneath it names",
        )
    for param, value in mount.statics.items():
        if param not in bound:
            continue
        try:
            same = same_segment(bound[param], value)
        except RequestValidationError:  # It has no text to compare.
            same = False
        if not same:
            raise DefinitionError(
                f"@mount {mount.name!r} fixes {param} to {value!r}, "
                f"but {bound[param]!r} is already bound above it",
            )


def fill_defaults(kind: Any, args: tuple[Any, ...]) -> Any:
    """Return `kind` with `args`, each default among them filled.

    ``Pair[int]`` writes the default of ``B = A`` as `A` itself. Only a
    default is filled, since an argument may be the same variable, left
    open by another class.
    """
    parameters = own_parameters(kind)
    given      = bind_defaults(kind, parameters, args)
    filled: list[Any] = []
    for parameter in parameters:
        # One that cannot be read is left out, for `typing` to write again.
        if parameter not in given:
            break
        each    = given[parameter]
        filled += each if isinstance(parameter, TypeVarTuple) else (each,)
    return kind[tuple(filled)]
