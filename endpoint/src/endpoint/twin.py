"""Writes the blocking twin of a module of awaited declarations.

A method that calls other operations cannot both block and await, so an
SDK serving both modes needs two trees. This writes the second from the
first::

    python -m endpoint.twin aio.py client.py
    python -m endpoint.twin --check aio.py client.py

``--check`` writes nothing and exits 1 where the twin is out of date.

Notes
-----
The rewrite is textual. It drops ``async`` and ``await`` and removes the
``Async`` prefix from every name, docstrings included, so a name that
starts with ``Async`` for another reason does not survive it. What it
cannot rewrite, such as a call into `asyncio`, is refused.
"""
from __future__ import annotations
from pathlib import Path
from keyword import kwlist
import argparse
import ast
import re


__all__ = (
    "REWRITES",
    "BANNER",
    "write_twin",
    "main",
)


BANNER = "# Generated from {source} by endpoint.twin. Edit that file instead.\n"
"""The first line of every generated module."""

KEYWORDS = "|".join(kwlist)

REWRITES: tuple[tuple[str, str], ...] = (
    (rf"\b(?!(?:{KEYWORDS})_async\b)(\w+)_async\b", r"\1"),
    (r"\bAsync(?=[A-Z])",             ""),
    (r"\basync (?=def |with |for )",  ""),
    (r"\bawait ",                     ""),
    (r"\bAwaitable\[((?:[^\[\]]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])+)\]", r"\1"),
    (r"\b__a(iter|enter|exit)__\b",   r"__\1__"),
)
"""Each pattern and what it becomes, applied in order.

A name such as ``is_async`` is left, since ``is`` is a keyword.
"""

AWAITED_NODES = (
    ast.AsyncFunctionDef, ast.AsyncWith, ast.AsyncFor, ast.Await,
)
"""Syntax no blocking module has."""


def write_twin(source: str, name: str) -> str:
    """Return the blocking form of one awaited module's source.

    Parameters
    ----------
    name
        The source's file name, named in the banner.

    Raises
    ------
    `ValueError`
        If the result is not valid Python, or still awaits something or
        uses `asyncio`, naming each line.
    """
    for pattern, replacement in REWRITES:
        source = re.sub(pattern, replacement, source)
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise ValueError(
            f"{name}:{exc.lineno}: the twin is not valid Python: {exc.msg}",
        ) from exc
    left = [
        f"{name}:{getattr(node, "lineno", 0)}: {found} has no blocking form"
        for node in ast.walk(tree) if (found := awaited_part(node))
    ]
    if left:
        raise ValueError("\n".join(left))
    return BANNER.format(source=name) + source


def awaited_part(node: ast.AST) -> str | None:
    """Return what one node uses that only awaited code has, or `None`."""
    match node:
        case ast.Attribute(value=ast.Name(id="asyncio"), attr=attr):
            return f"asyncio.{attr}"
        case ast.ImportFrom(module="asyncio"):
            return "asyncio"
        case ast.Attribute(attr="aclose"):
            return "aclose"
        case ast.Subscript(value=ast.Name(id="Awaitable")):
            return "Awaitable"
    return "async or await" if isinstance(node, AWAITED_NODES) else None


def main(argv: list[str] | None = None) -> int:
    """Write or check one twin, returning the exit code."""
    parser = argparse.ArgumentParser(prog="python -m endpoint.twin")
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--check", action="store_true")
    chosen = parser.parse_args(argv)

    if chosen.source.resolve() == chosen.target.resolve():
        parser.error("source and target are the same file")

    try:
        expected = write_twin(
            chosen.source.read_text(encoding="utf-8"),
            chosen.source.name,
        )
    except ValueError as exc:
        print(exc)
        return 1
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
