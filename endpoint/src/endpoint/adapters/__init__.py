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
from .generics import (
    fill_parameters,
    type_arguments,
    bind_arguments,
    own_parameters,
    bind_defaults,
    UNRESOLVED,
)
from .fields import open_alias
from .base import ResponseAdapter
from .converter import ModelConverter
from .dictionary import DictAdapter
from .stdlib import StdlibAdapter
from .pydantic import PydanticAdapter
from .msgspec import MsgspecAdapter
from .registry import AdapterRegistry


__all__ = (
    "fill_parameters",
    "type_arguments",
    "bind_arguments",
    "bind_defaults",
    "own_parameters",
    "AdapterRegistry",
    "PydanticAdapter",
    "ResponseAdapter",
    "ModelConverter",
    "MsgspecAdapter",
    "StdlibAdapter",
    "DictAdapter",
    "UNRESOLVED",
    "open_alias",
)
