"""Create, combine, check, read and update a hunt's findings.md.

Usage, from the repository root:
    python findings.py new <hunts-dir> <scope>
    python findings.py split <run-dir>
    python findings.py check <run-dir or module report>...
    python findings.py combine <run-dir>
    python findings.py finish <run-dir>
    python findings.py show <findings.md> <ID>...
    python findings.py set <findings.md> <ID>... --<field> <text>
    python findings.py unproven <findings.md> <text>...
    python findings.py plan <findings.md> [--only high,medium or IDs]

Exit codes: 0 clean; 1 problems found, nothing written; 2 bad usage or input.
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from checks import check_report, check_tracker, stage_of
from finding import parse_findings, paths_in, section
from lanes import make_lanes, select
from tracker import LEVELS, Entry, load, store, table

ASSETS   = Path(__file__).resolve().parent.parent / "assets"
EDITABLE = (
    "severity",
    "status",
    "depends",
    "question",
    "answer",
    "commit",
    "note",
)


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


def read(path: Path) -> list[str]:
    """Return the lines of a text file."""
    return path.read_text(encoding="utf-8").splitlines()


def write(path: Path, lines: list[str]) -> None:
    """Replace a file in one step, so a stopped run leaves no half file."""
    temporary = path.with_suffix(".tmp")
    temporary.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    os.replace(temporary, path)


def header(lines: list[str], name: str) -> str:
    """Return a `- Name: value` line from the top of findings.md."""
    prefix = f"- {name}: "
    values = [line[len(prefix) :] for line in lines[:12] if line.startswith(prefix)]
    if not values:
        raise ValueError(f"findings.md has no '- {name}:' line")
    return values[0].strip().strip("`")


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


def bullets(lines: list[str], title: str) -> list[str]:
    """Return a section's bullets, each joined onto one line."""
    start, end = section(lines, title)
    found: list[str] = []
    for line in lines[start + 1 : end] if start >= 0 else []:
        if line.startswith("- "):
            found.append(line.strip())
        elif line.strip() and found:
            found[-1] += f" {line.strip()}"
    return [line for line in found if line.lower() not in ("- none", "- none.")]


def append(lines: list[str], title: str, fresh: list[str]) -> None:
    """Add bullets at the end of a section, skipping those already there."""
    fresh      = [line for line in fresh if line not in lines]
    start, end = section(lines, title)
    if start < 0:
        raise ValueError(f"findings.md has no '## {title}' section")
    while not lines[end - 1].strip():
        end -= 1
    # The first bullet needs a blank line after the paragraph.
    if fresh and not lines[end - 1].startswith(("- ", "  ")):
        fresh.insert(0, "")
    lines[end:end] = fresh


def new(hunts: Path, scope: str) -> list[str]:
    """Create the next run folder and print its path."""
    scope = scope.replace("\\", "/").removeprefix("./").rstrip("/")
    if not git("ls-files", "--", scope):
        raise ValueError(f"no tracked files under {scope}")
    if dirty := git("status", "--porcelain", "--", scope):
        return [f"uncommitted changes in scope, commit them first:\n{dirty}"]
    used = [int(p.name) for p in hunts.glob("*") if re.fullmatch(r"\d{3}", p.name)]
    run  = hunts / f"{max(used, default=0) + 1:03d}"
    (run / "modules").mkdir(parents=True)
    text = (ASSETS / "findings.md").read_text(encoding="utf-8")
    text = text.replace("{run}", f"{hunts.resolve().parent.name}-{run.name}")
    text = text.replace("{scope}", scope)
    text = text.replace("{commit}", git("rev-parse", "--short=12", "HEAD"))
    write(run / "findings.md", text.splitlines())
    print((run / "findings.md").as_posix())
    return []


def report_name(path: str, scope: str) -> str:
    """Return the report name of a file, such as `codecs.csv_codec`."""
    inside = path.removeprefix(f"{scope}/") if path != scope else Path(path).name
    return inside.removesuffix(".py").replace("/", ".")


def assigned(lines: list[str]) -> tuple[dict[str, dict[str, str]], list[str]]:
    """Return report name to file for each area, and what is left out."""
    scope  = header(lines, "Scope")
    listed = git(
        "ls-tree",
        "-r",
        "--full-tree",
        "--name-only",
        header(lines, "Commit"),
        "--",
        scope,
    ).splitlines()
    areas: dict[str, dict[str, str]] = {}
    owner: dict[str, str] = {}
    problems: list[str]   = []
    # `skipped` goes first, so it can take single files out of a folder.
    rows = [(row[0].strip("`"), row[2]) for row in table(lines, "Areas", 3)]
    rows.sort(key=lambda row: row[0] != "skipped")
    for area, cell in rows:
        # `cross` looks between modules, so it has one report and owns no file.
        if area == "cross":
            areas[area] = {"cross": cell}
            continue
        paths = paths_in(cell)
        files = [
            name
            for name in listed
            if any(name == path or name.startswith(f"{path}/") for path in paths)
            and owner.get(name) != "skipped"
        ]
        if not files:
            problems.append(f"area {area}: matches no file")
        for name in files:
            if name in owner:
                problems.append(f"{name}: in both {owner[name]} and {area}")
            owner[name] = area
        areas[area] = {report_name(name, scope): name for name in files}
    problems += [f"{name}: in no area" for name in listed if name not in owner]
    areas.pop("skipped", None)
    return areas, problems


