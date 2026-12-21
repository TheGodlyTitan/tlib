#!/usr/bin/env python3
"""
test_checks.py — self-check for check_naming.py. Run it after editing a check.

    python test_checks.py

Writes a throwaway package to a temp dir, runs every check over it, and asserts
that each code fires exactly where it should and nowhere else. Stdlib only.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from check_naming import CHECKS, DEFAULT_ALLOWED_ATTRS, run_checks  # noqa: E402
from pkgindex import PackageIndex  # noqa: E402

# Each file maps to the codes its content must produce. Keep one violation per
# line so a code can be pinned to a line number if that ever matters.
FILES: dict[str, str] = {
    "__init__.py": '''
from demo.models import Card
from demo.rates import BulkRateLimiter, RateLimiter, Window
__all__ = ["Card", "RateLimiter", "BulkRateLimiter", "Window"]
''',
    "models.py": '''
from typing import ClassVar, Final
__all__ = ["Card", "Price"]


class Price:
    """Not exported: VIS011 on Card.price."""


class Card:
    price: Price
    name: str
    SCHEMA = {"type": "object"}                 # CAS003
    source: ClassVar[str] = "api"               # CAS002
    MAX_COPIES: Final = 4

    def __init__(self, name: str) -> None:
        self.name = name
        self.TIMEOUT = 30.0                     # CAS001
''',
    "rates.py": '''
from typing import ClassVar, Final
__all__ = ["RateLimiter", "BulkRateLimiter", "Window"]


class Window:
    """In the top-level __all__, so the annotations below don't leak a type."""


class RateLimiter:
    REQUESTS_PER_SECOND: ClassVar[int] = 10
    WINDOW: ClassVar[Window]                    # CAS005 via BulkRateLimiter
    BURST: Final = 1.0                          # CAS004 via BulkRateLimiter
    Window: ClassVar[Window]                    # not UPPERCASE: no CAS006

    def budget(self) -> float:
        return self.REQUESTS_PER_SECOND * self.BURST

    def _tick(self) -> None:
        """Class-private: this docstring deliberately omits the h-word."""


class BulkRateLimiter(RateLimiter):
    REQUESTS_PER_SECOND = 50                    # no CAS003: the base annotates it
    BURST = 2.0                                 # CAS004

    def _tick(self) -> None:                    # VIS014
        pass
''',
    "shadow.py": '''
from typing import ClassVar
__all__ = ["TCG", "Holder"]


class TCG:
    """An all-caps type name, so the attribute below really does shadow it."""


class Holder:
    TCG: ClassVar[TCG]                          # CAS006
''',
    "bad_names.py": '''
__all__ = ["Thing"]

_LIMIT = 5                                      # VIS005


class _Thing:                                   # VIS003
    def __init__(self) -> None:
        self.__token = "x"                      # VIS006


def _helper() -> None:                          # VIS004
    pass


class Thing:
    pass
''',
    "enums.py": '''
from enum import StrEnum
__all__ = ["Rarity", "Grade"]


class Rarity(StrEnum):
    COMMON = "common"                           # no CAS003: enum member
    RARE = "rare"


class Grade(Rarity):
    MINT = "mint"                               # no CAS003: enum ancestor
''',
    "reach.py": '''
from demo.rates import RateLimiter
__all__ = ["peek"]


def peek(limiter: RateLimiter) -> None:
    limiter._tick()                             # VIS013
    other = limiter                             # noqa
    print(other._tick)                          # VIS013 (suppressed below)
''',
}

# code -> (module, how many times it must fire)
EXPECTED: dict[str, tuple[str, int]] = {
    "VIS003": ("demo/bad_names.py", 1),
    "VIS004": ("demo/bad_names.py", 1),
    "VIS005": ("demo/bad_names.py", 1),
    "VIS006": ("demo/bad_names.py", 1),
    "VIS011": ("demo/models.py", 1),
    "VIS013": ("demo/reach.py", 2),
    "VIS015": ("demo/models.py", 0),
    "VIS014": ("demo/rates.py", 1),
    "CAS001": ("demo/models.py", 1),
    "CAS002": ("demo/", 2),      # Card.source, RateLimiter.Window
    "CAS003": ("demo/models.py", 1),
    "CAS004": ("demo/rates.py", 1),
    "CAS005": ("demo/rates.py", 2),   # one per bare declaration on RateLimiter
    "CAS006": ("demo/shadow.py", 1),
}


def build(root: Path) -> Path:
    pkg = root / "demo"
    pkg.mkdir()
    for name, body in FILES.items():
        (pkg / name).write_text(body.lstrip("\n"), encoding="utf-8")
    return pkg


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="naming-conventions-"))
    try:
        index = PackageIndex(build(root))
        assert not index.parse_errors, index.parse_errors
        findings = run_checks(index, set(DEFAULT_ALLOWED_ATTRS))
    finally:
        shutil.rmtree(root, ignore_errors=True)

    by_code: dict[str, list] = {}
    for f in findings:
        by_code.setdefault(f.code, []).append(f)

    failures: list[str] = []
    for code, (where, count) in EXPECTED.items():
        hits = by_code.get(code, [])
        if count == 0 and not hits:
            continue
        got = [f"{f.path.replace(chr(92), '/')}:{f.line}" for f in hits]
        if len(hits) != count:
            failures.append(f"{code}: expected {count} hit(s) in {where}, got {len(hits)} {got}")
        elif not all(h.startswith(where) for h in got):
            failures.append(f"{code}: expected hits in {where}, got {got}")

    # The enum module must be silent: its UPPERCASE members are not ClassVars.
    noise = [f for f in findings if "enums.py" in f.path]
    if noise:
        failures.append(f"enums.py should be clean, got {[(f.code, f.line) for f in noise]}")

    unknown = set(by_code) - set(CHECKS)
    if unknown:
        failures.append(f"findings carry unknown codes: {sorted(unknown)}")

    for line in failures:
        print(f"FAIL  {line}")
    if failures:
        print(f"\n{len(failures)} failure(s). Full output:")
        for f in findings:
            print(f"  {f.path}:{f.line} {f.code} {f.message[:90]}")
        return 1
    print(f"ok — {len(EXPECTED)} codes fired as expected over {len(FILES)} modules "
          f"({len(findings)} finding(s) total).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
