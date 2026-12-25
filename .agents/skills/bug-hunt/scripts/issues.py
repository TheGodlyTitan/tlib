"""Manage one project's reports, derived index and fix plan."""

import argparse
import hashlib
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from constants import SEVERITIES
from document import read, section, table, words_in
from entry import Entry
from lanes import make_lanes, select
from repo import git
from report import STATUSES, Report, index, load, parse

EDITABLE = (
    "severity", "title", "note", "question", "answer", "duplicate_of",
    "where", "symbol",
)


MOVES = {
    "unverified": {"open", "rejected", "duplicate"},
    "open":       set(STATUSES) - {"unverified"},
    "blocked":    {"open"},
    "deferred":   {"open"},
    "fixed":      {"open"},
    "duplicate":  {"open"},
    "stale":      {"open"},
    "rejected":   {"open"},
}
HANDOFF = ("ID", "Branch", "Candidates", "Last check", "Next action")


def publish(path: Path, text: str) -> None:
    """Replace a complete file atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        stream.write(text.encode("utf-8"))
    temporary = Path(stream.name)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def revision(report: Report) -> str:
    """Identify the report a coordinator actually read."""
    return hashlib.sha256(report.render().encode()).hexdigest()


def validate(records: dict[str, Report], repo: Path) -> None:
    """Validate references, commit ancestry and ordering across reports."""
    ancestors = set()
    if any(item.lists["commits"] for item in records.values()):
        ancestors = set(git("-C", str(repo), "rev-list", "HEAD").splitlines())
    aliases: dict[str, str] = {}
    graph: dict[str, set[str]] = {}
    for key, item in records.items():
        item.check(key)
        for alias in item.lists["known_as"]:
            if not alias or aliases.setdefault(alias, key) != key:
                raise ValueError(f"{key}: ambiguous alias {alias}")
        for commit in item.lists["commits"]:
            if commit not in ancestors:
                raise ValueError(f"{key}: need full commit on branch: {commit}")
        target = item.fields["duplicate_of"]
        if target and (target not in records or records[target].fields["duplicate_of"]):
            raise ValueError(f"{key}: invalid canonical target {target}")
        refs = set(item.lists["depends"] + item.lists["after"])
        if target:
            refs.add(target)
        missing = refs - records.keys()
        if missing:
            raise ValueError(f"{key}: unknown references {sorted(missing)}")
        graph[key] = refs
    while graph:
        ready = {key for key, deps in graph.items() if not deps}
        if not ready:
            raise ValueError(f"cycle among {sorted(graph)}")
        graph = {key: deps - ready for key, deps in graph.items() if key not in ready}


def registry(root: Path, repo: Path) -> dict[str, Report]:
    """Read the reports directly, even when the index is stale."""
    for folder in (root, root / "reports", root / "hunts"):
        if folder.resolve() != folder.absolute():
            raise ValueError(f"unexpected redirected registry path {folder}")
    records = {}
    for path in sorted((root / "reports").glob("*.md")):
        if path.is_symlink():
            raise ValueError(f"redirected report {path}")
        records[path.stem] = load(path)
    validate(records, repo)
    return records


def allocate(records: dict[str, Report], kind: str) -> str:
    """Allocate from the highest published number for this type."""
    numbers = [int(key.split("-")[1]) for key in records
               if key.startswith(kind.upper() + "-")]
    return f"{kind.upper()}-{max(numbers, default=0) + 1:04d}"


def handoffs(root: Path) -> dict[str, list[str]]:
    """Read the latest recorded check and recovery action per issue."""
    rows = {}
    for hunt in sorted((root / "hunts").glob("HUNT-*.md")):
        for key, *values in table(read(hunt), "Lanes", HANDOFF):
            rows[key] = values
    return rows


def plan(root: Path, records: dict[str, Report], only: str = "", hunt: str = "") -> str:
    """Build lanes and attach recorded recovery steps."""
    wanted = set(words_in(only))
    if bad := wanted - records.keys() - set(SEVERITIES):
        raise ValueError(f"unknown selection {sorted(bad)}")
    if hunt:
        if not re.fullmatch(r"HUNT-\d{3,}", hunt):
            raise ValueError("invalid hunt")
        lines = read(root / "hunts" / f"{hunt}.md")
        start, end = section(lines, "Findings")
        linked = set(re.findall(r"\[([A-Z]+-\d+)\]", "\n".join(lines[start:end])))
        if start < 0 or linked - records.keys():
            raise ValueError("missing Findings or unknown issue")
        wanted = {key for key in linked if not wanted or key in wanted
                  or records[key].fields["severity"] in wanted}
        if not wanted:
            return "No matching findings\n"
    canonical = {key: item.fields["duplicate_of"] or key
                 for key, item in records.items()}
    wanted  = {canonical.get(key, key) for key in wanted}
    entries = []
    actions = handoffs(root)
    if actions.keys() - records.keys():
        raise ValueError("unknown issue in Lanes")
    for key, item in records.items():
        fields = item.fields
        needs  = [canonical[ref] for ref in item.lists["depends"]]
        after  = [canonical[ref] for ref in item.lists["after"]]
        entries.append(Entry(
            key, key, fields["title"], fields["severity"], fields["status"],
            depends=" ".join(needs), after=" ".join(after), files=item.lists["files"],
            question=fields["question"], answer=fields["answer"],
        ))
    ready, skipped = select(entries, wanted)
    # A stale or rejected prerequisite may still lack the required behavior.
    for key, entry in list(ready.items()):
        pending = ("stale", "rejected")
        if any(records[ref].fields["status"] in pending for ref in entry.needs):
            entry.question = "Confirm prerequisite behavior and revise depends"
            entry.answer   = ""
            skipped[key]   = entry.question
    ready, reasons = select(entries, wanted)
    lines = ["Selected: " + (", ".join(sorted(ready)) or "none")]
    for lane, batches in enumerate(make_lanes(ready), 1):
        for step, batch in enumerate(batches, 1):
            lines.append(f"Lane {lane}, batch {step}")
            for entry in batch:
                action  = actions.get(entry.ident, ["confirm and fix"])
                files   = ", ".join(entry.files)
                details = " | ".join(action)
                lines.append(f"  {entry.ident} | {details} | {files}")
    for key, item in records.items():
        if wanted and key not in wanted and item.fields["severity"] not in wanted:
            continue
        if key in reasons or item.fields["status"] in ("blocked", "deferred"):
            reason  = skipped.get(key, reasons.get(key, item.fields["status"]))
            details = " | ".join(actions.get(key, []))
            lines.append(f"Hold {key}: {reason} | {details}")
    return "\n".join(lines).rstrip() + "\n"


def change(item: Report, args: argparse.Namespace) -> None:
    """Apply a guarded transition and append its evidence."""
    data = item.fields
    if args.expected != revision(item):
        raise ValueError("stale revision, read the report again")
    old = data["status"]
    new = args.status or old
    if new != old:
        if new not in MOVES[old] or not args.check_result.strip():
            raise ValueError(f"illegal transition or missing check: {old} to {new}")
        item.lists["commits"] = []
        data["duplicate_of"] = ""
        data["status"] = new
        if new in ("blocked", "deferred", "stale", "rejected") and not args.note:
            raise ValueError("supply a reason in note")
    if args.question is not None and args.question != data["question"]:
        if args.answer is not None:
            raise ValueError("record a new answer separately")
        data["answer"] = ""
    for key in EDITABLE:
        value = getattr(args, key)
        if value is not None:
            data[key] = value
    for key in ("files", "depends", "after", "commits"):
        value = getattr(args, key)
        if value is not None:
            item.lists[key] = value
    if args.check_result:
        result = item.parts["Verified"] + "\n\n" + args.check_result
        item.parts["Verified"] = result.strip()


def execute(root: Path, args: argparse.Namespace) -> None:
    """Validate all changes before publishing the report and derived view."""
    records = registry(root, args.project)
    action  = args.command
    target  = root / "index.md"
    if action == "plan":
        print(plan(root, records, args.only, args.hunt), end="")
        return
    if action == "check":
        if handoffs(root).keys() - records.keys():
            raise ValueError("unknown issue in Lanes")
        for path in (root / "hunts").glob("HUNT-*.md"):
            plan(root, records, hunt=path.stem)
        if target.read_text(encoding="utf-8") != index(list(records.values())):
            raise ValueError(f"{target}: stale index")
        print(f"ok: {len(records)} reports")
        return
    if action in ("show", "set"):
        if args.id not in records:
            raise ValueError(f"unknown id {args.id}")
        item = records[args.id]
        if action == "show":
            print(item.render(), end="")
            print(f"Revision: {revision(item)}")
            return
        change(item, args)
    if action == "add":
        draft = parse(args.draft.read_text(encoding="utf-8"))
        if draft.ident != "draft" or draft.fields["status"] != "unverified":
            raise ValueError("expected unverified draft")
        token = "submission/" + args.submission
        prior = next((r for r in records.values()
                      if token in r.lists["known_as"]), None)
        if prior:
            if (prior.parts["Evidence"] != draft.parts["Evidence"]
                    or prior.fields["type"] != draft.fields["type"]):
                raise ValueError("submission token already used with other evidence")
            item = prior
        else:
            draft.fields["id"] = allocate(records, draft.fields["type"])
            draft.lists["known_as"].append(token)
            item = draft
            records[item.ident] = item
    if action in ("add", "set"):
        validate(records, args.project)
        text = item.render()
        if parse(text) != item:
            raise ValueError("report does not round trip")
        publish(root / "reports" / f"{item.ident}.md", text)
        print(item.ident, revision(item))
    publish(target, index(list(records.values())))


def main() -> None:
    """Run a registry command from the project checkout."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("index", "check"):
        commands.add_parser(name)
    commands.add_parser("show").add_argument("id")
    add = commands.add_parser("add")
    add.add_argument("draft", type=Path)
    add.add_argument("--submission", required=True)
    update = commands.add_parser("set")
    update.add_argument("id")
    update.add_argument("--expected", required=True)
    update.add_argument("--check-result", default="")
    update.add_argument("--status", choices=STATUSES)
    for key in EDITABLE:
        update.add_argument("--" + key.replace("_", "-"))
    for key in ("files", "depends", "after", "commits"):
        update.add_argument("--" + key, nargs="*")
    planning = commands.add_parser("plan")
    planning.add_argument("--only", default="")
    planning.add_argument("--hunt", default="")
    legacy = commands.add_parser("import")
    legacy.add_argument("source", type=Path)
    legacy.add_argument("output", type=Path)
    legacy.add_argument("--results", type=Path)
    args         = parser.parse_args()
    args.project = args.project.resolve(strict=True)
    root         = args.project / "issues"
    if args.command == "import":
        from legacy import migrate

        source = args.source.resolve(strict=True)
        migrate(args.project, source, args.output.resolve(), args.results)
    elif args.command in ("add", "set", "index"):
        if root.is_symlink():
            raise ValueError("redirected issues directory")
        root.mkdir(exist_ok=True)
        lock = root / ".publishing"
        lock.mkdir()
        try:
            execute(root, args)
        finally:
            lock.rmdir()
    else:
        execute(root, args)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (ValueError, OSError) as error:
        sys.exit(f"error: {error}")
