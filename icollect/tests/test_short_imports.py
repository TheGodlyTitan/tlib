from __future__ import annotations
from pathlib import Path
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "icollect"

# Importing the package is what puts `icollect/` on the path, so the
# bare spelling below is only available once this has run.
import icollect  # noqa: E402,F401


def _top_level() -> set[str]:
    """
    Every name directly under `icollect/`, as the path insert exposes
    it to a bare `import`.
    """
    return {
        path.stem if path.suffix == ".py" else path.name
        for path in PACKAGE.iterdir()
        if path.suffix == ".py" or (path.is_dir() and path.name != "__pycache__")
    } - {"__init__", "__main__"}


# ── The Rule The Path Insert Buys ─────────────────────────────────────────────

def test_no_stratum_shadows_the_standard_library() -> None:
    # `icollect/` sits at `sys.path[0]`, so a package here named for a
    # stdlib module replaces it for the whole process — the failure
    # that put `logging` and `pydantic` under `utils/`.
    assert _top_level() & set(sys.stdlib_module_names) == set()


def test_no_stratum_shadows_a_dependency() -> None:
    from importlib.metadata import distributions

    installed = {
        name.removesuffix(".py")
        for dist in distributions()
        for name in (dist.read_text("top_level.txt") or "").split()
    }

    assert _top_level() & installed == set()


@pytest.mark.parametrize("name", ("logging", "pydantic"))
def test_the_shadowed_names_still_resolve_outside_the_package(
    name: str,
) -> None:
    module = __import__(name)

    assert "icollect" not in (module.__file__ or "")


# ── The Short Spelling ────────────────────────────────────────────────────────

def test_a_stratum_imports_by_its_bare_name() -> None:
    from bot.ui import Page
    from api.accounts import AccountStatus
    from utils.pydantic import Range

    assert Page.__module__.startswith("bot.ui")
    assert AccountStatus.ACTIVE
    assert Range


def test_the_package_config_wins_over_the_yaml_directory() -> None:
    # The repo root carries a bare `config/` of YAML. Without the path
    # insert landing at position 0 it would win as a namespace package.
    import config

    assert (config.__file__ or "").endswith(
        str(Path("icollect") / "config" / "__init__.py")
    )


def test_nothing_imports_a_stratum_by_its_long_path() -> None:
    # `from icollect.lib.enums import Currency` and `from lib.enums
    # import Currency` load the same file as two modules, so the two
    # `Currency` classes fail `isinstance` against each other. One
    # module in `lib/types/` spelled it the long way and config
    # validation rejected its own currencies.
    import re

    pattern = re.compile(r"^[ \t]*(?:from|import) icollect\.", re.MULTILINE)
    offenders = [
        str(path.relative_to(ROOT))
        for directory in (PACKAGE, ROOT / "tests")
        for path in directory.rglob("*.py")
        if pattern.search(path.read_text(encoding="utf-8"))
    ]

    assert offenders == []
