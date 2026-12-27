from __future__ import annotations
from typing import TYPE_CHECKING, TypeGuard
from collections.abc import Collection, Iterator, Mapping
from datetime import date, time
from enum import StrEnum, Enum, Flag
from operator import is_

from endpoint.errors import RequestValidationError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence


__all__ = (
    "encode_collection",
    "read_iterators",
    "is_collection",
    "flatten_pairs",
    "render_named",
    "encode_params",
    "encode_query",
    "query_scalar",
    "name_text",
    "QueryStyle",
)


TOO_DEEP = "a value is nested too deeply, or holds itself"


class QueryStyle(StrEnum):
    """How a collection-valued query parameter is serialised.

    APIs disagree on this and the difference is not cosmetic: an API
    expecting ``?id=1,2`` reads ``?id=1&id=2`` as a single value of
    ``1``.
    """

    REPEAT  = "repeat"
    COMMA   = "comma"
    SPACE   = "space"
    BRACKET = "bracket"
    INDEXED = "indexed"


def encode_query(
    name:   str,
    value:  object,
    style:  QueryStyle,
    render: Callable[[object], str] | None = None,
) -> list[tuple[str, str]]:
    """Return `value` as query pairs, in the convention `style` names.

    A collection renders per `style`; a scalar renders as one pair
    regardless of it. A mapping renders as ``name[key]`` pairs, and a
    collection inside one as ``name[key][0]`` whatever `style` is.

    Parameters
    ----------
    render
        Renders one scalar as text. `None` uses `query_scalar`.

    Returns
    -------
    `list[tuple[str, str]]`
        One pair per emitted parameter. Empty if `value` is an empty
        collection, since no API reads an empty repeat as a value.

    Raises
    ------
    `RequestValidationError`
        If `value`, or something in it, has no text form.
    """
    name = name_text(name)
    text = render or query_scalar
    if isinstance(value, Mapping):
        return flatten_pairs(name, value, text)

    if is_collection(value):
        items = [render_named(name, item, text) for item in value]
        return encode_collection(name, items, style)

    return [(name, render_named(name, value, text))]


def encode_params(
    params: Mapping[str, object],
) -> list[tuple[str, str | bytes]]:
    """Return a mapping of query parameters as pairs, `None` left out.

    Each value is written as `encode_query` writes it, repeating the name
    of a collection. Bytes are kept, since a URL can be written from them.

    Raises
    ------
    `RequestValidationError`
        If a value has no text form.
    """
    pairs: list[tuple[str, str | bytes]] = []
    for name, value in params.items():
        if isinstance(value, bytes):
            pairs.append((name_text(name), value))
        elif value is not None:
            pairs += encode_query(name, value, QueryStyle.REPEAT)
    return pairs


def flatten_pairs(
    name:   str,
    value:  object,
    render: Callable[[object], str] | None = None,
) -> list[tuple[str, str]]:
    """Return a nested value as pairs, nesting written in brackets.

    ``{"a": {"b": [1]}}`` under ``x`` gives ``x[a][b][0]=1``. `None`
    renders as empty text, which form APIs read as clearing a field.

    Raises
    ------
    `RequestValidationError`
        If something in `value` has no text form, or `value` is nested
        too deeply or holds itself.
    """
    if isinstance(value, Mapping):
        children = [
            (f"{name}[{key_text(name, key)}]", item)
            for key, item in value.items()
        ]
    elif is_collection(value):
        children = [(f"{name}[{at}]", item) for at, item in enumerate(value)]
    elif value is None:
        return [(name, "")]
    else:
        return [(name, render_named(name, value, render or query_scalar))]

    try:
        return [
            pair for key, item in children
            for pair in flatten_pairs(key, item, render)
        ]
    except RecursionError as exc:
        raise RequestValidationError(TOO_DEEP) from exc


def encode_collection(
    name:  str,
    items: Sequence[str],
    style: QueryStyle,
) -> list[tuple[str, str]]:
    """Return one collection's query pairs under `style`."""
    if not items:
        return []

    match style:
        case QueryStyle.REPEAT:
            return [(name, item) for item in items]
        case QueryStyle.COMMA:
            return [(name, ",".join(items))]
        case QueryStyle.SPACE:
            return [(name, " ".join(items))]
        case QueryStyle.BRACKET:
            return [(f"{name}[]", item) for item in items]
        case QueryStyle.INDEXED:
            return [
                (f"{name}[{index}]", item)
                for index, item in enumerate(items)
            ]

    # No cover: every member of the enum has its case above.
    raise AssertionError(f"unhandled {style!r}")  # pragma: no cover


