"""Bring module reports into the tracker, and tell when a hunt is complete."""

from pathlib import Path

from areas import assigned
from checks import check_report, check_tracker, finding_problems, stage_of
from constants import (
    COMPLETE,
    HUNTED,
    IN_PROGRESS,
    PREPARED,
    REPORTS,
    TODO,
    TRACKER,
    VERDICTS,
    VERIFIED,
)
from document import header, is_none, read, section, with_header, write
from entry import Entry
from finding import Finding, parse_findings
from prepare import empty_report
from repo import scope_modules
from tracker import store, tracked


def new_entry(finding: Finding, module: str, stage: str) -> Entry:
    """Return the tracker row for a finding in a module report."""
    fields = finding.fields
    # A verdict counts only once its verifier has finished the report.
    checked = stage == VERIFIED and finding.verdict
    status  = VERDICTS[finding.verdict] if checked else "unverified"
    return Entry(
        ident    = finding.ident,
        report   = f"{REPORTS}/{module}.md",
        title    = finding.title,
        severity = fields["Severity"],
        status   = status,
        depends  = fields["Depends"],
        after    = fields["After"],
        note     = fields["Note"],
        question = "none" if status == "rejected" else fields["Question"],
        files    = finding.files,
    )


def combine(run: Path) -> list[str]:
    """Add every hunted finding, and the verdict of every verified one."""
    target = run / TRACKER
    lines  = read(target)
    if header(lines, "Status") == PREPARED:
        return ["the owner has not approved the areas"]
    entries = {entry.ident: entry for entry in tracked(target)}
    before  = check_tracker(list(entries.values()))

    problems: list[str] = []
    for path in sorted((run / REPORTS).glob("*.md")):
        report = read(path)
        stage  = stage_of(report)
        if stage == TODO:
            continue
        if wrong := check_report(path, Path.cwd()):
            problems += [f"{path.stem}: {problem}" for problem in wrong]
            continue
        for finding in parse_findings(report):
            # From its verdict on, only the tracker changes a finding.
            old = entries.get(finding.ident)
            if old is None or old.status == "unverified":
                entries[finding.ident] = new_entry(finding, path.stem, stage)
    rows = list(entries.values())
    # A finding can name one whose module is still being hunted.
    late = [p for p in check_tracker(rows) if p not in before]
    late = [p for p in late if "depends on unknown" not in p]
    if not late:
        write(target, store(lines, rows))
    return problems + late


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
                problems.append(f"{area.name}: {module}: no report, run prepare")
    # `add` can open a report for a module that no area hunted.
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
        f"{finding.ident}: verdict not in {TRACKER}, run combine"
        for finding in parse_findings(report)
        if finding.ident not in entries
        or entries[finding.ident].status == "unverified"
    ]


def complete(run: Path) -> list[str]:
    """Combine, then close the hunt if nothing is missing."""
    if problems := combine(run) or check_run(run):
        return problems
    target = run / TRACKER
    lines  = read(target)
    if header(lines, "Status") == IN_PROGRESS:
        if is_none(header(lines, "Combined run")):
            return ["'- Combined run:' must say what running all fixes gave"]
        write(target, with_header(lines, "Status", COMPLETE))
    return []


def add(target: Path, draft: Path) -> list[str]:
    """Add findings met after their module was verified. Print their IDs."""
    lines   = read(target)
    source  = read(draft)
    found   = parse_findings(source)
    modules = scope_modules(header(lines, "Commit"), header(lines, "Scope"))
    if not found:
        return [f"{draft.name}: no finding in it"]
    problems = [f"{f.ident}: {p}" for f in found for p in finding_problems(f)]
    problems += [f"{f.ident}: already has a Verdict" for f in found if f.verdict]
    names = [finding.ident.rpartition("-")[0] for finding in found]
    problems += [f"{name}: no such module" for name in names if name not in modules]
    if problems:
        return problems
    for finding, module in zip(found, names, strict=True):
        path   = target.parent / REPORTS / f"{module}.md"
        exists = path.exists()
        report = read(path) if exists else empty_report(module, modules[module])
        used   = [int(f.ident.rpartition("-")[2]) for f in parse_findings(report)]
        ident  = f"{module}-{max(used, default=0) + 1:02d}"
        body   = [f"## {ident}: {finding.title}"]
        body  += source[finding.start + 1 : finding.end]
        place  = section(report, "Checked")[0]
        report[place:place] = [*body, ""] if body[-1].strip() else body
        write(path, with_header(report, "Stage", HUNTED))
        print(ident)
    return combine(target.parent)
