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

        if not final and "\n" not in text:
            if text:
                self.partial.append(text)
            return []
        lines        = text.split("\n")
        lines[0]     = "".join((*self.partial, lines[0]))
        last         = lines.pop()
        self.partial = [last] if last else []
        if final and last:
            lines.append(last)
        return lines

    def failure(self) -> ResponseDecodingError:
        """Return the error for a body that is not text in the charset."""
        return ResponseDecodingError(
            f"response body is not valid {self.charset}",
        )
