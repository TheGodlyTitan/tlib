from __future__ import annotations
from io import IncrementalNewlineDecoder
import codecs

from endpoint.errors import ResponseDecodingError

from .text import body_codec


__all__ = (
    "LineReader",
)


class LineReader:
    """Splits a body arriving in chunks into lines of text.

    A line ends at ``\\n``, ``\\r\\n`` or ``\\r``, which it is given without.
    A character or an ending cut in two by a chunk is put together again.

    Raises
    ------
    `ResponseDecodingError`
        If the charset is unknown, is one for host names or does not give text,
        or the bytes are not valid in it.
    """

    def __init__(self, charset: str | None) -> None:
        self.charset = charset or "utf-8"
        self.partial: list[str] = []
        try:
            name = body_codec(self.charset)
            # Refuses a codec such as base64, which does not give text.
            "".encode(self.charset)
        except (ValueError, LookupError) as exc:
            raise self.failure() from exc

        plain = codecs.getincrementaldecoder(name)()

        self.decoder = IncrementalNewlineDecoder(plain, translate=True)

    def feed(self, chunk: bytes, final: bool = False) -> list[str]:
        """Return the lines `chunk` completes.

        Parameters
        ----------
        final
            Whether the body ends here, so that a last line without an
            ending is returned too.
        """
        try:
            text = self.decoder.decode(chunk, final)
        except UnicodeError as exc:
            raise self.failure() from exc
        # Half a byte order mark is left over without an error.
        if final and self.decoder.getstate()[0]:
            raise self.failure()

        first, *others = text.split("\n")
        self.partial.append(first)
        if not others and not final:
            return []
        lines        = ["".join(self.partial), *others]
        self.partial = [lines.pop()]
        if final and self.partial[0]:
            lines.append(self.partial[0])
        return lines

    def failure(self) -> ResponseDecodingError:
        """Return the error for a body that is not text in the charset."""
        return ResponseDecodingError(
            f"response body is not valid {self.charset}",
        )
