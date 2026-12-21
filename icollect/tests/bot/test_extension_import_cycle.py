"""
Extensions reach into `bot` by leaf, never by the package root.

`icollect/bot/config/bot.py` used to import
`bot.cogs.{accounts,admin,draw}` at module level, closing a
real bot <-> extensions cycle: safe only because every extensions -> bot
edge already targeted a leaf submodule (`bot.embeds`, `bot.ui`, ...)
rather than the package root, which is the only reason importing a
still-initialising `bot` never raised. That coupling has since
moved to `icollect/config.py` (the composition root), so the cycle no
longer exists on that path — but nothing stops a future extension from
reintroducing it by doing `from bot import BotClient` instead of
reaching for the leaf it actually needs, and that would break the moment
some future import order put it ahead of `bot`'s own definitions.
This is the guard for that.
"""
from __future__ import annotations
from pathlib import Path
import ast

import pytest

EXTENSIONS_ROOT = Path(__file__).parents[2] / "icollect" / "bot" / "cogs"


def _module_level_import_targets(path: Path) -> list[str]:
    """Every module named by a top-level (not `setup()`-deferred) import."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    targets = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            targets.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            targets.append(node.module)
    return targets


@pytest.mark.parametrize(
    "path",
    sorted(EXTENSIONS_ROOT.rglob("*.py")),
    ids=lambda p: str(p.relative_to(EXTENSIONS_ROOT)),
)
def test_no_extension_module_eagerly_imports_the_bot_package_root(path: Path) -> None:
    for target in _module_level_import_targets(path):
        assert target != "bot", (
            f"{path} imports bot at module level. Only "
            f"bot.<leaf> submodules are safe to import eagerly — "
            f"importing the package root re-enters bot/__init__.py while "
            f"it is still running."
        )
