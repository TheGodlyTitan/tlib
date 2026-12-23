#!/usr/bin/env python3
"""Import graph and placement-rule checks for a Python package.

Parses every module under a source root with `ast`, resolves absolute and
relative imports to internal modules, and reports:

  * who imports each module (and which modules nothing imports)
  * every edge from a shared "kind" folder into a "feature" folder
  * every edge from one feature folder into another
  * every import cycle between modules

Usage
-----
    python import_graph.py --src src --root scrydex \
        --features pokemon lorcana mtg gundam one_piece riftbound \
        --shared models lib config query utils errors

    python import_graph.py --src src --root scrydex --features ... --shared ... --json
    python import_graph.py --src src --root scrydex --importers-of scrydex.lib.tcg

Exit codes: 0 clean, 1 a rule violation was found, 2 bad usage.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from collections import defaultdict
from pathlib import Path


def module_name(path: Path, src: Path) -> str:
    """Dotted module name for a file, relative to the source root."""
    rel = path.relative_to(src).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def discover(src: Path, root: str) -> dict[str, Path]:
    """Every module in the root package, keyed by dotted name."""
    pkg = src / Path(*root.split("."))
    found: dict[str, Path] = {}
    for path in sorted(pkg.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        found[module_name(path, src)] = path
    return found


def resolve(target: str, modules: set[str]) -> str | None:
    """Longest known module that is a prefix of `target`, else None.

    `from pkg.lib import Thing` yields the target `pkg.lib.Thing`, which is
    an attribute rather than a module; trimming back finds `pkg.lib`.
    """
    parts = target.split(".")
    while parts:
        candidate = ".".join(parts)
        if candidate in modules:
            return candidate
        parts.pop()
    return None


def type_checking_blocks(tree: ast.Module) -> list[tuple[int, int]]:
    """Line ranges of every `if TYPE_CHECKING:` body in the file."""
    spans: list[tuple[int, int]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.If):
            continue
        test = node.test
        flag = (
            test.id == "TYPE_CHECKING"
            if isinstance(test, ast.Name)
            else test.attr == "TYPE_CHECKING"
            if isinstance(test, ast.Attribute)
            else False
        )
        if flag and node.body:
            spans.append((node.body[0].lineno, max(n.end_lineno or n.lineno for n in node.body)))
    return spans


def imports_of(path: Path, name: str, modules: set[str]) -> dict[str, str]:
    """Internal modules imported by one file, mapped to "runtime" or "typing".

    An import inside an `if TYPE_CHECKING:` body is "typing": it creates no
    runtime dependency and cannot form a runtime cycle. A module imported
    both ways counts as "runtime".
    """
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    spans = type_checking_blocks(tree)
    is_package = path.name == "__init__.py"
    own_package = name if is_package else (name.rsplit(".", 1)[0] if "." in name else name)
    out: dict[str, str] = {}

    def record(target: str | None, line: int) -> None:
        if target is None:
            return
        kind = "typing" if any(lo <= line <= hi for lo, hi in spans) else "runtime"
        if out.get(target) != "runtime":
            out[target] = kind

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                record(resolve(alias.name, modules), node.lineno)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parts = own_package.split(".")
                climb = node.level - 1
                base = ".".join(parts[: len(parts) - climb]) if climb else own_package
                target = f"{base}.{node.module}" if node.module else base
            else:
                target = node.module or ""
            record(resolve(target, modules), node.lineno)
            for alias in node.names:
                record(resolve(f"{target}.{alias.name}", modules), node.lineno)
    out.pop(name, None)
    return out


def is_facade_edge(source: str, target: str) -> bool:
    """True when one module is an ancestor package of the other.

    A submodule reaching its own package facade, or a package `__init__`
    re-exporting its submodules, is packaging rather than a dependency.
    """
    return source.startswith(target + ".") or target.startswith(source + ".")


def group_of(name: str, root: str, features: set[str], shared: set[str]) -> tuple[str, str]:
    """(group kind, group name) for a module: feature / shared / other / root."""
    rest = name[len(root) + 1 :] if name.startswith(root + ".") else ""
    if not rest:
        return "root", root
    top = rest.split(".")[0]
    if top in features:
        return "feature", top
    if top in shared:
        return "shared", top
    return "other", top


def cycles(graph: dict[str, set[str]]) -> list[list[str]]:
    """Strongly connected components of size > 1, plus self-loops."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    out: list[list[str]] = []
    counter = 0

    def strongconnect(start: str) -> None:
        nonlocal counter
        index[start] = low[start] = counter
        counter += 1
        stack.append(start)
        on_stack.add(start)
        work: list[tuple[str, list[str], int]] = [(start, sorted(graph.get(start, ())), 0)]
        while work:
            node, children, pos = work[-1]
            if pos < len(children):
                work[-1] = (node, children, pos + 1)
                child = children[pos]
                if child not in index:
                    index[child] = low[child] = counter
                    counter += 1
                    stack.append(child)
                    on_stack.add(child)
                    work.append((child, sorted(graph.get(child, ())), 0))
                elif child in on_stack:
                    low[node] = min(low[node], index[child])
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[node])
            if low[node] == index[node]:
                component: list[str] = []
                while True:
                    top = stack.pop()
                    on_stack.discard(top)
                    component.append(top)
                    if top == node:
                        break
                if len(component) > 1 or node in graph.get(node, ()):
                    out.append(sorted(component))

    for node in sorted(graph):
        if node not in index:
            strongconnect(node)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--src", default="src", help="source root holding the package (default: src)")
    parser.add_argument("--root", required=True, help="root package name, e.g. scrydex")
    parser.add_argument("--features", nargs="*", default=[], help="feature folder names")
    parser.add_argument("--shared", nargs="*", default=[], help="shared kind folder names")
    parser.add_argument("--importers-of", help="print only the importers of this module")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    src = Path(args.src)
    if not src.is_dir():
        print(f"error: no such source root: {src}", file=sys.stderr)
        return 2
    modules = discover(src, args.root)
    if not modules:
        print(f"error: no modules found under {src}/{args.root}", file=sys.stderr)
        return 2

    names = set(modules)
    features, shared = set(args.features), set(args.shared)

    edges: dict[str, dict[str, str]] = {}
    for name, path in modules.items():
        edges[name] = imports_of(path, name, names)
    graph = {name: set(targets) for name, targets in edges.items()}

    importers: dict[str, set[str]] = defaultdict(set)
    for name, targets in graph.items():
        for target in targets:
            importers[target].add(name)

    if args.importers_of:
        hits = sorted(importers.get(args.importers_of, ()))
        if args.json:
            print(json.dumps({"module": args.importers_of, "importers": hits}, indent=2))
        else:
            print(f"{args.importers_of}: {len(hits)} importer(s)")
            for hit in hits:
                print(f"  {hit}")
        return 0

    shared_to_feature: list[dict[str, str]] = []
    feature_to_feature: list[dict[str, str]] = []
    for name, targets in edges.items():
        src_kind, src_group = group_of(name, args.root, features, shared)
        for target, edge_kind in sorted(targets.items()):
            dst_kind, dst_group = group_of(target, args.root, features, shared)
            record = {
                "from": name,
                "to": target,
                "from_group": src_group,
                "to_group": dst_group,
                "edge": edge_kind,
            }
            if src_kind == "shared" and dst_kind == "feature":
                shared_to_feature.append(record)
            elif src_kind == "feature" and dst_kind == "feature" and src_group != dst_group:
                feature_to_feature.append(record)

    orphans = sorted(
        name
        for name in names
        if not importers.get(name) and not name.endswith("__main__") and name != args.root
    )

    # Real cycles: runtime edges only, and ignoring a module's own package
    # facade. Facade cycles are reported separately -- they are ordinary
    # Python packaging, but they do make a facade's import order load-bearing.
    runtime_graph = {
        name: {t for t, k in targets.items() if k == "runtime" and not is_facade_edge(name, t)}
        for name, targets in edges.items()
    }
    facade_graph = {
        name: {t for t, k in targets.items() if k == "runtime" and is_facade_edge(name, t)}
        for name, targets in edges.items()
    }
    found_cycles = cycles(runtime_graph)
    facade_cycles = cycles({n: t | facade_graph[n] for n, t in runtime_graph.items()})
    facade_only = [component for component in facade_cycles if component not in found_cycles]

    members: dict[str, list[str]] = defaultdict(list)
    for name in sorted(names):
        kind, group = group_of(name, args.root, features, shared)
        members[f"{kind}:{group}"].append(name)

    unclassified = sorted(
        key.split(":", 1)[1] for key in members if key.split(":", 1)[0] == "other"
    )

    report = {
        "modules": len(names),
        "edges": sum(len(value) for value in graph.values()),
        "runtime_edges": sum(len(value) for value in runtime_graph.values()),
        "typing_edges": sum(
            1 for targets in edges.values() for kind in targets.values() if kind == "typing"
        ),
        "groups": {key: len(value) for key, value in sorted(members.items())},
        "unclassified_groups": unclassified,
        "shared_imports_feature": shared_to_feature,
        "feature_imports_feature": feature_to_feature,
        "cycles": found_cycles,
        "facade_cycles": facade_only,
        "orphans": orphans,
        "importers": {name: sorted(importers.get(name, ())) for name in sorted(names)},
    }

    violations = len(shared_to_feature) + len(feature_to_feature) + len(found_cycles)

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(
            f"{report['modules']} modules, {report['edges']} internal import edges "
            f"({report['runtime_edges']} runtime after facade edges are set aside, "
            f"{report['typing_edges']} TYPE_CHECKING-only)"
        )
        print("\ngroup sizes:")
        for key, count in sorted(report["groups"].items()):
            print(f"  {key:<28} {count}")
        if unclassified:
            print("\nfolders classified as neither feature nor shared:")
            print("  " + ", ".join(unclassified))
        print(f"\nshared folder imports a feature folder: {len(shared_to_feature)}")
        for edge in shared_to_feature:
            print(f"  {edge['from']} -> {edge['to']}  [{edge['edge']}]")
        print(f"\none feature imports another: {len(feature_to_feature)}")
        for edge in feature_to_feature:
            print(f"  {edge['from']} -> {edge['to']}  [{edge['edge']}]")
        print(f"\nruntime import cycles between distinct packages: {len(found_cycles)}")
        for component in found_cycles:
            print("  " + " <-> ".join(component))
        print(f"\npackage-facade cycles (a module and its own package): {len(facade_only)}")
        for component in facade_only:
            head = component[:4]
            tail = f" ... (+{len(component) - 4})" if len(component) > 4 else ""
            print("  " + " <-> ".join(head) + tail)
        print(f"\nmodules nothing imports: {len(orphans)}")
        for name in orphans:
            print(f"  {name}")

    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
