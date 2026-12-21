"""
No page method exists only to pass an interaction to its view.

Twenty-five of these did. Each was two lines whose whole body was
`await self._view.<method>(interaction)`, and the signature it was
passed as, `ButtonCallback`, is the signature the view method already
has. The eight admin pages never wrote one, which is what showed the
layer was optional: a page hands a component the bound view method it
means.

What survives is the five that transform a payload, turning a holding
into its card or a missing query into the one the command asked for.
Those earn their method; a bare relay does not.

Read from the source: a page takes a view, a catalog object and a config
between them, and the shape is visible in the text without building
any of that.
"""
from __future__ import annotations
from pathlib import Path
import ast

import pytest

from bot.ui import (
    TransactionsView,
    WishlistView,
    SettingsView,
    CatalogView,
    BinderView,
    AdminView,
)

PAGES_ROOT = Path(__file__).parents[3] / "icollect" / "bot" / "ui" / "pages"

MODULES = sorted(PAGES_ROOT.rglob("*.py"))


def _is_bare_relay(fn: ast.AsyncFunctionDef) -> str | None:
    """
    The view method a function relays to, passing nothing of its own.

    Returns the name when the body is one `await self._view.<name>(...)`
    whose only argument is a bare name, which is the interaction every
    callback already carries. Anything else returns None: a second
    argument, an attribute read or a fallback is the page doing work.
    """
    body = [
        node for node in fn.body
        if not (isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Constant))
    ]

    if len(body) != 1:
        return None

    statement = body[0]
    if not (isinstance(statement, ast.Expr)
            and isinstance(statement.value, ast.Await)):
        return None

    call = statement.value.value
    if not isinstance(call, ast.Call):
        return None

    target = call.func
    if not (isinstance(target, ast.Attribute)
            and isinstance(target.value, ast.Attribute)
            and target.value.attr == "_view"):
        return None

    if call.keywords or len(call.args) != 1:
        return None

    return target.attr if isinstance(call.args[0], ast.Name) else None


def _methods() -> list[tuple[str, ast.AsyncFunctionDef]]:
    found = []
    for path in MODULES:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for cls in (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)):
            found.extend(
                (f"{path.relative_to(PAGES_ROOT)}::{cls.name}.{fn.name}", fn)
                for fn in cls.body
                if isinstance(fn, ast.AsyncFunctionDef)
            )
    return found


METHODS = _methods()


def test_every_page_method_was_discovered() -> None:
    # A glob that silently matched nothing would make the case below
    # pass by never running.
    assert len(METHODS) > 3, MODULES


@pytest.mark.parametrize(
    "name,fn", METHODS, ids=[name for name, _ in METHODS]
)
def test_no_page_method_only_relays_the_interaction(
    name: str,
    fn:   ast.AsyncFunctionDef,
) -> None:
    relayed = _is_bare_relay(fn)

    assert relayed is None, (
        f"{name} does nothing but await self._view.{relayed}(interaction). "
        f"Hand the component `self._view.{relayed}` instead and delete "
        f"the method."
    )


# ── Resolution ────────────────────────────────────────────────────────────────
#
# A page names its view method as an attribute, resolved when
# `build_items` runs rather than when the module imports. A rename on
# the view side therefore surfaces at click time, which is the one risk
# in handing bound methods over.

VIEWS = {
    "binder":   BinderView,
    "catalog":  CatalogView,
    "admin":    AdminView,
    "payments": TransactionsView,
    "settings": SettingsView,
    "wishlist": WishlistView,
}


def _references() -> list[tuple[str, type, str]]:
    """Every `self._view.<name>` a page names, with the view it is on."""
    found = []

    for path in MODULES:
        relative = path.relative_to(PAGES_ROOT).as_posix()
        view     = VIEWS.get(relative.split("/")[0].removesuffix(".py"))

        if view is None:
            continue

        tree = ast.parse(path.read_text(encoding="utf-8"))
        found.extend(
            (relative, view, node.attr)
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Attribute)
            and node.value.attr == "_view"
        )

    return found


REFERENCES = _references()


def test_every_view_reference_was_discovered() -> None:
    assert len(REFERENCES) > 30, len(REFERENCES)


@pytest.mark.parametrize(
    "module,view,name",
    REFERENCES,
    ids=[f"{m}::{n}" for m, _, n in REFERENCES],
)
def test_every_view_method_a_page_names_exists(
    module: str,
    view:   type,
    name:   str,
) -> None:
    assert hasattr(view, name), (
        f"{module} hands a component {view.__name__}.{name}, which does "
        f"not exist. Nothing resolves that name until the control is "
        f"pressed."
    )
