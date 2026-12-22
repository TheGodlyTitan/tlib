#!/usr/bin/env python3
"""
check_naming.py — lint a package against this project's naming conventions.

Two conventions, two code prefixes:
    VIS — visibility: what is public, where code lives, when a name takes a
          leading underscore (references/visibility.md).
    CAS — class attribute case: lowercase per-object state vs UPPERCASE
          class-level values (references/class-attributes.md).

Static only: files are parsed with `ast`, never imported. Stdlib only.

Usage:
    python check_naming.py PACKAGE_DIR [--strict] [--format text|json]
                           [--select VIS003,CAS002] [--ignore VIS007]
                           [--include-tests] [--allow-attr NAME ...]

Exit codes: 0 clean (or warnings only), 1 errors (or warnings with --strict),
2 usage/parse problem.

Suppress one line:  `# naming: ignore`  or  `# naming: ignore[VIS013]`
See references/checks.md for what each code means and its known blind spots.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pkgindex import (  # noqa: E402
    ClassInfo,
    Module,
    PackageIndex,
    annotation_names,
    assigned_names,
    has_lu,
    is_const_case,
    is_dunder,
    is_mangled,
    is_sunder,
    top_level_statements,
)

__all__ = ["CHECKS", "Finding", "run_checks", "main"]

CHECKS: dict[str, tuple[str, str]] = {
    "VIS001": ("error",   "Package or module name has a leading underscore (Rule 2)"),
    "VIS002": ("warning", "Directory or module named for visibility, not domain (Rule 2)"),
    "VIS003": ("error",   "Class name has a leading underscore (Rule 3)"),
    "VIS004": ("error",   "Module-level function has a leading underscore (Rule 2)"),
    "VIS005": ("error",   "Module-level constant/variable has a leading underscore (Rule 8)"),
    "VIS006": ("error",   "Double-underscore name mangling (Rule 6)"),
    "VIS007": ("warning", "Module has no __all__ (Rule 2)"),
    "VIS008": ("error",   "__all__ lists a leading-underscore name"),
    "VIS009": ("error",   "__all__ lists a name the module doesn't define or import (Rule 1)"),
    "VIS010": ("warning", "Top-level package imports a package name but doesn't export it (Rule 1)"),
    "VIS011": ("warning", "Public signature/field uses a package type that isn't exported (Rule 1)"),
    "VIS012": ("warning", "Public method raises a package exception that isn't exported (Rule 1)"),
    "VIS013": ("warning", "Private member reached from outside its class (Rule 5)"),
    "VIS014": ("warning", "Subclass overrides a private method that isn't a documented hook (Rule 4)"),
    "VIS015": ("warning", "Overridden class constant has a leading underscore (Rule 8)"),
    "CAS001": ("error",   "Per-object attribute is UPPERCASE (Case rule 1)"),
    "CAS002": ("error",   "Shared (ClassVar/Final) attribute is lowercase (Case rule 2)"),
    "CAS003": ("warning", "UPPERCASE class attribute is not marked ClassVar or Final (Case rule 2)"),
    "CAS004": ("warning", "Final class attribute is overridden by a subclass (Case rule 4)"),
    "CAS005": ("warning", "Bare class-level declaration no leaf subclass sets (Case rule 5)"),
    "CAS006": ("error",   "Class attribute shadows the name of its own type (Case rule 6)"),
}

VISIBILITY_DIR_NAMES = frozenset({"internal", "internals", "backend", "core", "private", "impl"})

# Enum members are UPPERCASE by design and must not be ClassVar, so the case
# checks skip enum classes entirely.
ENUM_BASES = frozenset({"Enum", "StrEnum", "IntEnum", "IntFlag", "Flag", "ReprEnum", "EnumMeta", "EnumType"})

DEFAULT_ALLOWED_ATTRS = frozenset({
    # namedtuple's public API is underscored by design
    "_replace", "_asdict", "_fields", "_make", "_field_defaults",
    # stdlib escape hatches
    "_getframe", "_exit", "_current_frames",
})

HOOK_DOC = re.compile(r"\b(override|overridden|overriding|hook)\b", re.IGNORECASE)
SUPPRESS = re.compile(r"#\s*naming:\s*ignore(?:\[([A-Z0-9,\s]+)\])?")


@dataclass
class Finding:
    path: str
    line: int
    col: int
    code: str
    severity: str
    message: str


class Collector:
    def __init__(self, index: PackageIndex) -> None:
        self.index = index
        self.findings: list[Finding] = []
        self._seen: set[tuple] = set()

    def add(self, mod: Module, node: ast.AST | None, code: str, message: str) -> None:
        line = getattr(node, "lineno", 1) if node is not None else 1
        col = getattr(node, "col_offset", 0) if node is not None else 0
        key = (str(mod.rel), line, code, message)
        if key in self._seen:
            return
        self._seen.add(key)
        if 0 < line <= len(mod.lines):
            match = SUPPRESS.search(mod.lines[line - 1])
            if match and (not match.group(1) or code in {c.strip() for c in match.group(1).split(",")}):
                return
        self.findings.append(Finding(str(mod.rel), line, col + 1, code, CHECKS[code][0], message))


# --- checks ------------------------------------------------------------------

def check_paths(c: Collector) -> None:
    """VIS001, VIS002 — package/module names."""
    reported: set[Path] = set()
    for mod in c.index.modules.values():
        inside = mod.rel.parts  # starts with the package name
        for depth, part in enumerate(inside):
            stem = part[:-3] if part.endswith(".py") else part
            if stem in ("__init__", "__main__"):
                continue
            where = Path(*inside[: depth + 1])
            if where in reported:
                continue
            kind = "Module" if part.endswith(".py") else "Package"
            if has_lu(stem):
                reported.add(where)
                c.add(mod, None, "VIS001",
                      f"{kind} `{where}` has a leading underscore. Name it for its domain with no "
                      f"underscore; whether its contents are public is decided by {c.index.name}.__all__.")
            elif stem.lower() in VISIBILITY_DIR_NAMES:
                reported.add(where)
                c.add(mod, None, "VIS002",
                      f"{kind} `{where}` is named for who may use it, not what it does. Move its "
                      f"contents into modules named for their domain (transport/, parsing.py, ...).")


def check_module_names(c: Collector, mod: Module) -> None:
    """VIS003, VIS004, VIS005, VIS006 — names defined in a module."""
    for node in ast.walk(mod.tree):
        if isinstance(node, ast.ClassDef) and has_lu(node.name):
            c.add(mod, node, "VIS003",
                  f"Class `{node.name}`: classes never take an LU. Rename to `{node.name.lstrip('_')}`; "
                  f"keep it out of {c.index.name}.__all__ if it's backend.")

    for stmt in top_level_statements(mod.tree.body):
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and has_lu(stmt.name):
            c.add(mod, stmt, "VIS004",
                  f"Function `{stmt.name}`: module-level functions never take an LU. Rename to "
                  f"`{stmt.name.lstrip('_')}` and leave it out of {c.index.name}.__all__.")
        targets: list[ast.AST] = []
        if isinstance(stmt, ast.Assign):
            targets = stmt.targets
        elif isinstance(stmt, ast.AnnAssign):
            targets = [stmt.target]
        for target in targets:
            for name in assigned_names(target):
                if has_lu(name.id):
                    c.add(mod, name, "VIS005",
                          f"Module-level name `{name.id}`: module constants never take an LU. "
                          f"Rename to `{name.id.lstrip('_')}` and decide on purpose whether "
                          f"{c.index.name}.__all__ exports it.")

    for node in ast.walk(mod.tree):
        if isinstance(node, ast.ClassDef):
            for stmt in node.body:
                if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and is_mangled(stmt.name):
                    c.add(mod, stmt, "VIS006",
                          f"Method `{node.name}.{stmt.name}` is name-mangled. Use a single LU: "
                          f"`{stmt.name[1:]}`.")
                elif isinstance(stmt, (ast.Assign, ast.AnnAssign)):
                    for target in (stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]):
                        for name in assigned_names(target):
                            if is_mangled(name.id):
                                c.add(mod, name, "VIS006",
                                      f"Class attribute `{node.name}.{name.id}` is name-mangled. "
                                      f"Use `{name.id[1:]}` (or no LU if subclasses override it).")
        elif isinstance(node, ast.Attribute) and is_mangled(node.attr):
            c.add(mod, node, "VIS006",
                  f"`{node.attr}` is name-mangled (stored as `_Class{node.attr}`). Use a single LU: "
                  f"`{node.attr[1:]}`.")


def check_all(c: Collector, mod: Module) -> None:
    """VIS007, VIS008, VIS009, VIS010 — __all__ declarations."""
    is_top = mod.dotted == c.index.name
    found = c.index.read_all(mod)
    bindings = c.index.bindings(mod)

    if found is None:
        if mod.rel.name == "__main__.py":
            return
        defines_public = any(
            b.kind in ("class", "function", "assign", "import") and not name.startswith("_")
            for name, b in bindings.items()
        )
        if is_top or defines_public:
            msg = (f"`{mod.rel}` has no __all__. "
                   + (f"The public surface IS {c.index.name}.__all__; without it nothing is public."
                      if is_top else
                      "Every module lists what it exports to the rest of the package."))
            c.add(mod, None, "VIS007", msg)
        return

    names, anchor = found
    for name in names:
        if has_lu(name):
            c.add(mod, anchor, "VIS008",
                  f"__all__ in `{mod.rel}` lists `{name}`. Exported names never take an LU.")
        if name not in bindings and f"{mod.dotted}.{name}" not in c.index.modules:
            close = [b for b in bindings if b.lower().rstrip("s") == name.lower().rstrip("s")
                     or b.replace("Exception", "Error") == name or b.replace("Error", "Exception") == name]
            hint = f" Did you mean `{close[0]}`?" if close else ""
            c.add(mod, anchor, "VIS009",
                  f"__all__ in `{mod.rel}` lists `{name}`, but the module never defines or imports it "
                  f"(`from {mod.dotted} import *` would fail).{hint}")

    if is_top:
        exported = set(names)
        for bound, b in bindings.items():
            if b.kind != "import" or bound in exported or bound.startswith("_"):
                continue
            if not (b.source_module or "").startswith(c.index.name):
                continue
            if f"{b.source_module}.{b.source_name}" in c.index.modules:
                continue  # `from mypkg import transport` — a submodule, not a name
            c.add(mod, b.node, "VIS010",
                  f"`{bound}` is imported into {c.index.name}/__init__.py but not listed in __all__. "
                  f"Export it, or drop the import if it isn't meant to be public.")


def check_surface_leaks(c: Collector) -> None:
    """VIS011, VIS012 — types an EU receives/passes/catches must be exported."""
    index = c.index
    pkg_classes = set(index.classes_by_name)
    _, exported_names = index.exported_objects()
    unexported = pkg_classes - exported_names
    if not unexported:
        return

    def where(name: str) -> str:
        return ", ".join(sorted({str(ci.module.rel) for ci in index.classes_by_name[name]}))

    def check_function(mod: Module, fn: ast.FunctionDef | ast.AsyncFunctionDef, label: str) -> None:
        args = fn.args
        all_args = args.posonlyargs + args.args + args.kwonlyargs
        all_args += [a for a in (args.vararg, args.kwarg) if a]
        for arg in all_args:
            for name, node in annotation_names(arg.annotation):
                if name in unexported:
                    c.add(mod, node, "VIS011",
                          f"`{label}` takes `{name}` (parameter `{arg.arg}`), but `{name}` "
                          f"({where(name)}) isn't in {index.name}.__all__. Anything an EU passes in "
                          f"must be exported.")
        for name, node in annotation_names(fn.returns):
            if name in unexported:
                c.add(mod, node, "VIS011",
                      f"`{label}` returns `{name}`, but `{name}` ({where(name)}) isn't in "
                      f"{index.name}.__all__. Anything an EU receives must be exported.")
        for sub in ast.walk(fn):
            if isinstance(sub, ast.Raise) and sub.exc is not None:
                exc = sub.exc.func if isinstance(sub.exc, ast.Call) else sub.exc
                name = exc.id if isinstance(exc, ast.Name) else exc.attr if isinstance(exc, ast.Attribute) else None
                if name in unexported:
                    c.add(mod, sub, "VIS012",
                          f"`{label}` raises `{name}` ({where(name)}), which isn't in "
                          f"{index.name}.__all__. EUs can't catch what they can't import.")

    for _, mod, binding in index.surface():
        if not binding or binding.node is None or mod is None:
            continue
        node = binding.node
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            check_function(mod, node, node.name)
        elif isinstance(node, ast.ClassDef):
            for stmt in node.body:
                if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if has_lu(stmt.name) or is_mangled(stmt.name):
                        continue
                    check_function(mod, stmt, f"{node.name}.{stmt.name}")
                elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) \
                        and not has_lu(stmt.target.id):
                    for name, sub in annotation_names(stmt.annotation):
                        if name in unexported:
                            c.add(mod, sub, "VIS011",
                                  f"Field `{node.name}.{stmt.target.id}` is typed `{name}` "
                                  f"({where(name)}), which isn't in {index.name}.__all__. "
                                  f"EUs receive it, so export it.")


class PrivateAccessVisitor(ast.NodeVisitor):
    """VIS013 — `obj._member` where obj isn't self/cls/super() of the owning class."""

    def __init__(self, c: Collector, mod: Module, allowed: set[str]) -> None:
        self.c, self.mod, self.allowed = c, mod, allowed
        self.stack: list[ClassInfo] = []

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        info = self.c.index.class_by_node.get(id(node))
        if info:
            self.stack.append(info)
        self.generic_visit(node)
        if info:
            self.stack.pop()

    def visit_Attribute(self, node: ast.Attribute) -> None:
        attr = node.attr
        if has_lu(attr) and not is_mangled(attr) and attr not in self.allowed and not self._ok(node, attr):
            owners = sorted({ci.name for ci in self.c.index.classes if attr in ci.members})
            owned = f" (defined on {', '.join(owners)})" if owners else ""
            inside = f"`{self.stack[-1].name}`" if self.stack else "module-level code"
            receiver = ast.unparse(node.value)
            self.c.add(self.mod, node, "VIS013",
                       f"{inside} reaches into `{receiver}.{attr}`{owned}. Private members are for their "
                       f"own class. If another class needs this, extract it to a backend function or "
                       f"module constant (Rule 5) — don't drop the LU to make it a public method.")
        self.generic_visit(node)

    def _ok(self, node: ast.Attribute, attr: str) -> bool:
        recv = node.value
        if isinstance(recv, ast.Name) and recv.id in ("self", "cls", "mcs", "metacls"):
            return True
        if isinstance(recv, ast.Call) and isinstance(recv.func, ast.Name) and recv.func.id in ("super", "type"):
            return True
        # `other._x` inside a class that owns `_x` (e.g. __eq__ comparing two instances)
        for info in self.stack:
            if attr in self.c.index.all_members(info):
                if isinstance(recv, ast.Name) and recv.id in {info.name} | {
                    a.name for a in self.c.index.ancestors(info)
                }:
                    return True
                if not isinstance(recv, ast.Name) or recv.id[:1].islower():
                    return True
        return False


