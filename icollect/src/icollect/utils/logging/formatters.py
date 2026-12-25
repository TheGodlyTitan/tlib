from __future__ import annotations

import logging


class ColorFormatter(logging.Formatter):
    """Log formatter with ANSI color per level, for TTY/console output."""

    LEVEL_COLORS = [
        (logging.DEBUG,    "\x1b[40;1m"),
        (logging.INFO,     "\x1b[34;1m"),
        (logging.WARNING,  "\x1b[33;1m"),
        (logging.ERROR,    "\x1b[31m"),
        (logging.CRITICAL, "\x1b[41m"),
    ]

    FORMATS = {
        level: logging.Formatter(
            f"\x1b[30;1m%(asctime)s\x1b[0m {color}%(levelname)-8s\x1b[0m "
            f"\x1b[35m%(name)s\x1b[0m %(message)s",
            "%Y-%m-%d %H:%M:%S",
        )
        for level, color in LEVEL_COLORS
    }

    def format(self, record: logging.LogRecord) -> str:
        formatter = self.FORMATS.get(record.levelno, self.FORMATS[logging.DEBUG])

        if record.exc_info:
            text = formatter.formatException(record.exc_info)
            record.exc_text = f"\x1b[31m{text}\x1b[0m"

        output = formatter.format(record)
        record.exc_text = None
        return output
  
  
class PlainFormatter(logging.Formatter):
    """Plain log formatter for file output."""

    def __init__(self) -> None:
        super().__init__(
            fmt     = "%(asctime)s %(levelname)-8s %(name)s %(message)s",
            datefmt = "%Y-%m-%d %H:%M:%S",
        )


class BannerFormatter(logging.Formatter):
    """Log formatter that emits the record's message and nothing else."""

    def format(self, record: logging.LogRecord) -> str:
        return record.getMessage()
