"""Format checks for module reports and the tracker. They never judge truth."""

import re
from pathlib import Path

from finding import FIELDS, PARTS, Finding, is_none, parse_findings
from tracker import LEVELS, Entry

TYPES = (
    "bug",
    "contract",
    "boundary",
    "naming",
    "simplicity",
    "performance",
    "test",
    "security",
    "concurrency",
    "resource",
    "compatibility",
    "typing",
    "docs",
    "other",
)
REPORT_STATUSES  = ("unverified", "open", "rejected", "duplicate")
TRACKER_STATUSES = (
    "open",
    "rejected",
    "duplicate",
    "fixed",
    "stale",
    "blocked",
    "deferred",
)
STAGES = ("todo", "hunted", "verified")

IDENT    = re.compile(r"[A-Za-z_][\w.]*-\d{2,}")
TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "report.md"


def template_lines() -> set[str]:
    """Return the template's lines that must be filled in."""
    # Comparing whole lines leaves real XML or generics in evidence alone.
    lines = TEMPLATE.read_text(encoding="utf-8").splitlines()
    return {line.strip() for line in lines if "<" in line}


def stage_of(lines: list[str]) -> str:
    """Return the stage a module report says it is in."""
    values = [line[9:].strip() for line in lines if line.startswith("- Stage: ")]
    return values[0] if values else ""


def question_problems(question: str) -> list[str]:
    """Return a problem if a question gives no recommendation."""
    if is_none(question) or "Recommended:" in question:
        return []
    return ["Question needs a 'Recommended:' answer"]


def finding_problems(finding: Finding) -> list[str]:
    """Return what is wrong with one finding in a report."""
    fields   = finding.fields
    problems = [f"no '- {name}:' line" for name in FIELDS if name not in fields]
    unfilled = template_lines()
    problems += [
        f"{name} still has template text"
        for name in FIELDS
        if f"- {name}: {fields.get(name)}" in unfilled
    ]
    problems += [
        f"'### {name}' still has template text: {line.strip()[:40]}"
        for name, text in finding.parts.items()
        for line in text.splitlines()
        if line.strip() in unfilled
    ]
    for name, allowed in {
        "Severity": LEVELS,
        "Type": TYPES,
        "Status": REPORT_STATUSES,
    }.items():
        if fields.get(name) not in allowed:
            problems.append(f"{name} must be one of {", ".join(allowed)}")
    for name in PARTS:
        needed = name != "Verified" or finding.status != "unverified"
        if needed and not finding.parts.get(name):
            problems.append(f"no text under '### {name}'")
    if not finding.files:
        problems.append("Files needs at least one path in backticks")
    if finding.status in ("rejected", "duplicate") and is_none(fields.get("Note", "")):
        problems.append(f"{finding.status} needs a reason in Note")
    return problems + question_problems(fields.get("Question", ""))


def check_report(path: Path, root: Path) -> list[str]:
    """Return every problem in one module report."""
    lines = path.read_text(encoding="utf-8").splitlines()
    found = parse_findings(lines)
    stage = stage_of(lines)
    problems: list[str] = []
    if stage not in STAGES:
        problems.append(f"Stage must be one of {", ".join(STAGES)}")
    seen: set[str] = set()
    for finding in found:
        own = finding_problems(finding)
        if finding.ident in seen:
            own.append("listed twice")
        seen.add(finding.ident)
        if finding.ident.rpartition("-")[0] != path.stem:
            own.append(f"ID must start with '{path.stem}-'")
        if stage == "verified" and finding.status == "unverified":
            own.append("unverified in a verified report")
        # A new file is allowed, so only its folder has to exist.
        own += [
            f"no such file or folder: {name}"
            for name in finding.files
            if not (root / name).parent.is_dir()
        ]
        problems += [f"{finding.ident}: {problem}" for problem in own]
    # A heading that almost matches would otherwise be dropped in silence.
    headed = sum(1 for line in lines if line.startswith("- Severity:"))
    if headed != len(found):
        problems.append(f"{headed} 'Severity' lines but {len(found)} finding headings")
    return problems


def entry_problems(entry: Entry, by_id: dict[str, Entry]) -> list[str]:
    """Return what is wrong with one tracker row."""
    problems = question_problems(entry.question)
    if entry.severity not in LEVELS:
        problems.append(f"Severity must be one of {", ".join(LEVELS)}")
    if entry.status not in TRACKER_STATUSES:
        problems.append(f"Status must be one of {", ".join(TRACKER_STATUSES)}")
    elif entry.status not in ("open", "fixed") and is_none(entry.note):
        problems.append(f"{entry.status} needs a reason in Note")
    if entry.status == "fixed" and is_none(entry.commit):
        problems.append("fixed needs a Commit")
    if entry.status == "duplicate":
        named = set(IDENT.findall(entry.note)) - {entry.ident}
        if not named & set(by_id):
            problems.append("Note must name the finding it repeats")
    if entry.status == "open" and not entry.files:
        problems.append(f"{entry.report} has no such finding, or no Files")
    for other in entry.needs:
        if other not in by_id:
            problems.append(f"depends on unknown {other}")
        elif by_id[other].status == "duplicate":
            problems.append(f"depends on duplicate {other}")
    reached: set[str] = set()
    queue = list(entry.needs)
    while queue:
        current = queue.pop()
        if current in by_id and current not in reached:
            reached.add(current)
            queue += by_id[current].needs
    if entry.ident in reached:
        problems.append("depends on itself")
    return problems


def check_tracker(entries: list[Entry]) -> list[str]:
    """Return every problem in the tracker."""
    by_id  = {entry.ident: entry for entry in entries}
    idents = [entry.ident for entry in entries]
    return [f"{i}: listed twice" for i in by_id if idents.count(i) > 1] + [
        f"{entry.ident}: {problem}"
        for entry in entries
        for problem in entry_problems(entry, by_id)
    ]
