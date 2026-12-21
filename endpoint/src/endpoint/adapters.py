"""Holds the model-adapter contract and the adapters shipped with it.

An adapter turns response bytes into whatever the SDK models with, and
SDK values into request bytes. An SDK using one library names its
adapter on its client. An SDK mixing several names `AdapterRegistry`,
which picks per operation from the declared type.

What each adapter guarantees differs, and is not papered over:

| Adapter           | Missing field           | Wrong scalar type   |
|-------------------|-------------------------|---------------------|
| `PydanticAdapter` | rejected                | coerced or rejected |
| `MsgspecAdapter`  | rejected                | rejected            |
| `StdlibAdapter`   | rejected in a dataclass | passed through      |
| `DictAdapter`     | not noticed             | passed through      |
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Protocol, runtime_checkable, get_args
import json

from .errors import (
    ResponseDecodingError,
    ResponseValidationError,
    RequestEncodingError,
    DefinitionError,
)
from .structure import (
    OWNING_ADAPTERS,
    build_value,
    plain_value,
    Mismatch,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any


__all__ = (
    "ResponseAdapter",
    "AdapterRegistry",
    "ModelConverter",
    "MsgspecAdapter",
    "PydanticAdapter",
    "StdlibAdapter",
    "MODEL_LIBRARIES",
    "model_libraries",
    "value_libraries",
    "DictAdapter",
    "parse_json",
)


MODEL_LIBRARIES: frozenset[str] = frozenset(OWNING_ADAPTERS)
"""Packages whose types only their own adapter can build."""


@runtime_checkable
class ResponseAdapter(Protocol):
    """Converts between JSON bytes and an SDK's own types."""

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` decoded into `target`.

        Raises
        ------
        `ResponseDecodingError`
            If `content` is not JSON.
        `ResponseValidationError`
            If it is, and does not satisfy `target`.
        """
        ...

    def encode(self, value: Any) -> bytes:
        """Return `value` serialised as a JSON request body.

        Raises
        ------
        `RequestEncodingError`
            If `value` holds something JSON cannot carry.
        """
        ...


@runtime_checkable
class ModelConverter(Protocol):
    """Builds a model from plain values some codec already decoded.

    Separate from `ResponseAdapter` because only a body that is not JSON
    needs it. Every adapter shipped here provides both.
    """

    def convert(self, value: Any, target: Any) -> Any:
        """Return `value` as `target`, text read as the declared scalar.

        Raises
        ------
        `ResponseValidationError`
            If `value` does not satisfy `target`.
        """
        ...


def parse_json(content: bytes) -> Any:
    """Return `content` parsed as JSON.

    Raises
    ------
    `ResponseDecodingError`
        If it is not JSON.
    """
    try:
        return json.loads(content)
    except ValueError as exc:
        raise ResponseDecodingError(
            f"response body is not valid JSON: {exc}",
        ) from exc


class DictAdapter:
    """Returns parsed JSON and ignores any declared response model.

    For an SDK that wants dictionaries whatever its operations declare.
    Depends on nothing outside the standard library.
    """

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` parsed as JSON, or `None` when it is empty."""
        return parse_json(content) if content else None

    def convert(self, value: Any, target: Any) -> Any:
        """Return `value` unchanged."""
        return value

    def encode(self, value: Any) -> bytes:
        """Return `value` serialised as JSON."""
        if isinstance(value, bytes):
            return value
        try:
            return json.dumps(value).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise RequestEncodingError(
                f"cannot serialise {type(value).__name__} as JSON: {exc}",
            ) from exc


class StdlibAdapter:
    """Builds dataclasses, `TypedDict` types and native containers.

    The default. Needs nothing installed. It builds structure and does
    not validate scalars: a dataclass missing a required field is
    rejected, while a string where an `int` was declared is passed
    through.

    A dataclass field reads its wire name from ``metadata["alias"]``.
    Unknown keys are dropped. When encoding, a field holding `None` is
    omitted.
    """

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` built into `target`."""
        if not content:
            return None
        return self.convert(parse_json(content), target)

    def convert(self, value: Any, target: Any) -> Any:
        """Return plain values built into `target`."""
        try:
            return build_value(value, target)
        except Mismatch as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

    def encode(self, value: Any) -> bytes:
        """Return `value` serialised as JSON, by alias where one is set."""
        if isinstance(value, bytes):
            return value
        try:
            return json.dumps(value, default=plain_value).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise RequestEncodingError(
                f"cannot serialise {type(value).__name__} as JSON: {exc}",
            ) from exc


