"""Holds the walk that builds standard-library types from plain values.

Follows a declared type and a decoded value together: dataclasses are
constructed, `TypedDict` types and containers have their members built,
enums and dates are read from their wire form. Scalars are returned as
they came, because neither dataclasses nor `TypedDict` check them.
"""
from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    is_typeddict,
    NotRequired,
    get_origin,
    Annotated,
    Required,
    get_args,
    Final,
    Literal,
    TypeVar,
    Unpack,
    Union,
    Any,
)
from dataclasses import is_dataclass, MISSING, fields
from collections.abc import (
    MutableSequence,
    MutableMapping,
    Collection,
    MutableSet,
    Iterable,
    Sequence,
    Mapping,
    Set,
)
from collections import Counter, OrderedDict, defaultdict, deque
from contextlib import suppress
from functools import lru_cache, partial
from types import UnionType, NoneType
from datetime import date, time
from decimal import Decimal
from enum import Enum
from uuid import UUID
import json

from endpoint.errors import (
    ResponseValidationError,
    DefinitionError,
    EndpointError,
)

from .mismatch import Mismatch
from .libraries import adapter_advice, is_pydantic_dataclass
from .fields import (
    declared_types,
    member_types,
    open_alias,
    wire_name,
)

if TYPE_CHECKING:
    from .pydantic import PydanticAdapter


__all__ = (
    "build_dataclass",
    "build_with_pydantic",
    "pydantic_adapter",
    "generic_parts",
    "expect_mapping",
    "rank_members",
    "build_mapping",
    "build_scalar",
    "build_items",
    "build_union",
    "build_value",
    "PASSED_ON",
    "REFUSALS",
    "PARSED",
)


SCALARS = (str, int, float, bool)
"""Types a JSON scalar already is, passed through without a check."""

UNBUILT_IDS: frozenset[int] = frozenset(map(id, (*SCALARS, Any)))
"""Ids of the types whose values are returned as they came.

Ids, so that no metaclass is asked to hash or compare its class.
"""

PARSED = (Decimal, UUID)
"""Types constructed from their text."""

EMPTIES: dict[Any, type] = {
    **{kind: kind for kind in SCALARS},
    **{kind: kind for kind in (list, tuple, set, frozenset, deque)},
    **{kind: kind for kind in (dict, Counter, OrderedDict)},
    MutableSequence: list,
    MutableMapping:  dict,
    MutableSet:      set,
    Sequence:        list,
    Mapping:         dict,
    Set:             set,
}
"""What a `defaultdict` calls for a missing value of each type."""

type FieldPlan = tuple[str, str, Any, bool, bool]
"""A field's name, wire name and type, if it is unbuilt, and if required."""

REFUSALS = (ValueError, TypeError, ArithmeticError, AttributeError, LookupError)
"""What a model, enum or collection raises when it cannot take a value."""

PASSED_ON = (NotImplementedError, RecursionError)
"""Each kind of `RuntimeError` that is not a model refusing its value."""


def build_value(value: Any, target: Any, at: str = "$") -> Any:
    """Return `value` built into `target`.

    Parameters
    ----------
    at
        Where in the document `value` sits, for the error message.

    Raises
    ------
    `Mismatch`
        If the value's structure is not the type's.
    """
    # Most values are plain scalars, so they skip the dispatch below, which
    # still has to catch one behind an alias or a note.
    if target in SCALARS:
        return value
    target = open_alias(target)
    origin = get_origin(target)

    if target is None or target is Any or isinstance(target, TypeVar):
        return value
    if origin in (Annotated, Final, Required, NotRequired):
        return build_value(value, get_args(target)[0], at)
    if origin in (Union, UnionType):
        return build_union(value, get_args(target), at)
    if origin is Literal:
        if value in get_args(target):
            return value
        raise Mismatch(f"{at}: {value!r} is not one of {get_args(target)}")
    if target is NoneType:
        if value is None:
            return None
        raise Mismatch(f"{at}: expected null, got {type(value).__name__}")

    kind = origin or target
    if not isinstance(kind, type):
        return value
    if is_dataclass(kind):
        return build_dataclass(value, target, kind, at)
    if is_typeddict(kind):
        members = member_types(target, kind)
        known   = expect_mapping(value, at)
        return {
            key: build_value(item, members.get(key, Any), f"{at}.{key}")
            for key, item in known.items()
        }
    if kind in SCALARS or kind is object:
        return value
    # Before the containers, since a `Flag` is a ``Collection`` too.
    if issubclass(kind, Enum):
        return build_scalar(value, kind, at)
    if issubclass(kind, Mapping):
        return build_mapping(value, target, kind, at)
    # A list is already an ``Iterable``, so would pass with nothing built.
    listed = issubclass(kind, Collection) or kind is Iterable
    if listed and not issubclass(kind, (str, bytes)):
        return build_items(value, target, kind, at)
    return build_scalar(value, kind, at)


