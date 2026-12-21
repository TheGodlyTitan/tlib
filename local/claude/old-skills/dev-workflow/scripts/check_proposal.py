#!/usr/bin/env python3
"""Check the proposal skeleton or print one roadmap phase.

Checks the title, the top-level headings, their order, duplicates among
them, and that no required section is empty or placeholder-only.
Also checks that the alignment block in the Overview is filled in. Checks
shared roadmap blocks and linked evidence. Reads files without writing.

Usage:
    python check_proposal.py docs/proposals/<name>-proposals.md
    python check_proposal.py --strict <path>    # exit 1 when problems found
    python check_proposal.py --phase 5b <path>  # print only the selected brief

Exit codes:
    0  clean, or problems found without --strict
    1  problems found with --strict or no unique, populated phase
    2  usage error, or the file could not be read
"""

from io import TextIOWrapper
import argparse
import hashlib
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

ALIGNMENT_FIELDS = ["Goal", "Done when", "Assumptions"]

RULE = "skeleton (references/proposals.md, Skeleton)"

TITLE_PATTERN = re.compile(r"^# .+ Proposals$")
PLACEHOLDER_PATTERN = re.compile(r"^(?:\(.*\)|<[^<>]+>)$")


def split_sections(
    lines: list[str], heading: str = "## "
) -> tuple[list[str], list[tuple[str, list[str]]]]:
    """Collect titles and sections outside fenced code."""
    titles: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    in_fence = False
    for line in lines:
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        if not in_fence and line.startswith(heading):
            sections.append((line.removeprefix(heading).strip(), []))
        elif not in_fence and line.startswith("# "):
            titles.append(line.rstrip())
        elif sections:
            sections[-1][1].append(line)
    return titles, sections


def is_empty(body: list[str]) -> bool:
    """Check for blank or placeholder-only content."""
    content = [line.strip() for line in body if line.strip()]
    return all(PLACEHOLDER_PATTERN.match(line) for line in content)


def shared_blocks(entries: list[tuple[str, list[str]]]) -> tuple[list[str], list[str]]:
    """Require a complete pair when a roadmap shares implementation steps."""
    names = ("Shared procedure", "Shared gates")
    blocks = [(title, lines) for title, lines in entries if title in names]
    if not blocks:
        return [], []
    shared = dict(blocks)
    if len(blocks) != 2 or len(shared) != 2:
        raise ValueError("Include Shared procedure and Shared gates exactly once each.")
    if any(is_empty(lines) for lines in shared.values()):
        raise ValueError("Shared roadmap blocks must be populated.")
    return shared["Shared procedure"], shared["Shared gates"]


def print_phase(path: Path, phase: str) -> int:
    """Assemble one brief without exposing neighboring phases."""
    _, sections = split_sections(path.read_text(encoding="utf-8").splitlines())
    roadmaps = [body for name, body in sections if name == "§4 - Upgrade Roadmap"]
    if len(roadmaps) != 1:
        print("Expected one §4 roadmap.", file=sys.stderr)
        return 1
    _, entries = split_sections(roadmaps[0], "### ")
    matches = [
        (title, lines) for title, lines in entries
        if title.startswith(f"Phase {phase} — ")
    ]
    if len(matches) != 1 or is_empty(matches[0][1]):
        print(f"Expected one nonempty roadmap phase {phase!r}.", file=sys.stderr)
        return 1
    title, lines = matches[0]
    if phase != "final":
        try:
            procedure, gates = shared_blocks(entries)
        except ValueError as exc:
            print(exc, file=sys.stderr)
            return 1
        if procedure:
            print("### Shared procedure", *procedure, sep="\n")
            lines = [*lines, "### Shared gates", *gates]
    print(f"### {title}", *lines, sep="\n")
    return 0


def check_evidence(path: Path, body: list[str]) -> list[str]:
    """Verify the optional baseline appendix against the digest in §1."""
    linked = any("](evidence.md)" in line for line in body)
    hashes = [line for line in body if line.startswith("Evidence SHA-256:")]
    if not linked and not hashes:
        return []
    if not linked or len(hashes) != 1:
        return ["Link evidence.md and include one Evidence SHA-256 line in §1."]
    evidence = path.with_name("evidence.md")
    content = evidence.read_bytes() if evidence.is_file() else b""
    if not content.strip():
        return ["Missing or empty evidence.md."]
    digest = hashlib.sha256(content).hexdigest()
    if hashes[0] != f"Evidence SHA-256: `{digest}`":
        return ["Evidence SHA-256 does not match evidence.md."]
    return []


def check_alignment(body: list[str]) -> list[str]:
    """Return problems with the alignment block in the Overview body."""
    stripped = [line.strip() for line in body]
    if "### Alignment" not in stripped:
        return ["Overview has no '### Alignment' block."]
    block = stripped[stripped.index("### Alignment") + 1 :]
    problems = []
    for field in ALIGNMENT_FIELDS:
        label = f"**{field}:**"
        start = next((i for i, x in enumerate(block) if x.startswith(label)), None)
        if start is None:
            problems.append(f"Alignment field is missing: {field}")
            continue
        value = block[start][len(label) :].strip()
        if not value:
            # A value may follow on the next lines, such as a bullet list.
            value = next((x for x in block[start + 1 :] if x), "")
        if is_empty([value]) or value.startswith(("**", "#", "<")):
            problems.append(f"Alignment field is empty or placeholder: {field}")
    return problems


def check(path: Path) -> list[str]:
    """Return a list of problems found in the proposal at path."""
    lines = path.read_text(encoding="utf-8").splitlines()
    titles, sections = split_sections(lines)
    problems = []

    if len(titles) != 1 or not TITLE_PATTERN.match(titles[0]):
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

        if heading == "Overview":
            problems.extend(check_alignment(body))
        elif heading == "§1 - Current State Summary":
            problems.extend(check_evidence(path, body))
        elif heading == "§4 - Upgrade Roadmap":
            _, entries = split_sections(body, "### ")
            try:
                shared_blocks(entries)
            except ValueError as exc:
                problems.append(str(exc))

    return problems


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check the proposal skeleton or print one roadmap phase."
    )
    parser.add_argument("file", help="proposal file to check")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--phase", metavar="ID", help="print only this §4 entry")
    mode.add_argument(
        "--strict",
        action="store_true",
        help="exit with status 1 when problems are found",
    )
    args = parser.parse_args()

    path = Path(args.file)
    try:
        if args.phase is not None:
            return print_phase(path, args.phase)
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
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
