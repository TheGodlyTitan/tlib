"""Writes the blocking twin of a module of awaited declarations.

One declaration cannot type as `T` in one mode and as a coroutine of `T`
in the other, so an SDK serving both needs two trees. This writes the
second from the first::

    python -m endpoint.twin aio.py client.py
    python -m endpoint.twin --check aio.py client.py

``--check`` writes nothing and exits 1 where the twin is out of date.

Notes
-----
The rewrite is textual. It drops ``async`` and ``await`` and removes the
``Async`` prefix from every name, docstrings included, so a name that
starts with ``Async`` for another reason does not survive it.
"""
from __future__ import annotations
from pathlib import Path
import argparse
import re


__all__ = (
    "REWRITES",
    "BANNER",
    "write_twin",
    "main",
)


BANNER = "# Generated from {source} by endpoint.twin. Edit that file instead.\n"
"""The first line of every generated module."""

REWRITES: tuple[tuple[str, str], ...] = (
    (r"\basync_operation\b",          "operation"),
    (r"\b(\w+)_async\b",              r"\1"),
    (r"\bAsync(?=[A-Z])",             ""),
    (r"\basync (?=def |with |for )",  ""),
    (r"\bawait ",                     ""),
    (r"\bAwaitable\[([^\[\]]+)\]",    r"\1"),
    (r"\b__a(iter|enter|exit)__\b",   r"__\1__"),
)
"""Each pattern and what it becomes, applied in order."""


def write_twin(source: str, name: str) -> str:
    """Return the blocking form of one awaited module's source.

    Parameters
    ----------
    name
        The source's file name, named in the banner.
    """
    for pattern, replacement in REWRITES:
        source = re.sub(pattern, replacement, source)
    return BANNER.format(source=name) + source


def main(argv: list[str] | None = None) -> int:
    """Write or check one twin, returning the exit code."""
    parser = argparse.ArgumentParser(prog="python -m endpoint.twin")
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--check", action="store_true")
    chosen = parser.parse_args(argv)

    expected = write_twin(
        chosen.source.read_text(encoding="utf-8"),
        chosen.source.name,
    )
    if not chosen.check:
        chosen.target.write_text(expected, encoding="utf-8", newline="\n")
        return 0

    current = ""
    if chosen.target.exists():
        current = chosen.target.read_text(encoding="utf-8")
    if current == expected:
        return 0
    print(f"{chosen.target} is out of date with {chosen.source}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
