"""Inspect archived hunts. Use issues.py PROJECT COMMAND for live reports."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
import argparse
import sys

from helpers import (
    AREA_COLUMNS,
    CLOSED,
    CROSS,
    DEPTHS,
    FIELD,
    FINDING_COLUMNS,
    HEADING,
    IDENT,
    LEGACY_FIELDS,
    LEGACY_STATUSES,
    LINK,
    MODELS,
    MODULE_TEMPLATE,
    PARTS,
    QUESTION_COLUMNS,
    REPORTS,
    ROLES,
    SEVERITIES,
    SKIPPED_COLUMNS,
    STAGES,
    TRACKED_FIELDS,
    TRACKER,
    TYPES,
    UNEXPLAINED,
    VERDICTS,
    VERIFIED,
    header,
    is_none,
    paths_in,
    prose_lines,
    read,
    scope_modules,
    section,
    section_spans,
    table,
)
from lanes import Entry


# ── Module reports ───────────────────────────────────────────────────────────

@dataclass
class Finding:
    """One finding in a module report, with the lines it covers."""

    ident:  str
    title:  str
    start:  int
    end:    int
    fields: dict[str, str]
    parts:  dict[str, str]

    @property
    def files(self) -> list[str]:
        """Return the files the fix is expected to change."""
        return paths_in(self.fields.get("Files", ""))

    @property
    def verdict(self) -> str:
        """Return the verifier's verdict, or an empty string before it."""
        value = self.fields.get("Verdict", "")
        return "" if is_none(value) else value


def parse_finding(lines: list[str], start: int, end: int) -> Finding | None:
    """Return the finding in one section, or `None` if it holds none."""
    match = HEADING.match(lines[start])
    if not match:
        return None
    body  = lines[start + 1 : end]
    prose = list(prose_lines(body))
    heads = [(i, line[4:].strip()) for i, line in prose if line.startswith("### ")]
    top   = heads[0][0] if heads else len(body)
    fields = {
        field[1]: field[2].strip()
        for i, line in prose
        if i < top and (field := FIELD.match(line))
    }
    stops = [i for i, _ in heads[1:]] + [len(body)]
    parts = {
        name: "\n".join(body[i + 1 : stop]).strip()
        for (i, name), stop in zip(heads, stops, strict=True)
    }
    return Finding(match[1], match[2], start, end, fields, parts)


def parse_findings(lines: list[str]) -> list[Finding]:
    """Return every finding in a document, in order."""
    parsed = (parse_finding(lines, *span) for span in section_spans(lines))
    return [finding for finding in parsed if finding]


# ── Tracker rows ─────────────────────────────────────────────────────────────

def load(lines: list[str]) -> list[Entry]:
    """Return every tracked finding, without its files."""
    entries: list[Entry] = []
    start, end = section(lines, "Findings")
    header  = next((s for s in lines[start:end] if s.startswith("|")), "")
    columns = FINDING_COLUMNS if "After" in header else FINDING_COLUMNS[:-1]
    for ident, *rest in table(lines, "Findings", columns):
        if columns != FINDING_COLUMNS:
            rest.insert(4, "none")
        link = LINK.match(ident)
        if not link:
            raise ValueError(f"findings.md: ID is not a link: {ident}")
        entries.append(Entry(link[1], link[2], *rest))
    by_id = {entry.ident: entry for entry in entries}
    for ident, question, answer in table(lines, "Questions", QUESTION_COLUMNS):
        if ident not in by_id:
            raise ValueError(f"findings.md: question for unknown {ident}")
        by_id[ident].question = question
        by_id[ident].answer   = answer
    return entries


def tracked(path: Path) -> list[Entry]:
    """Return the tracker's entries, each with the files its report lists."""
    entries = load(read(path))
    files: dict[str, list[str]] = {}
    for report in {entry.report for entry in entries}:
        for finding in parse_findings(read(path.parent / report)):
            files[finding.ident] = finding.files
    for entry in entries:
        entry.files = files.get(entry.ident, [])
    return entries


def pick(entries: list[Entry], idents: list[str]) -> list[Entry]:
    """Return the named findings, refusing an unknown ID."""
    by_id = {entry.ident: entry for entry in entries}
    if unknown := [ident for ident in idents if ident not in by_id]:
        raise ValueError(f"unknown ID: {", ".join(unknown)}")
    return [by_id[ident] for ident in idents]


# ── Area coverage ────────────────────────────────────────────────────────────

