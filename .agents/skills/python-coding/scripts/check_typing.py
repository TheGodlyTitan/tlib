#!/usr/bin/env python3
"""
Check the mechanical half of references/typing.md: union and generic
spelling, return annotations, alias form, and generic-parameter
declaration. Everything the rule needs is in the syntax tree, so nothing
here imports the package it checks.

Run from the repository root:

    python scripts/check_typing.py                 # src, tests, examples
    python scripts/check_typing.py --strict src
    python scripts/check_typing.py --format json src/pkg

Exit 0 means clean or warnings only, 1 means an error (or any finding
with --strict), and 2 means a path does not exist or a file does not
parse. Suppress one rule on one line with `# typing: ignore[rule]`.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from collections import Counter
from pathlib import Path

SECTIONS = {
    "optional":       "Nullability and unions",
    "union":          "Nullability and unions",
    "typing-generic": "Builtin generics",
    "no-return":      "Return types",
    "alias-form":     "Aliases",
    "quoted-alias":   "Alias bodies",
    "module-typevar": "Generics",
}

WARNINGS = frozenset({"no-return"})
"""Advisory rules. Everything else is an error."""

DEPRECATED_GENERICS = {
    "List":      "list",
    "Dict":      "dict",
    "Tuple":     "tuple",
    "Set":       "set",
    "FrozenSet": "frozenset",
    "Type":      "type",
    "Deque":     "collections.deque",
    "DefaultDict": "collections.defaultdict",
}

SUPPRESS_RE = re.compile(r"#\s*typing:\s*ignore\[([\w,\s-]+)\]")
IDENTIFIER_RE = re.compile(r"^[A-Za-z_][\w.]*(?:\[.+\])?$")
DEFAULT_PATHS = ("src", "tests", "examples")


class Finding:
    """One reported line, with the rule it broke."""

    __slots__ = ("detail", "line", "path", "rule")

    def __init__(self, path: Path, line: int, rule: str, detail: str) -> None:
        self.path   = path
        self.line   = line
        self.rule   = rule
        self.detail = detail

    @property
    def severity(self) -> str:
        """Either `error` or `warning`."""
        return "warning" if self.rule in WARNINGS else "error"

    def as_dict(self) -> dict[str, object]:
        """The finding as one JSON object."""
        return {
            "path":     self.path.as_posix(),
            "line":     self.line,
            "rule":     self.rule,
            "severity": self.severity,
            "detail":   self.detail,
            "section":  SECTIONS[self.rule],
        }


def suppressions(source: str) -> dict[int, set[str]]:
    """Map each line number to the rules suppressed on it."""
    found: dict[int, set[str]] = {}
    for number, line in enumerate(source.splitlines(), 1):
        match = SUPPRESS_RE.search(line)
        if match:
            found[number] = {rule.strip() for rule in match.group(1).split(",")}
    return found


def named(node: ast.expr) -> str:
    """The trailing name of a `Name` or dotted `Attribute`, else ''."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def subscript_base(node: ast.expr) -> str:
    """The name being subscripted, for `X[...]`, else ''."""
    return named(node.value) if isinstance(node, ast.Subscript) else ""


def quoted_names(node: ast.expr) -> list[str]:
    """String literals used as a forward reference inside an alias body.

    A call's arguments are metadata rather than types, and a string that
    is not shaped like a name is a value: `Annotated[str, Field(pattern=
    r"^/[^\\s?#]*$")]` quotes nothing that needs unquoting.
    """
    found: list[str] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if isinstance(current, ast.Call):
            continue
        if isinstance(current, ast.Constant):
            if isinstance(current.value, str) and IDENTIFIER_RE.match(current.value):
                found.append(current.value)
            continue
        stack.extend(ast.iter_child_nodes(current))
    return found


def check_annotations(tree: ast.AST, report) -> None:
    """Union spelling and deprecated typing generics, anywhere they appear."""
    for node in ast.walk(tree):
        if not isinstance(node, ast.Subscript):
            continue
        base = named(node.value)
        if base == "Optional":
            report(node.lineno, "optional", "write `X | None`")
        elif base == "Union":
            report(node.lineno, "union", "write `X | Y`")
        elif base in DEPRECATED_GENERICS:
            report(
                node.lineno,
                "typing-generic",
                f"write `{DEPRECATED_GENERICS[base]}[...]`",
            )