def build_dataclass(
    value:  Any,
    target: Any,
    kind:   type,
    at:     str,
    plan:   list[FieldPlan] | None = None,
) -> Any:
    """Return a dataclass instance, its fields read by wire name.

    Parameters
    ----------
    plan
        What `plan_fields` gives for `target`, where the caller has it.

    Raises
    ------
    `Mismatch`
        If a field with no default is absent, or ``__post_init__`` raises
        one of `REFUSALS` or a `RuntimeError` not in `PASSED_ON`.

    Notes
    -----
    One built from ``Reference[Species]`` remembers it, as Python does for
    a class called that way. One with ``slots=True`` has no room to.
    """
    source = expect_mapping(value, at)
    if is_pydantic_dataclass(kind):
        made = build_with_pydantic(source, target, kind, at)
        # Pydantic builds a generic dataclass without its type argument. What
        # `typing` cannot read, or is linked too deeply to follow, keeps none.
        with suppress(DefinitionError, RecursionError):
            for item, named in generic_parts(made, target) or ():
                # One that a validator made may have been named there.
                if "__orig_class__" not in getattr(item, "__dict__", {}):
                    remember_type(item, named)
        return made
    if plan is None:
        plan = plan_fields(target, kind)
    built:   dict[str, Any] = {}
    missing: list[str]      = []

    for attribute, name, member, unbuilt, required in plan:
        if name in source:
            item = source[name]
            built[attribute] = (
                item if unbuilt else build_value(item, member, f"{at}.{name}")
            )
        elif required:
            missing.append(name)

    if missing:
        listed = ", ".join(missing)
        raise Mismatch(f"{at}: {kind.__name__} is missing {listed}")
    try:
        made = kind(**built)
    except PASSED_ON:
        raise
    except (RuntimeError, *REFUSALS) as exc:
        raise Mismatch(f"{at}: {kind.__name__} refused it: {exc}") from exc
    return remember_type(made, target)


def plan_fields(target: Any, kind: type) -> list[FieldPlan]:
    """Return how to build each field a dataclass is constructed with."""
    members = member_types(target, kind)
    return [
        (
            spec.name,
            wire_name(spec),
            members[spec.name],
            is_unbuilt(members[spec.name]),
            spec.default is MISSING and spec.default_factory is MISSING,
        )
        for spec in fields(kind) if spec.init
    ]


def generic_parts(
    value:  Any,
    target: Any,
    exact:  bool            = False,
    above:  tuple[int, ...] = (),
) -> list[tuple[Any, Any]] | None:
    """Return the generic dataclasses in a built value, each with its type.

    `None` means that `value` is not a `target`.

    Parameters
    ----------
    exact
        Whether everything inside has to fit as well, which tells apart
        ``Box[Card] | Box[Set]``. Otherwise a part that a validator replaced
        is passed over.
    above
        Ids of the dataclasses `value` is in, as a child may name its parent.
    """
    if target in SCALARS:       # First, as most values are.
        return [] if isinstance(value, target) else None
    target = open_alias(target)
    if target is Any:           # A class, which no list or dataclass extends.
        return []
    origin = get_origin(target)
    args   = get_args(target)
    if origin in (Annotated, Final, Required, NotRequired):
        return generic_parts(value, args[0], exact, above)
    if origin in (Union, UnionType):
        for strictly in (True,) if exact else (True, False):
            for member in args:
                parts = generic_parts(value, member, strictly, above)
                if parts is not None:
                    return parts
        return None
    if origin is Literal:
        return [] if value in args else None

    kind = origin or target
    if kind in SCALARS or kind is NoneType:
        return [] if isinstance(value, kind) else None
    if not isinstance(kind, type) or id(value) in above:
        return []
    inner = member_pairs(value, target, kind, exact)
    if inner is None:
        return None

    found: list[tuple[Any, Any]] = []
    if is_dataclass(kind):
        if origin is not None:
            found.append((value, target))
        above = (*above, id(value))
    for item, member in inner:
        parts = generic_parts(item, member, exact, above)
        if parts is None and exact:
            return None
        found += parts or []
    return found


