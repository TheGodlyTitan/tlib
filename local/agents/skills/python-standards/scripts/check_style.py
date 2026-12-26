#!/usr/bin/env python3
"""
Check the mechanical rules of the layout standard.

Reports only what is decidable from the text. Which of two spellings a
reader finds clearer, and whether an extracted local is well named, need
judgment and are left to the checklist.

Column numbers come from `pyproject.toml` by way of `ruff_limits.py`:
`line-length` is the hard limit, and `max-doc-length` sets the advisory
target one column above it. Nothing here states a column of its own,
and nothing here reports a line ruff accepts.

Standalone comments and docstrings are not measured: `lint_docs.py` in
``references/docs.md`` owns those lines, at the doc limit. A trailing
comment sits on a code line and is measured here.

One blind spot: a missing comma that collapsed a one element tuple into
a plain value leaves no item list behind, so nothing here can see it.

Usage:
    python check_style.py [PATH ...] [--strict] [--limit N] [--target N]
                          [--align-all] [--align-exempt NAME,NAME]
                          [--format text|json]

Exit codes:
    0  nothing reported, or warnings without --strict
    1  errors, or findings with --strict
    2  a path does not exist, a file does not parse, or no limits
"""

from __future__ import annotations

import argparse
import ast
import io
import json
import re
import sys
import tokenize
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ruff_limits import LimitsError, accepts, read_limits  # noqa: E402

KWARG = re.compile(
    r"^(?P<indent> *)(?P<name>[a-z_][a-z0-9_]*)(?P<gap> *)=(?!=) *\S.*,$",
)
ASSIGN = re.compile(
    r"^(?P<indent> *)(?P<name>[A-Za-z_][A-Za-z0-9_.]*)(?P<gap> *)"
    r"=(?!=) *\S.*(?<![,\\({\[])$",
)
PARAM = re.compile(
    r"^(?P<indent> *)(?P<name>[A-Za-z_][A-Za-z0-9_]*)(?P<pre> *):"
    r"(?P<gap> +)(?P<type>\S.*),$",
)
# A second `key=` on the same line means the arguments are packed, which
# has no column to align to.
PACKED   = re.compile(r", +[A-Za-z_][A-Za-z0-9_]*(?: *)=(?!=)")
OPENER   = re.compile(r"(?:(?P<call>[A-Za-z_][A-Za-z0-9_.]*) *)?\($")
DEF      = re.compile(r"^ *(?:async +)?def +")
SUPPRESS = re.compile(r"#\s*style:\s*ignore\[(?P<rules>[a-z0-9_,\- ]+)\]")

IO_CALLS = frozenset(
    {
        "open",
        "connect",
        "execute",
        "fetch",
        "request",
        "commit",
        "read_text",
        "write_text",
        "read_bytes",
        "write_bytes",
        "sleep",
    },
)
"""Call names a property has no business reaching for."""

# Rule name -> the SKILL.md section that explains it.
SECTIONS = {
    "long-line":      "Column Limit",
    "wide-line":      "Column Limit",
    "continuation":   "Column Limit",
    "kwarg-align":    "Alignment",
    "assign-align":   "Alignment",
    "param-align":    "Alignment",
    "trailing-comma": "Trailing Commas",
    "extra-comma":    "Trailing Commas",
    "quote":          "Strings",
    "str-concat":     "Strings",
    "str-format":     "Strings",
    "trailing-space": "Whitespace",
    "tab":            "Whitespace",
    "bracket-space":  "Whitespace",
    "chain-arg":      "Variable Extraction",
    "property-io":    "Properties",
}

WARNINGS = frozenset(
    {"wide-line", "bracket-space", "chain-arg", "property-io"},
)
"""Advisory rules. Everything else is an error."""


