from __future__ import annotations

import os
import sys
from typing import Any


def is_docker() -> bool:
    """Return True if the process appears to be running inside Docker."""
    path = "/proc/self/cgroup"
    return os.path.exists("/.dockerenv") or (
        os.path.isfile(path) and any("docker" in line for line in open(path))
    )


def stream_supports_color(stream: Any) -> bool:
    """Return True if the given stream supports ANSI color output."""
    is_a_tty = hasattr(stream, "isatty") and stream.isatty()

    if "PYCHARM_HOSTED" in os.environ or os.environ.get("TERM_PROGRAM") == "vscode":
        return is_a_tty
    if sys.platform != "win32":
        return is_a_tty or is_docker()
    return is_a_tty and ("ANSICON" in os.environ or "WT_SESSION" in os.environ)
