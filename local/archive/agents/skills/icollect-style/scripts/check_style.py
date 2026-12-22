"""
Check the mechanical rules of the iCollect style standard.

Reports only what is decidable from the text. Property versus method,
variable extraction, and whether a header labels a real group need
judgment and are left to the checklist.

One blind spot: a missing comma that collapsed a one element tuple
into a plain value leaves no item list behind, so nothing here can
see it.

Usage:
    python check_style.py [PATH ...] [--strict] [--limit N]
                          [--align-all] [--align-exempt NAME,NAME]

Exit codes:
    0  nothing reported, or findings without --strict
    1  findings and --strict
    2  a path does not exist, or a file does not parse
"""
from __future__ import annotations

import argparse
import ast
import io
import re
import sys
import tokenize
from collections import Counter
from pathlib import Path

HEADER_MARK = re.compile(r"^ *# ──")
HEADER = re.compile(
    r"^(?P<indent> *)# ── (?P<name>[^─]+?) ─+$",
)
KWARG = re.compile(
    r"^(?P<indent> *)(?P<name>[a-z_][a-z0-9_]*)(?P<gap> *)=(?!=) *\S.*,$",
)
# A second `key=` on the same line means the arguments are packed, which
# has no column to align to.
PACKED = re.compile(r", +[A-Za-z_][A-Za-z0-9_]*(?: *)=(?!=)")
OPENER = re.compile(r"(?:(?P<call>[A-Za-z_][A-Za-z0-9_.]*) *)?\($")
MANGLED = re.compile(r"^ *(?:async +)?def +__[a-z][A-Za-z0-9_]*(?<!__) *\(")

# Rule name -> the SKILL.md section that explains it.
SECTIONS = {
    "long-line":      "Column Limit",
    "trailing-space": "Whitespace",
    "tab":            "Whitespace",
    "header-form":    "Section Headers",
    "header-width":   "Section Headers",
    "header-spacing": "Section Headers",
    "trailing-comma": "Trailing Commas",
    "quote":          "Strings",
    "kwarg-align":    "Alignment",
    "name-mangle":    "Private Members",
}


def string_spans(source: str) -> tuple[set[int], list[tokenize.TokenInfo]]:
    """Line numbers covered by a multi-line string, and every STRING token."""
    covered: set[int] = set()
    strings: list[tokenize.TokenInfo] = []
    reader = io.StringIO(source).readline
    for token in tokenize.generate_tokens(reader):
        if token.type != tokenize.STRING:
            continue
        strings.append(token)
        if token.end[0] > token.start[0]:
            covered.update(range(token.start[0] + 1, token.end[0] + 1))
    return covered, strings


def check_headers(lines: list[str], report) -> None:
    for i, line in enumerate(lines, 1):
        if not HEADER_MARK.match(line):
            continue
        match = HEADER.match(line)
        if not match:
            report(i, "header-form", line.strip()[:48])
            continue
        if len(line) != 80:
            report(i, "header-width", f"{len(line)} characters")
        before = 0
        j = i - 2
        while j >= 0 and not lines[j].strip():
            before += 1
            j -= 1
        want = 1 if match.group("indent") else 2
        if before != want:
            report(i, "header-spacing", f"{before} blank before, want {want}")
        after = 0
        j = i
        while j < len(lines) and not lines[j].strip():
            after += 1
            j += 1
        if after != 1:
            report(i, "header-spacing", f"{after} blank after, want 1")