class Finding:
    """One reported line, with the rule it broke."""

    __slots__ = ("detail", "line", "path", "rule")

    def __init__(self, path: Path, line: int, rule: str, detail: str) -> None:
        self.path   = path
        self.line   = line
        self.rule   = rule
        self.detail = detail

    @property
    def severity(self) -> str:
        """Either `error` or `warning`."""
        return "warning" if self.rule in WARNINGS else "error"

    def as_dict(self) -> dict[str, object]:
        """The finding as one JSON object."""
        return {
            "path": self.path.as_posix(),
            "line": self.line,
            "rule": self.rule,
            "severity": self.severity,
            "detail": self.detail,
            "section": SECTIONS[self.rule],
        }


def scan_tokens(source: str):
    """
    Line numbers inside a multi-line string, every STRING token, every
    comment line holding nothing else, the suppressions declared on each
    line, and every token.
    """
    covered: set[int] = set()
    strings: list[tokenize.TokenInfo] = []
    comment_only: set[int] = set()
    suppressed: dict[int, set[str]] = {}
    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    for token in tokens:
        if token.type == tokenize.STRING:
            strings.append(token)
            if token.end[0] > token.start[0]:
                covered.update(range(token.start[0] + 1, token.end[0] + 1))
        elif token.type == tokenize.COMMENT:
            if not token.line[: token.start[1]].strip():
                comment_only.add(token.start[0])
            match = SUPPRESS.search(token.string)
            if match:
                names = {
                    name.strip()
                    for name in match.group("rules").split(",")
                    if name.strip()
                }
                suppressed.setdefault(token.start[0], set()).update(names)
    return covered, strings, comment_only, suppressed, tokens


def doc_statement_lines(tree: ast.AST) -> set[int]:
    """Line numbers covered by a bare string-literal statement."""
    lines: set[int] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            lines.update(range(node.lineno, (node.end_lineno or 0) + 1))
    return lines


def item_lists(tree: ast.AST):
    """
    Every bracketed item list in the module, as (node, elements). An
    import list is absent on purpose: the import block has its own
    standard. A comprehension has no item list, so it never appears,
    and neither does a call whose one argument is a bare generator: the
    generator's own span covers that call's parentheses, so the comma
    after the call would read as the generator's own.
    """
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if len(node.args) == 1 and isinstance(
                node.args[0], ast.GeneratorExp,
            ) and not node.keywords:
                continue
            yield node, [*node.args, *node.keywords]
        elif isinstance(node, (ast.List, ast.Set, ast.Tuple)):
            yield node, list(node.elts)
        elif isinstance(node, ast.Dict):
            yield node, [v for v in node.values if v is not None]
        elif isinstance(node, ast.arguments):
            yield node, [
                *node.posonlyargs,
                *node.args,
                *node.kwonlyargs,
                *[a for a in (node.vararg, node.kwarg) if a],
                *node.defaults,
                *[d for d in node.kw_defaults if d],
            ]


def first_char_after(lines: list[str], line: int, col: int) -> tuple[str, int]:
    """
    The next meaningful character after a position, and its line. `col`
    is an ast column offset, which counts UTF-8 bytes rather than
    characters, so the first line is sliced as bytes.
    """
    for i in range(line - 1, len(lines)):
        if i == line - 1:
            tail = lines[i].encode("utf-8")[col:]
            text = tail.decode("utf-8", "replace")
        else:
            text = lines[i]
        text = text.split("#", 1)[0]
        if text.strip():
            return text.strip()[0], i + 1
    return "", line


def check_commas(lines: list[str], tree: ast.AST, report) -> None:
    """A multi-line construct ends with a comma, a one-line one does not."""
    seen: set[tuple[int, int]] = set()
    for node, items in item_lists(tree):
        if not items:
            continue
        last = max(
            items,
            key=lambda n: (n.end_lineno or 0, n.end_col_offset or 0),
        )
        char, line = first_char_after(
            lines, last.end_lineno, last.end_col_offset,
        )
        one_line = getattr(node, "lineno", 0) == getattr(node, "end_lineno", 1)
        if char == ",":
            # A one element tuple is a tuple only because of the comma.
            lone_tuple = isinstance(node, ast.Tuple) and len(items) == 1
            if one_line and not lone_tuple:
                report(line, "extra-comma", lines[line - 1].strip()[:48])
            continue
        if char not in ")]}":
            continue
        # The closer shares the last item's line, so the tail is written
        # inline and carries no comma.
        if line == last.end_lineno:
            continue
        if (line, last.end_lineno) in seen:
            continue
        seen.add((line, last.end_lineno))
        report(line, "trailing-comma", lines[last.end_lineno - 1].strip()[:48])


