"""Set up a hunt: the run folder, empty reports, briefs and approval."""

from datetime import date
from pathlib import Path

from area import Area
from areas import assigned
from checks import stage_of
from constants import (
    BASELINE_COLUMNS,
    BRIEF_TEMPLATE,
    BRIEFS,
    FINDINGS_TEMPLATE,
    IN_PROGRESS,
    MODULE_TEMPLATE,
    PREPARED,
    REPORTS,
    RUN,
    TRACKER,
    VERIFIED,
)
from document import append, header, read, section, table, with_header, write
from repo import git, size_of


def filled(template: list[str], values: dict[str, str]) -> list[str]:
    """Return a template with each `{name}` replaced."""
    text = "\n".join(template)
    for name, value in values.items():
        text = text.replace(f"{{{name}}}", value)
    return text.splitlines()


def new(hunts: Path, scope: str) -> list[str]:
    """Create the next run folder and print the path of its findings.md."""
    scope = scope.replace("\\", "/").removeprefix("./").rstrip("/")
    if not git("ls-files", "--", scope):
        raise ValueError(f"no tracked files under {scope}")
    if dirty := git("status", "--porcelain", "--", scope):
        return [f"uncommitted changes in scope, commit them first:\n{dirty}"]
    used = [int(p.name) for p in hunts.glob("*") if RUN.fullmatch(p.name)]
    run  = hunts / f"{max(used, default=0) + 1:03d}"
    for folder in (REPORTS, BRIEFS):
        (run / folder).mkdir(parents=True)
    values = {
        "run": f"{hunts.resolve().parent.name}-{run.name}",
        "scope": scope,
        "commit": git("rev-parse", "--short=12", "HEAD"),
    }
    write(run / TRACKER, filled(read(FINDINGS_TEMPLATE), values))
    print((run / TRACKER).as_posix())
    return []


def empty_report(module: str, file: str) -> list[str]:
    """Return a module report without the template's example finding."""
    # The example finding is for reading. A clean module has nothing to delete.
    lines   = read(MODULE_TEMPLATE)
    example = next(i for i, x in enumerate(lines) if x.startswith("## <module>"))
    kept    = lines[:example] + lines[section(lines, "Checked")[0] :]
    return filled(kept, {"module": module, "file": file or "none"})


def brief(lines: list[str], area: Area) -> list[str]:
    """Return the brief of one area."""
    start, end = section(lines, "Baseline")
    reports = [
        f"- `{REPORTS}/{module}.md`: {area.files.get(module, "between modules")}"
        for module in area.modules
    ]
    values = {
        "area": f"{area.number} {area.name}",
        "depth": area.depth,
        "reports": "\n".join(reports),
        "baseline": "\n".join(lines[start + 1 : end]).strip(),
    }
    return filled(read(BRIEF_TEMPLATE), values)


def prepare(run: Path) -> list[str]:
    """Create every report and brief, and print each area for the owner."""
    lines = read(run / TRACKER)
    if header(lines, "Status") != PREPARED:
        return ["the areas are approved, so they can no longer change"]
    areas, problems = assigned(lines)
    if not areas:
        problems.append("the Areas table is empty")
    if not table(lines, "Baseline", BASELINE_COLUMNS):
        problems.append("the Baseline table is empty")
    if problems:
        return problems
    wanted = {
        module: area.files.get(module, "")
        for area in areas
        for module in area.modules
    }
    folder = run / REPORTS
    for path in folder.glob("*.md"):
        # An area can lose a module while the owner is still deciding.
        if path.stem not in wanted and "- Stage: todo" in read(path):
            path.unlink()
    for module, file in wanted.items():
        path = folder / f"{module}.md"
        if not path.exists():
            write(path, empty_report(module, file))
    for path in (run / BRIEFS).glob("*.md"):
        path.unlink()
    for area in areas:
        write(run / BRIEFS / f"{area.name}.md", brief(lines, area))
        size = size_of(header(lines, "Commit"), list(area.files.values()))
        print(
            f"{area.number} {area.name}: {size} lines, {area.depth}, "
            f"hunter {area.hunter}, verifier {area.verifier}, "
            f"reports: {" ".join(area.modules)}",
        )
    return []


def approve(run: Path) -> list[str]:
    """Record that the owner approved the areas, and open the hunt."""
    lines = read(run / TRACKER)
    if header(lines, "Status") != PREPARED:
        return ["already approved"]
    areas, problems = assigned(lines)
    for area in areas:
        paths = [run / BRIEFS / f"{area.name}.md"]
        paths += [run / REPORTS / f"{module}.md" for module in area.modules]
        problems += [f"{p.name}: missing, run prepare" for p in paths if not p.exists()]
        if paths[0].exists() and read(paths[0]) != brief(lines, area):
            problems.append(f"{area.name}: changed since prepare, run it again")
    if problems or not areas:
        return problems or ["the Areas table is empty"]
    lines = with_header(lines, "Approved", date.today().isoformat())
    write(run / TRACKER, with_header(lines, "Status", IN_PROGRESS))
    return []


def lesson(run: Path, text: str) -> list[str]:
    """Add a repeated mistake to the brief of every area not yet verified."""
    areas, problems = assigned(read(run / TRACKER))
    if problems:
        return problems
    for area in areas:
        reports = [run / REPORTS / f"{module}.md" for module in area.modules]
        if all(stage_of(read(path)) == VERIFIED for path in reports):
            continue
        path  = run / BRIEFS / f"{area.name}.md"
        lines = read(path)
        append(lines, "Lessons", [f"- {" ".join(text.split())}"])
        write(path, lines)
        print(path.as_posix())
    return []
