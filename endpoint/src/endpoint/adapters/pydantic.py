from __future__ import annotations
from typing import TYPE_CHECKING, get_args
from contextlib import suppress
from functools import partial
from codecs import BOM_UTF8
from math import isfinite
import json

from endpoint.errors import (
    ResponseValidationError,
    ResponseDecodingError,
    RequestEncodingError,
    DefinitionError,
)

from .libraries import require_library
from .dumping import plain_value
from .parsing import parse_json

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "PydanticAdapter",
)


class PydanticAdapter:
    """Validates responses into Pydantic v2 models.

    Handles any type a ``TypeAdapter`` accepts, so ``list[Card]`` and
    ``Page[Card]`` work alongside a plain model. Adapters are cached per
    target type, since building one is the expensive half.

    Notes
    -----
    Requires ``pydantic>=2.4.2``, which the framework does not depend on.
    """

    def __init__(self) -> None:
        require_library("pydantic")
        from pydantic import TypeAdapter

        self.type_adapter = TypeAdapter
        self.cache: dict[Any, Any] = {}

    def adapter_for(self, target: Any) -> Any:
        """Return the cached ``TypeAdapter`` for one target type."""
        try:
            key    = member_order(target)
            cached = self.cache.get(key)
        except TypeError:
            return self.type_adapter(target)

        if cached is None:
            cached = self.type_adapter(target)
            self.cache[key] = cached
        return cached

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` validated against `target`.

        The Pydantic error stays available as ``__cause__``.
        """
        if not content:
            return None
        if target is None:
            return parse_json(content)

        from pydantic import (
            PydanticUndefinedAnnotation,
            PydanticUserError,
            ValidationError,
        )

        if content[:3] == BOM_UTF8:
            content = content[3:]

        try:
            return self.adapter_for(target).validate_json(content)
        except (PydanticUserError, PydanticUndefinedAnnotation) as exc:
            raise unbuildable(target, exc) from exc
        except ValidationError as exc:
            # A located one is a `Json` field: the body itself did parse.
            # A top-level `Json` is unlocated too, but reads text.
            if any(
                error["type"] == "json_invalid" and not error["loc"]
                and not isinstance(error["input"], str)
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
        from pydantic import (
            PydanticUndefinedAnnotation,
            PydanticUserError,
            ValidationError,
        )

        try:
            return self.adapter_for(target).validate_python(value)
        except (PydanticUserError, PydanticUndefinedAnnotation) as exc:
            raise unbuildable(target, exc) from exc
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
            content = json.dumps(value, default=self.dump_model, allow_nan=False)
            # Pydantic writes a NaN or infinity in an `Any` field as null.
            if "null" in content:
                refuse_non_finite(value)
            return content.encode("utf-8")
        except (TypeError, ValueError, RecursionError) as exc:
            raise RequestEncodingError(
                f"cannot serialise {type(value).__name__} as JSON: {exc}",
            ) from exc

    def dump_model(self, value: Any) -> Any:
        """Return one object `json` cannot write as plain values."""
        return plain_model(value, "json")


def plain_model(value: Any, mode: str) -> Any:
    """Return a model dumped in `mode`, or anything else as plain values."""
    dump = getattr(value, "model_dump", None)
    if dump is None:
        # A Pydantic dataclass, whose aliases only Pydantic knows. `vars`, as
        # an inherited serializer lacks a stdlib subclass's own fields.
        serializer = vars(type(value)).get("__pydantic_serializer__")
        if serializer is None:
            return plain_value(value)
        dump = partial(serializer.to_python, value)
    return dump(mode=mode, by_alias=True, exclude_none=True)


def refuse_non_finite(value: Any) -> None:
    """Raise `ValueError` if `value` holds a NaN or infinite float."""
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, float):
            if not isfinite(item):
                raise ValueError(
                    "Out of range float values are not JSON compliant",
                )
        elif isinstance(item, dict):
            pending += item.values()
        elif isinstance(item, (list, tuple, set, frozenset)):
            pending += item
        elif item is not None and not isinstance(item, (str, int)):
            # What has no plain form in Python mode, a set of models for one,
            # is left as JSON mode wrote it.
            with suppress(TypeError, ValueError):
                pending.append(plain_model(item, "python"))


def unbuildable(target: Any, exc: Exception) -> DefinitionError:
    """Return the error for a type Pydantic cannot build."""
    return DefinitionError(f"PydanticAdapter cannot build {target!r}: {exc}")


def member_order(target: Any) -> Any:
    """Return a cache key that keeps the order of a type's arguments.

    ``A | B`` equals ``B | A``, but the two validate differently.
    """
    args = get_args(target)
    if not args:
        return target
    return (target, *map(member_order, args))
