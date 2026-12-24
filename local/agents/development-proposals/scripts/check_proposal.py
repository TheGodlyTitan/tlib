"""Check that a proposal file follows the skeleton.

Checks the title, the top-level headings, their order, duplicates among
them, and that no required section is empty or placeholder-only.
Subsections are ignored. Reads the file; writes nothing.

Usage:
    python check_proposal.py docs/proposals/<name>-proposals.md
    python check_proposal.py --strict <path>    # exit 1 when problems found

Exit codes:
    0  clean, or problems found without --strict
    1  problems found with --strict
    2  usage error, or the file could not be read
"""

import argparse
import re
import sys
from pathlib import Path

REQUIRED_HEADINGS = [
    "Overview",
    "§1 - Current State Summary",
    "§2 - Principle Evaluations",
    "§3 - Proposed Upgrade",
    "§4 - Upgrade Roadmap",
    "§5 - Risks and Open Questions",
    "Remarks",
]

RULE = "skeleton (SKILL.md, Skeleton)"

TITLE_PATTERN = re.compile(r"^# .+ Proposals$")
PLACEHOLDER_PATTERN = re.compile(r"^\(.*\)$")


def split_sections(lines: list[str]) -> tuple[str | None, list[tuple[str, list[str]]]]:
    """Return the title line and the (heading, body lines) pairs, skipping code fences."""
    title = None
    sections: list[tuple[str, list[str]]] = []
    in_fence = False
    for line in lines:
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        if not in_fence and line.startswith("## "):
            sections.append((line[3:].strip(), []))
        elif not in_fence and line.startswith("# ") and title is None:
            title = line.rstrip()
        elif sections:
            sections[-1][1].append(line)
    return title, sections


def is_empty(body: list[str]) -> bool:
    """Return True if a section has no content beyond blank or placeholder lines."""
    content = [line.strip() for line in body if line.strip()]
    return all(PLACEHOLDER_PATTERN.match(line) for line in content)


def check(path: Path) -> list[str]:
    """Return a list of problems found in the proposal at path."""
    lines = path.read_text(encoding="utf-8").splitlines()
    title, sections = split_sections(lines)
    problems = []

    if title is None or not TITLE_PATTERN.match(title):
        problems.append("Title must be a single '# <Name> Proposals' line.")

    found = [heading for heading, _ in sections]
    duplicates = [h for h in REQUIRED_HEADINGS if found.count(h) > 1]
    if duplicates:
        problems.append(f"Headings appear more than once: {', '.join(duplicates)}")

    if found != REQUIRED_HEADINGS:
        missing = [h for h in REQUIRED_HEADINGS if h not in found]
        extra = [h for h in found if h not in REQUIRED_HEADINGS]
        if missing:
            problems.append(f"Missing headings: {', '.join(missing)}")
        if extra:
            problems.append(f"Unexpected top-level headings: {', '.join(extra)}")
        if not missing and not extra and not duplicates:
            problems.append("Headings are out of order.")

    for heading, body in sections:
        if heading in REQUIRED_HEADINGS and is_empty(body):
            problems.append(f"Section is empty or placeholder-only: {heading}")

    return problems


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check that a proposal file follows the skeleton."
    )
    parser.add_argument("file", help="proposal file to check")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit with status 1 when problems are found",
    )
    args = parser.parse_args()

    path = Path(args.file)
    try:
        problems = check(path)
    except OSError as exc:
        print(f"error: could not read {path}: {exc}", file=sys.stderr)
        return 2
    except UnicodeDecodeError as exc:
        print(f"error: {path} is not UTF-8 text: {exc}", file=sys.stderr)
        return 2

    status = "FAIL" if problems else "OK"
    print(f"{status}: {path}: {len(problems)} problem(s)")
    for problem in problems:
        print(f"  [{RULE}] {problem}")

    return 1 if (problems and args.strict) else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
