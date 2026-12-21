"""Holds the model-adapter contract and the adapters shipped with it.

An adapter turns response bytes into whatever the SDK models with, and
SDK values into request bytes. The framework never guesses which library
an SDK chose: the SDK names its adapter once on its client.

The default `DictAdapter` needs nothing installed and returns parsed
JSON, so an SDK with no model layer still works.

Declaring the adapter is one line, which is why nothing here sniffs a
target type at runtime to work out which library it came from.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Protocol, runtime_checkable
import json

from .errors import ResponseValidationError, RequestEncodingError

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "ResponseAdapter",
    "MsgspecAdapter",
    "PydanticAdapter",
    "DictAdapter",
)


@runtime_checkable
class ResponseAdapter(Protocol):
    """Converts between response bytes and an SDK's own types."""

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` decoded into `target`.

        `target` is `None` where an operation declared no response
        model, which returns parsed JSON.
        """
        ...

    def encode(self, value: Any) -> bytes:
        """Return `value` serialised as a request body."""
        ...


class DictAdapter:
    """Returns parsed JSON and ignores any declared response model.

    The default. Depends on nothing outside the standard library, so an
    SDK that models nothing still gets a working client.
    """

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` parsed as JSON, or `None` when it is empty."""
        if not content:
            return None
        try:
            return json.loads(content)
        except json.JSONDecodeError as exc:
            raise ResponseValidationError(
                f"response body is not valid JSON: {exc}",
            ) from exc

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

        Raises
        ------
        `ResponseValidationError`
            If the body does not satisfy `target`. The Pydantic error
            stays available as ``__cause__``.
        """
        if not content:
            return None
        if target is None:
            return json.loads(content)

        from pydantic import ValidationError

        try:
            return self.adapter_for(target).validate_json(content)
        except ValidationError as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

    def encode(self, value: Any) -> bytes:
        """Return `value` serialised as JSON, by alias where one is set."""
        if isinstance(value, bytes):
            return value
        dump = getattr(value, "model_dump_json", None)
        if dump is not None:
            return str(dump(by_alias=True, exclude_none=True)).encode("utf-8")
        return json.dumps(value).encode("utf-8")


class MsgspecAdapter:
    """Decodes responses into ``msgspec.Struct`` types and plain types.

    Notes
    -----
    Requires ``msgspec``, which the framework does not depend on.
    """

    def __init__(self) -> None:
        import msgspec.json

        self.decoder = msgspec.json.decode
        self.encoder = msgspec.json.encode

    def decode(self, content: bytes, target: Any) -> Any:
        """Return `content` decoded into `target`.

        Raises
        ------
        `ResponseValidationError`
            If the body does not satisfy `target`.
        """
        if not content:
            return None
        if target is None:
            return json.loads(content)

        import msgspec

        try:
            return self.decoder(content, type=target)
        except msgspec.ValidationError as exc:
            raise ResponseValidationError(
                f"response does not satisfy {target!r}: {exc}",
            ) from exc

    def encode(self, value: Any) -> bytes:
        """Return `value` serialised as JSON."""
        if isinstance(value, bytes):
            return value
        return bytes(self.encoder(value))
