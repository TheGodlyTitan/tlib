from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from .formatters import (
    BannerFormatter,
    ColorFormatter,
    PlainFormatter,
)
from .color import stream_supports_color
from .startup import LOGGER

if TYPE_CHECKING:
    from .config import LoggingConfig


def configure_logging(config: LoggingConfig) -> None:
    """
    Apply a validated LoggingConfig to Python's logging system.

    Sets the root logger to `config.level`, attaches the console, file
    and startup-report handlers it enables, then applies the per-module
    overrides. Assumes `config` has already been loaded and validated:
    levels arrive as resolved ints, so this function performs no file
    I/O and no fallback of its own.

    Parameters
    ----------
    config : `LoggingConfig`
        The validated logging configuration to apply.
    """
    root = logging.getLogger()
    root.setLevel(config.level)

    _setup_console_handler(root, config)
    _setup_file_handler(root, config)
    _setup_startup_handler(config)
    _apply_module_overrides(config)


def _setup_console_handler(root: logging.Logger, config: LoggingConfig) -> None:
    """Attach a console handler to the root logger, if enabled."""
    console = config.handlers.console
    if not console.enabled:
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(console.level)
    handler.setFormatter(
        ColorFormatter() if stream_supports_color(handler.stream)
        else PlainFormatter()
    )
    root.addHandler(handler)


def _setup_file_handler(root: logging.Logger, config: LoggingConfig) -> None:
    """Attach a rotating file handler to the root logger, if enabled."""
    file_cfg = config.handlers.file
    if not file_cfg.enabled:
        return

    log_path = Path(file_cfg.path)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    handler = logging.handlers.RotatingFileHandler(
        filename    = log_path,
        maxBytes    = file_cfg.max_bytes,
        backupCount = file_cfg.backup_count,
        encoding    = "utf-8",
    )
    handler.setLevel(file_cfg.level)
    handler.setFormatter(PlainFormatter())
    root.addHandler(handler)


def _setup_startup_handler(config: LoggingConfig) -> None:
    """
    Attach the startup report's own handler, if the console is enabled.

    The report is console furniture, so it goes out on the console's
    stream and nowhere else. `propagate = False` is what stops the root
    console handler printing the block a second time behind a timestamp;
    the file keeps every step the block summarises, at DEBUG.
    """
    if not config.handlers.console.enabled:
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(BannerFormatter())

    logger = logging.getLogger(LOGGER)
    logger.addHandler(handler)
    logger.propagate = False


def _apply_module_overrides(config: LoggingConfig) -> None:
    """Apply per-module level overrides, falling back to root level."""
    for module, level in config.modules.items():
        resolved = config.level if level is None else level
        logging.getLogger(module).setLevel(resolved)