def check_quotes(strings, report) -> None:
    """Double quotes, unless a double quote is inside the string."""
    for token in strings:
        body = token.string.lstrip("fFrRbBuU")
        if not body.startswith("'"):
            continue
        if body.startswith("'" * 3):
            report(token.start[0], "quote", "triple single quotes")
        elif '"' not in body:
            report(token.start[0], "quote", body[:40])


def literal_strings(node: ast.AST) -> bool:
    """Whether every element of a sequence node is a string literal."""
    if not isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return False
    return bool(node.elts) and all(
        isinstance(e, ast.Constant) and isinstance(e.value, str)
        for e in node.elts
    )


def is_literal_str(node: ast.AST) -> bool:
    """Whether a node is a string literal."""
    return isinstance(node, ast.Constant) and isinstance(node.value, str)


def check_strings(tree: ast.AST, report) -> None:
    """Concatenation and interpolation written the wrong way."""
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            if is_literal_str(node.left) and is_literal_str(node.right):
                report(node.lineno, "str-concat", "+ between literals")
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            if is_literal_str(node.left):
                report(node.lineno, "str-format", "% template")
        elif isinstance(node, ast.Call) and isinstance(
            node.func, ast.Attribute,
        ):
            attr = node.func.attr
            if attr == "join" and len(node.args) == 1:
                if literal_strings(node.args[0]):
                    report(node.lineno, "str-concat", "join over literals")
            elif attr == "format" and is_literal_str(node.func.value):
                report(node.lineno, "str-format", ".format call")


def chain_depth(node: ast.AST) -> int:
    """How many attribute hops a chain makes, or 0 if it holds a call."""
    depth = 0
    while isinstance(node, ast.Attribute):
        depth += 1
        node = node.value
    return depth if isinstance(node, ast.Name) else 0


def check_chains(tree: ast.AST, report) -> None:
    """An attribute chain two hops deep passed straight as an argument."""
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        passed = [*node.args, *[kw.value for kw in node.keywords]]
        for arg in passed:
            if isinstance(arg, ast.Attribute) and chain_depth(arg) >= 2:
                report(arg.lineno, "chain-arg", ast.unparse(arg)[:48])


def called_name(node: ast.expr) -> str:
    """The bare name a call reaches for, attribute or plain."""
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    return ""


def check_properties(tree: ast.AST, report) -> None:
    """A property that awaits, raises or reaches outside the object."""
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        decorators = {
            d.id for d in node.decorator_list if isinstance(d, ast.Name)
        }
        if "property" not in decorators:
            continue
        for inner in ast.walk(node):
            if isinstance(inner, ast.Await):
                report(inner.lineno, "property-io", f"{node.name} awaits")
            elif isinstance(inner, ast.Raise):
                report(inner.lineno, "property-io", f"{node.name} raises")
            elif isinstance(inner, ast.Call):
                name = called_name(inner.func)
                if name in IO_CALLS:
                    report(
                        inner.lineno,
                        "property-io",
                        f"{node.name} calls {name}",
                    )


SKIP_TOKENS = frozenset(
    {
        tokenize.NL,
        tokenize.NEWLINE,
        tokenize.INDENT,
        tokenize.DEDENT,
        tokenize.COMMENT,
    },
)


