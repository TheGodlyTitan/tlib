#!/usr/bin/env python3
"""Self-check for check_typing: python -I test_check_typing.py.

Each rule gets a fixture that breaks it and a fixture that does not, so a
check cannot pass by firing on everything or by never firing at all.
"""

import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_typing import (
    check_aliases,
    check_annotations,
    check_returns,
    check_typevars,
    suppressions,
)

CHECKS = (check_annotations, check_returns, check_aliases, check_typevars)


def rules(source: str) -> list[str]:
    """Every rule name the checks report over one snippet of source."""
    tree = ast.parse(source)
    found: list[str] = []
    ignored = suppressions(source)

    def report(line: int, rule: str, detail: str) -> None:
        if rule not in ignored.get(line, ()):
            found.append(rule)

    for check in CHECKS:
        check(tree, report)
    return found


CASES: list[tuple[str, str, str]] = [
    # (rule, source that must fire it, source that must stay quiet)
    (
        "optional",
        "def f(a: Optional[int]) -> None: ...",
        "def f(a: int | None) -> None: ...",
    ),
    (
        "union",
        "def f(a: Union[int, str]) -> None: ...",
        "def f(a: int | str) -> None: ...",
    ),
    (
        "typing-generic",
        "def f(a: List[int]) -> None: ...",
        "def f(a: list[int]) -> None: ...",
    ),
    (
        "typing-generic",
        "def f(a: Dict[str, int]) -> None: ...",
        "def f(a: dict[str, int]) -> None: ...",
    ),
    (
        "no-return",
        "def f(a: int): ...",
        "def f(a: int) -> None: ...",
    ),
    (
        "no-return",
        "async def f(): ...",
        "async def f() -> None: ...",
    ),
    (
        "alias-form",
        "Pool = Mapping[str, int]",
        "type Pool = Mapping[str, int]",
    ),
    (
        "alias-form",
        "Key: TypeAlias = str | int",
        "type Key = str | int",
    ),
    (
        "alias-form",
        "Ids = list[int] | None",
        "type Ids = list[int] | None",
    ),
    (
        "quoted-alias",
        'type Hook = Callable[["Interaction"], None]',
        "type Hook = Callable[[Interaction], None]",
    ),
    (
        "module-typevar",
        'T = TypeVar("T", bound=Base)',
        "class Resource[T: Base]: ...",
    ),
]

QUIET = [
    # A plain value assignment is not an alias.
    "HANDLER = SomeClass",
    "LIMIT = 30",
    # A string that is not shaped like a name is a value, not a forward
    # reference. This is the false positive found on scrydex's
    # config/types.py, where a regex pattern was reported as a quoted type.
    'type URLPath = Annotated[str, Field(pattern=r"^/[^\\s?#]*$")]',
    # A call argument is metadata, even when it is identifier-shaped.
    'type Name = Annotated[str, Field(description="Card")]',
    # A nested alias body already in the right form.
    "type ListOrEmpty[T] = Annotated[list[T], BeforeValidator(none_to_empty)]",
    # A TypeVar declared inside a function body is not a module-level one.
    "def f() -> None:\n    T = TypeVar('T')",
    # Deprecated generics named but not subscripted are an import concern.
    "from typing import List",
]


def main() -> int:
    failures: list[str] = []

    for rule, bad, good in CASES:
        if rule not in rules(bad):
            failures.append(f"{rule}: did not fire on {bad!r} (got {rules(bad)})")
        if rule in rules(good):
            failures.append(f"{rule}: fired on the correct form {good!r}")

    for source in QUIET:
        if reported := rules(source):
            failures.append(f"fired {reported} on {source!r}, which breaks nothing")

    # A suppression comment silences exactly its own rule, and nothing else.
    suppressed = "def f(a: Optional[int]):  # typing: ignore[optional]\n    ..."
    if "optional" in rules(suppressed):
        failures.append("suppression did not silence 'optional'")
    if "no-return" not in rules(suppressed):
        failures.append("suppression silenced 'no-return' as well")

    for failure in failures:
        print(f"FAIL {failure}")
    total = len(CASES) * 2 + len(QUIET) + 2
    print(f"\n{total} cases, {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
