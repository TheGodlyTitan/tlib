#!/usr/bin/env python3
"""Compare two Python trees for AST equality, ignoring docstrings.

Usage: python -I astcheck.py BASE NEW [FILE ...]

FILE paths are relative to NEW. Exits 0 when every compared file matches,
1 on any difference, 2 on bad arguments.
"""

import ast
import pathlib
import sys

SKIP_DIRS = {"__pycache__", ".git", ".venv", "venv", ".tox", "build",
             "dist", "node_modules", ".mypy_cache", ".pytest_cache"}
"""Directory names never descended into."""

BODY_FIELDS = ("body", "orelse", "finalbody")


def _is_bare_string(stmt: ast.stmt) -> bool:
    return (isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Constant)
            and isinstance(stmt.value.value, str))


def strip(tree: ast.AST) -> ast.AST:
    """Remove every bare string-literal statement from `tree`, in place.

    Covers docstrings and attribute docstrings alike. A block left empty
    gets a `pass`, so a body holding only a docstring still parses the
    same way on both sides.
    """
    for node in ast.walk(tree):
        for field in BODY_FIELDS:
            block = getattr(node, field, None)
            if not isinstance(block, list) or not block:
                continue
            if not isinstance(block[0], ast.stmt):
                continue
            kept = [s for s in block if not _is_bare_string(s)]
            # An empty orelse/finalbody is legal; an empty body is not.
            if not kept and field == "body":
                kept = [ast.Pass()]
            setattr(node, field, kept)
    return tree


def dump(path: pathlib.Path) -> str:
    """Return the docstring-free AST dump of the file at `path`."""
    source = path.read_text(encoding="utf-8")
    return ast.dump(strip(ast.parse(source, filename=str(path))))


def python_files(root: pathlib.Path) -> list[pathlib.Path]:
    """Return every `.py` file under `root`, outside `SKIP_DIRS`, sorted."""
    return sorted(p for p in root.rglob("*.py")
                  if not SKIP_DIRS.intersection(p.relative_to(root).parts))


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    base, new = pathlib.Path(argv[0]), pathlib.Path(argv[1])
    for root in (base, new):
        if not root.is_dir():
            print(f"not a directory: {root}", file=sys.stderr)
            return 2

    targets = argv[2:]
    problems: list[str] = []
    if targets:
        files = []
        for t in targets:
            f = new / t
            if f.is_file():
                files.append(f)
            else:
                problems.append(f"MISSING {t}")
    else:
        files = python_files(new)

    for f in files:
        rel = f.relative_to(new)
        b = base / rel
        if not b.exists():
            problems.append(f"NEW FILE {rel}")
            continue
        try:
            if dump(b) != dump(f):
                problems.append(f"AST DIFF {rel}")
        except SyntaxError as e:
            problems.append(f"SYNTAX {rel}: {e}")

    # Deletions only make sense for a whole-tree comparison.
    if not targets:
        new_rels = {p.relative_to(new) for p in files}
        for p in python_files(base):
            if p.relative_to(base) not in new_rels:
                problems.append(f"DELETED {p.relative_to(base)}")

    if problems:
        print("\n".join(problems))
        return 1
    print(f"AST OK ({len(files)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))