def check_overrides(c: Collector) -> None:
    """VIS014, VIS015 — what subclasses override."""
    index = c.index
    for info in index.classes:
        ancestors = index.ancestors(info)
        if not ancestors:
            continue
        for name, method in info.methods.items():
            if not has_lu(name):
                continue
            for anc in ancestors:
                if name in anc.methods:
                    doc = ast.get_docstring(anc.methods[name]) or ""
                    if not HOOK_DOC.search(doc):
                        c.add(info.module, method, "VIS014",
                              f"`{info.name}.{name}` overrides `{anc.name}.{name}`, which is "
                              f"class-private, not a subclass hook. Either make it a hook (say so in "
                              f"`{anc.name}.{name}`'s docstring, e.g. \"Override to ...\") or don't "
                              f"override it.")
                    break
        for name, node in info.class_attrs.items():
            # A bare `_x: T` narrows an inherited attribute's type and
            # assigns nothing, so it overrides no constant.
            if not has_lu(name) or name in info.declared_only:
                continue
            for anc in ancestors:
                if name in anc.class_attrs:
                    c.add(info.module, node, "VIS015",
                          f"`{info.name}.{name}` overrides `{anc.name}.{name}`. Class constants that "
                          f"subclasses override take no LU: rename to `{name.lstrip('_')}` in both.")
                    break


