"""Format checks for area reports and findings.md. They never judge truth."""

import re
from pathlib import Path

from finding import FIELDS, PARTS, Finding, is_none, parse_findings

SEVERITIES = ("high", "medium", "low")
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
HUNT_STATUSES = ("unverified", "open", "rejected", "duplicate")
FIX_STATUSES  = ("fixed", "stale", "blocked", "deferred")
NEED_NOTE     = ("rejected", "duplicate", "stale", "blocked", "deferred")
STAGES        = ("hunting", "hunted", "verified")

PLACEHOLDER = re.compile(r"^<[^<>]+>$", re.DOTALL)


def stage_of(lines: list[str]) -> str:
    """Return the stage an area report says it is in."""
    values = [line[9:].strip() for line in lines if line.startswith("- Stage: ")]
    return values[0] if values else ""


def finding_problems(finding: Finding, statuses: tuple[str, ...]) -> list[str]:
    """Return what is wrong with one finding on its own."""
    fields, status = finding.fields, finding.status
    problems  = [f"no '- {name}:' line" for name in FIELDS if name not in fields]
    problems += [
        f"{name} is still a placeholder"
        for name, value in (fields | finding.parts).items()
        if PLACEHOLDER.match(value.strip())
    ]
    if fields.get("Severity") not in SEVERITIES:
        problems.append(f"severity must be one of {", ".join(SEVERITIES)}")
    if fields.get("Type") not in TYPES:
        problems.append(f"type must be one of {", ".join(TYPES)}")
    if status not in statuses:
        problems.append(f"status must be one of {", ".join(statuses)}")
    for name in PARTS:
        needed = name != "Verified" or status != "unverified"
        if needed and not finding.parts.get(name):
            problems.append(f"no text under '### {name}'")
    if not finding.files:
        problems.append("Files needs at least one path in backticks")
    question = fields.get("Question", "")
    if not is_none(question) and "Recommended:" not in question:
        problems.append("Question needs a 'Recommended:' answer")
    if status in NEED_NOTE and is_none(fields.get("Note", "")):
        problems.append(f"{status} needs a reason in Note")
    if status == "fixed" and is_none(fields.get("Commit", "")):
        problems.append("fixed needs a Commit")
    return problems


def cycle_problems(findings: dict[str, Finding]) -> list[str]:
    """Return each finding that depends on itself, directly or not."""
    problems: list[str] = []
    for ident in findings:
        reached: set[str] = set()
        queue = list(findings[ident].depends)
        while queue:
            current = queue.pop()
            if current in findings and current not in reached:
                reached.add(current)
                queue += findings[current].depends
        if ident in reached:
            problems.append(f"{ident}: depends on itself through {sorted(reached)}")
    return problems


def link_problems(found: list[Finding]) -> list[str]:
    """Return repeated IDs and broken links between findings."""
    by_id = {finding.ident: finding for finding in found}
    problems: list[str] = []
    seen:     set[str]  = set()
    for finding in found:
        if finding.ident in seen:
            problems.append(f"{finding.ident}: listed twice")
        seen.add(finding.ident)
        for other in finding.depends:
            if other not in by_id:
                problems.append(f"{finding.ident}: depends on unknown {other}")
            elif by_id[other].status == "duplicate":
                problems.append(f"{finding.ident}: depends on duplicate {other}")
        named = set(re.findall(r"[\w-]+-\d{2,}", finding.fields.get("Note", "")))
        if finding.status == "duplicate" and not (named - {finding.ident}) & set(by_id):
            problems.append(f"{finding.ident}: Note must name the finding it repeats")
    return problems + cycle_problems(by_id)


def check_area(path: Path, root: Path) -> list[str]:
    """Return every problem in one area report."""
    lines = path.read_text(encoding="utf-8").splitlines()
    found = parse_findings(lines)
    stage = stage_of(lines)
    problems: list[str] = []
    if stage not in STAGES:
        problems.append(f"Stage must be one of {", ".join(STAGES)}")
    seen: set[str] = set()
    for finding in found:
        if finding.ident in seen:
            problems.append(f"{finding.ident}: listed twice")
        seen.add(finding.ident)
        own = finding_problems(finding, HUNT_STATUSES)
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


def check_document(lines: list[str]) -> list[str]:
    """Return every problem in the findings of findings.md."""
    found    = parse_findings(lines)
    statuses = HUNT_STATUSES[1:] + FIX_STATUSES
    problems = [
        f"{finding.ident}: {problem}"
        for finding in found
        for problem in finding_problems(finding, statuses)
    ]
    return problems + link_problems(found)
