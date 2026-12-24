from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint.errors import (
    RequestEncodingError,
    ConfigurationError,
    DefinitionError,
)

from .converter import ModelConverter
from .libraries import (
    model_libraries,
    value_libraries,
)
from .stdlib import StdlibAdapter
from .pydantic import PydanticAdapter
from .msgspec import MsgspecAdapter

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any
    from .base import ResponseAdapter


__all__ = (
    "AdapterRegistry",
)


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
        """Return plain values built by the adapter `target` belongs to.

        Raises
        ------
        `ConfigurationError`
            If that adapter has no ``convert()``.
        """
        adapter = self.adapter_for(target)
        if not isinstance(adapter, ModelConverter):
            raise ConfigurationError(
                f"{type(adapter).__name__} has no convert(), so it cannot "
                f"build {target!r} from a body that is not JSON",
            )
        return adapter.convert(value, target)

    def encode(self, value: Any) -> bytes:
        """Return `value` serialised by the adapter its models belong to.

        Raises
        ------
        `RequestEncodingError`
            If `value` holds both Pydantic and msgspec models and no
            registered adapter takes its class.
        """
        kind = type(value)
        for matches, adapter in self.rules:
            if matches(kind):
                return adapter.encode(value)
        found = value_libraries(value)
        try:
            adapter = self.pick_adapter(found, kind)
        except DefinitionError as exc:
            if len(found) < 2:
                raise
            listed = " and ".join(sorted(found))
            raise RequestEncodingError(
                f"cannot serialise {kind.__name__} as JSON: it mixes {listed} "
                f"models, and one body is written by one library",
            ) from exc
        return adapter.encode(value)