def check_spacing(tokens, report) -> None:
    """No space inside a bracket, and none before a comma or a colon."""
    previous = None
    for token in tokens:
        if token.type in SKIP_TOKENS:
            continue
        if previous is not None and previous.end[0] == token.start[0]:
            was_op = previous.type == tokenize.OP
            is_op  = token.type == tokenize.OP
            gap    = token.start[1] - previous.end[1]
            opens  = was_op and previous.string in "([{"
            closes = is_op and token.string in ")]}"
            punct  = is_op and token.string in {",", ":"}
            if gap > 0 and closes:
                report(
                    token.start[0],
                    "bracket-space",
                    f"space before {token.string}",
                )
            elif gap > 0 and opens:
                report(
                    previous.start[0],
                    "bracket-space",
                    f"space after {previous.string}",
                )
            elif gap > 0 and punct:
                report(
                    token.start[0],
                    "bracket-space",
                    f"space before {token.string}",
                )
        previous = token


def opener_above(lines: list[str], index: int) -> tuple[str, bool, int]:
    """
    The call name whose bracket opened above line `index` (0 based),
    whether its first argument line is positional, and the opener's own
    index.
    """
    for j in range(index - 1, max(index - 40, -1), -1):
        match = OPENER.search(lines[j].rstrip())
        if not match:
            continue
        name  = (match.group("call") or "").rsplit(".", 1)[-1]
        first = lines[j + 1].strip() if j + 1 < len(lines) else ""
        positional = bool(first) and not re.match(
            r"^(?:self\b|\*|[a-z_][a-z0-9_]* *=(?!=))", first,
        )
        return name, positional, j
    return "", False, -1


def group_runs(lines: list[str], covered: set[int], pattern, reject=None):
    """Runs of two or more consecutive matching lines at one indent."""
    run: list[tuple[int, re.Match[str]]] = []
    for i, line in enumerate(lines, 1):
        match = None if i in covered else pattern.match(line)
        if match is not None and reject is not None and reject(line, match):
            match = None
        if match is None:
            if len(run) > 1:
                yield run
            run = []
            continue
        same = run and len(match.group("indent")) == len(
            run[0][1].group("indent"),
        )
        if run and not same:
            if len(run) > 1:
                yield run
            run = []
        run.append((i, match))
    if len(run) > 1:
        yield run


def check_kwarg_runs(
    lines, covered, exempt, report, align_all: bool = False,
) -> None:
    """One keyword argument per line is spaced and aligned."""

    def reject(line: str, match: re.Match[str]) -> bool:
        return bool(PACKED.search(line)) or ":" in line.split("=", 1)[0]

    for run in group_runs(lines, covered, KWARG, reject):
        name, positional, _ = opener_above(lines, run[0][0] - 1)
        if name in exempt or (positional and not align_all):
            continue
        want = max(len(m.group("name")) for _, m in run) + 1
        for number, match in run:
            at     = len(match.group("name")) + len(match.group("gap"))
            after  = match.end("gap") + 1
            spaced = lines[number - 1][after:after + 1]
            if at != want or spaced != " ":
                report(number, "kwarg-align", f"= at column {at}, want {want}")


def check_assign_runs(lines, covered, report) -> None:
    """A run of plain assignments aligns on the `=`."""
    for run in group_runs(lines, covered, ASSIGN):
        want = max(len(m.group("name")) for _, m in run) + 1
        for number, match in run:
            at = len(match.group("name")) + len(match.group("gap"))
            if at != want:
                report(
                    number, "assign-align", f"= at column {at}, want {want}",
                )


def check_param_runs(lines, covered, report) -> None:
    """A parameter list aligns on its annotations."""
    for run in group_runs(lines, covered, PARAM):
        _, _, opener = opener_above(lines, run[0][0] - 1)
        if opener < 0 or not DEF.match(lines[opener]):
            continue
        want = max(len(m.group("name")) for _, m in run) + 2
        for number, match in run:
            at = (
                len(match.group("name"))
                + len(match.group("pre"))
                + 1
                + len(match.group("gap"))
            )
            if at != want:
                report(
                    number,
                    "param-align",
                    f"annotation at column {at}, want {want}",
                )


