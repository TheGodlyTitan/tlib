"""Create and check tlib proposals.

The required sections of each form come from the templates in ../assets, so
the layout is defined there only.

Usage:
    python check_proposal.py <file> [<file> ...]
    python check_proposal.py --new <project> "<Name>" [--short]
    python check_proposal.py --changed <file>

Exit codes: 0 clean; 1 problems found, or cited files changed; 2 bad usage.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"

# Sections each status adds to the form's own.
STATUS_SECTIONS = {
    "draft": [],
    "reviewed": ["Review"],
    "approved": ["Decision"],
    "rejected": ["Decision"],
    "complete": ["Decision", "Result"],
}
OPTIONAL = {"Review", "Decision", "Result", "Remarks"}
FIELDS = ["number", "name", "status", "commit"]

FILENAME = re.compile(r"^(\d{3})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
PRIORITY = re.compile(r"^- \*\*Priority:\*\* [^<\s]", re.MULTILINE)
NUMBERED = re.compile(r"^(\d{3})-")
CITATION = re.compile(r"`([^`\s:]+\.[A-Za-z0-9]+):(\d+)(?:-(\d+))?`")
PLACEHOLDER = re.compile(r"^(\*\*[^*]+:\*\*)?\s*(<.*>)?$")


def git(root: Path, *args: str) -> str:
    """Return the output of a git command run in root."""
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return result.stdout.strip()


def parse(text: str) -> tuple[dict[str, str], str, dict[str, list[str]], list[str]]:
    """Return metadata, title, sections by heading and the heading order."""
    lines = text.splitlines()
    meta: dict[str, str] = {}
    if lines[:1] == ["---"] and "---" in lines[1:]:
        end = lines.index("---", 1)
        for line in lines[1:end]:
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
        lines = lines[end + 1 :]

    title, sections, order, body, fenced = "", {}, [], None, False
    for line in lines:
        if line.lstrip().startswith("```"):
            fenced = not fenced
        if not fenced and line.startswith("## "):
            order.append(line[3:].strip())
            body = sections.setdefault(order[-1], [])
        elif not fenced and line.startswith("# ") and not title:
            title = line[2:].strip()
        elif body is not None:
            body.append(line)
    return meta, title, sections, order


def form_headings(form: str) -> list[str]:
    """Return the headings of the `full` or `short` template."""
    return parse((ASSETS / f"{form}.md").read_text(encoding="utf-8"))[3]


def numbered_entries(tasks: Path) -> list[tuple[str, Path]]:
    """Return (number, path) for each numbered file or task folder."""
    found = []
    for path in tasks.rglob("*"):
        match = NUMBERED.match(path.name)
        inside = path.relative_to(tasks).parts[:-1]
        if match and not any(NUMBERED.match(part) for part in inside):
            found.append((match[1], path))
    return found


def next_number(root: Path, project: str) -> str:
    """Return the next number, counting every one the project has ever used."""
    used = [0]
    areas = [f"local/{project}", f"local/archive/{project}"]
    for area in areas:
        used += [int(n) for n, _ in numbered_entries(root / area)]
    history = git(root, "log", "--all", "--name-only", "--format=", "--", *areas)
    used += [int(n) for n in re.findall(r"/(\d{3})-", history)]
    return f"{max(used) + 1:03d}"


def new(root: Path, project: str, name: str, short: bool) -> Path:
    """Write a proposal from a template and return its path."""
    if not (root / project / "pyproject.toml").is_file():
        raise ValueError(f"not a project (no {project}/pyproject.toml)")
    if '"' in name:
        raise ValueError("the name cannot contain a double quote")
    slug = "-".join(re.findall(r"[a-z0-9]+", name.lower()))
    if not slug:
        raise ValueError("the name needs a letter or digit")
    number = next_number(root, project)
    template = (ASSETS / f"{'short' if short else 'full'}.md").read_text(
        encoding="utf-8"
    )
    path = root / "local" / project / "tasks" / f"{number}-{slug}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    text = template.replace("{number}", number).replace("{name}", name)
    text = text.replace("{commit}", git(root, "rev-parse", "--short", "HEAD"))
    with path.open("x", encoding="utf-8", newline="\n") as file:
        file.write(text)
    return path


def check_citations(root: Path, text: str) -> list[str]:
    """Return problems with `path:line` citations."""
    problems = []
    for name, start, end in CITATION.findall(text):
        cited = root / name
        first, last = int(start), int(end or start)
        if not cited.is_file():
            problems.append(f"cited file not found from the root: {name}")
        elif not 1 <= first <= last <= len(cited.read_bytes().splitlines()):
            problems.append(f"cited lines do not exist: {name}:{start}-{last}")
    return problems


def check(path: Path) -> list[str]:
    """Return the problems found in the proposal at path."""
    path = path.resolve()
    text = path.read_text(encoding="utf-8-sig")
    meta, title, sections, order = parse(text)
    problems = []

    parts = path.parts
    if len(parts) < 5 or (parts[-4], parts[-2]) != ("local", "tasks"):
        return ["location must be local/<project>/tasks/NNN-name.md"]
    root = path.parents[3]
    if not (root / parts[-3] / "pyproject.toml").is_file():
        problems.append(f"not a project: {parts[-3]}")

    filename = FILENAME.match(path.name)
    if not filename:
        problems.append("filename must be NNN-lowercase-name.md")

    problems += [f"metadata field missing: {f}" for f in FIELDS if not meta.get(f)]
    number = meta.get("number", "")
    if number and not re.fullmatch(r'"\d{3}"', number):
        problems.append('number must be three digits in quotes, like "012"')
    if filename and number and number.strip('"') != filename[1]:
        problems.append("number does not match the filename")
    if filename:
        for other_number, other in numbered_entries(path.parent):
            if other_number == filename[1] and other != path:
                problems.append(f"number {other_number} is also used by {other.name}")
    expected = f"{number.strip('\"')}: {meta.get('name', '').strip('\"')} Proposals"
    if number and meta.get("name") and title != expected:
        problems.append(f"title must be '# {expected}', matching the metadata")
    if not PRIORITY.search(text.partition("\n## ")[0]):
        problems.append("priority line missing under the title")

    status = meta.get("status", "")
    if status and status not in STATUS_SECTIONS:
        problems.append(f"status must be one of: {', '.join(STATUS_SECTIONS)}")

    full, short = form_headings("full"), form_headings("short")
    core = full if (set(full) - set(short)) & set(order) else short
    problems += [f"section missing: {h}" for h in core if h not in sections]
    problems += [
        f"unexpected section: {h}" for h in sections if h not in {*core, *OPTIONAL}
    ]
    problems += [f"section repeated: {h}" for h in sections if order.count(h) > 1]
    if [h for h in order if h in core] != [h for h in core if h in order]:
        problems.append(f"sections out of order; expected: {', '.join(core)}")
    needed = STATUS_SECTIONS.get(status, [])
    problems += [f"{status} needs section: {h}" for h in needed if h not in sections]

    templates = "".join(
        (ASSETS / f"{kind}.md").read_text(encoding="utf-8")
        for kind in ("full", "short")
    )
    unfilled = {x for x in templates.splitlines() if x.startswith("<")}
    for heading, body in sections.items():
        if all(PLACEHOLDER.match(line.strip()) for line in body):
            problems.append(f"section is empty or a placeholder: {heading}")
        elif unfilled & set(body):
            problems.append(f"template placeholder left in: {heading}")

    overview = [line.strip() for line in sections.get("Overview", [])]
    for field in ("Goal", "Done when", "Assumptions"):
        label = f"**{field}:**"
        start = next((i for i, x in enumerate(overview) if x.startswith(label)), None)
        if start is None:
            problems.append(f"alignment field missing: {field}")
            continue
        value = overview[start][len(label) :].strip()
        # A value may follow on the next lines, such as a list.
        value = value or next((x for x in overview[start + 1 :] if x), "")
        if not value or value.startswith(("**", "#", "<")):
            problems.append(f"alignment field is empty: {field}")

    findings = [line.lstrip() for line in sections.get("Review", [])]
    open_finding = any(line.startswith("- [ ]") for line in findings)
    if open_finding and status not in ("draft", "rejected"):
        problems.append("Review has an open finding")

    if status in ("draft", "reviewed"):
        current = "\n".join(sections.get(core[1], []))
        if not CITATION.search(current):
            problems.append(f"{core[1]} cites no code as `path:line`")
        body_text = "\n".join(
            line for h, body in sections.items() if h != "Review" for line in body
        )
        problems += check_citations(root, body_text)

    return problems


def state(path: Path) -> str:
    """Return the status and open finding count of the proposal at path."""
    meta, _, sections, _ = parse(path.read_text(encoding="utf-8-sig"))
    findings = sections.get("Review", [])
    count = sum(line.lstrip().startswith("- [ ]") for line in findings)
    note = f", {count} open finding(s)" if count else ""
    return f"({meta.get('status', 'no status')}{note})"


def changed(path: Path) -> list[str]:
    """Return cited files that differ from the commit the research was read at."""
    path = path.resolve()
    text = path.read_text(encoding="utf-8-sig")
    commit = parse(text)[0].get("commit", "")
    cited = sorted({name for name, _, _ in CITATION.findall(text)})
    if not commit or not cited:
        raise ValueError("needs a commit field and at least one citation")
    return git(path.parents[3], "diff", "--name-only", commit, "--", *cited).split()


def main() -> int:
    """Run the command line."""
    parser = argparse.ArgumentParser(description="Create and check tlib proposals.")
    parser.add_argument("files", nargs="*", type=Path, help="proposals to check")
    parser.add_argument("--new", nargs=2, metavar=("PROJECT", "NAME"))
    parser.add_argument("--short", action="store_true", help="with --new")
    parser.add_argument("--changed", type=Path, metavar="FILE")
    args = parser.parse_args()

    try:
        if args.new:
            root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel"))
            print(new(root, *args.new, args.short).relative_to(root).as_posix())
            return 0
        if args.changed:
            names = changed(args.changed)
            print("\n".join(names) if names else "No cited file has changed.")
            return 1 if names else 0
        if not args.files:
            parser.error("give a file, --new or --changed")
        failed = 0
        for path in args.files:
            problems = check(path)
            failed += bool(problems)
            print(f"{'FAIL' if problems else 'OK'}: {path} {state(path)}")
            for problem in problems:
                print(f"  {problem}")
        return 1 if failed else 0
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"error: {getattr(exc, 'stderr', None) or exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
