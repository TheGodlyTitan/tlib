"""Create, combine, check, read and update a hunt's findings.md.

Usage, from the repository root:
    python findings.py new <hunts-dir> <scope>
    python findings.py check <run-dir or area report>
    python findings.py combine <run-dir>
    python findings.py finish <run-dir>
    python findings.py show <findings.md> <ID>...
    python findings.py set <findings.md> <ID>... --<field> <text>
    python findings.py plan <findings.md> [--only high,medium or IDs]

Exit codes: 0 clean; 1 problems found, nothing written; 2 bad usage or input.
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from checks import check_area, check_document, stage_of
from finding import Finding, parse_findings, paths_in, prose_lines, section
from lanes import make_lanes, rank, select

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "findings.md"
START    = "<!-- index:start -->"
END      = "<!-- index:end -->"
EDITABLE = (
    "severity",
    "files",
    "depends",
    "status",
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
    return values[0].strip()


def rows(lines: list[str], title: str) -> list[list[str]]:
    """Return the filled rows of the table in a section."""
    start, end = section(lines, title)
    cells = [
        [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        for line in lines[start + 1 : end]
        if line.startswith("|")
    ]
    return [row for row in cells[2:] if row and not row[0].startswith("<")]


def with_index(lines: list[str]) -> list[str]:
    """Return the document with its generated index rebuilt."""
    found   = sorted(parse_findings(lines), key=rank)
    waiting = [finding for finding in found if finding.is_waiting]
    count   = {
        status: sum(finding.status == status for finding in found)
        for status in dict.fromkeys(finding.status for finding in found)
    }
    summary = ", ".join(f"{number} {status}" for status, number in count.items())

    index = [START, "## Index", "", "Generated. Do not edit.", ""]
    index += [f"**{len(found)} findings:** {summary or "none"}.", ""]
    if waiting:
        index += ["**Waiting for the owner.** Not fixed until answered.", ""]
        index += ["| ID | Question |", "|---|---|"]
        index += [f"| {f.ident} | {cell(f.fields["Question"])} |" for f in waiting]
        index += [""]
    if found:
        index += ["| ID | Finding | Severity | Status |", "|---|---|---|---|"]
        index += [
            f"| {f.ident} | {cell(f.title)} | {f.fields.get("Severity")} "
            f"| {"waiting" if f.is_waiting else f.status} |"
            for f in found
        ]
        index += [""]
    if START not in lines or END not in lines:
        raise ValueError("findings.md has lost its index markers")
    return lines[: lines.index(START)] + index + lines[lines.index(END) :]


def cell(text: str) -> str:
    """Return text that cannot break out of a table cell."""
    return re.sub(r"(?<!\\)\|", r"\\|", text)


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


def new(hunts: Path, scope: str) -> list[str]:
    """Create the next run folder and print its path."""
    scope = scope.replace("\\", "/").rstrip("/")
    if not git("ls-files", "--", scope):
        raise ValueError(f"no tracked files under {scope}")
    if dirty := git("status", "--porcelain", "--", scope):
        return [f"uncommitted changes in scope, commit them first:\n{dirty}"]
    used = [int(p.name) for p in hunts.glob("*") if re.fullmatch(r"\d{3}", p.name)]
    run  = hunts / f"{max(used, default=0) + 1:03d}"
    (run / "areas").mkdir(parents=True)
    text = TEMPLATE.read_text(encoding="utf-8")
    name = f"{hunts.resolve().parent.name}-{run.name}"
    for key, value in {
        "{run}": name,
        "{scope}": scope,
        "{commit}": git("rev-parse", "--short=12", "HEAD"),
    }.items():
        text = text.replace(key, value)
    write(run / "findings.md", text.splitlines())
    print((run / "findings.md").as_posix())
    return []


def area_paths(run: Path) -> list[Path]:
    """Return the run's area reports."""
    return sorted((run / "areas").glob("*.md"))


def combine(run: Path) -> list[str]:
    """Add each verified area to findings.md. Never change what is there."""
    target = run / "findings.md"
    lines  = read(target)
    known  = {finding.ident for finding in parse_findings(lines)}

    problems: list[str] = []
    for path in area_paths(run):
        area = read(path)
        if stage_of(area) != "verified":
            continue
        if wrong := check_area(path, Path.cwd()):
            problems += [f"{path.as_posix()}: {problem}" for problem in wrong]
            continue
        for title in ("Minor", "Unproven"):
            extra  = [f"- {path.stem}: {b[2:]}" for b in bullets(area, title)]
            _, end = section(lines, title)
            if end < 0:
                raise ValueError(f"findings.md has no '## {title}' section")
            while not lines[end - 1].strip():
                end -= 1
            lines[end:end] = [line for line in extra if line not in lines]
        for finding in parse_findings(area):
            if finding.ident not in known:
                block = "\n".join(area[finding.start : finding.end]).rstrip()
                lines = [*lines, "", *block.splitlines()]
    if problems:
        return problems
    lines = with_index(lines)
    if problems := check_document(lines):
        return problems
    write(target, lines)
    return []


