"""Format checks for module reports and the tracker. They never judge truth."""

from collections.abc import Collection
from functools import cache
from pathlib import Path

from constants import (
    CLOSED,
    FIELDS,
    IDENT,
    MODULE_TEMPLATE,
    PARTS,
    SEVERITIES,
    STAGES,
    STATUSES,
    TYPES,
    UNEXPLAINED,
    VERDICTS,
    VERIFIED,
)
from document import is_none, read
from entry import Entry
from finding import Finding, parse_findings


@cache
def template_lines() -> frozenset[str]:
    """Return the template's lines that must be filled in."""
    # Comparing whole lines leaves real XML or generics in evidence alone.
    lines = read(MODULE_TEMPLATE)
    return frozenset(line.strip() for line in lines if "<" in line)


def stage_of(lines: list[str]) -> str:
    """Return the stage a module report says it is in."""
    values = [line[9:].strip() for line in lines if line.startswith("- Stage: ")]
    return values[0] if values else ""


def question_problems(question: str) -> list[str]:
    """Return a problem if a question gives no recommendation."""
    if is_none(question) or "Recommended:" in question:
        return []
    return ["Question needs a 'Recommended:' answer"]


def one_of(name: str, value: str | None, allowed: Collection[str]) -> list[str]:
    """Return a problem if a value is not one of those allowed."""
    if value in allowed:
        return []
    return [f"{name} must be one of {", ".join(allowed)}"]


def unfilled_problems(finding: Finding) -> list[str]:
    """Return a problem for each line still holding template text."""
    unfilled = template_lines()
    return [
        f"{name} still has template text"
        for name in FIELDS
        if f"- {name}: {finding.fields.get(name)}" in unfilled
    ] + [
        f"'### {name}' still has template text: {line.strip()[:40]}"
        for name, text in finding.parts.items()
        for line in text.splitlines()
        if line.strip() in unfilled
    ]


def finding_problems(finding: Finding) -> list[str]:
    """Return what is wrong with one finding in a report."""
    fields   = finding.fields
    problems = [f"no '- {name}:' line" for name in FIELDS if name not in fields]
    problems += unfilled_problems(finding)
    problems += one_of("Severity", fields.get("Severity"), SEVERITIES)
    problems += one_of("Type", fields.get("Type"), TYPES)
    if finding.verdict:
        problems += one_of("Verdict", finding.verdict, VERDICTS)
    for name in PARTS:
        needed = name != "Verified" or finding.verdict
        if needed and not finding.parts.get(name):
            problems.append(f"no text under '### {name}'")
    if not finding.files:
        problems.append("Files needs at least one path in backticks")
    if finding.verdict == "rejected" and is_none(fields.get("Note", "")):
        problems.append("rejected needs a reason in Note")
    return problems + question_problems(fields.get("Question", ""))


def check_report(path: Path, root: Path) -> list[str]:
    """Return every problem in one module report."""
    lines    = read(path)
    found    = parse_findings(lines)
    stage    = stage_of(lines)
    problems = one_of("Stage", stage, STAGES)
    seen: set[str] = set()
    for finding in found:
        own = finding_problems(finding)
        if finding.ident in seen:
            own.append("listed twice")
        seen.add(finding.ident)
        if finding.ident.rpartition("-")[0] != path.stem:
            own.append(f"ID must start with '{path.stem}-'")
        if stage == VERIFIED and not finding.verdict:
            own.append("no Verdict in a verified report")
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


def order_problems(entry: Entry, by_id: dict[str, Entry]) -> list[str]:
    """Return what is wrong with the findings one row comes after."""
    problems: list[str] = []
    for other in entry.follows:
        if other not in by_id:
            problems.append(f"depends on unknown {other}")
        elif by_id[other].status == "duplicate":
            problems.append(f"depends on duplicate {other}")
    reached: set[str] = set()
    queue = list(entry.follows)
    while queue:
        current = queue.pop()
        if current in by_id and current not in reached:
            reached.add(current)
            queue += by_id[current].follows
    if entry.ident in reached:
        problems.append("depends on itself")
    return problems


def entry_problems(entry: Entry, by_id: dict[str, Entry]) -> list[str]:
    """Return what is wrong with one tracker row."""
    problems = question_problems(entry.question)
    problems += one_of("Severity", entry.severity, SEVERITIES)
    problems += one_of("Status", entry.status, STATUSES)
    explained = entry.status in UNEXPLAINED or not is_none(entry.note)
    if entry.status in STATUSES and not explained:
        problems.append(f"{entry.status} needs a reason in Note")
    if entry.status == "fixed" and is_none(entry.commit):
        problems.append("fixed needs a Commit")
    if entry.status == "duplicate":
        named = set(IDENT.findall(entry.note)) - {entry.ident}
        if not named & set(by_id):
            problems.append("Note must name the finding it repeats")
    if entry.status not in CLOSED and not entry.files:
        problems.append(f"{entry.report} has no such finding, or no Files")
    return problems + order_problems(entry, by_id)


def check_tracker(entries: list[Entry]) -> list[str]:
    """Return every problem in the tracker."""
    by_id  = {entry.ident: entry for entry in entries}
    idents = [entry.ident for entry in entries]
    return [f"{i}: listed twice" for i in by_id if idents.count(i) > 1] + [
        f"{entry.ident}: {problem}"
        for entry in entries
        for problem in entry_problems(entry, by_id)
    ]
