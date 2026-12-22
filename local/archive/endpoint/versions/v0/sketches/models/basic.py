import json
from typing import Type, TypeVar

T = TypeVar("T")

class DictAdapter:
    """Default zero-dependency adapter returning raw dicts."""
    def decode(self, raw_bytes: bytes, target_type: Type[T]) -> T:
        return json.loads(raw_bytes)

    def decode_list(self, raw_bytes: bytes, target_type: Type[T]) -> list[T]:
        return json.loads(raw_bytes)


class PydanticAdapter:
    """Adapter for Pydantic v2 BaseModels and TypeAdapters."""
    def __init__(self) -> None:
        from pydantic import TypeAdapter
        self._type_adapter = TypeAdapter
        self._cache: dict[Any, Any] = {}

    def _get_adapter(self, tp: Any) -> Any:
        if tp not in self._cache:
            self._cache[tp] = self._type_adapter(tp)
        return self._cache[tp]

    def decode(self, raw_bytes: bytes, target_type: Type[T]) -> T:
        return self._get_adapter(target_type).validate_json(raw_bytes)

    def decode_list(self, raw_bytes: bytes, target_type: Type[T]) -> list[T]:
        return self._get_adapter(list[target_type]).validate_json(raw_bytes)


class MsgspecAdapter:
    """Adapter for msgspec.Struct and standard Python types."""
    def __init__(self) -> None:
        import msgspec.json
        self._decoder = msgspec.json.decode

    def decode(self, raw_bytes: bytes, target_type: Type[T]) -> T:
        return self._decoder(raw_bytes, type=target_type)

    def decode_list(self, raw_bytes: bytes, target_type: Type[T]) -> list[T]:
        return self._decoder(raw_bytes, type=list[target_type])
