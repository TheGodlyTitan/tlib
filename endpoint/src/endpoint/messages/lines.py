from __future__ import annotations
from io import IncrementalNewlineDecoder
import codecs

from endpoint.errors import ResponseDecodingError


__all__ = (
    "LineReader",
)


MARKS: dict[str, bytes] = {
    "utf-16": codecs.BOM_UTF16,
    "utf-32": codecs.BOM_UTF32,
}
"""The mark of this machine's byte order, for a charset that may name none."""


class LineReader:
    """Splits a body arriving in chunks into lines of text.

    It reads the text `decode_text` reads from the whole body. A line ends
    at ``\\n``, ``\\r\\n`` or ``\\r``, which it is given without. A character
    or an ending cut in two by a chunk is put together again. A ``punycode``
    body gives its lines only once it has ended, as no part of it can be read
    alone.

    Raises
    ------
    `ResponseDecodingError`
        If the charset is unknown or does not give text, or the bytes are not
        valid in it.
    """

    def __init__(self, charset: str | None) -> None:
        self.charset = charset or "utf-8"
        self.partial: list[str] = []
        try:
            codec = codecs.lookup(self.charset)
            # Refuses a codec such as base64, which does not give text.
            "".encode(self.charset)
        except (ValueError, LookupError) as exc:
            raise self.failure() from exc

        # A byte order mark before UTF-8 text is dropped.
        name  = "utf-8-sig" if codec.name == "utf-8" else self.charset
        plain = codecs.getincrementaldecoder(name)()

        # What is held back: the whole body, or enough of it to hold a mark.
        self.held     = bytearray()
        self.mark     = MARKS.get(codec.name, b"")
        self.is_whole = codec.name == "punycode"

        self.decoder = IncrementalNewlineDecoder(plain, translate=True)

    def feed(self, chunk: bytes, final: bool = False) -> list[str]:
        """Return the lines `chunk` completes.

        Parameters
        ----------
        final
            Whether the body ends here, so that a last line without an
            ending is returned too.
        """
        if self.is_whole or self.mark:
            self.held += chunk
            if not final and (self.is_whole or len(self.held) < len(self.mark)):
                return []
            chunk, self.held = bytes(self.held), bytearray()
            # Without a mark, read in this machine's order, as `decode` does.
            # The other order's mark is this one reversed.
            if self.mark and not chunk.startswith((self.mark, self.mark[::-1])):
                chunk = self.mark + chunk
            self.mark = b""

        try:
            text = self.decoder.decode(chunk, final)
        except UnicodeError as exc:
            raise self.failure() from exc
        # A decoder keeps a mark cut short, which decoding it whole refuses.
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