def read_iterators(value: object) -> object:
    """Return `value` with every iterator in it read into a list.

    A collection that can be read only once is read into a list too.
    Mappings and collections are searched. One holding neither is returned
    as it is, not copied.

    Raises
    ------
    `RequestValidationError`
        If `value` is nested too deeply, or holds itself.
    """
    try:
        return replace_iterators(value)
    except RecursionError as exc:
        raise RequestValidationError(TOO_DEEP) from exc


def replace_iterators(value: object) -> object:
    """Return `value` as `read_iterators` does, one level at a time."""
    # Most parameters are flat text, which holds nothing to read.
    if type(value) is dict:
        for item in value.values():
            if type(item) is not str and item is not None:
                break
        else:
            return value

    if isinstance(value, Mapping):
        entries = [
            (key, item, replace_iterators(item)) for key, item in value.items()
        ]
        if all(item is read for _, item, read in entries):
            return value
        return {key: read for key, _, read in entries}

    if not is_collection(value):
        return value
    items = list(value)
    read  = [replace_iterators(item) for item in items]
    if (not isinstance(value, Iterator) and all(map(is_, items, read))
            # A second pass finds nothing in one that can be read only once.
            and (not items or any(True for _ in value))):
        return value
    return read


def is_collection(value: object) -> TypeGuard[Iterable[object]]:
    """Return whether a value is sent as several, not as one.

    Any collection or iterator but text, bytes, a mapping and an enum
    flag, which iterates over its bits but is one number on the wire.
    """
    return isinstance(value, (Collection, Iterator)) and not isinstance(
        value, (str, bytes, bytearray, memoryview, Mapping, Flag),
    )


def render_named(
    name:   str,
    value:  object,
    render: Callable[[object], str],
) -> str:
    """Return one value's text, naming it in the error if it has none."""
    try:
        return render(value)
    except RequestValidationError as exc:
        raise RequestValidationError(f"{name!r} cannot be sent: {exc}") from exc


def key_text(name: str, key: object) -> str:
    """Return a mapping key as text, written as a value is.

    An enum member whose class writes its own text is written with it.
    """
    if isinstance(key, Enum) and writes_itself(key):
        key = str(key)
    return render_named(name, key, query_scalar)


def writes_itself(member: Enum) -> bool:
    """Return whether an enum's text is not the inherited ``Class.MEMBER``."""
    return type(member).__str__ not in (Enum.__str__, Flag.__str__)


def name_text(name: str) -> str:
    """Return a parameter name as text, an enum member as its value.

    A member whose class writes its own text, or whose value has none, is
    returned as given.
    """
    if (not isinstance(name, Enum)
            or writes_itself(name)
            or not isinstance(name.value, (str, int, float, date, time))):
        return name
    return query_scalar(name)


def query_scalar(value: object) -> str:
    """Return one scalar as its query-string text.

    Booleans render lowercase, an `Enum` member as its value, and a date
    or time in ISO 8601. An object of any other class is written with that
    class's own ``__str__``.

    Raises
    ------
    `RequestValidationError`
        If the value is `None`, bytes, or iterable and not text, its
        class defines no ``__str__``, or writing it raises `ValueError`,
        as a number of over 4,300 digits does.
    """
    if isinstance(value, Enum):
        value = value.value
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, (date, time)):
        return value.isoformat()

    kind = type(value)
    if not isinstance(value, (str, int, float)) and (
            isinstance(value, (bytes, bytearray, memoryview))
            or hasattr(kind, "__iter__") or kind.__str__ is object.__str__):
        raise RequestValidationError(
            f"a value of type {kind.__name__} has no text form; pass text, "
            f"or set encoder= on its marker",
        )
    try:
        return str(value)
    except ValueError as exc:  # Python writes at most 4,300 digits.
        raise RequestValidationError(
            f"a value of type {kind.__name__} has no text form: {exc}",
        ) from exc
