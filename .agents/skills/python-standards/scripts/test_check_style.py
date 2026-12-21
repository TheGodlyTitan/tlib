#!/usr/bin/env python3
"""
Self-check for `check_style.py` and `ruff_limits.py`.

Asserts that each rule fires on a fixture that breaks it and stays
quiet on one that does not, that the column limits come from
`pyproject.toml` rather than from the scripts, and that the width
checks agree with ruff on the pragma, URL and trailing-comment
carve-outs. Run it after editing a check:

    python test_checks.py

Exits 0 when every case passes, 1 on the first failure.
"""

from __future__ import annotations

import sys
import tempfile
from argparse import Namespace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_style as cs  # noqa: E402
import ruff_limits as rl  # noqa: E402

CODE_LIMIT = 88
DOC_LIMIT = 79
TARGET = 80

cases = 0
failures: list[str] = []


def found(source: str, **options) -> set[tuple[int, str]]:
    """Every (line, rule) `check_style` reports for a fixture."""
    args = Namespace(
        limit=options.get("limit", CODE_LIMIT),
        target=options.get("target", TARGET),
        exempt=options.get("exempt", set()),
        align_all=options.get("align_all", False),
    )
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "fixture.py"
        path.write_text(source, encoding="utf-8")
        results: list[cs.Finding] = []
        if not cs.check_file(path, args, results):
            raise AssertionError("fixture did not parse")
    return {(f.line, f.rule) for f in results}


def check(label: str, condition: bool) -> None:
    """Record one assertion."""
    global cases
    cases += 1
    if not condition:
        failures.append(label)


def fires(label: str, rule: str, source: str, **options) -> None:
    """The rule is reported somewhere in the fixture."""
    hits = {r for _, r in found(source, **options)}
    check(f"{rule} fires on {label}", rule in hits)


def quiet(label: str, rule: str, source: str, **options) -> None:
    """The rule is not reported anywhere in the fixture."""
    hits = {r for _, r in found(source, **options)}
    check(f"{rule} quiet on {label}", rule not in hits)


HEAD = '"""Fixture."""\n\n'


def body(*statements: str) -> str:
    """A parseable module around the given lines."""
    return HEAD + "\n".join(statements) + "\n"


# -- limits come from pyproject.toml, not from the scripts -------------

def test_limits() -> None:
    limits = rl.read_limits(Path(__file__))
    check("line-length read from pyproject", limits.code == CODE_LIMIT)
    check("max-doc-length read from pyproject", limits.doc == DOC_LIMIT)
    check("target is one past the doc limit", limits.target == TARGET)
    check("limits name their source", limits.source.name == "pyproject.toml")
    source = Path(__file__).read_text(encoding="utf-8")
    script = (Path(__file__).parent / "check_style.py").read_text(
        encoding="utf-8",
    )
    helper = (Path(__file__).parent / "ruff_limits.py").read_text(
        encoding="utf-8",
    )
    for name, text in (("check_style.py", script), ("ruff_limits.py", helper)):
        for number in ("88", "80", "79"):
            check(
                f"{name} states no column {number}",
                f"= {number}" not in text and f"!= {number}" not in text,
            )
    check("the self-check is the only place naming them", "88" in source)


# -- width, and the carve-outs it shares with ruff ---------------------

def test_width() -> None:
    long_code = "x = " + '"' + "a" * 95 + '"'
    fires("a 100 column code line", "long-line", body(long_code))
    quiet(
        "a code line that fits once its pragma is dropped",
        "long-line",
        body("y = 1  # type: ignore[assignment]" + " " * 0),
    )
    pragma = "zz = " + '"' + "a" * 80 + '"' + "  # type: ignore[assignment]"
    check("the pragma fixture is overlong", len(pragma) > CODE_LIMIT)
    quiet("a pragma-exempt code line", "long-line", body(pragma))
    url = "url = " + '"https://example.com/' + "p" * 70 + '"'
    check("the url fixture is overlong", len(url) > CODE_LIMIT)
    quiet("a line ending in a URL", "long-line", body(url))
    single = "x" * 95
    check("the single-chunk fixture is overlong", len(single) > CODE_LIMIT)
    quiet("a single-chunk line", "long-line", body(single))
    wide = "w = " + '"' + "a" * 78 + '"'
    check("the wide fixture is 84 columns", len(wide) == 84)
    fires("a line past the target", "wide-line", body(wide))
    quiet("a line past the target", "long-line", body(wide))


def test_prose_is_not_measured() -> None:
    """lint_docs.py owns standalone comments; this script owns code."""
    comment = "# " + "a" * 84
    check("the comment fixture is past the doc limit", len(comment) > DOC_LIMIT)
    quiet("a standalone comment", "long-line", body(comment, "x = 1"))
    quiet("a standalone comment", "wide-line", body(comment, "x = 1"))
    doc = HEAD.replace("Fixture.", "D" * 84)
    quiet("a docstring line", "long-line", doc + "x = 1\n")
    # A trailing comment sits on a code line, so the code limit governs.
    trailing = "x = 1  # " + "a" * 82
    check("the trailing fixture is overlong", len(trailing) > CODE_LIMIT)
    fires("a trailing comment past the code limit", "long-line", body(trailing))
    short = "x = 1  # " + "a" * 74
    check("the short trailing fixture fits 88", len(short) <= CODE_LIMIT)
    quiet(
        "a trailing comment inside the code limit",
        "long-line",
        body(short),
    )


