#!/usr/bin/env python3
"""List every docstring and comment block in a file, with line ranges.

Usage: python -I ranges.py FILE [--text]

Each block prints as a header ``rep.py`` accepts directly:

    @@ <start> <end>   # <KIND> <owner>

KIND is one of:

- ``DOC``     docstring of a module, class or function
- ``ATTR``    any other bare string statement (attribute docstrings)
- ``CMT``     a run of full-line comments at the same indentation
- ``INLINE``  a comment or docstring sharing its line with code;
              replacing the range replaces that code too, so ``rep.py``
              refuses it without ``--allow-inline``
"""

import argparse
import ast
import io
import pathlib
import sys
import tokenize

STMT_LISTS = ("body", "orelse", "finalbody")
OWNER_TYPES = (ast.Module, ast.ClassDef, ast.FunctionDef,
               ast.AsyncFunctionDef)


def _is_bare_string(stmt: ast.AST) -> bool:
    return (isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Constant)
            and isinstance(stmt.value.value, str))


def _owner(node: ast.AST) -> str:
    if isinstance(node, ast.Module):
        return "module"
    kind = "class" if isinstance(node, ast.ClassDef) else "def"
    return f"{kind} {node.name}"


def string_blocks(tree: ast.Module, lines: list[str]):
    """Yield ``(start, end, kind, label)`` for every bare string statement."""
    for node in ast.walk(tree):
        for field in STMT_LISTS:
            block = getattr(node, field, None)
            if not isinstance(block, list):
                continue
            for i, stmt in enumerate(block):
                if not _is_bare_string(stmt):
                    continue
                is_doc = (field == "body" and i == 0
                          and isinstance(node, OWNER_TYPES))
                kind = "DOC" if is_doc else "ATTR"
                label = _owner(node) if is_doc else ""
                before = lines[stmt.lineno - 1][:stmt.col_offset]
                after = lines[stmt.end_lineno - 1][stmt.end_col_offset:]
                if before.strip() or after.split("#", 1)[0].strip():
                    label = f"{kind} {label}".strip()
                    kind = "INLINE"
                yield stmt.lineno, stmt.end_lineno, kind, label


def comment_blocks(source: str, lines: list[str]):
    """Yield ``(start, end, kind, label)`` for every comment block."""
    run = None  # (start, end, column)
    tokens = tokenize.generate_tokens(io.StringIO(source).readline)
    for tok in tokens:
        if tok.type != tokenize.COMMENT:
            continue
        row, col = tok.start
        if lines[row - 1][:col].strip():
            if run:
                yield run[0], run[1], "CMT", ""
                run = None
            yield row, row, "INLINE", "comment"
            continue
        if run and row == run[1] + 1 and col == run[2]:
            run = (run[0], row, col)
        else:
            if run:
                yield run[0], run[1], "CMT", ""
            run = (row, row, col)
    if run:
        yield run[0], run[1], "CMT", ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", type=pathlib.Path)
    parser.add_argument("--text", action="store_true",
                        help="print each block's lines under its header")
    args = parser.parse_args()

    source = args.file.read_text(encoding="utf-8")
    lines = source.splitlines()
    try:
        tree = ast.parse(source, filename=str(args.file))
    except SyntaxError as e:
        print(f"cannot parse {args.file}: {e}", file=sys.stderr)
        return 1

    items = sorted(set(string_blocks(tree, lines))
                   | set(comment_blocks(source, lines)))
    for start, end, kind, label in items:
        print(f"@@ {start} {end}   # {kind} {label}".rstrip())
        if args.text:
            for i in range(start, end + 1):
                print(f"   {i}| {lines[i - 1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())