def member_pairs(
    value:  Any,
    target: Any,
    kind:   type,
    exact:  bool,
) -> Iterable[tuple[Any, Any]] | None:
    """Return what a built value holds, each part with the type named for it.

    `None` means that `value` is not a `target`.

    Parameters
    ----------
    kind
        The class `target` names, without its arguments.
    exact
        Whether a tuple of another length is no match.
    """
    if is_dataclass(kind):
        if type(value) is not kind:
            return None
        return built_fields(value, target, kind)
    if is_typeddict(kind):
        if not isinstance(value, dict):
            return None
        types = member_types(target, kind)
        return [(value[name], types[name]) for name in types if name in value]

    args = get_args(target)
    if issubclass(kind, Mapping):
        if not isinstance(value, Mapping):
            return None
        named, member = args if len(args) == 2 else (Any, Any)
        return [
            pair for key, item in value.items()
            for pair in ((key, named), (item, member))
        ]
    if issubclass(kind, Collection) and not issubclass(kind, (str, bytes, Enum)):
        if not isinstance(value, Collection) or isinstance(value, (str, bytes)):
            return None
        if kind is not tuple or args[-1:] == (Ellipsis,):
            return [(item, args[0]) for item in value] if args else []
        args = spread_members(args, len(value))
        if exact and args and len(args) != len(value):
            return None
        return zip(value, args)

    # Not followed. A `date` is no list, which another member may name.
    listed = isinstance(value, Collection) and not isinstance(value, (str, bytes))
    nested = listed or is_dataclass(value)
    return None if nested and kind not in type(value).__mro__ else []


def built_fields(value: Any, target: Any, kind: type) -> list[tuple[Any, Any]]:
    """Return what a dataclass's fields were given, each with its type."""
    try:
        members = member_types(target, kind)
    except DefinitionError:
        return []               # Pydantic may read what `typing` cannot.
    pairs: list[tuple[Any, Any]] = []
    for spec in fields(kind):
        item  = getattr(value, spec.name, None)
        # A default is shared, so what it holds is not this field's to name.
        # `pydantic.Field` holds the default one step further in.
        given = getattr(spec.default, "default", spec.default)
        if item is not given:
            pairs.append((item, members[spec.name]))
    return pairs


def remember_type(made: Any, target: Any) -> Any:
    """Return an instance, told the arguments its class was named with."""
    if get_origin(target) is not None:
        with suppress(AttributeError):
            object.__setattr__(made, "__orig_class__", target)
    return made


def build_with_pydantic(
    source: Mapping[str, Any],
    target: Any,
    kind:   type,
    at:     str,
) -> Any:
    """Return a Pydantic dataclass, whose aliases only Pydantic knows.

    Raises
    ------
    `DefinitionError`
        If Pydantic cannot build the type.
    `Mismatch`
        If it refuses the value.
    """
    adapter = pydantic_adapter(kind)
    plain   = dict(source)
    refused = None
    # Only from JSON does Pydantic read the text of a ``date | str`` as a date.
    # Pydantic 2.4.2 raises `NotImplementedError` there for an unknown class.
    try:
        if is_json(plain):
            return adapter.decode(json.dumps(plain).encode(), target)
    except ResponseValidationError as exc:
        # Kept, as a strict class only says below that it is given no instance.
        refused = exc.__cause__
    except (EndpointError, RuntimeError, *REFUSALS):
        pass
    try:
        return adapter.convert(plain, target)
    except (ResponseValidationError, *REFUSALS) as exc:
        reason = refused or exc.__cause__ or exc
    # A strict class takes an object from JSON alone, even one with a `date`.
    with suppress(EndpointError, RuntimeError, *REFUSALS):
        return adapter.decode(adapter.encode(plain), target)
    raise Mismatch(f"{at}: {kind.__name__} refused it: {reason}") from reason


