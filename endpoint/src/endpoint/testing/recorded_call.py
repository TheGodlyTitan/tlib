from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
import json

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any


__all__ = (
    "RecordedCall",
)


@dataclass(frozen=True, slots=True)
class RecordedCall:
    """One request a mock transport was asked to send.

    Attributes
    ----------
    query : `tuple[tuple[str, str | bytes], ...]`
        Every query pair the request carried, those inside `url` first
        and those from `Request.params` after. Order is preserved within
        each, so a test can assert a repeated key survived.
    """

    method:  str
    url:     str
    path:    str
    query:   tuple[tuple[str, str | bytes], ...]
    headers: Mapping[str, str]
    content: bytes | None
    files:   tuple[tuple[str, Any], ...] | None = None
    timeout: float | None                       = None

    @property
    def query_map(self) -> dict[str, list[str | bytes]]:
        """Return the query pairs grouped by key."""
        grouped: dict[str, list[str | bytes]] = {}
        for key, value in self.query:
            grouped.setdefault(key, []).append(value)
        return grouped

    def json(self) -> Any:
        """Return the request body parsed as JSON, or `None` if absent."""
        if not self.content:
            return None
        return json.loads(self.content)

    def __str__(self) -> str:
        return f"{self.method} {self.path}"