def split(run: Path) -> list[str]:
    """Create an empty report for every module and print each area's size."""
    lines = read(run / "findings.md")
    areas, problems = assigned(lines)
    if problems:
        return problems
    # The example finding is for reading. A clean module has nothing to delete.
    template = read(ASSETS / "report.md")
    example  = next(i for i, x in enumerate(template) if x.startswith("## <module>"))
    template = template[:example] + template[section(template, "Considered")[0] :]
    for area, modules in areas.items():
        size = 0
        for module, name in modules.items():
            path = run / "modules" / f"{module}.md"
            if not path.exists():
                filled = [x.replace("{module}", module) for x in template]
                write(path, [x.replace("{file}", name) for x in filled])
            if area != "cross":
                text  = git("show", f"{header(lines, "Commit")}:{name}")
                size += len(text.splitlines())
        print(f"{area}: {size} lines, reports: {" ".join(modules)}")
    return []


def combine(run: Path) -> list[str]:
    """Add each verified report to the tracker. Never change a row there."""
    target  = run / "findings.md"
    lines   = read(target)
    entries = tracked(target)
    known   = {entry.ident for entry in entries}
    before  = check_tracker(entries)

    problems: list[str] = []
    for path in sorted((run / "modules").glob("*.md")):
        report = read(path)
        if stage_of(report) != "verified":
            continue
        if wrong := check_report(path, Path.cwd()):
            problems += [f"{path.stem}: {problem}" for problem in wrong]
            continue
        for title in ("Minor", "Unproven"):
            extra = [f"- {path.stem}: {b[2:]}" for b in bullets(report, title)]
            append(lines, title, extra)
        for finding in parse_findings(report):
            if finding.ident in known:
                continue
            fields   = finding.fields
            question = fields["Question"] if finding.status == "open" else "none"
            entries.append(
                Entry(
                    ident    = finding.ident,
                    report   = f"modules/{path.name}",
                    title    = finding.title,
                    severity = fields["Severity"],
                    status   = finding.status,
                    depends  = fields["Depends"],
                    note     = fields["Note"],
                    question = question,
                    files    = finding.files,
                ),
            )
    # A dependency on a module still being verified resolves later.
    late = [p for p in check_tracker(entries) if p not in before]
    problems += [p for p in late if "depends on unknown" not in p]
    if not problems:
        write(target, store(lines, entries))
    return problems


def check(target: Path) -> list[str]:
    """Check one module report, or a run and where each module stands."""
    if target.is_file() and target.parent.name == "modules":
        return [f"{target.stem}: {p}" for p in check_report(target, Path.cwd())]
    run     = target.parent if target.is_file() else target
    lines   = read(run / "findings.md")
    entries = tracked(run / "findings.md")
    known   = {entry.ident for entry in entries}

    areas, problems = assigned(lines)
    problems += check_tracker(entries)
    if not table(lines, "Baseline", 3):
        problems.append("the Baseline table is empty")
    reports = {path.stem: path for path in (run / "modules").glob("*.md")}
    for area, modules in areas.items():
        for module in modules:
            path = reports.pop(module, None)
            if path is None:
                problems.append(f"{area}: {module}: no report, run split")
                continue
            problems += [f"{module}: {p}" for p in check_report(path, Path.cwd())]
            report = read(path)
            if stage_of(report) != "verified":
                problems.append(f"{area}: {module}: {stage_of(report)}")
                continue
            problems += [
                f"{finding.ident}: not in findings.md, run combine"
                for finding in parse_findings(report)
                if finding.ident not in known
            ]
    return problems + [f"{name}: report is in no area" for name in sorted(reports)]


def finish(run: Path) -> list[str]:
    """Combine, then mark the hunt finished if nothing is missing."""
    if problems := combine(run) or check(run):
        return problems
    lines = read(run / "findings.md")
    write(
        run / "findings.md",
        ["- Hunt: finished" if x == "- Hunt: in progress" else x for x in lines],
    )
    return []


def pick(entries: list[Entry], idents: list[str]) -> list[Entry]:
    """Return the named findings, refusing an unknown ID."""
    by_id = {entry.ident: entry for entry in entries}
    if unknown := [ident for ident in idents if ident not in by_id]:
        raise ValueError(f"unknown ID: {", ".join(unknown)}")
    return [by_id[ident] for ident in idents]


