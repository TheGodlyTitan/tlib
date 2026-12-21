"""
No view or page assigns a field over one of its own methods.

`AdminView` held both an `_analytics` snapshot and an `_analytics()`
provider. Python resolves the instance attribute first, so every call
through the provider was `None()` and the panel's analytics scopes and
its account count had been dead for as long as both names existed. A
`TypeError` from inside a component callback also answered nothing
before `BaseView.on_error`, so nothing surfaced it.

Read from the source rather than from an instance: these classes take
a bot, a catalog, a service factory and a config between them, and the
collision is visible in the text without building any of that.
"""
from __future__ import annotations
from pathlib import Path
import ast

import pytest

UI_ROOT = Path(__file__).parents[3] / "icollect" / "bot" / "ui"

MODULES = sorted((UI_ROOT / "views").rglob("*.py")) + sorted(
    (UI_ROOT / "pages").rglob("*.py")
)


def _collisions(cls: ast.ClassDef) -> set[str]:
    """Names this class defines as a method and also assigns to self."""
    methods = {
        node.name
        for node in cls.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assigned = {
        target.attr
        for node in ast.walk(cls)
        for target in _assigned_targets(node)
        if isinstance(target, ast.Attribute)
        and isinstance(target.value, ast.Name)
        and target.value.id == "self"
    }
    return methods & assigned


def _assigned_targets(node: ast.AST) -> list[ast.expr]:
    """Every expression a statement assigns to."""
    if isinstance(node, ast.Assign):
        return list(node.targets)
    if isinstance(node, (ast.AnnAssign, ast.AugAssign)):
        return [node.target]
    return []


def _classes() -> list[tuple[str, ast.ClassDef]]:
    found = []
    for path in MODULES:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        found.extend(
            (f"{path.relative_to(UI_ROOT)}::{node.name}", node)
            for node in ast.walk(tree)
            if isinstance(node, ast.ClassDef)
        )
    return found


CLASSES = _classes()


def test_every_view_and_page_class_was_discovered() -> None:
    # A glob that silently matched nothing would make the case below
    # pass by never running.
    assert len(CLASSES) > 20, MODULES


@pytest.mark.parametrize(
    "name,cls", CLASSES, ids=[name for name, _ in CLASSES]
)
def test_no_field_shadows_a_method_of_the_same_class(
    name: str,
    cls:  ast.ClassDef,
) -> None:
    assert not _collisions(cls), (
        f"{name} assigns {sorted(_collisions(cls))} to self and also "
        f"defines it as a method. The attribute wins at every call site, "
        f"so the method is unreachable."
    )
