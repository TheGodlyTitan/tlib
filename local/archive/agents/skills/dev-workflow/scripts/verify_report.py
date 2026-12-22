#!/usr/bin/env python3
"""Check that a branch report follows the template and the report rules.

Required headings, their order, and placeholders are read from
assets/report-template.md. Reads files; writes nothing. Checks form, not truth.

Usage:
    python verify_report.py .local/branches/<branch>/report.md

Exit codes:
    0  clean
    1  problems found
    2  usage error, or a file could not be read
"""

import re
import sys
from pathlib import Path

TEMPLATE  = Path(__file__).resolve().parent.parent / "assets" / "report-template.md"
MAX_LINES = 150
STATUSES  = ("complete", "partial", "blocked")

PLACEHOLDER = re.compile(r"<[^<>!\n][^<>\n]*>")
SECRET      = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|\bgh[pousr]_[A-Za-z0-9]{20,}"
    r"|\bsk-[A-Za-z0-9_-]{20,}"
    r"|\bAKIA[0-9A-Z]{16}\b"
    r"|(?i:api[_-]?key|token|secret|password)\s*[:=]\s*['\"]?[A-Za-z0-9_\-/+]{12,}"
)


def headings(lines: list[str]) -> list[tuple[int, str, bool]]:
    """Return (line number, name, optional) for each level-two heading."""
    found    = []
    in_fence = False
    for number, line in enumerate(lines, 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif not in_fence and line.startswith("## "):
            name, _, marker = line[3:].partition("<!--")
            found.append((number, name.strip(), "optional" in marker))
    return found


def check_location(path: Path) -> list[str]:
    """Return problems with where the report is saved."""
    parts = path.resolve().parts
    saved = parts[-4:-2] == (".local", "branches") and parts[-1] == "report.md"
    if saved:
        return []
    return ["line 1: save the report as .local/branches/<branch>/report.md"]


def check_frontmatter(lines: list[str]) -> tuple[list[str], str]:
    """Return frontmatter problems and the status value."""
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        return ["line 1: add the frontmatter block from the template"], ""
    fields = {}
    for line in lines[1 : lines.index("---", 1)]:
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    problems = [
        f"line 1: fill in the '{key}' frontmatter field"
        for key in ("title", "date", "branch", "status")
        if not fields.get(key)
    ]
    status = fields.get("status", "")
    if status and status not in STATUSES:
        problems.append(f"line 1: status must be one of {', '.join(STATUSES)}")
    date = fields.get("date", "")
    if date and not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", date):
        problems.append("line 1: date must be YYYY-MM-DD HH:MM")
    return problems, status


def check_sections(lines: list[str], template: list[str]) -> list[str]:
    """Return problems with missing, extra, misordered, or empty sections."""
    expected = headings(template)
    found    = headings(lines)
    names    = [name for _, name, _ in found]
    order    = [name for _, name, _ in expected]
    problems = [
        f"line {len(lines)}: add the '## {name}' section"
        for _, name, optional in expected
        if not optional and name not in names
    ]
    if [name for name in names if name in order] != [
        name for name in order if name in names
    ]:
        problems.append("line 1: put sections in template order, once each")
    ends = [number for number, _, _ in found[1:]] + [len(lines) + 1]
    for (number, name, _), end in zip(found, ends):
        body = "\n".join(lines[number : end - 1])
        body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
        if name not in order:
            problems.append(f"line {number}: remove unknown section '{name}'")
        elif not body.strip():
            problems.append(f"line {number}: fill in '{name}' or write 'None.'")
    return problems


def check_lines(lines: list[str], template: list[str], status: str) -> list[str]:
    """Check for leftovers, secrets and invalid verification rows."""
    placeholders = set(PLACEHOLDER.findall("\n".join(template)))
    problems     = []
    section      = ""
    passed       = False
    for number, line in enumerate(lines, 1):
        if line.startswith("## "):
            section = line[3:].partition("<!--")[0].strip()
        if "<!--" in line and "optional" not in line:
            problems.append(f"line {number}: delete the template comment")
        if any(mark in line for mark in placeholders):
            problems.append(f"line {number}: replace the placeholder")
        if SECRET.search(line):
            problems.append(f"line {number}: remove what looks like a secret")
        row = line.strip()
        if section != "Verification" or not row.startswith("|"):
            continue
        cells = re.split(r"(?<!\\)\|", row[1:].removesuffix("|"))
        if len(cells) != 3:
            problems.append(f"line {number}: expected three verification cells")
            continue
        name, method, result = (cell.strip() for cell in cells)
        if (name == "Check" and result == "Result") or set(row) <= set("|-: "):
            continue
        result   = result.lower()
        required = not name.startswith("Optional: ")
        if result.startswith("not run:"):
            if not result.removeprefix("not run:").strip():
                problems.append(f"line {number}: explain why the check did not run")
        elif result in ("pass", "fail"):
            if method.strip("` ") in ("", "-"):
                problems.append(f"line {number}: name the command or method")
        else:
            problems.append(f"line {number}: result is pass, fail, or 'not run: why'")
        if required and result == "pass" and name:
            passed = True
        if status == "complete" and required and result != "pass":
            problems.append(f"line {number}: check prevents complete status")
    if status == "complete" and not passed:
        problems.append("line 1: complete requires a passing required check")
    return problems


def check(path: Path) -> list[str]:
    """Return all problems found in the report at path."""
    lines    = path.read_text(encoding="utf-8").splitlines()
    template = TEMPLATE.read_text(encoding="utf-8").splitlines()
    problems, status = check_frontmatter(lines)
    problems = check_location(path) + problems
    problems += check_sections(lines, template)
    problems += check_lines(lines, template, status)
    if len(lines) > MAX_LINES:
        problems.append(f"line {MAX_LINES + 1}: cut to {MAX_LINES} lines or fewer")
    return problems


def main() -> int:
    """Run the check named on the command line."""
    if len(sys.argv) != 2:
        print("usage: verify_report.py <report.md>", file=sys.stderr)
        return 2
    try:
        problems = check(Path(sys.argv[1]))
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"{'FAIL' if problems else 'OK'}: {len(problems)} problem(s)")
    for problem in problems:
        print(f"  {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