def coverage_problems(run: Path, lines: list[str]) -> list[str]:
    """Return what the run has not planned, hunted or verified."""
    areas = {row[0].strip("`"): row for row in rows(lines, "Areas")}
    done  = {path.stem: stage_of(read(path)) for path in area_paths(run)}
    problems = [
        f"area {name}: {done.get(name, "not started")}"
        for name in areas
        if name != "skipped" and done.get(name) != "verified"
    ]
    problems += [
        f"area {name}: not in the Areas table" for name in done if name not in areas
    ]
    # `cross` reads the whole scope, so counting it would hide a missed file.
    paths = [
        path
        for name, row in areas.items()
        if name != "cross"
        for path in paths_in(row[-1])
    ]
    commit, scope = header(lines, "Commit"), header(lines, "Scope").strip("`")
    tracked = git("ls-tree", "-r", "--full-tree", "--name-only", commit, "--", scope)
    problems += [
        f"{name}: in no area"
        for name in tracked.splitlines()
        if not any(name == path or name.startswith(f"{path}/") for path in paths)
    ]
    if not rows(lines, "Baseline"):
        problems.append("the Baseline table is empty")
    return problems


def check(target: Path) -> list[str]:
    """Check one area report, or a run and where each area stands."""
    if target.is_file() and target.parent.name == "areas":
        return check_area(target, Path.cwd())
    run      = target.parent if target.is_file() else target
    lines    = read(run / "findings.md")
    known    = {finding.ident for finding in parse_findings(lines)}
    problems = check_document(lines)
    for path in area_paths(run):
        problems += [f"{path.stem}: {p}" for p in check_area(path, Path.cwd())]
        area = read(path)
        if stage_of(area) == "verified":
            problems += [
                f"{f.ident}: not in findings.md, run combine"
                for f in parse_findings(area)
                if f.ident not in known
            ]
    return problems + coverage_problems(run, lines)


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


def pick(found: list[Finding], idents: list[str]) -> list[Finding]:
    """Return the named findings, refusing an unknown ID."""
    by_id = {finding.ident: finding for finding in found}
    if unknown := [ident for ident in idents if ident not in by_id]:
        raise ValueError(f"unknown ID: {", ".join(unknown)}")
    return [by_id[ident] for ident in idents]


def show(path: Path, idents: list[str]) -> list[str]:
    """Print the run's header and baseline, then only the named findings."""
    lines  = read(path)
    chosen = pick(parse_findings(lines), idents)
    first  = next(i for i, line in prose_lines(lines) if line.startswith("## "))

    start, end = section(lines, "Baseline")
    print("\n".join([*lines[:first], *lines[start:end]]))
    for finding in chosen:
        print("\n".join(lines[finding.start : finding.end]).rstrip() + "\n")
    return []


def change(path: Path, idents: list[str], values: dict[str, str]) -> list[str]:
    """Set fields on the named findings and rebuild the index."""
    lines  = read(path)
    before = check_document(lines)
    # An answer to an earlier question must not approve a new one.
    if "question" in values:
        values = {"answer": "none"} | values
    for finding in pick(parse_findings(lines), idents):
        for name, value in values.items():
            label = name.capitalize()
            if label not in finding.field_lines:
                raise ValueError(f"{finding.ident} has no '- {label}:' line")
            lines[finding.field_lines[label]] = f"- {label}: {" ".join(value.split())}"
    if problems := [p for p in check_document(lines) if p not in before]:
        return problems
    write(path, with_index(lines))
    return []


def plan(path: Path, only: str) -> list[str]:
    """Print the lanes that can be fixed at the same time."""
    lines = read(path)
    if header(lines, "Hunt") != "finished":
        return ["the hunt is not finished: run bug-hunt again to resume it"]
    if problems := check_document(lines):
        return problems
    found  = parse_findings(lines)
    wanted = {word for word in re.split(r"[,\s]+", only) if word}
    pick(found, sorted(wanted - {"high", "medium", "low"}))
    ready, skipped = select(found, wanted)
    for number, lane in enumerate(make_lanes(ready), 1):
        print(f"Lane {number}")
        for step, batch in enumerate(lane, 1):
            files = sorted({name for finding in batch for name in finding.files})
            print(f"  batch {number}.{step}: {" ".join(f.ident for f in batch)}")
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
    for name in ("check", "combine", "finish"):
        commands.add_parser(name).add_argument("path", type=Path)
    for name in ("show", "set"):
        command = commands.add_parser(name)
        command.add_argument("path", type=Path)
        command.add_argument("ids", nargs="+")
    for name in EDITABLE:
        command.add_argument(f"--{name}")
    command = commands.add_parser("plan")
    command.add_argument("path", type=Path)
    command.add_argument("--only", default="")
    return parser.parse_args()


def run_command(args: argparse.Namespace) -> list[str]:
    """Run the chosen command and return its problems."""
    match args.command:
        case "new":
            return new(args.path, args.scope)
        case "check":
            return check(args.path)
        case "combine":
            return combine(args.path)
        case "finish":
            return finish(args.path)
        case "show":
            return show(args.path, args.ids)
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
    if not problems and args.command not in ("new", "show", "plan"):
        print("ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