def is_json(value: Any) -> bool:
    """Return whether a value is just what reading its JSON would give.

    A tuple, a key that is no text or a `str` subclass would come back as
    something else.
    """
    kind = type(value)
    if kind is dict:
        return all(type(key) is str and is_json(value[key]) for key in value)
    if kind is list:
        return all(map(is_json, value))
    return value is None or kind in SCALARS


# Bounded, since a program may make classes for as long as it runs. One for
# each class, as an adapter keeps every type it has built.
@lru_cache(maxsize=1024)
def pydantic_adapter(kind: type) -> PydanticAdapter:
    """Return the adapter that builds one Pydantic dataclass."""
    # Here, since that module imports this one.
    from .pydantic import PydanticAdapter

    return PydanticAdapter()


def build_union(value: Any, members: tuple[Any, ...], at: str) -> Any:
    """Return `value` as the first member of a union that fits it.

    A scalar has to match its member's class here, unlike elsewhere, or
    ``str | Card`` would accept a mapping as a string. Where `None` is the
    only alternative there is nothing to tell apart, so ``int | None``
    accepts what ``int`` does. A member behind a ``type`` alias, a
    `NewType` or ``Annotated`` counts as what it stands for.
    """
    if value is None and NoneType in members:
        return None
    others = [member for member in members if member is not NoneType]
    if len(others) == 1:
        return build_value(value, others[0], at)

    # Only here, so that ``str | None`` costs nothing more.
    others = open_members(others)
    if value is None and NoneType in others:
        return None

    reasons: list[str] = []
    for member in rank_members(value, others):
        # Building a record first and reading its tag after would double the
        # work at every level of a tree of tagged ones.
        wrong = wrong_tag(value, member, at)
        if wrong is not None:
            reasons.append(wrong)
            continue
        if member in SCALARS:
            accepted = (int, float) if member is float else member
            if isinstance(value, accepted):
                return value
            continue
        try:
            return build_value(value, member, at)
        except Mismatch as exc:
            reasons.append(str(exc))

    detail = "; ".join(reasons) or "no structure matched"
    raise Mismatch(
        f"{at}: {type(value).__name__} fits no member of the union ({detail})",
    )


def open_members(members: Iterable[Any]) -> list[Any]:
    """Return a union's members, those behind an alias or a note included."""
    opened: list[Any] = []
    for member in members:
        member = open_alias(member)
        while get_origin(member) is Annotated:
            member = open_alias(get_args(member)[0])
        if get_origin(member) in (Union, UnionType):
            opened.extend(open_members(get_args(member)))
        else:
            opened.append(member)
    return opened


def rank_members(value: Any, members: list[Any]) -> list[Any]:
    """Return a union's members in the order to try them.

    That is declaration order, except that dataclasses and `TypedDict`
    types change places among themselves, the one naming the most of the
    object's keys first.
    """
    if not isinstance(value, Mapping):
        return members
    known   = [known_keys(member) for member in members]
    records = [
        (len(value.keys() & keys), member)
        for member, keys in zip(members, known) if keys is not None
    ]
    records.sort(key=lambda record: record[0], reverse=True)
    ranked = iter(records)
    return [
        member if keys is None else next(ranked)[1]
        for member, keys in zip(members, known)
    ]


def known_keys(member: Any) -> frozenset[str] | None:
    """Return the wire keys a record type names, or `None` for another."""
    kind = get_origin(member) or member
    if is_typeddict(kind):
        return frozenset(declared_types(kind))
    if isinstance(kind, type) and is_pydantic_dataclass(kind):
        return pydantic_keys(kind)
    if isinstance(kind, type) and is_dataclass(kind):
        return frozenset(wire_name(spec) for spec in fields(kind) if spec.init)
    return None