class PydanticAdapter:
    """Validates responses into Pydantic v2 models.

    Handles any type a ``TypeAdapter`` accepts, so ``list[Card]`` and
    ``Page[Card]`` work alongside a plain model. Adapters are cached per
    target type, since building one is the expensive half.

    Notes
    -----
    Requires ``pydantic>=2``, which the framework does not depend on.
    """

    def __init__(self) -> None:
        from pydantic import TypeAdapter

        self.type_adapter = TypeAdapter
        self.cache: dict[Any, Any] = {}

    def adapter_for(self, target: Any) -> Any:
        """Return the cached ``TypeAdapter`` for one target type."""
        try:
            cached = self.cache.get(target)
        except TypeError:
            return self.type_adapter(target)

        if cached is None:
            cached = self.type_adapter(target)
            self.cache[target] = cached
        return cached

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` validated against `target`.

        The Pydantic error stays available as ``__cause__``.
        """
        if not content:
            return None
        if target is None:
            return parse_json(content)

        from pydantic import ValidationError

        try:
            return self.adapter_for(target).validate_json(content)
        except ValidationError as exc:
            # A located one is a `Json` field: the body itself did parse.
            if any(
                error["type"] == "json_invalid" and not error["loc"]
                for error in exc.errors()
            ):
                raise ResponseDecodingError(
                    f"response body is not valid JSON: {exc}",
                ) from exc
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

    def convert(self, value: Any, target: Any) -> Any:
        """Return plain values validated against `target`."""
        from pydantic import ValidationError

        try:
            return self.adapter_for(target).validate_python(value)
        except ValidationError as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

    def encode(self, value: Any) -> bytes:
        """Return `value` serialised as JSON, by alias where one is set.

        A model's fields holding `None` are omitted. A plain mapping's
        are kept.
        """
        if isinstance(value, bytes):
            return value
        try:
            return json.dumps(value, default=self.dump_model).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise RequestEncodingError(
                f"cannot serialise {type(value).__name__} as JSON: {exc}",
            ) from exc

    def dump_model(self, value: Any) -> Any:
        """Return one object `json` cannot write as plain values."""
        dump = getattr(value, "model_dump", None)
        if dump is not None:
            return dump(mode="json", by_alias=True, exclude_none=True)
        return plain_value(value)


class MsgspecAdapter:
    """Decodes responses into ``msgspec.Struct`` types and plain types.

    Validation is strict for JSON. A body that arrived as text, such as
    XML or CSV, has its scalars read from strings.

    Notes
    -----
    Requires ``msgspec``, which the framework does not depend on. A
    field holding `None` is sent as ``null``; declare a request struct
    with ``omit_defaults=True`` to leave it out.
    """

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` decoded into `target`."""
        if not content:
            return None
        if target is None:
            return parse_json(content)

        import msgspec

        try:
            return msgspec.json.decode(content, type=target)
        except msgspec.ValidationError as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc
        except msgspec.DecodeError as exc:
            raise ResponseDecodingError(
                f"response body is not valid JSON: {exc}",
            ) from exc

    def convert(self, value: Any, target: Any) -> Any:
        """Return plain values converted to `target`."""
        import msgspec

        try:
            return msgspec.convert(value, type=target, strict=False)
        except msgspec.ValidationError as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

    def encode(self, value: Any) -> bytes:
        """Return `value` serialised as JSON."""
        if isinstance(value, bytes):
            return value

        import msgspec

        try:
            return bytes(msgspec.json.encode(value))
        except (TypeError, ValueError) as exc:
            raise RequestEncodingError(
                f"cannot serialise {type(value).__name__} as JSON: {exc}",
            ) from exc


class AdapterRegistry:
    """Picks an adapter per type, so one client can mix model libraries.

    A type naming a Pydantic model anywhere in it, ``list[Card]``
    included, goes to `PydanticAdapter`; one naming a msgspec struct
    goes to `MsgspecAdapter`; the rest go to `StdlibAdapter`. Neither
    library is imported until a type of its own appears.

    Examples
    --------
    .. code-block:: python

        class Api(Client):
            HOST    = "https://api.example.com"
            ADAPTER = AdapterRegistry
    """

    def __init__(self) -> None:
        self.rules: list[tuple[Callable[[Any], bool], ResponseAdapter]] = []
        self.shared: dict[str, ResponseAdapter] = {}

    def register(
        self,
        matches: Callable[[Any], bool],
        adapter: ResponseAdapter,
    ) -> None:
        """Use `adapter` for every type `matches` accepts.

        Asked before the built-in choice, the latest registration first.
        `matches` receives the declared type when decoding, and the
        value's own class when encoding.
        """
        self.rules.insert(0, (matches, adapter))

    def adapter_for(self, target: Any) -> ResponseAdapter:
        """Return the adapter that builds one declared type.

        Raises
        ------
        `DefinitionError`
            If the type mixes Pydantic and msgspec, since neither can
            build the other's models.
        """
        for matches, adapter in self.rules:
            if matches(target):
                return adapter
        return self.pick_adapter(model_libraries(target), target)

    def pick_adapter(self, found: frozenset[str], named: Any) -> ResponseAdapter:
        """Return the shared adapter for the libraries a type uses."""
        if len(found) > 1:
            listed = " and ".join(sorted(found))
            raise DefinitionError(
                f"{named!r} mixes {listed} models; one type can be built by "
                f"one library",
            )
        name = next(iter(found), "stdlib")
        if name not in self.shared:
            kinds: dict[str, Callable[[], ResponseAdapter]] = {
                "pydantic": PydanticAdapter,
                "msgspec":  MsgspecAdapter,
                "stdlib":   StdlibAdapter,
            }
            self.shared[name] = kinds[name]()
        return self.shared[name]

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` decoded by the adapter `target` belongs to."""
        return self.adapter_for(target).decode(content, target)

    def convert(self, value: Any, target: Any) -> Any:
        """Return plain values built by the adapter `target` belongs to."""
        adapter = self.adapter_for(target)
        if not isinstance(adapter, ModelConverter):
            raise DefinitionError(
                f"{type(adapter).__name__} has no convert(), so it cannot "
                f"build {target!r} from a body that is not JSON",
            )
        return adapter.convert(value, target)

    def encode(self, value: Any) -> bytes:
        """Return `value` serialised by the adapter its models belong to."""
        kind = type(value)
        for matches, adapter in self.rules:
            if matches(kind):
                return adapter.encode(value)
        return self.pick_adapter(value_libraries(value), kind).encode(value)


def model_libraries(target: Any) -> frozenset[str]:
    """Return which of `MODEL_LIBRARIES` a type is built from.

    Reads class ancestry and type arguments, so it imports nothing.
    """
    target = getattr(target, "__value__", target)
    found  = {
        base.__module__.partition(".")[0]
        for base in getattr(target, "__mro__", ())
    }
    nested = [model_libraries(argument) for argument in get_args(target)]
    return MODEL_LIBRARIES.intersection(found).union(*nested)


def value_libraries(value: Any) -> frozenset[str]:
    """Return which of `MODEL_LIBRARIES` a value's own models come from."""
    if isinstance(value, dict):
        items = list(value.values())
    elif isinstance(value, (list, tuple, set, frozenset)):
        items = list(value)
    else:
        return model_libraries(type(value))
    return frozenset().union(*(value_libraries(item) for item in items))