def show(path: Path, idents: list[str]) -> list[str]:
    """Print the baseline, then each finding's tracked state and its report."""
    lines  = read(path)
    chosen = pick(load(lines), idents)

    start, end = section(lines, "Baseline")
    print("\n".join(lines[start:end]))
    for entry in chosen:
        print(f"<!-- State from findings.md, which wins over the report. {entry.ident}")
        for name in EDITABLE:
            print(f"{name}: {getattr(entry, name)}")
        print("-->")
        report  = read(path.parent / entry.report)
        matches = [f for f in parse_findings(report) if f.ident == entry.ident]
        if not matches:
            raise ValueError(f"{entry.report} has no {entry.ident}")
        print("\n".join(report[matches[0].start : matches[0].end]).rstrip() + "\n")
    return []


def change(path: Path, idents: list[str], values: dict[str, str]) -> list[str]:
    """Set fields on the named rows."""
    entries = tracked(path)
    before  = check_tracker(entries)
    for commit in re.split(r"[,\s]+", values.get("commit", "none").strip()):
        if commit not in ("", "none") and not is_on_branch(path.parent, commit):
            return [f"commit {commit} is not on the branch checked out here"]
    # An answer to an earlier question must not approve a new one.
    if "question" in values:
        values = {"answer": "none"} | values
    for entry in pick(entries, idents):
        for name, value in values.items():
            setattr(entry, name, " ".join(value.split()) or "none")
    if problems := [p for p in check_tracker(entries) if p not in before]:
        return problems
    write(path, store(read(path), entries))
    return []


def is_on_branch(folder: Path, commit: str) -> bool:
    """Return whether HEAD in a folder contains a commit."""
    try:
        git("-C", str(folder), "merge-base", "--is-ancestor", commit, "HEAD")
    except ValueError:
        return False
    return True


def unproven(path: Path, texts: list[str]) -> list[str]:
    """Add numbered entries to Unproven, and print their numbers."""
    lines = read(path)
    used  = [int(number) for number in re.findall(r"\bU-(\d+)", "\n".join(lines))]
    fresh = [
        f"- **U-{number:02d}**: {" ".join(text.split())}"
        for number, text in enumerate(texts, max(used, default=0) + 1)
    ]
    append(lines, "Unproven", fresh)
    write(path, lines)
    print("\n".join(fresh))
    return []


def plan(path: Path, only: str) -> list[str]:
    """Print the lanes that can be fixed at the same time."""
    if header(read(path), "Hunt") != "finished":
        return ["the hunt is not finished: run bug-hunt again to resume it"]
    entries = tracked(path)
    if problems := check_tracker(entries):
        return problems
    wanted = {word for word in re.split(r"[,\s]+", only) if word}
    pick(entries, sorted(wanted - set(LEVELS)))
    ready, skipped = select(entries, wanted)
    for number, lane in enumerate(make_lanes(ready), 1):
        print(f"Lane {number}")
        for step, batch in enumerate(lane, 1):
            files = sorted({name for entry in batch for name in entry.files})
            print(f"  batch {number}.{step}: {" ".join(e.ident for e in batch)}")
            print(f"    files: {" ".join(files)}")
    if not ready:
        print("nothing to fix")
    for ident, reason in skipped.items():
        print(f"not planned: {ident}, {reason}")
    return []


def parse_args() -> argparse.Namespace:
    """Return the parsed command line."""
    parser   = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    command  = commands.add_parser("new")
    command.add_argument("path", type=Path)
    command.add_argument("scope")
    commands.add_parser("check").add_argument("paths", type=Path, nargs="+")
    for name in ("split", "combine", "finish"):
        commands.add_parser(name).add_argument("path", type=Path)
    for name in ("show", "set"):
        command = commands.add_parser(name)
        command.add_argument("path", type=Path)
        command.add_argument("ids", nargs="+")
    for name in EDITABLE:
        command.add_argument(f"--{name}")
    command = commands.add_parser("unproven")
    command.add_argument("path", type=Path)
    command.add_argument("texts", nargs="+")
    command = commands.add_parser("plan")
    command.add_argument("path", type=Path)
    command.add_argument("--only", default="")
    return parser.parse_args()


def run_command(args: argparse.Namespace) -> list[str]:
    """Run the chosen command and return its problems."""
    match args.command:
        case "new":
            return new(args.path, args.scope)
        case "split":
            return split(args.path)
        case "check":
            return [problem for path in args.paths for problem in check(path)]
        case "combine":
            return combine(args.path)
        case "finish":
            return finish(args.path)
        case "show":
            return show(args.path, args.ids)
        case "unproven":
            return unproven(args.path, args.texts)
        case "plan":
            return plan(args.path, args.only)
    values = {name: getattr(args, name) for name in EDITABLE}
    values = {name: value for name, value in values.items() if value is not None}
    if not values:
        raise ValueError("set needs at least one field, such as --status")
    return change(args.path, args.ids, values)


def main() -> int:
    """Run one command and return the exit code."""
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    args = parse_args()
    try:
        problems = run_command(args)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for problem in problems:
        print(problem)
    if not problems and args.command in ("check", "combine", "finish", "set"):
        print("ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
