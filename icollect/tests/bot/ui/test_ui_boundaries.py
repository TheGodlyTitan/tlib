"""
The UI package draws for the cogs and never reaches back into them.

Every view and every page used to sit inside the cog whose screens it
built, which made the dependency ambiguous in both directions: a page
could read the cog's own modules, and a cog could not re-export its
view without charging every importer the whole Discord client.
`bot.ui` now owns all of them, and these are the three rules that
keep the move from eroding.

Why module level only
---------------------
Each check walks `tree.body`, so an import inside `if TYPE_CHECKING:`
is deliberately out of scope. A reference a checker reads is not an
import edge, which is what lets `views/draw.py` and `views/settings.py`
annotate against the config models their cogs validate — the same
licence `bot/embeds/draw.py` already takes.

Sibling of `test_extension_root_imports.py` and
`test_extension_import_cycle.py`, which guard the matching rules on
the other side of the boundary.
"""
from __future__ import annotations
from pathlib import Path
import ast

import pytest

UI_ROOT = Path(__file__).parents[3] / "icollect" / "bot" / "ui"

MODULES = sorted(UI_ROOT.rglob("*.py"))


def _module_level_import_targets(path: Path) -> list[str]:
    """Every absolute module named by a top-level import."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    targets = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            targets.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            if node.module:
                targets.append(node.module)
    return targets


def test_every_ui_module_was_discovered() -> None:
    # A glob that silently matched nothing would make every case below
    # pass by never running.
    assert len(MODULES) > 50, MODULES


@pytest.mark.parametrize(
    "path", MODULES, ids=lambda p: str(p.relative_to(UI_ROOT))
)
def test_no_ui_module_imports_a_cog(path: Path) -> None:
    for target in _module_level_import_targets(path):
        assert not target.startswith("bot.cogs"), (
            f"{path} imports {target} at module level. A component "
            f"renders a value a cog owns by taking it as a row, or asks "
            f"for a shape with a Protocol the cog satisfies by having "
            f"the method — never by importing the cog."
        )


@pytest.mark.parametrize(
    "path", MODULES, ids=lambda p: str(p.relative_to(UI_ROOT))
)
def test_no_ui_module_imports_the_ui_package_root(path: Path) -> None:
    for target in _module_level_import_targets(path):
        assert target != "bot.ui" and not target.startswith("bot.ui."), (
            f"{path} imports {target} at module level. Reaching the "
            f"root from inside it re-enters bot/ui/__init__.py while it "
            f"is still running, so whether it works depends on which "
            f"line of that file is executing. Import the kind package "
            f"relatively instead — `from ..selects import X`."
        )


@pytest.mark.parametrize(
    "path", MODULES, ids=lambda p: str(p.relative_to(UI_ROOT))
)
def test_no_ui_module_imports_the_bot_package_root(path: Path) -> None:
    for target in _module_level_import_targets(path):
        assert target != "bot", (
            f"{path} imports bot at module level. Only bot.<leaf> "
            f"submodules are safe to import eagerly — importing the "
            f"package root re-enters bot/__init__.py while it is still "
            f"running."
        )
