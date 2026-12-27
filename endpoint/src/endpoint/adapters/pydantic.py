from __future__ import annotations
from typing import TYPE_CHECKING, get_args
from functools import partial
from codecs import BOM_UTF8
import json

from endpoint.errors import (
    ResponseValidationError,
    ResponseDecodingError,
    RequestEncodingError,
    DefinitionError,
)

from .libraries import require_library
from .dumping import plain_value
from .structure import REFUSALS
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
        # First, as Pydantic 2.4.2 reads a class only on making the adapter.
        finish_class(target)
        try:
            key    = member_order(target)
            cached = self.cache.get(key)
        except TypeError:
            return finish_adapter(self.type_adapter(target))

        if cached is None:
            cached = self.type_adapter(target)
            self.cache[key] = cached
        return finish_adapter(cached)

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

        adapter = checked_adapter(self, target)
        try:
            return adapter.validate_json(content)
        except (PydanticUserError, PydanticUndefinedAnnotation) as exc:
            raise unbuildable(target, exc) from exc     # A type built late.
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
        except NotImplementedError:
            raise
        except (RuntimeError, *REFUSALS) as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

    def convert(self, value: Any, target: Any) -> Any:
        """Return plain values validated against `target`."""
        from pydantic import PydanticUndefinedAnnotation, PydanticUserError

        adapter = checked_adapter(self, target)
        try:
            return adapter.validate_python(value)
        except (PydanticUserError, PydanticUndefinedAnnotation) as exc:
            raise unbuildable(target, exc) from exc     # A type built late.
        except NotImplementedError:
            raise
        except (RuntimeError, *REFUSALS) as exc:        # ValidationError too.
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

    def encode(self, value: Any) -> bytes:
        """Return `value` serialised as JSON, by alias where one is set.

        A model's fields holding `None` are omitted. A plain mapping's
        are kept.

        A NaN or infinity raises `RequestEncodingError`. On newer Pydantic,
        one in an `Any` field of a model or Pydantic dataclass is sent as
        ``null`` instead.
        """
        if isinstance(value, bytes):
            return value

        from pydantic import PydanticUserError

        try:
            content = json.dumps(value, default=self.dump_model, allow_nan=False)
            return content.encode("utf-8")
        except (
            PydanticUserError, NameError, SyntaxError, RuntimeError, *REFUSALS,
        ) as exc:
            raise RequestEncodingError(
                f"cannot serialise {type(value).__name__} as JSON: {exc}",
            ) from exc

    def dump_model(self, value: Any) -> Any:
        """Return one object `json` cannot write as plain values."""
        dump = getattr(value, "model_dump", None)
        if dump is None:
            # A Pydantic dataclass, whose aliases only Pydantic knows. `vars`,
            # as an inherited serializer lacks a stdlib subclass's own fields.
            serializer = vars(type(value)).get("__pydantic_serializer__")
            if serializer is None:
                return plain_value(value)
            dump = partial(serializer.to_python, value)
        # A NaN in an `Any` field arrives as `None`, as a null that a
        # serializer chose does, so it is sent.
        return dump(mode="json", by_alias=True, exclude_none=True)


def checked_adapter(source: PydanticAdapter, target: Any) -> Any:
    """Return a type's ``TypeAdapter``, or raise Endpoint's own error.

    Raises
    ------
    `DefinitionError`
        If Pydantic cannot build one.
    """
    from pydantic import PydanticUserError

    try:
        return source.adapter_for(target)
    except (PydanticUserError, NameError, SyntaxError, *REFUSALS) as exc:
        raise unbuildable(target, exc) from exc


def finish_class(target: Any) -> None:
    """Do any work Pydantic put off when it read a model or dataclass.

    It puts it off until a value arrives where ``defer_build`` is set, or a
    field names a class defined later.
    """
    from pydantic.dataclasses import is_pydantic_dataclass, rebuild_dataclass
    from pydantic import BaseModel

    rebuild: Any = BaseModel.model_rebuild
    if not isinstance(target, type):
        return
    if is_pydantic_dataclass(target):
        rebuild_dataclass(target, raise_errors=False)
    elif issubclass(target, BaseModel):
        # Pydantic's own, since a model may use the name for something else.
        rebuild.__func__(target, raise_errors=False)


def finish_adapter(adapter: Any) -> Any:
    """Return a ``TypeAdapter``, having done any work Pydantic put off."""
    # Pydantic before 2.10 puts none off here, and has no such method.
    if hasattr(adapter, "rebuild"):
        adapter.rebuild(raise_errors=False)
    return adapter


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
