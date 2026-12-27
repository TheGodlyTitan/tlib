"""Enforces the layout `docs/architecture.md` describes.

A package imports only from packages in the layers above it, and a
module holds one class. Both are read from the source, so an import only
a type checker sees counts too.

Tests are read for one thing: a name defined twice in a file, where the
second hides the first and a test can vanish without failing.
"""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import ast

import pytest


ROOT   = Path(__file__).parents[1] / "src/endpoint"
LAYERS = (
    {"errors"},
    {"messages"},
    {
        "params", "adapters", "auth", "cache", "codecs", "transports",
        "retry", "ratelimit", "pagination",
    },
    {"engine", "binding"},
    {"clients", "components"},
    {"mounts", "operations"},
    {"testing"},
)
DEPTH  = {name: i for i, layer in enumerate(LAYERS) for name in layer}

# An HTTPStatusError carries the response it was raised for.
ALLOWED = {("errors", "messages", "Response")}

MODULES = sorted(ROOT.glob("*/*.py"))
TESTS   = sorted(Path(__file__).parent.rglob("*.py"))


def crossings(tree: ast.Module) -> list[tuple[str, str]]:
    """Return each package and name a module imports from Endpoint."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and not node.level:
            root, _, package = (node.module or "").partition(".")
            if root == "endpoint":
                found += [(package, name.name) for name in node.names]
        elif isinstance(node, ast.Import):
            found += [
                (name.name, "*") for name in node.names
                if name.name.partition(".")[0] == "endpoint"
            ]
    return found


def test_every_package_has_a_layer():
    packages = {path.parent.name for path in MODULES}
    assert packages == set(DEPTH)
    loose = {path.name for path in ROOT.glob("*.py")}
    assert loose == {"__init__.py", "twin.py"}


@pytest.mark.parametrize(
    "path", MODULES, ids=lambda p: p.relative_to(ROOT).as_posix(),
)
def test_a_module_keeps_to_its_layer_and_one_class(path):
    package = path.parent.name
    tree    = ast.parse(path.read_text(encoding="utf-8"))

    for target, name in crossings(tree):
        if (package, target, name) not in ALLOWED:
            assert DEPTH.get(target, len(LAYERS)) < DEPTH[package], (
                f"{package} may not import {name} from {target}"
            )

    classes = [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
    assert package == "errors" or len(classes) <= 1, classes


def test_only_a_transport_imports_httpx2():
    found = {
        path.parent.name for path in MODULES
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if (isinstance(node, ast.Import)
            and any(name.name.partition(".")[0] == "httpx2" for name in node.names))
        or (isinstance(node, ast.ImportFrom)
            and (node.module or "").partition(".")[0] == "httpx2")
    }
    assert found == {"transports"}


def test_a_test_file_defines_each_name_once():
    twice = {}
    for path in TESTS:
        tree   = ast.parse(path.read_text(encoding="utf-8"))
        kinds  = (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        counts = Counter(node.name for node in tree.body if isinstance(node, kinds))
        if names := [name for name, count in counts.items() if count > 1]:
            twice[path.name] = names
    assert not twice