def test_whitespace() -> None:
    fires("a trailing space", "trailing-space", body("x = 1 "))
    quiet("a clean line", "trailing-space", body("x = 1"))
    fires("a tab", "tab", body("x\t= 1"))
    quiet("spaces", "tab", body("x = 1"))
    fires("a space before a bracket", "bracket-space", body("f = ( 1, 2)"))
    fires("a space before a comma", "bracket-space", body("f = (1 , 2)"))
    quiet("tight brackets", "bracket-space", body("f = (1, 2)"))
    fires(
        "a backslash continuation",
        "continuation",
        body("x = 1 + \\", "    2"),
    )
    quiet("parentheses", "continuation", body("x = (1 +", "     2)"))


def test_commas() -> None:
    missing = body("values = [", '    "a",', '    "b"', "]")
    fires("a missing trailing comma", "trailing-comma", missing)
    closed = body("values = [", '    "a",', '    "b",', "]")
    quiet("a closed list", "trailing-comma", closed)
    fires("a one-line list", "extra-comma", body('values = ["a", "b",]'))
    quiet("a one-line list", "extra-comma", body('values = ["a", "b"]'))
    quiet("a one element tuple", "extra-comma", body('names = ("a",)'))
    quiet(
        "a call taking one generator",
        "extra-comma",
        body("total = sum(", "    len(n) for n in names", ")"),
    )


def test_strings() -> None:
    fires("single quotes", "quote", body("x = 'a'"))
    quiet("a single-quoted string holding a double", "quote", body(
        "x = 'say \"hi\"'",
    ))
    quiet("double quotes", "quote", body('x = "a"'))
    fires("a literal sum", "str-concat", body('x = "a" + "b"'))
    fires("join over literals", "str-concat", body('x = "".join(["a", "b"])'))
    quiet("implicit concatenation", "str-concat", body('x = (', '    "a"',
                                                       '    "b"', ')'))
    quiet("join over a name", "str-concat", body('x = ", ".join(names)'))
    fires("a percent template", "str-format", body('x = "%s" % name'))
    fires("a format call", "str-format", body('x = "{}".format(name)'))
    quiet("an f-string", "str-format", body('x = f"{name}"'))
    quiet(
        "a logging template passed separately",
        "str-format",
        body('LOG.info("Loaded %s records", count)'),
    )


def test_alignment() -> None:
    bad_kwargs = body(
        "handler = FileHandler(",
        "    filename = path,",
        '    mode = "a",',
        ")",
    )
    fires("a misaligned keyword block", "kwarg-align", bad_kwargs)
    good_kwargs = body(
        "handler = FileHandler(",
        "    filename = path,",
        '    mode     = "a",',
        ")",
    )
    quiet("an aligned keyword block", "kwarg-align", good_kwargs)
    packed = body("delta = timedelta(hours=1, minutes=30)")
    quiet("packed arguments", "kwarg-align", packed)
    positional = body(
        "items = sorted(",
        "    values,",
        "    key = len,",
        "    reverse = True,",
        ")",
    )
    quiet("a positional-led call", "kwarg-align", positional)
    fires(
        "a positional-led call under --align-all",
        "kwarg-align",
        positional,
        align_all=True,
    )
    quiet("an exempt call", "kwarg-align", bad_kwargs, exempt={"FileHandler"})

    fires(
        "a misaligned assignment run",
        "assign-align",
        body("self.path = path", "self.timeout = timeout"),
    )
    quiet(
        "an aligned assignment run",
        "assign-align",
        body("self.path    = path", "self.timeout = timeout"),
    )
    quiet(
        "a run broken by a blank line",
        "assign-align",
        body("path = 1", "", "timeout = 2"),
    )
    quiet("a lone assignment", "assign-align", body("path = 1"))

    fires(
        "a misaligned parameter list",
        "param-align",
        body("def f(", "    path: Path,", "    timeout: float,", ") -> None:",
             "    return None"),
    )
    quiet(
        "an aligned parameter list",
        "param-align",
        body("def f(", "    path:    Path,", "    timeout: float,",
             ") -> None:", "    return None"),
    )
    quiet(
        "an aligned call that is not a def",
        "param-align",
        body("x = dict(", '    path="a",', '    timeout="b",', ")"),
    )


def test_judgment_warnings() -> None:
    fires(
        "a two-hop chain passed as an argument",
        "chain-arg",
        body("entries = sorted(self.path.parent)"),
    )
    quiet(
        "a one-hop chain",
        "chain-arg",
        body("entries = sorted(self.items)"),
    )
    quiet(
        "a chain as the receiver",
        "chain-arg",
        body("x = self.queue.inner.join()"),
    )
    raising = body(
        "class C:",
        "    @property",
        "    def total(self):",
        "        raise ValueError",
    )
    fires("a property that raises", "property-io", raising)
    quiet(
        "a property that reads held state",
        "property-io",
        body("class C:", "    @property", "    def total(self):",
             "        return self._total"),
    )


def test_suppression() -> None:
    line = "x = 1 "
    fires("a trailing space", "trailing-space", body(line))
    quiet(
        "a suppressed trailing space",
        "trailing-space",
        body("x = 1   # style: ignore[trailing-space] -- deliberate"),
    )
    check(
        "a suppression names one rule only",
        ("tab" in {r for _, r in found(body("x\t= 1  # style: ignore[quote]"))}),
    )


def test_severity() -> None:
    check(
        "wide-line is advisory",
        "wide-line" in cs.WARNINGS and "long-line" not in cs.WARNINGS,
    )
    check(
        "every rule names a section",
        set(cs.SECTIONS) >= cs.WARNINGS,
    )


def main() -> int:
    for test in (
        test_limits,
        test_width,
        test_prose_is_not_measured,
        test_whitespace,
        test_commas,
        test_strings,
        test_alignment,
        test_judgment_warnings,
        test_suppression,
        test_severity,
    ):
        test()
    for failure in failures:
        print(f"FAIL  {failure}")
    print(f"{cases} cases, {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