def check_attribute_case(c: Collector) -> None:
    """CAS001-CAS006 — lowercase per-object state, UPPERCASE class-level values."""
    index = c.index

    def is_enum(info: ClassInfo) -> bool:
        bases = list(info.bases)
        for anc in index.ancestors(info):
            bases += anc.bases
        return any(b in ENUM_BASES or b.endswith("Enum") for b in bases)

    def shared_markers(ann: ast.expr | None) -> set[str]:
        names = {name for name, _ in annotation_names(ann)}
        return names & {"ClassVar", "Final"}

    for info in index.classes:
        if is_enum(info):
            continue
        # CAS001 — `self.NAME = ...`: two objects can differ, so it is per-object.
        for method in info.methods.values():
            for sub in ast.walk(method):
                if (
                    isinstance(sub, ast.Attribute)
                    and isinstance(sub.ctx, ast.Store)
                    and isinstance(sub.value, ast.Name)
                    and sub.value.id == "self"
                    and is_const_case(sub.attr)
                    and not is_dunder(sub.attr)
                    and not is_sunder(sub.attr)
                ):
                    lu = "_" * (len(sub.attr) - len(sub.attr.lstrip("_")))
                    c.add(info.module, sub, "CAS001",
                          f"`{info.name}.{sub.attr}` is set per object in `{method.name}`, so it is "
                          f"instance state: spell it `{lu}{sub.attr.lstrip('_').lower()}`. UPPERCASE is "
                          f"for values every object of the class shares.")

        for name, node in info.class_attrs.items():
            if is_dunder(name) or is_sunder(name):
                continue
            ann = info.class_attr_annotations.get(name)
            markers = shared_markers(ann)
            stem = name.lstrip("_")
            lu = "_" * (len(name) - len(stem))

            if markers and not is_const_case(name):
                c.add(info.module, node, "CAS002",
                      f"`{info.name}.{name}` is annotated `{'/'.join(sorted(markers))}`, so every object "
                      f"of the class shares it: spell it `{lu}{stem.upper()}`. "
                      + ("The uppercased name would collide with its own type — pick a name for the role "
                         "instead, e.g. `GAME: ClassVar[TCG]` (Case rule 6)."
                         if stem.upper() in {n for n, _ in annotation_names(ann)} else
                         "Drop the annotation instead if the value really differs per object."))
            elif is_const_case(name) and not markers and not any(
                shared_markers(a.class_attr_annotations.get(name)) for a in index.ancestors(info)
            ):  # a subclass override inherits the base's ClassVar (Case rule 3)
                c.add(info.module, node, "CAS003",
                      f"`{info.name}.{name}` is UPPERCASE but isn't marked `ClassVar` or `Final`. "
                      f"Annotate it `ClassVar[T]` (`Final` if nothing overrides it) — on a Pydantic model "
                      f"or dataclass an unmarked UPPERCASE name becomes a validated, serialized field.")

            # CAS006 — `TCG: ClassVar[TCG]` makes TCG mean the attribute inside the class body.
            # A lowercase field may share its type's spelling (`date: date`); UPPERCASE may not.
            if is_const_case(name) and name in {n for n, _ in annotation_names(ann)}:
                c.add(info.module, node, "CAS006",
                      f"`{info.name}.{name}` has the same name as the type it holds, so `{name}` no "
                      f"longer resolves to that type inside the class body. Name it for its role "
                      f"instead (e.g. `GAME: ClassVar[TCG]`).")

            if "Final" in markers:
                for sub in index.descendants(info):
                    if name in sub.class_attrs:
                        c.add(sub.module, sub.class_attrs[name], "CAS004",
                              f"`{sub.name}.{name}` overrides `{info.name}.{name}`, which is `Final`. "
                              f"`Final` is for values nothing overrides — use `ClassVar[T]` on "
                              f"`{info.name}` for anything subclasses set.")

            # CAS005 — a bare declaration binds nothing: every leaf subclass must supply a value.
            if name not in info.declared_only or not markers:
                continue
            for sub in index.descendants(info):
                if index.descendants(sub):
                    continue  # an intermediate base may legitimately pass it along
                chain = [sub] + [a for a in index.ancestors(sub) if a is not info]
                if any((name in ci.class_attrs and name not in ci.declared_only)
                       or name in ci.instance_attrs for ci in chain):
                    continue
                c.add(sub.module, sub.node, "CAS005",
                      f"`{sub.name}` never sets `{name}`, which `{info.name}` declares with no value "
                      f"(`{name}: {ast.unparse(ann)}`). A bare declaration creates no attribute, so "
                      f"reading `{sub.name}.{name}` raises AttributeError.")


