#!/usr/bin/env python3
"""
surface.py — show the public surface, or gather the facts to decide one name.

Static only (ast), stdlib only.

Usage:
    python surface.py PACKAGE_DIR                    # public surface + backend modules
    python surface.py PACKAGE_DIR --lookup NAME      # facts + verdict for one name
    python surface.py PACKAGE_DIR --lookup Class.member [--tests tests/]

--lookup matches the name with and without a leading underscore, so
`--lookup parse_price` also finds `_parse_price`, and `--lookup path` also
finds `PATH`. It reports whether the name is exported, where it's defined, who
uses it, and whether subclasses override it, then walks the decision flows in
SKILL.md to a suggested verdict — visibility (the underscore) for any name, and
case for a class attribute.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pkgindex import (  # noqa: E402
    ClassInfo,
    Module,
    PackageIndex,
    annotation_names,
    has_lu,
    is_const_case,
    top_level_statements,
)

__all__ = ["main"]

HOOK_DOC = re.compile(r"\b(override|overridden|overriding|hook)\b", re.IGNORECASE)


def kind_label(binding) -> str:
    if binding is None:
        return "UNRESOLVED"
    if binding.kind == "assign":
        return "constant"
    if binding.kind == "import":
        return "external import"
    return binding.kind


def show_surface(index: PackageIndex) -> int:
    rows = index.surface()
    top_all = index.read_all(index.top)
    print(f"Public surface — {index.name}.__all__ ({len(rows)} names)\n")
    if top_all is None:
        print(f"  (none: {index.name}/__init__.py has no __all__, so nothing is public)")
    width = max((len(n) for n, _, _ in rows), default=0)
    exported_defs: set[tuple[str, str]] = set()
    for name, mod, binding in rows:
        line = getattr(binding.node, "lineno", "?") if binding and binding.node else "?"
        where = f"{mod.rel}:{line}" if mod else "— not defined or imported in __init__.py"
        real = getattr(binding.node, "name", None) if binding else None
        alias = f"  (real name: {real})" if real and real != name else ""
        print(f"  {name:<{width}}  {kind_label(binding):<15} {where}{alias}")
        if mod and binding and binding.node is not None:
            exported_defs.add((mod.dotted, getattr(binding.node, "name", name)))

    print("\nBackend — module-level names not reachable from the public surface\n")
    for dotted, mod in sorted(index.modules.items()):
        if mod.dotted == index.name:
            continue
        backend = []
        for stmt in top_level_statements(mod.tree.body):
            if isinstance(stmt, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                names = [stmt.name]
            elif isinstance(stmt, ast.Assign):
                names = [t.id for t in stmt.targets if isinstance(t, ast.Name)]
            elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                names = [stmt.target.id]
            else:
                continue
            backend += [n for n in names if not n.startswith("__") and (dotted, n) not in exported_defs]
        if backend:
            print(f"  {mod.rel}: {', '.join(backend)}")
    return 0


# --- lookup ------------------------------------------------------------------

class UsageFinder(ast.NodeVisitor):
    def __init__(self, index: PackageIndex, mod: Module, names: set[str]) -> None:
        self.index, self.mod, self.names = index, mod, names
        self.stack: list[str] = []
        self.hits: list[tuple[Module, int, str | None, str]] = []  # (module, line, enclosing class, text)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in self.names and isinstance(node.ctx, ast.Load):
            self._hit(node, ast.unparse(node))
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if node.id in self.names and isinstance(node.ctx, ast.Load):
            self._hit(node, node.id)

    def _hit(self, node: ast.AST, text: str) -> None:
        self.hits.append((self.mod, node.lineno, self.stack[-1] if self.stack else None, text))


def related(index: PackageIndex, owner: ClassInfo) -> set[str]:
    return {owner.name} | {a.name for a in index.ancestors(owner)} | {d.name for d in index.descendants(owner)}


def lookup(index: PackageIndex, query: str, extra: list[Module]) -> int:
    cls_filter, _, raw = query.rpartition(".")
    base = raw.lstrip("_")
    names = {f"{p}{n}" for p in ("", "_") for n in (base, base.upper(), base.lower())}

    # where is it defined?
    module_defs: list[tuple[Module, ast.AST, str]] = []
    member_defs: list[tuple[ClassInfo, str, str]] = []  # (class, member name, kind)
    for mod in index.modules.values():
        for stmt in top_level_statements(mod.tree.body):
            if isinstance(stmt, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name in names:
                module_defs.append((mod, stmt, "class" if isinstance(stmt, ast.ClassDef) else "function"))
            elif isinstance(stmt, ast.Assign):
                for t in stmt.targets:
                    if isinstance(t, ast.Name) and t.id in names:
                        module_defs.append((mod, t, "constant"))
            elif isinstance(stmt, getattr(ast, "TypeAlias", ())) and isinstance(stmt.name, ast.Name)                     and stmt.name.id in names:
                module_defs.append((mod, stmt.name, "type alias"))
    for info in index.classes:
        if cls_filter and info.name != cls_filter:
            continue
        for name in names:
            if name in info.methods:
                member_defs.append((info, name, "method"))
            elif name in info.class_attrs:
                member_defs.append((info, name, "class constant"))
            elif name in info.instance_attrs:
                member_defs.append((info, name, "attribute"))
    if cls_filter:
        module_defs = []

    surface = index.surface()
    exported = {n for n, _, _ in surface} & names
    _, exported_real = index.exported_objects()

    print(f"Lookup: {query}   (matching {', '.join(sorted(names))})\n")
    print(f"Exported from {index.name}.__all__: {'yes — ' + ', '.join(sorted(exported)) if exported else 'no'}")

    if not module_defs and not member_defs:
        print("\nNot defined anywhere in the package. If it's new, walk the decision flow by hand.")
        return 1

    print("\nDefined at:")
    for mod, node, kind in module_defs:
        print(f"  {mod.rel}:{node.lineno}  module-level {kind}")
    for info, name, kind in member_defs:
        node = info.methods.get(name) or info.class_attrs.get(name) or info.instance_attrs.get(name)
        print(f"  {info.module.rel}:{node.lineno}  {info.name}.{name}  ({kind})")

    # who uses it?
    hits: list[tuple[Module, int, str | None, str]] = []
    for mod in list(index.modules.values()) + extra:
        finder = UsageFinder(index, mod, names)
        finder.visit(mod.tree)
        hits += finder.hits

    print("\nUsed at:")
    if not hits:
        print("  (no references found)")
    for mod, line, cls, text in sorted(hits, key=lambda h: (str(h[0].rel), h[1])):
        tag = " [test]" if mod.is_test else ""
        print(f"  {mod.rel}:{line}  {text}  — in {cls or 'module scope'}{tag}")

    # verdict
    print("\nVerdict (decision flow):")
    if exported:
        print("  Exported → PUBLIC. No LU. It's covered by versioning guarantees.")
        return 0

    for mod, node, kind in module_defs:
        print(f"  {mod.rel}: module-level {kind}, not exported → BACKEND. No LU; keep it in the "
              f"module for its domain and list it in that module's __all__.")
        if kind == "constant":
            print("    Constants are the easiest names to depend on by accident — decide on purpose "
                  f"whether {index.name}.__all__ should export it.")
    for info, name, kind in member_defs:
        label = f"{info.name}.{name}"
        family = related(index, info)
        outside = sorted({(str(m.rel), l, c or "module scope") for m, l, c, t in hits
                          if not m.is_test and c not in family})
        overriders = [d.name for d in index.descendants(info)
                      if name in d.methods or name in d.class_attrs]
        print(f"  {label} ({kind}):")
        if info.name in exported_real and not has_lu(name):
            print(f"    Used by EUs?                → likely: {info.name} is exported and this has no LU.")
            print("      → If EUs are meant to use it: NO LU, done (other classes may call it too).")
            print("      → If not, keep walking:")
        else:
            print("    Used by EUs?                → if yes: NO LU. (Can't be detected — your call.)")
        if outside:
            where = "; ".join(f"{c} ({p}:{l})" for p, l, c in outside[:5])
            print(f"    Needed by another class?    → YES: {where}")
            print("      → EXTRACT to a backend function / module constant in its domain module "
                  "(Rule 5). Don't drop the LU to promote it.")
            continue
        print("    Needed by another class?    → no")
        if overriders:
            print(f"    Overridden by subclasses?   → YES: {', '.join(overriders)}")
            if kind == "method":
                print("      → Subclass hook: LU (`_name`). Say so in the base docstring "
                      "(\"Override to ...\").")
            else:
                print("      → Overridden class constant: NO LU.")
            continue
        print("    Overridden by subclasses?   → no")
        doc = ast.get_docstring(info.methods[name]) if name in info.methods else None
        if doc and HOOK_DOC.search(doc):
            print("    Documented as a hook?       → yes (docstring) → LU: subclass hook, even "
                  "with no overrides yet.")
            continue
        print("    Used only inside its class? → yes → LU (`_name`, single underscore).")

    case_verdict(index, member_defs)
    return 0


def case_verdict(index: PackageIndex, member_defs: list[tuple[ClassInfo, str, str]]) -> None:
    """The second, independent decision for a class attribute: lowercase or UPPERCASE."""
    attrs = [(info, name, kind) for info, name, kind in member_defs if kind != "method"]
    if not attrs:
        return
    print("\nCase (independent of the underscore above):")
    for info, name, kind in attrs:
        ann = info.class_attr_annotations.get(name)
        shared = {n for n, _ in annotation_names(ann)} & {"ClassVar", "Final"}
        stem = name.lstrip("_")
        lu = "_" * (len(name) - len(stem))
        print(f"  {info.name}.{name} ({kind}):")
        if kind == "attribute":
            print("    Assigned per object (in a method) → per-object state → "
                  f"lowercase `{lu}{stem.lower()}`, no ClassVar.")
            continue
        print(f"    Annotated ClassVar/Final?   → {'yes: ' + ', '.join(sorted(shared)) if shared else 'no'}")
        print("    Could two objects differ?   → your call (can't be detected).")
        if shared and not is_const_case(name):
            print(f"      → Shared, so UPPERCASE: rename to `{lu}{stem.upper()}`. "
                  "(Or drop the annotation if it really differs per object.)")
        elif is_const_case(name) and not shared:
            print("      → UPPERCASE but unannotated: add `ClassVar[T]` "
                  "(`Final` if nothing overrides it). On a model it is a field until you do.")
        elif shared and name in info.declared_only:
            print("      → Bare declaration: every leaf subclass must set it, or reading it "
                  "raises AttributeError.")
        else:
            print("      → Consistent as it stands.")
        if is_const_case(name) and name in {n for n, _ in annotation_names(ann)}:
            print(f"      → `{name}` also names its own type: rename to the role "
                  "(`GAME: ClassVar[TCG]`).")


# A console that is not UTF-8 (Windows cp1252) would otherwise raise on the
# arrows and bullets below.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", type=Path, help="package directory (the one with the top-level __init__.py)")
    parser.add_argument("--lookup", metavar="NAME", help="name or Class.member to decide on")
    parser.add_argument("--tests", type=Path, action="append", default=[],
                        help="test dir/file to include in usages (shown, but never counts — Rule 7)")
    args = parser.parse_args(argv)

    index = PackageIndex(args.package)
    for path, exc in index.parse_errors:
        print(f"warning: could not parse {path}: {exc.msg} (line {exc.lineno})", file=sys.stderr)
    if not args.lookup:
        return show_surface(index)
    extra: list[Module] = []
    for path in args.tests:
        extra += index.add_extra(path)
    return lookup(index, args.lookup, extra)


if __name__ == "__main__":
    sys.exit(main())