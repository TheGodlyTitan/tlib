"""Shared issue vocabulary, ID allocation, Markdown readers and Git queries."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path
import re
import subprocess


# ── Project issues ───────────────────────────────────────────────────────────

ASSETS = Path(__file__).resolve().parent.parent / "assets"

# Worst first, because the order is what ranks findings.
SEVERITIES = ("serious", "high", "medium", "low")

TYPES = (
    "bug",
    "contract",
    "security",
    "concurrency",
    "resource",
    "performance",
    "compatibility",
    "typing",
    "test",
    "docs",
    "simplicity",
    "boundary",
    "naming",
    "other",
)

# Still needs action. Every other status is closed.
ACTIVE   = ("unverified", "open", "blocked", "deferred")
STATUSES = (*ACTIVE, "fixed", "stale", "duplicate", "rejected")

PARTS = (
    "Problem",
    "Evidence",
    "Cause",
    "Context",
    "Fix",
    "Test",
    "Verified",
)

HANDOFF = ("ID", "Branch", "Candidates", "Last check", "Next action")

# Nothing to fix, so these sort last.
CLOSED = ("declined", "duplicate", "rejected")
# The code is right already, so a finding that depends on one can go ahead.
SETTLED = ("fixed", "stale", "rejected")
# Findings one fix agent handles.
BATCH = 8


def allocate(records: Iterable[str], kind: str) -> str:
    """Allocate from the highest published number for this type."""
    numbers = [int(key.split("-")[1]) for key in records
               if key.startswith(kind.upper() + "-")]
    return f"{kind.upper()}-{max(numbers, default=0) + 1:04d}"


# ── Archived hunts ───────────────────────────────────────────────────────────

STAGES = ("todo", "hunted", "verified")
TODO, HUNTED, VERIFIED = STAGES

DEPTHS = ("light", "standard", "deep")

# Model names recorded in archived areas.
MODELS = ("opus", "sonnet", "haiku")
ROLES  = ("hunter", "verifier", "fixer")

# The area that looks between modules. It has one report and owns no file.
CROSS = "cross"

# Historical spellings used only when checking the old trackers.
VERDICTS        = ("confirmed", "rejected")
LEGACY_STATUSES = (
    "unverified", "open", "fixed", "declined", "deferred",
    "blocked", "stale", "duplicate", "rejected",
)
# Every other status needs a reason in Note.
UNEXPLAINED = ("unverified", "open", "fixed")

MODULE_TEMPLATE = ASSETS / "module-template.md"

TRACKER = "findings.md"
REPORTS = "modules"

LEGACY_FIELDS = (
    "Severity",
    "Type",
    "Where",
    "Files",
    "Depends",
    "After",
    "Question",
    "Note",
    "Verdict",
)

FINDING_COLUMNS = (
    "ID",
    "Finding",
    "Severity",
    "Status",
    "Depends",
    "After",
    "Commit",
    "Note",
)
QUESTION_COLUMNS = ("ID", "Question", "Answer")
SKIPPED_COLUMNS  = ("Modules", "Reason")
AREA_COLUMNS     = (
    "#",
    "Area",
    "Modules",
    "Depth",
    "Hunter",
    "Verifier",
    "Fixer",
)

# Fields shown from the historical tracker.
TRACKED_FIELDS = (
    "severity",
    "status",
    "depends",
    "after",
    "question",
    "answer",
    "commit",
    "note",
)


# ── Markdown ─────────────────────────────────────────────────────────────────

IDENT   = re.compile(r"[A-Za-z_][\w.]*-\d{2,}")
HEADING = re.compile(rf"^## ({IDENT.pattern}): (.+)$")
FIELD   = re.compile(r"^- ([A-Z][a-z]+):\s*(.*)$")
FENCE   = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
TICKED  = re.compile(r"`([^`]+)`")
LINK    = re.compile(r"^\[([^\]]+)\]\(([^)]+)\)$")
CELL    = re.compile(r"(?<!\\)\|")
COMMAS  = re.compile(r"[,\s]+")


def read(path: Path) -> list[str]:
    """Return the lines of a text file."""
    return path.read_text(encoding="utf-8").splitlines()


def is_none(value: str) -> bool:
    """Return whether a field is empty or says none."""
    return value.strip().lower() in ("", "none")


def words_in(value: str) -> list[str]:
    """Return the words of a list written with commas or spaces."""
    return [] if is_none(value) else [w for w in COMMAS.split(value) if w]


def paths_in(cell: str) -> list[str]:
    """Return the backticked paths in a cell, in one spelling."""
    paths = (path.replace("\\", "/").rstrip("/") for path in TICKED.findall(cell))
    return [path.removeprefix("./") for path in paths]


def prose_lines(lines: list[str]) -> Iterator[tuple[int, str]]:
    """Yield (index, line) for each line outside a code fence."""
    fence = ""
    for index, line in enumerate(lines):
        match = FENCE.match(line)
        if fence:
            closes = match and match[1].startswith(fence) and not match[2].strip()
            fence  = "" if closes else fence
        elif match:
            fence = match[1]
        else:
            yield index, line


def section_spans(lines: list[str]) -> list[tuple[int, int]]:
    """Return the start and end of every level-two section."""
    starts = [i for i, line in prose_lines(lines) if line.startswith("## ")]
    return list(zip(starts, [*starts[1:], len(lines)], strict=True))


def section(lines: list[str], title: str) -> tuple[int, int]:
    """Return the start and end of a level-two section, or (-1, -1)."""
    for start, end in section_spans(lines):
        if lines[start].strip() == f"## {title}":
            return start, end
    return -1, -1


def required_section(lines: list[str], title: str) -> tuple[int, int]:
    """Return the start and end of a section findings.md must have."""
    start, end = section(lines, title)
    if start < 0:
        raise ValueError(f"findings.md has no '## {title}' section")
    return start, end


def header(lines: list[str], name: str) -> str:
    """Return a `- Name: value` line from the top of findings.md."""
    prefix = f"- {name}: "
    values = [line[len(prefix) :] for line in lines[:12] if line.startswith(prefix)]
    if not values:
        raise ValueError(f"findings.md has no '- {name}:' line")
    return values[0].strip().strip("`")


def table(
    lines:   list[str],
    title:   str,
    columns: tuple[str, ...],
) -> list[list[str]]:
    """Return the rows of a section's table, refusing a damaged one."""
    start, end = required_section(lines, title)
    rows: list[list[str]] = []
    for number, line in enumerate(lines[start:end], start + 1):
        if line.startswith("|"):
            cells = CELL.split(line.strip())[1:-1]
            if len(cells) != len(columns):
                raise ValueError(
                    f"findings.md:{number}: needs {len(columns)} columns",
                )
            rows.append([cell.strip().replace("\\|", "|") for cell in cells])
    return rows[2:]


# ── Git ──────────────────────────────────────────────────────────────────────

def git(*args: str) -> str:
    """Return the output of a git command."""
    result = subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"git {args[0]} failed")
    return result.stdout.strip()


def is_on_branch(folder: Path, commit: str) -> bool:
    """Return whether HEAD in a folder contains a commit."""
    try:
        git("-C", str(folder), "merge-base", "--is-ancestor", commit, "HEAD")
    except ValueError:
        return False
    return True


def module_name(path: str, scope: str) -> str:
    """Return a file's module name inside the scope, such as `codecs.base`."""
    inside = path.removeprefix(f"{scope}/") if path != scope else Path(path).name
    return inside.removesuffix(".py").replace("/", ".")


def scope_modules(commit: str, scope: str) -> dict[str, str]:
    """Return every module of the scope at a commit, with its file."""
    listed = git("ls-tree", "-r", "--full-tree", "--name-only", commit, "--", scope)
    return {module_name(path, scope): path for path in listed.splitlines()}


def size_of(commit: str, paths: list[str]) -> int:
    """Return how many lines some files had at a commit."""
    return sum(len(git("show", f"{commit}:{path}").splitlines()) for path in paths)