def check_returns(tree: ast.AST, report) -> None:
    """Every function carries a return annotation, `-> None` included."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns is None:
            report(node.lineno, "no-return", f"{node.name} has no return annotation")


def check_aliases(tree: ast.Module, report) -> None:
    """Alias form at module level, and quoted names inside an alias body."""
    for node in tree.body:
        if isinstance(node, ast.TypeAlias):
            for name in quoted_names(node.value):
                report(node.lineno, "quoted-alias", f"drop the quotes around {name!r}")
            continue
        if isinstance(node, ast.AnnAssign) and named(node.annotation) == "TypeAlias":
            report(node.lineno, "alias-form", "write `type X = ...`")
        elif isinstance(node, ast.Assign) and is_alias_body(node.value):
            target = named(node.targets[0]) if len(node.targets) == 1 else ""
            report(node.lineno, "alias-form", f"write `type {target} = ...`" if target else "write `type X = ...`")


def is_alias_body(value: ast.expr) -> bool:
    """True for a bare assignment whose value reads as a type expression.

    Only the unambiguous shapes count: a subscripted typing construct
    (`Mapping[str, int]`) or a `|` union of names. A plain `X = SomeClass`
    is an ordinary alias of a value and is left alone.
    """
    if isinstance(value, ast.Subscript):
        base = subscript_base(value)
        return base in DEPRECATED_GENERICS or base in {
            "Optional", "Union", "Literal", "Annotated", "Callable",
            "Mapping", "Sequence", "Iterable", "Awaitable", "AsyncGenerator",
            "Generator", "Iterator", "list", "dict", "tuple", "set", "frozenset", "type",
        }
    if isinstance(value, ast.BinOp) and isinstance(value.op, ast.BitOr):
        return all(is_type_atom(side) for side in (value.left, value.right))
    return False


def is_type_atom(node: ast.expr) -> bool:
    """True for one side of a `|` union: a name, a subscript, or `None`."""
    if isinstance(node, ast.Constant):
        return node.value is None
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return all(is_type_atom(side) for side in (node.left, node.right))
    return bool(named(node) or subscript_base(node))


def check_typevars(tree: ast.Module, report) -> None:
    """A module-level `TypeVar` call, which PEP 695 brackets replace."""
    for node in tree.body:
        if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Call):
            continue
        if named(node.value.func) in {"TypeVar", "ParamSpec", "TypeVarTuple"}:
            report(
                node.lineno,
                "module-typevar",
                f"declare it in brackets on the class or function: {named(node.value.func)}",
            )


def check_file(path: Path, found: list[Finding]) -> bool:
    """Check one file, appending findings. False if it cannot be read or parsed."""
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
    except (OSError, UnicodeDecodeError) as error:
        print(f"{path}: cannot read: {error}", file=sys.stderr)
        return False
    except SyntaxError as error:
        print(f"{path}: cannot parse: {error}", file=sys.stderr)
        return False

    ignored = suppressions(source)

    def report(line: int, rule: str, detail: str) -> None:
        if rule in ignored.get(line, ()):
            return
        found.append(Finding(path, line, rule, detail))

    check_annotations(tree, report)
    check_returns(tree, report)
    check_aliases(tree, report)
    check_typevars(tree, report)
    return True


def collect(paths: list[str]) -> tuple[list[Path], bool]:
    """Expand paths to Python files. False if one of them does not exist."""
    files: list[Path] = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            files.extend(sorted(path.rglob("*.py")))
        elif path.is_file():
            files.append(path)
        else:
            print(f"no such path: {raw}", file=sys.stderr)
            return files, False
    return files, True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check annotation form against references/typing.md.")
    parser.add_argument("paths", nargs="*", default=list(DEFAULT_PATHS), help="files or directories")
    parser.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)

    files, ok = collect(args.paths or list(DEFAULT_PATHS))
    if not ok:
        return 2

    found: list[Finding] = []
    readable = all([check_file(path, found) for path in files])
    if not readable:
        return 2

    found.sort(key=lambda f: (f.path, f.line, f.rule))
    errors = sum(1 for f in found if f.severity == "error")
    if args.format == "json":
        print(json.dumps({
            "files": len(files),
            "errors": errors,
            "warnings": len(found) - errors,
            "findings": [f.as_dict() for f in found],
        }, indent=2))
    else:
        for finding in found:
            tail = f": {finding.detail}" if finding.detail else ""
            print(f"{finding.path}:{finding.line}: {finding.severity[0].upper()} {finding.rule}{tail}")
        print(f"\n{len(files)} files, {errors} errors, {len(found) - errors} warnings")
        for rule, count in Counter(f.rule for f in found).most_common():
            print(f"  {count:5}  {rule:<15} see {SECTIONS[rule]}")
    return 1 if errors or (found and args.strict) else 0


if __name__ == "__main__":
    raise SystemExit(main())
