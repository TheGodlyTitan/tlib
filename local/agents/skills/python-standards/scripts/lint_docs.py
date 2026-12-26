#!/usr/bin/env python3
"""Check docstrings and comments against the skill's mechanical rules.

Usage: python -I lint_docs.py PATH [PATH ...] [--root DIR]

Scans only docstrings (and other bare string-literal statements) and
``#`` comments, never code. File paths named in them are resolved
against --root, which defaults to the current directory. Exits 1 when
any error is found; review items are printed but do not fail.

The column limit is ``[tool.ruff.lint.pycodestyle] max-doc-length`` in
``pyproject.toml``, read through ``ruff_limits.py`` beside this
script. That module also supplies ruff's pragma, URL and
single-chunk carve-outs, so this script and ``check_style.py``
cannot return opposite verdicts on one line, and neither reports a
line ruff accepts. A trailing comment sits on a code line and is
measured by ``line-length`` instead, so the doc limit is not applied to
it here.
"""

import argparse
import ast
import io
import pathlib
import re
import sys
import tokenize

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from ruff_limits import LimitsError, accepts, read_limits  # noqa: E402

SKIP_DIRS = {"__pycache__", ".git", ".venv", "venv", ".tox", "build",
             "dist", "node_modules", ".mypy_cache", ".pytest_cache"}
"""Directory names never descended into."""

ALLOWED_MARKERS = {"TODO", "FIXME", "NOTE"}

ERROR_PATTERNS = [
    (re.compile(r"[–—]"), "em/en dash, use ASCII --"),
    (re.compile(r"\*\*[^*\s][^*]*?\*\*"), "bold"),
]

REVIEW_PATTERNS = [
    (re.compile(p, re.IGNORECASE), why) for p, why in [
        (r"\bdeliberate(ly)?\b", "emphasis"),
        (r"\bload-bearing\b", "emphasis"),
        (r"\bon purpose\b", "emphasis"),
        (r"\bthe point\b", "emphasis"),
        (r"\bmeasured\b", "how a fact was found"),
        (r"\bno longer\b", "history"),
        (r"\bused to\b", "history"),
        (r"\bthis removes\b", "history"),
    ]
]

MARKER = re.compile(r"#\s*([A-Z]{3,})\b\s*[:(]")
PATH_REF = re.compile(
    r"``([\w.\-/]+\.(?:md|rst|txt|py|toml|ya?ml|json|cfg|ini))``")

HEADER_MARK = re.compile(r"^ *# ─")
"""Anything trying to be a section banner."""

HEADER = re.compile(r"^(?P<indent> *)# ── (?P<name>[^─]+?) ─+$")
"""A well-formed banner: two fillers, the name, then filler to the edge."""


def doc_lines(source: str) -> set[int]:
    """Return the 1-based line numbers covered by bare string statements."""
    lines: set[int] = set()
    for node in ast.walk(ast.parse(source)):
        if (isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)):
            lines.update(range(node.lineno, node.end_lineno + 1))
    return lines


def class_body_lines(source: str) -> set[int]:
    """Return the 1-based line numbers inside a class body."""
    lines: set[int] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ClassDef) and node.body:
            lines.update(range(node.body[0].lineno, node.end_lineno + 1))
    return lines


def comment_lines(source: str) -> dict[int, str]:
    """Return each line holding a ``#`` comment, mapped to the comment."""
    found: dict[int, str] = {}
    tokens = tokenize.generate_tokens(io.StringIO(source).readline)
    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            found[tok.start[0]] = tok.string
    return found


def standalone(line: str, comment: str) -> bool:
    """Whether a comment is the only thing on its line."""
    return line.strip() == comment.strip()


def check_banner(
    lines: list[str],
    number: int,
    in_class: bool,
    limit: int,
    errors: list[str],
    where: str,
) -> None:
    """Check one section banner's form, width and surrounding blanks."""
    line = lines[number - 1]
    match = HEADER.match(line)
    if not match:
        errors.append(f"{where}: banner form, see Section banners")
        return
    if len(line) != limit:
        errors.append(f"{where}: banner is {len(line)} columns, want {limit}")
    before = 0
    j = number - 2
    while j >= 0 and not lines[j].strip():
        before += 1
        j -= 1
    want = 1 if in_class else 2
    if before != want:
        errors.append(f"{where}: {before} blank before banner, want {want}")
    after = 0
    j = number
    while j < len(lines) and not lines[j].strip():
        after += 1
        j += 1
    if after != 1:
        errors.append(f"{where}: {after} blank after banner, want 1")


def check_file(path: pathlib.Path, root: pathlib.Path, limit: int,
               errors: list[str], review: list[str]) -> None:
    source = path.read_text(encoding="utf-8")
    try:
        docs = doc_lines(source)
        in_class = class_body_lines(source)
        comments = comment_lines(source)
    except (SyntaxError, tokenize.TokenError) as e:
        errors.append(f"{path}: cannot parse: {e}")
        return

    lines = source.splitlines()
    for n, line in enumerate(lines, start=1):
        in_doc = n in docs
        comment = comments.get(n)
        if not in_doc and comment is None:
            continue
        # A trailing comment on a code line: check only the comment text.
        text = line if in_doc else comment
        where = f"{path}:{n}"
        alone = in_doc or standalone(line, comment)

        # A trailing comment's width is governed by the code limit, which
        # check_style.py applies. Only measure what this skill owns.
        if alone and not accepts(line, limit):
            errors.append(f"{where}: {len(line)} columns")
        if comment is not None and alone and HEADER_MARK.match(line):
            check_banner(lines, n, n in in_class, limit, errors, where)
        for pattern, why in ERROR_PATTERNS:
            if pattern.search(text):
                errors.append(f"{where}: {why}")
        if comment:
            m = MARKER.match(comment)
            if m and m.group(1) not in ALLOWED_MARKERS:
                errors.append(f"{where}: marker {m.group(1)}")
        for ref in PATH_REF.findall(text):
            if "/" in ref and not (root / ref).exists():
                errors.append(f"{where}: missing file {ref}")
        reasons = sorted({why for pattern, why in REVIEW_PATTERNS
                          if pattern.search(text)})
        if reasons:
            review.append(f"{where}: {', '.join(reasons)}: {text.strip()}")


def iter_files(paths: list[str]) -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    for p in map(pathlib.Path, paths):
        if p.is_dir():
            files.extend(
                f for f in sorted(p.rglob("*.py"))
                if not SKIP_DIRS.intersection(f.relative_to(p).parts))
        elif p.is_file():
            files.append(p)
        else:
            print(f"not found: {p}", file=sys.stderr)
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--root", default=".", type=pathlib.Path,
                        help="directory that file references resolve "
                             "against")
    args = parser.parse_args()

    try:
        limits = read_limits(pathlib.Path(args.paths[0]))
    except LimitsError as e:
        print(f"cannot read limits: {e}", file=sys.stderr)
        return 2

    errors: list[str] = []
    review: list[str] = []
    files = iter_files(args.paths)
    for f in files:
        check_file(f, args.root, limits.doc, errors, review)

    for e in errors:
        print(f"ERROR  {e}")
    for r in review:
        print(f"REVIEW {r}")
    print(f"{len(files)} files, {len(errors)} errors, "
          f"{len(review)} review items (doc limit {limits.doc})")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
