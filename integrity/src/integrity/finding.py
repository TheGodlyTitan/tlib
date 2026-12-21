from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class Finding:
    message: str
    entity_id: str
    expected: Any
    actual: Any