def check_file(path: Path, args, found: list) -> bool:
    """Check one file, appending findings. False if it cannot be read."""
    try:
        source = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError) as error:
        print(f"{path}: cannot read: {error}", file=sys.stderr)
        return False
    lines = source.splitlines()
    try:
        covered, strings, comment_only, suppressed, tokens = scan_tokens(
            source,
        )
        tree = ast.parse(source)
    except (tokenize.TokenError, IndentationError, SyntaxError) as error:
        print(f"{path}: cannot parse: {error}", file=sys.stderr)
        return False
    prose = doc_statement_lines(tree) | comment_only

    def report(number: int, rule: str, detail: str) -> None:
        if rule in suppressed.get(number, ()):
            return
        found.append(Finding(path, number, rule, detail))

    for i, line in enumerate(lines, 1):
        if i not in prose:
            if not accepts(line, args.limit):
                report(i, "long-line", f"{len(line)} characters")
            elif len(line) > args.target:
                report(i, "wide-line", f"{len(line)} characters")
            if i not in covered and line.rstrip().endswith("\\"):
                report(i, "continuation", "backslash continuation")
        if line != line.rstrip():
            report(i, "trailing-space", "")
        if "\t" in line:
            report(i, "tab", "")

    check_commas(lines, tree, report)
    check_quotes(strings, report)
    check_strings(tree, report)
    check_chains(tree, report)
    check_properties(tree, report)
    check_spacing(tokens, report)
    check_kwarg_runs(lines, covered, args.exempt, report, args.align_all)
    check_assign_runs(lines, covered, report)
    check_param_runs(lines, covered, report)
    return True


def build_parser() -> argparse.ArgumentParser:
    """The command line, with no column number of its own."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("paths", nargs="*", default=None)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--target", type=int, default=None)
    parser.add_argument("--align-exempt", default="")
    parser.add_argument("--align-all", action="store_true")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the checks and print what they found."""
    # Findings quote source text, which carries box drawing characters.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)

    roots   = [Path(p) for p in (args.paths or ["src", "tests", "examples"])]
    missing = [p for p in roots if not p.exists()]
    if missing:
        joined = ", ".join(str(path) for path in missing)
        print(f"no such path: {joined}", file=sys.stderr)
        return 2

    try:
        limits = read_limits(roots[0])
    except LimitsError as error:
        print(f"cannot read limits: {error}", file=sys.stderr)
        return 2
    if args.limit is None:
        args.limit = limits.code
    if args.target is None:
        args.target = limits.target

    files = sorted(
        {
            f
            for root in roots
            for f in ([root] if root.is_file() else root.rglob("*.py"))
        },
    )
    args.exempt = {n.strip() for n in args.align_exempt.split(",") if n.strip()}
    found: list[Finding] = []
    readable = all(check_file(f, args, found) for f in files)
    if not readable:
        return 2

    found.sort(key=lambda f: (f.path, f.line, f.rule))
    errors = sum(1 for f in found if f.severity == "error")
    if args.format == "json":
        report = {
            "limits": {
                "code": limits.code,
                "doc": limits.doc,
                "target": limits.target,
                "source": limits.source.as_posix(),
            },
            "files": len(files),
            "errors": errors,
            "warnings": len(found) - errors,
            "findings": [f.as_dict() for f in found],
        }
        print(json.dumps(report, indent=2))
    else:
        for finding in found:
            tail = f": {finding.detail}" if finding.detail else ""
            mark = finding.severity[0].upper()
            print(f"{finding.path}:{finding.line}: {mark} {finding.rule}{tail}")
        counts = Counter(f.rule for f in found)
        print(
            f"\n{len(files)} files, {errors} errors, "
            f"{len(found) - errors} warnings "
            f"(limit {limits.code}, target {limits.target})",
        )
        for rule, count in counts.most_common():
            print(f"  {count:5}  {rule:<15} see {SECTIONS[rule]}")
    return 1 if errors or (found and args.strict) else 0


if __name__ == "__main__":
    raise SystemExit(main())
