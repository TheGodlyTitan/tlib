from __future__ import annotations
from typing import TYPE_CHECKING
import logging

if TYPE_CHECKING:
    from typing import Final


__all__ = (
    "ColorFormatter",
)


class ColorFormatter(logging.Formatter):
    """Log formatter with one ANSI colour per level."""

    _LEVEL_COLORS: Final[list[tuple[int, str]]] = [
        (logging.DEBUG,    "\x1b[40;1m"),
        (logging.INFO,     "\x1b[34;1m"),
        (logging.WARNING,  "\x1b[33;1m"),
        (logging.ERROR,    "\x1b[31m"),
        (logging.CRITICAL, "\x1b[41m"),
    ]

    _FORMATS: Final[dict[int, logging.Formatter]] = {
        level: logging.Formatter(
            f"\x1b[30;1m%(asctime)s\x1b[0m {color}%(levelname)-8s\x1b[0m "
            f"\x1b[35m%(name)s\x1b[0m %(message)s",
            "%Y-%m-%d %H:%M:%S",
        )
        for level, color in _LEVEL_COLORS
    }

    def format(self, record: logging.LogRecord) -> str:
        """Return the record formatted in its level's colour.

        Use the colour of `logging.DEBUG` for unknown levels. Colour any
        traceback and clear `record.exc_text` before returning so other
        handlers can format the exception independently.
        """
        formatter = self._FORMATS.get(record.levelno, self._FORMATS[logging.DEBUG])

        if record.exc_info:
            text            = formatter.formatException(record.exc_info)
            record.exc_text = f"\x1b[31m{text}\x1b[0m"

        output          = formatter.format(record)
        record.exc_text = None
        return output
