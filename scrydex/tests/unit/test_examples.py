"""Every example parses, and imports nothing the SDK does not have.

The two defects this catches both shipped: one example did not parse at
all, and one imported `scrydex.events`, a module that has never existed.
Neither is a lint finding, and neither is caught by running the suite --
an example is documentation, and nothing else imports it.

The examples are not *executed* here. They spend credits by design, and
several do work at module level; parsing them and resolving their imports
is what proves the promise they make without paying it.
"""
from __future__ import annotations
from importlib.util import find_spec
from pathlib import Path
import ast

import pytest


EXAMPLES = sorted((Path(__file__).parent.parent.parent / "examples").glob("*.py"))


def _scrydex_imports(tree: ast.Module) -> set[str]:
    """Every `scrydex...` module name the file imports from."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(
                alias.name for alias in node.names
                if alias.name.split(".")[0] == "scrydex"
            )
        # `level` is a relative import, which an example never has.
        elif isinstance(node, ast.ImportFrom) and not node.level:
            if node.module and node.module.split(".")[0] == "scrydex":
                names.add(node.module)
    return names


def test_there_are_examples():
    # A glob that matched nothing would make every test below vacuous.
    assert EXAMPLES


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.name)
def test_an_example_parses(path: Path):
    ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.name)
def test_an_example_imports_only_modules_that_exist(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for module in sorted(_scrydex_imports(tree)):
        assert find_spec(module) is not None, (
            f"{path.name} imports {module}, which does not exist"
        )