# --- driver ------------------------------------------------------------------

def run_checks(index: PackageIndex, allowed_attrs: set[str]) -> list[Finding]:
    c = Collector(index)
    check_paths(c)
    for mod in index.modules.values():
        check_module_names(c, mod)
        check_all(c, mod)
        if not mod.is_test:  # Rule 7: tests may access anything
            PrivateAccessVisitor(c, mod, allowed_attrs).visit(mod.tree)
    check_surface_leaks(c)
    check_overrides(c)
    check_attribute_case(c)
    return sorted(c.findings, key=lambda f: (f.path, f.line, f.col, f.code))


def parse_codes(raw: str | None) -> set[str] | None:
    if not raw:
        return None
    codes = {code.strip().upper() for code in raw.split(",") if code.strip()}
    unknown = codes - set(CHECKS)
    if unknown:
        raise SystemExit(f"error: unknown check code(s): {', '.join(sorted(unknown))}")
    return codes


# A console that is not UTF-8 (Windows cp1252) would otherwise raise on the
# arrows and bullets below.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", type=Path, nargs="?",
                        help="package directory (the one with the top-level __init__.py)")
    parser.add_argument("--select", help="only run these codes, comma-separated")
    parser.add_argument("--ignore", help="skip these codes, comma-separated")
    parser.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    parser.add_argument("--include-tests", action="store_true",
                        help="also scan test files inside the package (VIS013 still skips them)")
    parser.add_argument("--allow-attr", action="append", default=[], metavar="NAME",
                        help="underscored attribute that VIS013 should ignore (repeatable)")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--list-checks", action="store_true", help="print the check codes and exit")
    args = parser.parse_args(argv)

    if args.list_checks:
        for code, (severity, text) in CHECKS.items():
            print(f"{code}  {severity:<7}  {text}")
        return 0

    if args.package is None:
        parser.error("the following arguments are required: package")
    index = PackageIndex(args.package, include_tests=args.include_tests)
    findings = run_checks(index, set(DEFAULT_ALLOWED_ATTRS) | set(args.allow_attr))

    select, ignore = parse_codes(args.select), parse_codes(args.ignore) or set()
    findings = [f for f in findings if (select is None or f.code in select) and f.code not in ignore]
    errors = sum(f.severity == "error" for f in findings)
    warnings = len(findings) - errors

    if args.format == "json":
        print(json.dumps({
            "package": index.name,
            "errors": errors,
            "warnings": warnings,
            "parse_errors": [f"{p}: {e.msg} (line {e.lineno})" for p, e in index.parse_errors],
            "findings": [asdict(f) for f in findings],
        }, indent=2))
    else:
        for path, exc in index.parse_errors:
            print(f"{path}:{exc.lineno}: could not parse: {exc.msg}", file=sys.stderr)
        for f in findings:
            print(f"{f.path}:{f.line}:{f.col}: {f.code} [{f.severity}] {f.message}")
        scanned = len(index.modules)
        print(f"\n{index.name}: {scanned} module(s) scanned — {errors} error(s), {warnings} warning(s).")

    if index.parse_errors:
        return 2
    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())