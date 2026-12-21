from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
import re

import pytest

if TYPE_CHECKING:
    from typing import Iterator


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "icollect"

# A project import, in either form, naming the package it reaches.
_IMPORT = re.compile(
    r"^\s*(?:from\s+(icollect[\w.]*)\s+import|import\s+(icollect[\w.]*))",
    re.M,
)


def _project_imports(path: Path) -> Iterator[str]:
    """
    Every `icollect` module path imported by one file.
    """
    source = path.read_text(encoding="utf-8")
    for absolute, bare in _IMPORT.findall(source):
        yield absolute or bare


def _modules(package: str) -> list[Path]:
    """
    Every Python module under one `icollect` subpackage.
    """
    return [
        path for path in (PACKAGE / package).rglob("*.py")
        if "__pycache__" not in path.parts
    ]


# ── The Floor ─────────────────────────────────────────────────────────────────

def test_lib_imports_nothing_from_the_project_but_itself() -> None:
    # `lib/` is the shared vocabulary every stratum speaks in, so a
    # project import here would be the first cycle in the codebase.
    # This is the package's one rule and the only one a test can hold.
    offenders = [
        (path.relative_to(ROOT).as_posix(), target)
        for path in _modules("lib")
        for target in _project_imports(path)
        if not target.startswith("lib")
    ]

    assert offenders == []


def test_lib_holds_only_the_shared_vocabulary() -> None:
    # Phase 5 took logging, the pydantic helpers and the error roots out.
    # Each would come back as a module here, so the directory listing is
    # what notices. Named rather than enumerated: lib gains vocabulary
    # over time, and a full listing fails on every legitimate addition.
    evicted = {"logging", "pydantic", "errors.py"}
    present = {
        path.relative_to(PACKAGE / "lib").parts[0]
        for path in _modules("lib")
    }

    assert present & evicted == set()


def test_the_xp_curve_sits_above_data() -> None:
    # It stayed in `lib/` for as long as `PlayerLevel.level` resolved a
    # player's level from their XP: promoting the curve then would have
    # put Data on the Service stratum and cycled
    # `api/leveling/service.py` -> `database.repositories` -> `models`.
    # That property is gone, so the curve went up with it and a level is
    # only ever worked out above Data. A model growing one back is what
    # this notices.
    from database.models import PlayerLevel
    from api.leveling import calculate_level

    assert calculate_level.__module__ == "api.leveling.curve"
    assert not hasattr(PlayerLevel, "level")
    assert not hasattr(PlayerLevel, "is_max")


def test_the_error_roots_import_nothing() -> None:
    # `icollect/errors.py` is subclassed by the error modules of bot,
    # database, pools, content and the catalog, so reaching a base must
    # never pull a stratum in.
    assert list(_project_imports(PACKAGE / "errors.py")) == []


# ── The Utilities lib Gave Up ─────────────────────────────────────────────────

@pytest.mark.parametrize("package", ["utils/pydantic", "utils/logging"])
def test_the_utility_imports_nothing_but_the_error_roots(
    package: str,
) -> None:
    # Both are leaves: ten component `config.py` modules import
    # `utils.pydantic`, so anything it reached for would be
    # reached by all of them.
    reached = {
        target
        for path in _modules(package)
        for target in _project_imports(path)
    }

    assert reached <= {"errors"}, reached


def test_icollect_pydantic_is_not_the_pydantic_library() -> None:
    # Both utilities sit under `utils/` rather than at the package top
    # level, which is what lets `icollect/` go on `sys.path` without
    # shadowing the stdlib `logging` and the real pydantic. This pins
    # the half a name collision could still break.
    from pydantic import BaseModel

    from utils.pydantic import require_env

    assert BaseModel.__module__.startswith("pydantic")
    assert require_env.__module__ == "utils.pydantic.helpers"


def test_the_config_errors_sit_beside_the_base_they_subclass() -> None:
    # Not in `icollect/config/`: importing a submodule runs that
    # package's `__init__.py`, which composes every component's section,
    # so `pools/errors.py` reaching a `ConfigError` there would be
    # pools -> config -> pools.
    from errors import (
        MissingEnvironmentVariable,
        iCollectException,
        ConfigError,
    )

    assert issubclass(ConfigError, iCollectException)
    assert issubclass(MissingEnvironmentVariable, ConfigError)


def test_the_transaction_return_type_lives_with_the_transaction() -> None:
    from api.types import ServiceGenerator

    assert ServiceGenerator.__module__ == "api.types"
