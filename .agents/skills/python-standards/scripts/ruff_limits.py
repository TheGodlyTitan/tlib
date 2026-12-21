#!/usr/bin/env python3
"""Ruff's column limits and carve-outs, read from `pyproject.toml`.

Shared by `check_style.py` and `lint_docs.py` beside it, so that a
line one checker accepts is never rejected by the other. Neither checker states a column
number of its own: both read `[tool.ruff] line-length` and
`[tool.ruff.lint.pycodestyle] max-doc-length`, and a missing key is an
error rather than a fallback.

`accepts` reproduces the three carve-outs ruff applies to `E501` and
`W505` alike, each confirmed against ruff 0.17.6:

- a line that is a single whitespace-separated chunk
- a line that fits once a trailing pragma comment is dropped
- a line whose last chunk holds a URL starting before the limit

`# mypy:` and `# nopycln:` are not pragmas to ruff and are not listed
here. Task tags (`TODO`, `FIXME`) are not exempt either: ruff flags an
overlong `# TODO: ...` comment.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

__all__ = (
    "Limits",
    "LimitsError",
    "accepts",
    "find_pyproject",
    "read_limits",
)

PRAGMAS = (
    "type:",
    "noqa",
    "nosec",
    "nosonar",
    "pylint:",
    "pyright:",
    "ruff:",
    "isort:",
    "flake8:",
)
"""Comment prefixes ruff treats as a pragma, lowercased."""


class LimitsError(Exception):
    """No `pyproject.toml`, or it declares no limit the checkers need."""


@dataclass(frozen=True)
class Limits:
    """The column limits a checker enforces, and where they came from."""

    code: int
    doc: int
    source: Path

    @property
    def target(self) -> int:
        """
        The advisory column target for code lines.

        One column past the doc limit, which is the relationship the
        standard states: a section header marks the comment edge
        exactly and the code target approximately, one column wide of
        it. Derived rather than configured so that no checker carries a
        column number of its own.
        """
        return self.doc + 1


def find_pyproject(start: Path | None = None) -> Path:
    """Return the nearest `pyproject.toml` at or above `start`."""
    here = (start or Path.cwd()).resolve()
    if here.is_file():
        here = here.parent
    for directory in (here, *here.parents):
        candidate = directory / "pyproject.toml"
        if candidate.is_file():
            return candidate
    raise LimitsError(f"no pyproject.toml at or above {here}")


def read_limits(start: Path | None = None) -> Limits:
    """Read both column limits from the nearest `pyproject.toml`."""
    path = find_pyproject(start)
    with path.open("rb") as handle:
        config = tomllib.load(handle)
    ruff = config.get("tool", {}).get("ruff", {})
    code = ruff.get("line-length")
    doc  = ruff.get("lint", {}).get("pycodestyle", {}).get("max-doc-length")
    missing = [
        name
        for name, value in (
            ("[tool.ruff] line-length", code),
            ("[tool.ruff.lint.pycodestyle] max-doc-length", doc),
        )
        if value is None
    ]
    if missing:
        joined = ", ".join(missing)
        raise LimitsError(f"{path}: missing {joined}")
    return Limits(code=int(code), doc=int(doc), source=path)


def strip_pragma(line: str) -> str:
    """
    The line with a trailing pragma comment removed.

    Only the last `#` is considered, and only when the comment it opens
    begins with a pragma: this is what ruff does before measuring.
    """
    index = line.rfind("#")
    if index < 0:
        return line
    comment = line[index:].lstrip("#").lstrip().lower()
    if comment.startswith(PRAGMAS):
        return line[:index].rstrip()
    return line


def ends_with_url(line: str, limit: int) -> bool:
    """Whether the last chunk holds a URL that starts before `limit`."""
    stripped = line.rstrip()
    chunk    = stripped.rsplit(None, 1)[-1] if stripped.split() else ""
    if "://" not in chunk:
        return False
    return len(stripped) - len(chunk) < limit


def accepts(line: str, limit: int) -> bool:
    """
    Whether ruff accepts `line` at `limit`, counting characters.

    Counts characters rather than bytes, so a box-drawing section
    header measures as the number of columns it occupies.
    """
    if len(line) <= limit:
        return True
    line = strip_pragma(line)
    if len(line) <= limit:
        return True
    if len(line.split()) < 2:
        return True
    return ends_with_url(line, limit)
