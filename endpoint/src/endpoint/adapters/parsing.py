from __future__ import annotations
from typing import TYPE_CHECKING
import json

from endpoint.errors import ResponseDecodingError

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "parse_json",
)


def parse_json(content: bytes) -> Any:
    """Return `content` parsed as JSON.

    Raises
    ------
    `ResponseDecodingError`
        If it is not JSON.
    """
    try:
        return json.loads(content)
    except (ValueError, RecursionError) as exc:
        raise ResponseDecodingError(
            f"response body is not valid JSON: {exc}",
        ) from exc
