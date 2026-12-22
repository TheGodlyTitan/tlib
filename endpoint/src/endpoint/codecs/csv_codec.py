from __future__ import annotations
from typing import TYPE_CHECKING
import csv
import io

from endpoint.errors import RequestEncodingError

from .text import decode_text

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "CSVCodec",
)


class CSVCodec:
    """Reads a headed CSV document into one mapping per row."""

    def decode(self, content: bytes, charset: str | None = None) -> Any:
        """Return the rows, every value still text."""
        text = decode_text(content, charset)
        return list(csv.DictReader(io.StringIO(text, newline="")))

    def encode(self, value: Any) -> bytes:
        """Return a list of mappings as CSV, headed by the first one's keys."""
        buffer = io.StringIO(newline="")
        try:
            rows = list(value)
            if not rows:
                return b""
            writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        except (AttributeError, TypeError, ValueError) as exc:
            raise RequestEncodingError(f"cannot write CSV: {exc}") from exc
        return buffer.getvalue().encode("utf-8")
