from typing import Any, Protocol, Type, TypeVar

T = TypeVar("T")

class ModelAdapter(Protocol):
    """Contract for deserializing raw API responses into target models."""

    def decode(self, raw_bytes: bytes, target_type: Type[T]) -> T:
        """Decode raw response bytes into a single model instance."""
        ...

    def decode_list(self, raw_bytes: bytes, target_type: Type[T]) -> list[T]:
        """Decode raw response bytes into a list of model instances."""
        ...
