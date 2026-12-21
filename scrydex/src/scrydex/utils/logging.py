"""Opt-in logging for the SDK."""
from __future__ import annotations
from typing import TYPE_CHECKING
import logging
import sys
import os

if TYPE_CHECKING:
    from typing import (
        Final,
        Any,
    )


__all__ = (
    "setup_logging",
)


# Keep `logging.lastResort` from sending unhandled warnings to stderr.
logging.getLogger("scrydex").addHandler(logging.NullHandler())


def setup_logging(
    level:       int | str = logging.INFO,
    *,
    handler:     logging.Handler | None = None,
    root_logger: bool = False,
) -> None:
    """Configure the ``scrydex`` logger, or the root logger when asked.

    Replace all handlers on the selected logger except null handlers.
    Configuring the SDK logger stops propagation to the root logger.

    Parameters
    ----------
    level : `int` | `str`
        A numeric level or a registered level name in any case.
    handler : `logging.Handler` | `None`
        Use the supplied handler with its existing formatter.
        `None` creates a stream handler for stderr.
    root_logger : `bool`
        `True` configures the root logger for the whole process.

    Raises
    ------
    `ValueError`
        If the uppercased level name is unregistered.
    """
    if isinstance(level, str):
        level = resolve_level(level)

    if handler is None:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(
            ColorFormatter() if stream_supports_color(handler.stream)
            else PlainFormatter(),
        )

    logger = logging.getLogger(None if root_logger else "scrydex")
    logger.setLevel(level)

    for existing in logger.handlers[:]:
        if not isinstance(existing, logging.NullHandler):
            logger.removeHandler(existing)

    logger.addHandler(handler)
    if not root_logger:
        # An application handler on the root logger could emit a second copy.
        logger.propagate = False


def resolve_level(value: str) -> int:
    """Return the numeric level registered for the uppercased name.

    Raises
    ------
    `ValueError`
        If the uppercased name is unregistered.
    """
    levels = logging.getLevelNamesMapping()
    level  = levels.get(value.upper())

    if level is None:
        names = ", ".join(sorted(levels))
        raise ValueError(
            f"Unknown log level {value!r}. Expected one of {names}.",
        )

    return level


def is_docker() -> bool:
    """Return whether the process appears to be running inside Docker."""
    path = "/proc/self/cgroup"
    if os.path.exists("/.dockerenv"):
        return True
    if not os.path.isfile(path):
        return False
    with open(path, encoding="utf-8") as file:
        return any("docker" in line for line in file)


def stream_supports_color(stream: Any) -> bool:
    """Return whether to use ANSI colour on the stream.

    Treat streams without ``isatty`` as non-terminals. Outside the IDE
    checks, Docker on non-Windows platforms allows colour even for
    non-terminals.
    """
    is_a_tty = hasattr(stream, "isatty") and stream.isatty()

    if "PYCHARM_HOSTED" in os.environ or os.environ.get("TERM_PROGRAM") == "vscode":
        return is_a_tty
    if sys.platform != "win32":
        return is_a_tty or is_docker()
    return is_a_tty and ("ANSICON" in os.environ or "WT_SESSION" in os.environ)


class PlainFormatter(logging.Formatter):
    """Log formatter for output that takes no colour."""

    def __init__(self) -> None:
        super().__init__(
            fmt     = "%(asctime)s %(levelname)-8s %(name)s %(message)s",
            datefmt = "%Y-%m-%d %H:%M:%S",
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
