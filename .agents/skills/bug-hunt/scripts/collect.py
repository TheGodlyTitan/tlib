"""Check the internal consistency of archived module reports and trackers."""

from pathlib import Path

from areas import assigned
from checks import check_report, check_tracker, stage_of
from constants import REPORTS, TRACKER, VERIFIED
from document import read
from entry import Entry
from finding import parse_findings
from tracker import tracked


def check(target: Path) -> list[str]:
    """Check one module report, or a run and where each module stands."""
    if target.is_file() and target.parent.name == REPORTS:
        return [f"{target.stem}: {p}" for p in check_report(target, Path.cwd())]
    return check_run(target.parent if target.is_file() else target)


def check_run(run: Path) -> list[str]:
    """Return every problem in a run, and each module not yet verified."""
    lines   = read(run / TRACKER)
    entries = {entry.ident: entry for entry in tracked(run / TRACKER)}
    areas, problems = assigned(lines)
    problems += check_tracker(list(entries.values()))
    reports = {path.stem: path for path in (run / REPORTS).glob("*.md")}
    for area in areas:
        for module in area.modules:
            if path := reports.pop(module, None):
                problems += module_problems(area.name, path, entries)
            else:
                problems.append(f"{area.name}: {module}: no report")
    # `add` could open a report for a module that no area hunted.
    for path in reports.values():
        problems += module_problems("no area", path, entries)
    return problems


def module_problems(area: str, path: Path, entries: dict[str, Entry]) -> list[str]:
    """Return what keeps one module's report from being done."""
    problems = [f"{path.stem}: {p}" for p in check_report(path, Path.cwd())]
    report   = read(path)
    if stage_of(report) != VERIFIED:
        return [*problems, f"{area}: {path.stem}: {stage_of(report)}"]
    return problems + [
        f"{finding.ident}: verdict not in {TRACKER}"
        for finding in parse_findings(report)
        if finding.ident not in entries
        or entries[finding.ident].status == "unverified"
    ]
