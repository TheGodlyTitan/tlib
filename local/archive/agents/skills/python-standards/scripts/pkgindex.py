#!/usr/bin/env python3
"""
pkgindex.py — shared package indexing for the naming scripts.

Parses every module of a Python package with `ast` (stdlib only, nothing is
imported or executed) and answers the questions both scripts ask: what is in
the top-level `__all__`, where does an exported name really live, and which
classes define which members.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path

__all__ = [
    "Binding",
    "ClassInfo",
    "Module",
    "PackageIndex",
    "annotation_names",
    "assigned_names",
    "has_lu",
    "is_const_case",
    "is_dunder",
    "is_mangled",
    "is_sunder",
    "is_test_path",
    "top_level_statements",
]

TEST_DIR_NAMES = frozenset({"tests", "test", "testing"})


# --- name predicates ---------------------------------------------------------

def is_dunder(name: str) -> bool:
    return len(name) > 4 and name.startswith("__") and name.endswith("__")


def is_sunder(name: str) -> bool:
    """`_name_` — reserved by enum and friends, not a visibility marker."""
    return (
        len(name) > 2
        and name.startswith("_")
        and name.endswith("_")
        and name[1] != "_"
        and name[-2] != "_"
    )


def is_mangled(name: str) -> bool:
    return name.startswith("__") and not is_dunder(name)


def has_lu(name: str) -> bool:
    """Leading underscore that means 'private' (dunders and sunders excluded)."""
    return name.startswith("_") and not is_dunder(name) and not is_sunder(name)


def is_const_case(name: str) -> bool:
    """UPPERCASE by convention (`NAME`, `_NAME`), ignoring leading underscores."""
    stem = name.lstrip("_")
    return bool(stem) and any(ch.isalpha() for ch in stem) and stem.upper() == stem


def is_test_path(rel: Path) -> bool:
    if any(part in TEST_DIR_NAMES for part in rel.parts[:-1]):
        return True
    name = rel.name
    return name.startswith("test_") or name.endswith("_test.py") or name == "conftest.py"


def annotation_names(node: ast.AST | None) -> list[tuple[str, ast.AST]]:
    """Every identifier an annotation mentions, string annotations included."""
    found: list[tuple[str, ast.AST]] = []
    if node is None:
        return found
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name):
            found.append((sub.id, sub))
        elif isinstance(sub, ast.Attribute):
            found.append((sub.attr, sub))
        elif isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            try:
                parsed = ast.parse(sub.value, mode="eval")
            except SyntaxError:
                continue
            found.extend((name, sub) for name, _ in annotation_names(parsed))
    return found


# --- data --------------------------------------------------------------------

@dataclass
class Module:
    path: Path              # absolute path on disk
    rel: Path               # path relative to the package's parent dir
    dotted: str             # e.g. mypkg.transport.auth
    tree: ast.Module
    lines: list[str]
    is_init: bool
    is_test: bool


@dataclass
class Binding:
    kind: str                       # class | function | assign | import | module-import | module
    node: ast.AST | None
    source_module: str | None = None
    source_name: str | None = None


@dataclass
class ClassInfo:
    node: ast.ClassDef
    module: Module
    bases: list[str]
    methods: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = field(default_factory=dict)
    class_attrs: dict[str, ast.AST] = field(default_factory=dict)
    # Annotation of each class attribute (None when it was a bare `X = ...`)
    class_attr_annotations: dict[str, ast.expr | None] = field(default_factory=dict)
    instance_attrs: dict[str, ast.AST] = field(default_factory=dict)
    # Names only annotated (`_x: int`), which bind nothing at runtime
    declared_only: set[str] = field(default_factory=set)

    @property
    def name(self) -> str:
        return self.node.name

    @property
    def members(self) -> set[str]:
        return set(self.methods) | set(self.class_attrs) | set(self.instance_attrs)


def top_level_statements(body: list[ast.stmt]):
    """Module-level statements, looking through if/try blocks (TYPE_CHECKING etc.)."""
    for stmt in body:
        if isinstance(stmt, ast.If):
            yield from top_level_statements(stmt.body)
            yield from top_level_statements(stmt.orelse)
        elif isinstance(stmt, ast.Try):
            for block in (stmt.body, stmt.orelse, stmt.finalbody):
                yield from top_level_statements(block)
            for handler in stmt.handlers:
                yield from top_level_statements(handler.body)
        else:
            yield stmt


def assigned_names(target: ast.AST) -> list[ast.Name]:
    if isinstance(target, ast.Name):
        return [target]
    if isinstance(target, (ast.Tuple, ast.List)):
        out: list[ast.Name] = []
        for elt in target.elts:
            out.extend(assigned_names(elt))
        return out
    return []


# --- index -------------------------------------------------------------------

class PackageIndex:
    def __init__(self, root: Path, include_tests: bool = False) -> None:
        root = root.resolve()
        if not (root / "__init__.py").is_file():
            raise SystemExit(f"error: {root} is not a package (no __init__.py)")
        self.root = root
        self.name = root.name
        self.modules: dict[str, Module] = {}
        self.parse_errors: list[tuple[Path, SyntaxError]] = []
        self._bindings: dict[str, dict[str, Binding]] = {}
        self._star_open: set[str] = set()

        for path in sorted(root.rglob("*.py")):
            rel = path.relative_to(root.parent)
            if any(p == "__pycache__" or p.startswith(".") for p in rel.parts):
                continue
            test = is_test_path(path.relative_to(root))
            if test and not include_tests:
                continue
            self._add(path, rel, test)

        self.classes: list[ClassInfo] = []
        self.classes_by_name: dict[str, list[ClassInfo]] = {}
        self.class_by_node: dict[int, ClassInfo] = {}
        for mod in self.modules.values():
            for node in ast.walk(mod.tree):
                if isinstance(node, ast.ClassDef):
                    info = self._class_info(node, mod)
                    self.classes.append(info)
                    self.classes_by_name.setdefault(info.name, []).append(info)
                    self.class_by_node[id(node)] = info

    def add_extra(self, path: Path) -> list[Module]:
        """Parse extra files (e.g. an outside tests/ dir) without indexing classes."""
        added = []
        files = sorted(path.rglob("*.py")) if path.is_dir() else [path]
        for file in files:
            if "__pycache__" in file.parts:
                continue
            rel = file.resolve().relative_to(path.resolve().parent) if path.is_dir() else Path(file.name)
            mod = self._add(file.resolve(), rel, True, dotted=f"<extra>:{rel}", register=False)
            if mod:
                added.append(mod)
        return added

    def _add(self, path: Path, rel: Path, test: bool, dotted: str | None = None,
             register: bool = True) -> Module | None:
        source = path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(source, filename=str(path))
        except SyntaxError as exc:
            self.parse_errors.append((path, exc))
            return None
        if dotted is None:
            parts = list(rel.with_suffix("").parts)
            is_init = parts[-1] == "__init__"
            if is_init:
                parts = parts[:-1]
            dotted = ".".join(parts)
        else:
            is_init = path.name == "__init__.py"
        mod = Module(path, rel, dotted, tree, source.splitlines(), is_init, test)
        if register:
            self.modules[dotted] = mod
        return mod

    @property
    def top(self) -> Module:
        return self.modules[self.name]

    # -- classes --

    def _class_info(self, node: ast.ClassDef, mod: Module) -> ClassInfo:
        bases = []
        for base in node.bases:
            if isinstance(base, ast.Name):
                bases.append(base.id)
            elif isinstance(base, ast.Attribute):
                bases.append(base.attr)
            elif isinstance(base, ast.Subscript):  # Generic[T], Base[T]
                inner = base.value
                if isinstance(inner, ast.Name):
                    bases.append(inner.id)
                elif isinstance(inner, ast.Attribute):
                    bases.append(inner.attr)
        info = ClassInfo(node, mod, bases)
        for stmt in node.body:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                info.methods[stmt.name] = stmt
                for sub in ast.walk(stmt):
                    if (
                        isinstance(sub, ast.Attribute)
                        and isinstance(sub.ctx, ast.Store)
                        and isinstance(sub.value, ast.Name)
                        and sub.value.id in ("self", "cls")
                    ):
                        info.instance_attrs.setdefault(sub.attr, sub)
            elif isinstance(stmt, ast.Assign):
                for target in stmt.targets:
                    for name in assigned_names(target):
                        info.class_attrs[name.id] = name
                        info.class_attr_annotations.setdefault(name.id, None)
            elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                info.class_attrs[stmt.target.id] = stmt.target
                info.class_attr_annotations[stmt.target.id] = stmt.annotation
                if stmt.value is None:
                    info.declared_only.add(stmt.target.id)
        return info

    def ancestors(self, info: ClassInfo) -> list[ClassInfo]:
        """Package-defined ancestors, nearest first (matched by class name)."""
        seen: set[int] = {id(info.node)}
        order: list[ClassInfo] = []
        queue = list(info.bases)
        while queue:
            base = queue.pop(0)
            for cand in self.classes_by_name.get(base, []):
                if id(cand.node) in seen:
                    continue
                seen.add(id(cand.node))
                order.append(cand)
                queue.extend(cand.bases)
        return order

    def descendants(self, info: ClassInfo) -> list[ClassInfo]:
        return [c for c in self.classes if info in self.ancestors(c)]

    def all_members(self, info: ClassInfo) -> set[str]:
        members = set(info.members)
        for anc in self.ancestors(info):
            members |= anc.members
        return members

    # -- bindings & __all__ --

    def resolve_module(self, mod: Module, node: ast.ImportFrom) -> str | None:
        if node.level == 0:
            return node.module
        parts = mod.dotted.split(".")
        if not mod.is_init:
            parts = parts[:-1]
        if node.level > 1:
            parts = parts[: len(parts) - (node.level - 1)]
        if node.module:
            parts += node.module.split(".")
        return ".".join(parts)

    def bindings(self, mod: Module) -> dict[str, Binding]:
        if mod.dotted in self._bindings:
            return self._bindings[mod.dotted]
        out: dict[str, Binding] = {}
        for stmt in top_level_statements(mod.tree.body):
            if isinstance(stmt, ast.ClassDef):
                out[stmt.name] = Binding("class", stmt)
            elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out[stmt.name] = Binding("function", stmt)
            elif isinstance(stmt, ast.Assign):
                for target in stmt.targets:
                    for name in assigned_names(target):
                        out[name.id] = Binding("assign", name)
            elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                out[stmt.target.id] = Binding("assign", stmt.target)
            elif isinstance(stmt, getattr(ast, "TypeAlias", ())) and isinstance(stmt.name, ast.Name):
                out[stmt.name.id] = Binding("assign", stmt.name)
            elif isinstance(stmt, ast.ImportFrom):
                source = self.resolve_module(mod, stmt)
                for alias in stmt.names:
                    if alias.name == "*":
                        for name in self.star_names(source):
                            out[name] = Binding("import", stmt, source, name)
                        continue
                    out[alias.asname or alias.name] = Binding("import", stmt, source, alias.name)
            elif isinstance(stmt, ast.Import):
                for alias in stmt.names:
                    bound = alias.asname or alias.name.split(".")[0]
                    out[bound] = Binding("module-import", stmt, alias.name, None)
        self._bindings[mod.dotted] = out
        return out

    def star_names(self, dotted: str | None) -> list[str]:
        """What `from <dotted> import *` binds: its __all__, else its non-LU names."""
        mod = self.modules.get(dotted or "")
        if mod is None or dotted in self._star_open:
            return []
        self._star_open.add(dotted)          # a star cycle would recurse forever
        try:
            found = self.read_all(mod)
            if found is not None:
                return found[0]
            return [n for n in self.bindings(mod) if not has_lu(n)]
        finally:
            self._star_open.discard(dotted)

    def resolve(self, dotted: str, name: str, depth: int = 0) -> tuple[Module, Binding] | None:
        """Follow re-exports to the module that actually defines `name`."""
        mod = self.modules.get(dotted)
        if mod is None:
            return None
        binding = self.bindings(mod).get(name)
        if binding is None:
            sub = self.modules.get(f"{dotted}.{name}")
            return (sub, Binding("module", None)) if sub else None
        if binding.kind == "import" and depth < 12 and binding.source_module:
            found = self.resolve(binding.source_module, binding.source_name or name, depth + 1)
            if found:
                return found
        return mod, binding

    def read_all(self, mod: Module) -> tuple[list[str], ast.AST] | None:
        names: list[str] | None = None
        anchor: ast.AST | None = None
        for stmt in top_level_statements(mod.tree.body):
            value = None
            if isinstance(stmt, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "__all__" for t in stmt.targets
            ):
                value, names, anchor = stmt.value, [], stmt
            elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) \
                    and stmt.target.id == "__all__":
                value, names, anchor = stmt.value, [], stmt
            elif isinstance(stmt, ast.AugAssign) and isinstance(stmt.target, ast.Name) \
                    and stmt.target.id == "__all__":
                value = stmt.value
                names = names if names is not None else []
                anchor = anchor or stmt
            if value is not None and isinstance(value, (ast.List, ast.Tuple, ast.Set)):
                for elt in value.elts:
                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                        names.append(elt.value)  # type: ignore[union-attr]
        if names is None or anchor is None:
            return None
        return names, anchor

    def surface(self) -> list[tuple[str, Module | None, Binding | None]]:
        """Each name in the top-level __all__ with where it is really defined."""
        found = self.read_all(self.top)
        if not found:
            return []
        rows = []
        for name in found[0]:
            hit = self.resolve(self.top.dotted, name)
            rows.append((name, hit[0], hit[1]) if hit else (name, None, None))
        return rows

    def exported_objects(self) -> tuple[set[int], set[str]]:
        """(ids of exported class/function nodes, their real names)."""
        ids: set[int] = set()
        names: set[str] = set()
        for _, _, binding in self.surface():
            if binding and binding.kind in ("class", "function") and binding.node is not None:
                ids.add(id(binding.node))
                names.add(binding.node.name)  # type: ignore[attr-defined]
        return ids, names