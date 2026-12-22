#!/usr/bin/env python3
"""Self-check for ``lint_docs.py``.

Asserts that each error fires on a fixture that breaks the rule and
stays quiet on one that does not, that the column limit comes from
``pyproject.toml`` rather than from the script, and that the width
check matches ruff: pragma and URL carve-outs honoured, and the doc
limit never applied to a trailing comment. Run it after editing a
check:

    python -I test_lint_docs.py

Exits 0 when every case passes, 1 on the first failure.
"""

import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import lint_docs as ld  # noqa: E402
from ruff_limits import read_limits  # noqa: E402

DOC_LIMIT = 79
CODE_LIMIT = 88

cases = 0
failures = []

FILL = "\u2500"
"""U+2500 BOX DRAWINGS LIGHT HORIZONTAL, the only banner filler."""


def run(source, limit=DOC_LIMIT):
    """Every error and review item lint_docs reports for a fixture."""
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        path = root / "fixture.py"
        path.write_text(source, encoding="utf-8")
        errors, review = [], []
        ld.check_file(path, root, limit, errors, review)
    strip = len(str(path)) + 1
    return [e[strip:] for e in errors], [r[strip:] for r in review]


def check(label, condition):
    """Record one assertion."""
    global cases
    cases += 1
    if not condition:
        failures.append(label)


def has(label, needle, source, limit=DOC_LIMIT):
    """An error mentioning ``needle`` is reported."""
    errors, _ = run(source, limit)
    check(f"{needle!r} reported for {label}",
          any(needle in e for e in errors))


def lacks(label, needle, source, limit=DOC_LIMIT):
    """No error mentioning ``needle`` is reported."""
    errors, _ = run(source, limit)
    check(f"{needle!r} not reported for {label}",
          not any(needle in e for e in errors))


def banner(name, width=DOC_LIMIT, indent=""):
    """A well-formed banner of the given width."""
    head = f"{indent}# {FILL * 2} {name} "
    return head + FILL * (width - len(head))


def test_limit_source():
    limits = read_limits(pathlib.Path(__file__))
    check("doc limit read from pyproject", limits.doc == DOC_LIMIT)
    text = (pathlib.Path(__file__).parent / "lint_docs.py").read_text(
        encoding="utf-8")
    check("lint_docs.py holds no MAX_COLS", "MAX_COLS" not in text)
    for number in ("79", "80", "88"):
        check(f"lint_docs.py states no column {number}",
              f"= {number}" not in text and f"!= {number}" not in text)


def test_columns():
    long_comment = "# " + "a" * 84
    check("the comment fixture is overlong", len(long_comment) > DOC_LIMIT)
    has("an overlong standalone comment", "86 columns",
        f'"""D."""\n\n{long_comment}\nx = 1\n')
    short = "# " + "a" * 70
    lacks("a comment that fits", "columns", f'"""D."""\n\n{short}\nx = 1\n')
    long_doc = '"""' + "Dddd " * 17 + '."""'
    check("the docstring fixture is overlong", len(long_doc) > DOC_LIMIT)
    has("an overlong docstring", "columns", f"{long_doc}\n")
    # One unbroken word is exempt, as it is to ruff.
    lacks("a single-word docstring", "columns",
          '"""' + "D" * 84 + '"""\n')


def test_ruff_carve_outs():
    pragma = "# " + "a" * 70 + "  # type: ignore[arg-type]"
    check("the pragma fixture is overlong", len(pragma) > DOC_LIMIT)
    lacks("a pragma-exempt comment", "columns",
          f'"""D."""\n\n{pragma}\nx = 1\n')
    url = "# see https://example.com/" + "p" * 60
    check("the url fixture is overlong", len(url) > DOC_LIMIT)
    lacks("a comment ending in a URL", "columns",
          f'"""D."""\n\n{url}\nx = 1\n')
    single = "#" + "a" * 90
    lacks("a single-chunk comment", "columns",
          f'"""D."""\n\n{single}\nx = 1\n')


def test_trailing_comments_are_code_lines():
    """A trailing comment answers to line-length, not to the doc limit."""
    trailing = "x = 1  # " + "a" * 74
    check("the trailing fixture is past the doc limit",
          DOC_LIMIT < len(trailing) <= CODE_LIMIT)
    lacks("a trailing comment past the doc limit", "columns",
          f'"""D."""\n\n{trailing}\n')
    over = "x = 1  # " + "a" * 90
    check("the second fixture is past the code limit", len(over) > CODE_LIMIT)
    lacks("a trailing comment past the code limit", "columns",
          f'"""D."""\n\n{over}\n')
    # Its text is still this skill's business.
    has("a trailing comment with bold", "bold",
        '"""D."""\n\nx = 1  # a **bold** claim\n')


def test_banners():
    good = banner("Parsing")
    check("the banner fixture is exactly the doc limit",
          len(good) == DOC_LIMIT)
    lacks("a well-formed banner", "banner",
          f'"""D."""\n\n\n{good}\n\nx = 1\n')
    lacks("a well-formed banner", "columns",
          f'"""D."""\n\n\n{good}\n\nx = 1\n')
    wide = banner("Parsing", width=DOC_LIMIT + 1)
    has("an 80 column banner", "banner is 80 columns",
        f'"""D."""\n\n\n{wide}\n\nx = 1\n')
    has("a one-filler opener", "banner form",
        f'"""D."""\n\n\n# {FILL} Parsing {FILL * 60}\n\nx = 1\n')
    has("an ASCII-filled banner", "em/en dash",
        '"""D."""\n\n\n# \u2014\u2014 Parsing \u2014\u2014\n\nx = 1\n')
    lacks("a plain label comment", "banner",
          '"""D."""\n\n\n# Constants\n\nx = 1\n')


def test_banner_blanks():
    good = banner("Parsing")
    has("one blank before a module banner", "1 blank before banner, want 2",
        f'"""D."""\n\n{good}\n\nx = 1\n')
    has("two blanks after a banner", "2 blank after banner, want 1",
        f'"""D."""\n\n\n{good}\n\n\nx = 1\n')
    inner = banner("Helpers", indent="    ")
    check("the indented banner is the doc limit", len(inner) == DOC_LIMIT)
    body = (
        '"""D."""\n\n\nclass C:\n'
        '    """C."""\n\n'
        f"{inner}\n\n"
        "    x = 1\n"
    )
    lacks("one blank before a class-body banner", "blank before", body)
    two = (
        '"""D."""\n\n\nclass C:\n'
        '    """C."""\n\n\n'
        f"{inner}\n\n"
        "    x = 1\n"
    )
    has("two blanks before a class-body banner",
        "2 blank before banner, want 1", two)


def test_text_rules():
    has("bold", "bold", '"""A **bold** claim."""\n')
    has("an em dash", "em/en dash", '"""A dash \u2014 here."""\n')
    has("a banned marker", "marker HACK", '"""D."""\n\n# HACK: fix later\nx = 1\n')
    lacks("an allowed marker", "marker", '"""D."""\n\n# TODO: later\nx = 1\n')
    has("a missing file reference", "missing file",
        '"""See ``docs/nope.md`` for more."""\n')


def test_review_items():
    _, review = run('"""This is deliberate."""\n')
    check("emphasis is a review item, not an error",
          any("emphasis" in r for r in review))


def main():
    for test in (
        test_limit_source,
        test_columns,
        test_ruff_carve_outs,
        test_trailing_comments_are_code_lines,
        test_banners,
        test_banner_blanks,
        test_text_rules,
        test_review_items,
    ):
        test()
    for failure in failures:
        print(f"FAIL  {failure}")
    print(f"{cases} cases, {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