@dataclass
class Area:
    """A group of modules one agent works on, and the models that do it."""

    number:   str
    name:     str
    names:    list[str]
    depth:    str
    hunter:   str
    verifier: str
    fixer:    str
    # Module to file, filled in from the names. A name can cover a package.
    files: dict[str, str] = field(default_factory=dict, kw_only=True)

    @property
    def modules(self) -> list[str]:
        """Return the modules that need a report."""
        extra = [CROSS] if CROSS in self.names else []
        return [*self.files, *extra]


def load_areas(lines: list[str]) -> list[Area]:
    """Return the areas as written, without their files."""
    return [
        Area(number, name, paths_in(names), *rest)
        for number, name, names, *rest in table(lines, "Areas", AREA_COLUMNS)
    ]


def row_problems(area: Area, place: int) -> list[str]:
    """Return what is wrong with one row, before looking at its modules."""
    problems: list[str] = []
    if area.number != str(place):
        problems.append(f"must have number {place}")
    if area.depth not in DEPTHS:
        problems.append(f"Depth must be one of {", ".join(DEPTHS)}")
    for role in ROLES:
        value = getattr(area, role)
        # Legacy hunts could leave the fixer empty.
        if value not in MODELS and not (role == "fixer" and is_none(value)):
            problems.append(f"{role.title()} must be one of {", ".join(MODELS)}")
    return problems


def assigned(lines: list[str]) -> tuple[list[Area], list[str]]:
    """Return the areas with their files, and every problem in the tables."""
    areas = load_areas(lines)
    owner: dict[str, str] = {}
    problems: list[str]   = []
    for place, area in enumerate(areas, 1):
        label = f"area {area.name}"
        problems += [f"{label}: {p}" for p in row_problems(area, place)]
        for name in area.names:
            if name in owner:
                problems.append(f"{name}: in both {owner[name]} and {area.name}")
            owner[name] = area.name
    for names, _ in table(lines, "Skipped", SKIPPED_COLUMNS):
        for name in paths_in(names):
            if name in owner:
                problems.append(f"{name}: skipped, and in {owner[name]}")
            owner[name] = ""

    by_name = {area.name: area for area in areas}
    used: set[str] = {CROSS}
    modules = scope_modules(header(lines, "Commit"), header(lines, "Scope"))
    for module, path in modules.items():
        # The longest name wins, so one module can leave its package's area.
        parts = module.split(".")
        outer = (".".join(parts[:end]) for end in range(len(parts), 0, -1))
        found = next((name for name in outer if name in owner), None)
        if found is None:
            problems.append(f"{module}: in no area, and not skipped")
            continue
        used.add(found)
        if owner[found]:
            by_name[owner[found]].files[module] = path
    problems += [f"{name}: no such module" for name in owner if name not in used]
    return areas, problems


# ── Archive checks ───────────────────────────────────────────────────────────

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
        for name in LEGACY_FIELDS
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
    problems = [f"no '- {name}:' line" for name in LEGACY_FIELDS if name not in fields]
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
    problems += one_of("Status", entry.status, LEGACY_STATUSES)
    explained = entry.status in UNEXPLAINED or not is_none(entry.note)
    if entry.status in LEGACY_STATUSES and not explained:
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


# ── Commands ─────────────────────────────────────────────────────────────────

def show(path: Path, idents: list[str]) -> None:
    """Print the baseline, then each finding's tracked state and its report."""
    lines  = read(path)
    chosen = pick(load(lines), idents)

    start, end = section(lines, "Baseline")
    print("\n".join(lines[start:end]))
    for entry in chosen:
        print(f"<!-- Historical tracker state for {entry.ident}")
        for name in TRACKED_FIELDS:
            print(f"{name}: {getattr(entry, name)}")
        print("-->")
        report  = read(path.parent / entry.report)
        matches = [f for f in parse_findings(report) if f.ident == entry.ident]
        if not matches:
            raise ValueError(f"{entry.report} has no {entry.ident}")
        print("\n".join(report[matches[0].start : matches[0].end]).rstrip() + "\n")


def main() -> int:
    """Limit legacy access to inspection and format checks."""
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser   = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check").add_argument("paths", type=Path, nargs="+")
    command = commands.add_parser("show")
    command.add_argument("path", type=Path)
    command.add_argument("ids", nargs="+")
    args = parser.parse_args()
    try:
        if args.command == "show":
            show(args.path, args.ids)
            return 0
        problems = [problem for path in args.paths for problem in check(path)]
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for problem in problems:
        print(problem)
    if not problems:
        print("ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