def pydantic_keys(kind: type) -> frozenset[str]:
    """Return the wire keys a Pydantic dataclass reads."""
    config   = getattr(kind, "__pydantic_config__", None) or {}
    generate = config.get("alias_generator")
    by_name  = config.get("populate_by_name") or config.get("validate_by_name")
    declared = getattr(kind, "__pydantic_fields__", {})
    keys: set[str] = set()
    for spec in fields(kind):
        if not spec.init:
            continue
        alias: Any = getattr(declared.get(spec.name), "validation_alias", None)
        if alias is None and callable(generate):
            # Pydantic 2.4.2 does not keep what a generator gave.
            alias = generate(spec.name)
        if alias is None or by_name:
            keys.add(spec.name)
        # An `AliasChoices` holds several, and an `AliasPath` starts at a key.
        for choice in getattr(alias, "choices", (alias,)):
            if choice is not None:
                keys.add(getattr(choice, "path", (choice,))[0])
    return frozenset(keys)


def wrong_tag(value: Any, member: Any, at: str) -> str | None:
    """Return why a `Literal` field rules a record type out, if one does.

    A Pydantic dataclass is left to Pydantic, which knows the tag's alias.
    """
    kind   = get_origin(member) or member
    if isinstance(kind, type) and is_pydantic_dataclass(kind):
        return None
    record = isinstance(kind, type) and is_dataclass(kind)
    if not isinstance(value, Mapping) or not (record or is_typeddict(kind)):
        return None
    try:
        types = declared_types(kind)
    except DefinitionError:
        return None             # Building it reports that, if it is tried.

    names = (
        {spec.name: wire_name(spec) for spec in fields(kind) if spec.init}
        if record else {name: name for name in types}
    )
    for attribute, name in names.items():
        hint = types[attribute]
        if get_origin(hint) is Literal and name in value:
            if value[name] not in get_args(hint):
                return (
                    f"{at}.{name}: {value[name]!r} is not a value "
                    f"{kind.__name__} takes"
                )
    return None


def build_items(value: Any, target: Any, kind: type, at: str) -> Any:
    """Return a collection of the declared kind with every item built.

    Raises
    ------
    `DefinitionError`
        If `kind` is a named tuple, whose fields this would not build.
    `Mismatch`
        If the value is not a list the kind can be made from.
    """
    if issubclass(kind, tuple) and hasattr(kind, "_fields"):
        raise DefinitionError(
            f"StdlibAdapter cannot build the named tuple {kind.__name__}; "
            f"use a dataclass or tuple[...]",
        )
    if not isinstance(value, (list, tuple)):
        raise Mismatch(f"{at}: expected a list, got {type(value).__name__}")

    members = get_args(target)
    # Tells ``tuple[()]`` from a bare `tuple`: `get_args` is empty for both.
    written = getattr(target, "__args__", None) is not None
    if kind is tuple and written and members[-1:] != (Ellipsis,):
        members = spread_members(members, len(value))
        if len(members) != len(value):
            raise Mismatch(
                f"{at}: expected {len(members)} item(s), got {len(value)}",
            )
        return tuple(
            build_value(item, member, f"{at}[{index}]")
            for index, (item, member) in enumerate(zip(value, members))
        )

    member = members[0] if members else Any
    plain  = type(value) is list or type(value) is tuple
    if kind is list and plain and is_unbuilt(member):
        return list(value)
    record = get_origin(member) or member
    # Its fields are read once here, not again for every row.
    if (plain and value and isinstance(value[0], Mapping)
            and isinstance(record, type) and is_dataclass(record)
            and not is_pydantic_dataclass(record)):
        plan  = plan_fields(member, record)
        built = [
            build_dataclass(item, member, record, f"{at}[{index}]", plan)
            for index, item in enumerate(value)
        ]
    else:
        built = [
            build_value(item, member, f"{at}[{index}]")
            for index, item in enumerate(value)
        ]
    if kind in (Set, MutableSet):
        kind = set
    # Anything else stays a list: ``Sequence`` is one, and a class such as
    # `range` is not made from one.
    if kind is not tuple and not issubclass(kind, (list, set, frozenset, deque)):
        return built
    try:
        return kind(built)
    except PASSED_ON:
        raise
    except (RuntimeError, *REFUSALS) as exc:
        raise Mismatch(f"{at}: {exc}") from exc


