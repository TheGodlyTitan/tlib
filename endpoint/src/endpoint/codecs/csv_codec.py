from __future__ import annotations
from typing import TYPE_CHECKING
from collections.abc import Mapping
from collections import deque
from itertools import chain
import csv
import io

from endpoint.errors import (
    RequestValidationError,
    ResponseDecodingError,
    RequestEncodingError,
)
from endpoint.messages import (
    query_scalar,
    decode_text,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from typing import Any


__all__ = (
    "CSVCodec",
)


def cell_text(value: object) -> str:
    """Return one cell as its text, `None` as an empty cell."""
    if type(value) is str:      # Most cells. A subclass may write its own.
        return value
    return "" if value is None else query_scalar(value)


def leaves_quote_open(text: str) -> bool:
    """Return whether a quoted cell is still open where `text` ends."""
    # An open cell takes in the line added here; `strict=True` would also
    # refuse text after a closing quote, which this codec reads.
    lines = chain(io.StringIO(text, newline=""), ("\n", "end"))
    return deque(csv.reader(lines), maxlen=1)[0] != ["end"]


def check_spanning_records(text: str) -> None:
    """Raise `csv.Error` if a record over several lines is malformed."""
    # A stray quote closed by a later one takes in the rows between. Only
    # records over several lines are read strictly, so `"x"y` still reads.
    lines  = io.StringIO(text, newline="").readlines()
    reader = csv.reader(lines)
    start  = 0
    for _ in reader:
        record = lines[start:reader.line_num]
        start  = reader.line_num
        if len(record) > 1:
            list(csv.reader(record, strict=True))


def check_unnamed(text: str, names: Sequence[str]) -> None:
    """Raise if a column with no name holds a value that would be dropped.

    A row keeps one value under an empty name, that of the last such column.

    Raises
    ------
    `ResponseDecodingError`
        If any other holds a value.
    """
    dropped = [at for at, name in enumerate(names) if not name][:-1]
    if not dropped:
        return
    rows = csv.reader(io.StringIO(text, newline=""))
    next(rows)
    for number, row in enumerate(filter(None, rows), start=1):
        if any(row[at] for at in dropped):
            raise ResponseDecodingError(
                f"CSV row {number} has a value in a column with no name, "
                f"which another such column would replace",
            )


class CSVCodec:
    """Reads a headed CSV document into one mapping per row."""

    def decode(self, content: bytes, charset: str | None = None) -> Any:
        """Return the rows, every value still text.

        Raises
        ------
        `ResponseDecodingError`
            If the document cannot be read, a quote is never closed or closes
            badly over several lines, the header names a column twice, or a
            row has more or fewer cells than the header names. Also if a
            value is in a column with no name that is not the last such.
        """
        text = decode_text(content, charset)
        try:
            reader = csv.DictReader(io.StringIO(text, newline=""))
            names  = [name for name in reader.fieldnames or () if name]
            rows   = list(reader)
            opened = '"' in text and leaves_quote_open(text)
            if '"' in text and not opened:
                check_spanning_records(text)
        except csv.Error as exc:
            raise ResponseDecodingError(
                f"response body is not valid CSV: {exc}",
            ) from exc
        if opened:
            raise ResponseDecodingError("CSV has a quote that is never closed")
        if len(names) != len(set(names)):
            raise ResponseDecodingError("CSV header names a column twice")
        # Every cell of a row is surplus to a header that has none.
        if rows and reader.fieldnames == []:
            raise ResponseDecodingError("CSV header is a blank line")
        for number, row in enumerate(rows, start=1):
            if None in row:
                raise ResponseDecodingError(
                    f"CSV row {number} has more cells than the header",
                )
            if None in row.values():
                raise ResponseDecodingError(
                    f"CSV row {number} has fewer cells than the header",
                )
        check_unnamed(text, reader.fieldnames or ())
        return rows

    def encode(self, value: Any) -> bytes:
        """Return a list of mappings as CSV, headed by all of their keys.

        A cell is written as a query writes it, and `None` as an empty one.

        Raises
        ------
        `RequestEncodingError`
            If `value` is one mapping or one string, a row is not a mapping,
            or a cell has no text form.
        """
        if isinstance(value, (Mapping, str, bytes, bytearray)):
            raise RequestEncodingError(
                f"a CSV body must be a list of mappings, "
                f"got {type(value).__name__}",
            )
        buffer = io.StringIO(newline="")
        try:
            rows = list(value)
            if not rows:
                return b""
            names  = dict.fromkeys(name for row in rows for name in row)
            writer = csv.DictWriter(buffer, fieldnames=list(names))
            writer.writeheader()
            writer.writerows(
                {name: cell_text(item) for name, item in row.items()}
                for row in rows
            )
            return buffer.getvalue().encode("utf-8")
        except (
            RequestValidationError,
            AttributeError,
            TypeError,
            ValueError,
            csv.Error,
        ) as exc:
            raise RequestEncodingError(f"cannot write CSV: {exc}") from exc