def item_lists(tree: ast.AST):
    """
    Every bracketed item list in the module, as its element nodes. An
    import list is absent on purpose: the import block has its own
    standard. A comprehension has no item list, so it never appears.
    """
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            yield [*node.args, *node.keywords]
        elif isinstance(node, (ast.List, ast.Set, ast.Tuple)):
            yield list(node.elts)
        elif isinstance(node, ast.Dict):
            yield [v for v in node.values if v is not None]
        elif isinstance(node, ast.arguments):
            yield [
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


def check_trailing_commas(lines: list[str], tree: ast.AST, report) -> None:
    seen: set[tuple[int, int]] = set()
    for items in item_lists(tree):
        if not items:
            continue
        last = max(
            items,
            key=lambda n: (n.end_lineno or 0, n.end_col_offset or 0),
        )
        char, line = first_char_after(
            lines, last.end_lineno, last.end_col_offset,
        )
        if char == "," or char not in ")]}":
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
    for token in strings:
        body = token.string.lstrip("fFrRbBuU")
        if not body.startswith("'"):
            continue
        if body.startswith("'''"):
            report(token.start[0], "quote", "triple single quotes")
        elif '"' not in body:
            report(token.start[0], "quote", body[:40])


def opener_above(lines: list[str], index: int) -> tuple[str, bool]:
    """
    The call name whose bracket opened above line `index` (0 based), and
    whether its first argument line is positional.
    """
    for j in range(index - 1, max(index - 40, -1), -1):
        match = OPENER.search(lines[j].rstrip())
        if not match:
            continue
        name = (match.group("call") or "").rsplit(".", 1)[-1]
        first = lines[j + 1].strip() if j + 1 < len(lines) else ""
        positional = bool(first) and not re.match(
            r"^(?:self\b|\*|[a-z_][a-z0-9_]* *=(?!=))", first,
        )
        return name, positional
    return "", False


def check_kwarg_runs(
    lines: list[str],
    covered: set[int],
    exempt: set[str],
    report,
    align_all: bool = False,
) -> None:
    run: list[tuple[int, re.Match[str]]] = []

    def flush() -> None:
        if len(run) < 2:
            run.clear()
            return
        name, positional = opener_above(lines, run[0][0] - 1)
        if name in exempt or (positional and not align_all):
            run.clear()
            return
        want = max(len(m.group("name")) for _, m in run) + 1
        for number, match in run:
            at = len(match.group("name")) + len(match.group("gap"))
            spaced = lines[number - 1][
                match.end("gap") + 1:match.end("gap") + 2
            ]
            if at != want or spaced != " ":
                report(
                    number,
                    "kwarg-align",
                    f"= at column {at}, want {want}",
                )
        run.clear()

    for i, line in enumerate(lines, 1):
        match = KWARG.match(line) if i not in covered else None
        if match and PACKED.search(line):
            match = None
        if match and ":" not in line.split("=", 1)[0]:
            if run and len(match.group("indent")) != len(
                run[0][1].group("indent"),
            ):
                flush()
            run.append((i, match))
        else:
            flush()
    flush()


def check_file(path: Path, args, found: list) -> bool:
    source = path.read_text(encoding="utf-8")
    lines = source.splitlines()
    try:
        covered, strings = string_spans(source)
        tree = ast.parse(source)
    except (tokenize.TokenError, IndentationError, SyntaxError) as error:
        print(f"{path}: cannot parse: {error}", file=sys.stderr)
        return False

    def report(number: int, rule: str, detail: str) -> None:
        found.append((path, number, rule, detail))

    for i, line in enumerate(lines, 1):
        if len(line) > args.limit and not HEADER_MARK.match(line):
            report(i, "long-line", f"{len(line)} characters")
        if line != line.rstrip():
            report(i, "trailing-space", "")
        if "\t" in line:
            report(i, "tab", "")
        if MANGLED.match(line):
            report(i, "name-mangle", line.strip()[:48])

    check_headers(lines, report)
    check_trailing_commas(lines, tree, report)
    check_quotes(strings, report)
    check_kwarg_runs(lines, covered, args.exempt, report, args.align_all)
    return True


def main(argv: list[str] | None = None) -> int:
    # Findings quote source text, which carries box drawing characters.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", default=None)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--limit", type=int, default=80)
    parser.add_argument("--align-exempt", default="")
    parser.add_argument("--align-all", action="store_true")
    args = parser.parse_args(argv)

    roots = [Path(p) for p in (args.paths or ["icollect", "tests"])]
    missing = [p for p in roots if not p.exists()]
    if missing:
        joined = ", ".join(str(path) for path in missing)
        print(f"no such path: {joined}", file=sys.stderr)
        return 2

    files = sorted(
        {
            f
            for root in roots
            for f in ([root] if root.is_file() else root.rglob("*.py"))
        },
    )
    args.exempt = {n.strip() for n in args.align_exempt.split(",") if n.strip()}
    found: list[tuple[Path, int, str, str]] = []
    readable = all(check_file(f, args, found) for f in files)
    if not readable:
        return 2

    for path, number, rule, detail in sorted(found, key=lambda r: (r[0], r[1])):
        tail = f": {detail}" if detail else ""
        print(f"{path}:{number}: {rule}{tail}")

    counts = Counter(rule for _, _, rule, _ in found)
    print(f"\n{len(files)} files, {len(found)} findings")
    for rule, count in counts.most_common():
        print(f"  {count:5}  {rule:<15} see {SECTIONS[rule]}")
    return 1 if found and args.strict else 0


if __name__ == "__main__":
    raise SystemExit(main())