def is_unbuilt(member: Any) -> bool:
    """Return whether a value of this type is returned as it came."""
    return id(member) in UNBUILT_IDS


def spread_members(members: tuple[Any, ...], count: int) -> tuple[Any, ...]:
    """Return a tuple's member types, an unpacked one repeated to fit `count`.

    ``tuple[int, *tuple[str, ...]]`` with three items gives `int`, `str`,
    `str`.
    """
    for index, member in enumerate(members):
        # Written ``Unpack[...]`` or with a star, which `typing` keeps apart.
        if get_origin(member) is Unpack:
            member = get_args(member)[0]
        elif not getattr(member, "__unpacked__", False):
            continue
        args = get_args(member)
        if get_origin(member) is tuple and args[-1:] == (Ellipsis,):
            repeats = max(count - len(members) + 1, 0)
            return (
                *members[:index],
                *(args[0],) * repeats,
                *members[index + 1:],
            )
    return members


def build_mapping(value: Any, target: Any, kind: type, at: str) -> Any:
    """Return a mapping with every key and value built.

    A `Counter`, `OrderedDict` or `defaultdict` is built as declared, and
    any other kind as a `dict`.
    """
    source  = expect_mapping(value, at)
    members = get_args(target)
    if kind is Counter and members:     # It names only its key.
        members = (*members, int)
    named, member = members if len(members) == 2 else (Any, Any)
    if (kind is dict and type(source) is dict
            and named is str and is_unbuilt(member)
            and all(type(key) is str for key in source)):
        return source.copy()
    built = {
        build_value(key, named, f"{at}.{key}"):
            build_value(item, member, f"{at}.{key}")
        for key, item in source.items()
    }
    if kind is defaultdict:
        return defaultdict(missing_factory(member), built)
    return kind(built) if kind in (Counter, OrderedDict) else built


def missing_factory(member: Any) -> Any:
    """Return what makes a missing value of a `defaultdict`, or `None`.

    `None` for any type not in `EMPTIES`, so a missing key raises
    `KeyError` and a class of the user's is never called.
    """
    [opened, *others] = open_members([member])
    kind = get_origin(opened) or opened
    if others or not isinstance(kind, type):
        return None
    if kind is defaultdict:
        # Built only when asked for, as a recursive alias has no end.
        return partial(build_value, {}, opened)
    return EMPTIES.get(kind)


def build_scalar(value: Any, kind: type, at: str) -> Any:
    """Return an enum, date or other parsed scalar from its wire form.

    Raises
    ------
    `DefinitionError`
        If `kind` is a model only another adapter can build, or a protocol
        without ``@runtime_checkable``.
    `Mismatch`
        If the value is not one `kind` accepts.
    """
    try:
        if issubclass(kind, (date, time)) and isinstance(value, str):
            return kind.fromisoformat(value)
        if issubclass(kind, Enum):
            return kind(value)
        if kind in PARSED:
            return kind(str(value))
    except PASSED_ON:
        raise
    except (RuntimeError, *REFUSALS) as exc:
        raise Mismatch(f"{at}: {exc}") from exc

    try:
        if isinstance(value, kind):
            return value
    except TypeError as exc:
        raise DefinitionError(
            f"StdlibAdapter cannot tell what satisfies {kind.__name__}: {exc}",
        ) from exc
    advice = adapter_advice(kind)
    if advice is not None:
        raise DefinitionError(f"StdlibAdapter cannot build {advice}")
    raise Mismatch(f"{at}: cannot build {kind.__name__} from {value!r}")


def expect_mapping(value: Any, at: str) -> Mapping[str, Any]:
    """Return `value` if it is an object, or raise `Mismatch`."""
    if isinstance(value, Mapping):
        return value
    raise Mismatch(f"{at}: expected an object, got {type(value).__name__}")
