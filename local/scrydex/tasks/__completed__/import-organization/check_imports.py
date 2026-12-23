#!/usr/bin/env python3
"""Check a Python package against the sideways/down import convention.

Project agnostic: the root package, isolated packages and shared package are
passed as arguments, so the same script works for any codebase that follows
the convention.

Rules
-----
IMP001  Relative import goes up (``from ..x import Y``).
IMP002  Relative import goes more than one level down (``from .sub.mod import Y``).
IMP003  Absolute import reaches past a package's ``__init__`` (``from root.pkg.mod import Y``).
IMP004  Internal import of the top-level package (``from root import Y``).
IMP005  Isolated package imports from another isolated package.
IMP006  Absolute import of the file's own package (should be relative).

Usage
-----
    python check_imports.py PATH --root scrydex --isolated pokemon lorcana mtg

PATH is the directory that *contains* the root package (usually the repo or
``src/`` directory). Exits 0 when clean, 1 when violations are found.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class Violation:
    path: str
    line: int
    code: str
    message: str
    found: str
    suggest: str | None = None


def module_parts(file: Path, base: Path) -> list[str]:
    """Dotted module path of ``file`` relative to ``base``, as parts."""
    rel = file.relative_to(base).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return parts


def package_parts(file: Path, base: Path) -> list[str]:
    """Dotted path of the package that ``file`` lives in."""
    parts = module_parts(file, base)
    return parts if file.name == "__init__.py" else parts[:-1]


def is_package(base: Path, parts: list[str]) -> bool:
    return (base.joinpath(*parts) / "__init__.py").is_file()


def names_of(node: ast.ImportFrom) -> str:
    return ", ".join(a.name + (f" as {a.asname}" if a.asname else "") for a in node.names)


def check_file(file: Path, base: Path, root: str, isolated: set[str]) -> list[Violation]:
    out: list[Violation] = []
    src = file.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(file))
    pkg = package_parts(file, base)
    is_root_init = file == base / root / "__init__.py"
    own_isolated = pkg[1] if len(pkg) > 1 and pkg[1] in isolated else None
    rel_path = str(file.relative_to(base))

    def add(node: ast.AST, code: str, msg: str, suggest: str | None = None) -> None:
        found = ast.get_source_segment(src, node) or ""
        out.append(Violation(rel_path, node.lineno, code, msg, found.strip(), suggest))

    def check_absolute(node: ast.AST, target: list[str], names: str | None) -> None:
        if not target or target[0] != root:
            return  # stdlib / third-party: not covered
        if len(target) == 1:
            if not is_root_init:
                add(node, "IMP004", f"internal code must not import from top-level '{root}'")
            return
        if own_isolated and target[1] in isolated and target[1] != own_isolated:
            add(node, "IMP005", f"isolated package '{own_isolated}' imports from '{target[1]}'; move shared code to the shared package")
            return
        if pkg and target[: len(pkg)] == pkg and len(target) > len(pkg):
            rest = target[len(pkg):]
            sug = f"from .{rest[0]} import {names}" if names else None
            add(node, "IMP006", "absolute import of own package; use a relative import", sug)
            return
        if len(target) >= 3 and is_package(base, target[:2]):
            sug = f"from {'.'.join(target[:2])} import {names}" if names else None
            add(node, "IMP003", f"import from package '{'.'.join(target[:2])}', not a module inside it", sug)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                check_absolute(node, alias.name.split("."), None)
        elif isinstance(node, ast.ImportFrom):
            names = names_of(node)
            mod = node.module.split(".") if node.module else []
            if node.level >= 2:
                up = node.level - 1
                if up > len(pkg):
                    add(node, "IMP001", "relative import climbs above the root package")
                    continue
                resolved = pkg[: len(pkg) - up] + mod
                sug = f"from {'.'.join(resolved)} import {names}" if resolved else None
                add(node, "IMP001", "relative import goes up; use an absolute import", sug)
                # Also run the absolute checks on where it resolves to.
                if resolved and resolved[0] == root:
                    check_absolute(node, resolved, names)
            elif node.level == 1:
                if len(mod) >= 2 and is_package(base, pkg + mod[:1]):
                    add(node, "IMP002", f"go one level down only; import from '.{mod[0]}'", f"from .{mod[0]} import {names}")
            else:
                check_absolute(node, mod, names)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", type=Path, help="directory containing the root package")
    ap.add_argument("--root", required=True, help="root package name, e.g. scrydex")
    ap.add_argument("--isolated", nargs="*", default=[], help="sub-packages that must not import each other")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    args = ap.parse_args(argv)

    base = args.path.resolve()
    root_dir = base / args.root
    if not (root_dir / "__init__.py").is_file():
        ap.error(f"{root_dir} is not a package")

    violations: list[Violation] = []
    for file in sorted(root_dir.rglob("*.py")):
        violations += check_file(file, base, args.root, set(args.isolated))

    if args.json:
        print(json.dumps([asdict(v) for v in violations], indent=2))
    else:
        for v in violations:
            print(f"{v.path}:{v.line}: {v.code} {v.message}")
            print(f"    found:   {v.found}")
            if v.suggest:
                print(f"    suggest: {v.suggest}")
        print(f"\n{len(violations)} violation(s)", file=sys.stderr)
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())