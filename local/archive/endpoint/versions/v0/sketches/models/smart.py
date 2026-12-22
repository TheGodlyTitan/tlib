from __future__ import annotations

import json
import sys
from abc import ABC, abstractmethod
from typing import Any, Protocol, Type, TypeVar, runtime_checkable

T = TypeVar("T")

# ---------------------------------------------------------------------------
# 1. Structural Protocol (For Type Hinting & Custom Third-Party Adapters)
# ---------------------------------------------------------------------------

@runtime_checkable
class Adapter(Protocol):
    """Contract that any serialization adapter must fulfill."""

    def decode(self, raw_bytes: bytes, target_type: Type[T] | None = None) -> T:
        ...

    def decode_list(self, raw_bytes: bytes, target_type: Type[T] | None = None) -> list[T]:
        ...

    def encode(self, payload: Any) -> bytes:
        ...


# ---------------------------------------------------------------------------
# 2. Abstract Base Class (Shared Logic & Safe Empty-Body Handling)
# ---------------------------------------------------------------------------

class BaseAdapter(ABC):
    """Shared foundation for built-in adapters."""

    def decode(self, raw_bytes: bytes, target_type: Type[T] | None = None) -> Any:
        if not raw_bytes:
            return None
        if target_type is None or target_type is dict:
            return json.loads(raw_bytes)
        return self._decode_impl(raw_bytes, target_type)

    def decode_list(self, raw_bytes: bytes, target_type: Type[T] | None = None) -> list[Any]:
        if not raw_bytes:
            return []
        if target_type is None or target_type is dict:
            return json.loads(raw_bytes)
        return self._decode_list_impl(raw_bytes, target_type)

    def encode(self, payload: Any) -> bytes:
        if payload is None:
            return b""
        if isinstance(payload, bytes):
            return payload
        return self._encode_impl(payload)

    @abstractmethod
    def _decode_impl(self, raw_bytes: bytes, target_type: Type[T]) -> T:
        ...

    @abstractmethod
    def _decode_list_impl(self, raw_bytes: bytes, target_type: Type[T]) -> list[T]:
        ...

    @abstractmethod
    def _encode_impl(self, payload: Any) -> bytes:
        ...


# ---------------------------------------------------------------------------
# 3. Zero-Dependency SmartAdapter
# ---------------------------------------------------------------------------

class SmartAdapter(BaseAdapter):
    """
    Automatically detects Pydantic v2, msgspec, dataclasses, or plain dicts
    at runtime without requiring them as hard package dependencies.
    """

    def __init__(self) -> None:
        self._pydantic_cache: dict[Any, Any] = {}

    # --- Detection Helpers (No top-level imports required) ---

    @staticmethod
    def _is_msgspec(tp: Any) -> bool:
        # msgspec.Struct classes always define __struct_fields__
        return hasattr(tp, "__struct_fields__") or (
            "msgspec" in sys.modules and getattr(tp, "__module__", "").startswith("msgspec")
        )

    @staticmethod
    def _is_pydantic(tp: Any) -> bool:
        # Pydantic v2 BaseModels define model_validate
        return hasattr(tp, "model_validate") or hasattr(tp, "__pydantic_core_schema__")

    def _get_pydantic_adapter(self, tp: Any) -> Any:
        if tp not in self._pydantic_cache:
            from pydantic import TypeAdapter  # Lazy import only if actually used
            self._pydantic_cache[tp] = TypeAdapter(tp)
        return self._pydantic_cache[tp]

    # --- Decoding ---

    def _decode_impl(self, raw_bytes: bytes, target_type: Type[T]) -> T:
        if self._is_msgspec(target_type):
            import msgspec.json  # Lazy import only if actually used
            return msgspec.json.decode(raw_bytes, type=target_type)

        if self._is_pydantic(target_type):
            return self._get_pydantic_adapter(target_type).validate_json(raw_bytes)

        # Fallback: standard dataclass or plain class accepting **kwargs
        data = json.loads(raw_bytes)
        return target_type(**data) if isinstance(data, dict) else data

    def _decode_list_impl(self, raw_bytes: bytes, target_type: Type[T]) -> list[T]:
        if self._is_msgspec(target_type):
            import msgspec.json
            return msgspec.json.decode(raw_bytes, type=list[target_type])

        if self._is_pydantic(target_type):
            return self._get_pydantic_adapter(list[target_type]).validate_json(raw_bytes)

        items = json.loads(raw_bytes)
        return [target_type(**item) if isinstance(item, dict) else item for item in items]

    # --- Encoding (For POST / PUT / PATCH payloads) ---

    def _encode_impl(self, payload: Any) -> bytes:
        if self._is_msgspec(payload):
            import msgspec.json
            return msgspec.json.encode(payload)

        if hasattr(payload, "model_dump_json"):  # Pydantic v2 instance
            return payload.model_dump_json().encode("utf-8")

        if hasattr(payload, "__dataclass_fields__"):  # Standard Python dataclass
            import dataclasses
            return json.dumps(dataclasses.asdict(payload)).encode("utf-8")

        return json.dumps(payload).encode("utf-8")
