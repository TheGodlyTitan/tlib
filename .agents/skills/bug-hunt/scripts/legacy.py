"""Stage the two Endpoint hunt formats without writing to either source."""

import csv
import re
from collections import Counter
from pathlib import Path

from constants import FINDING_COLUMNS, HEADING, PARTS, QUESTION_COLUMNS
from document import header, read, section, table, words_in
from finding import parse_findings
from issues import HANDOFF, allocate, plan, registry, validate
from repo import git
from report import Report, index


def write(path: Path, content: str) -> None:
    """Write one deterministic staging artifact."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8", newline="\n")


def segment(lines: list[str], label: str) -> str:
    """Copy a historical section verbatim."""
    start, end = section(lines, label)
    return "\n".join(lines[start + 1:end]).strip() if start >= 0 else ""


def patches(repo: Path) -> dict[str, str]:
    """Collect reachable non-merge patches once for the import."""
    log = git("-C", str(repo), "log", "--no-merges", "--format=%x1e%H", "--no-color",
              "--no-ext-diff", "--no-renames", "-U1", "HEAD", "--",
              "endpoint", ".github")
    return {part[:40]: part[40:] for part in log.split("\x1e") if part}


def survival(repo: Path, patch: str) -> list[str]:
    """Check each hunk for surviving changes and reversions."""
    gaps = []
    for diff in patch.split("\ndiff --git ")[1:]:
        name = diff.splitlines()[0].split(" b/")[-1]
        path = repo / name
        if not path.is_file():
            gaps.append(name)
            continue
        text  = "\n" + path.read_text(encoding="utf-8") + "\n"
        hunks = re.split(r"(?m)^@@ .*?@@.*\n", diff)[1:]
        if not hunks:
            gaps.append(name)
        for hunk in hunks:
            lines  = hunk.splitlines()
            before = "\n".join(s[1:] for s in lines if s.startswith((" ", "-")))
            after  = "\n".join(s[1:] for s in lines if s.startswith((" ", "+")))
            if not after.strip() or "\n" + after + "\n" not in text or (
                before.strip() and "\n" + before + "\n" in text
            ):
                gaps.append(name)
                break
    return gaps if "diff --git " in patch else ["missing diff"]


def recover(note: str, status: str, repo: Path) -> list[str]:
    """Distinguish held work from unchecked and failed candidate patches."""
    if status == "unverified":
        return ["-", "-", "unverified", "independent check and owner answer"]
    if status == "deferred":
        return ["-", "-", "owner decision", "hold for owner"]
    if status == "blocked" and "endpoint-002/" not in note:
        return ["-", "-", "two failures and revert", "review residual scope"]
    if "STATE: not started" in note:
        return ["-", "-", "not started", "confirm and fix"]
    branch = re.search(r"endpoint-002/[\w.-]+", note)
    if not branch:
        return ["-", "-", "unknown", "review history"]
    ref     = branch[0].rstrip(".")
    text    = note.split("not merged")[0] if status == "open" else note
    commits = re.findall(r"\b[0-9a-f]{7,40}\b", text)
    full    = []
    for short in dict.fromkeys(commits):
        oid = git("-C", str(repo), "rev-parse", "--verify", short + "^{commit}")
        git("-C", str(repo), "merge-base", "--is-ancestor", oid, ref)
        full.append(oid)
    if not full:
        raise ValueError(f"missing candidates on {ref}")
    if status == "blocked":
        result = ["failed twice", "hold for reviewed repair"]
    elif "FAILED" in note:
        result = ["first check failed", "repair and recheck"]
    elif "check unfinished" in note:
        result = ["partial check", "finish independent check"]
    else:
        result = ["unchecked", "check existing candidate"]
    return [ref, " ".join(full), *result]


def tracker(folder: Path) -> list[tuple[int, list[str]]]:
    """Read seven or eight columns with the original row numbers."""
    lines   = read(folder / "findings.md")
    columns = FINDING_COLUMNS if folder.name == "002" else FINDING_COLUMNS[:-1]
    rows    = table(lines, "Findings", columns)
    places  = [i for i, line in enumerate(lines, 1) if line.startswith("| [")]
    return list(zip(places, rows, strict=True))


def migrate(project: Path, source: Path, output: Path) -> None:
    """Build a review package from a clean Endpoint integration snapshot."""
    from leads import reconcile

    repo = Path(git("-C", str(project), "rev-parse", "--show-toplevel")).resolve()
    if output.is_relative_to(repo) or output.is_relative_to(source) or output.exists():
        raise ValueError("use a fresh scratch directory outside the repository")
    if project != repo / "endpoint" or source != repo / "local/endpoint/hunts":
        raise ValueError("expected Endpoint and its hunt directories")
    paths = ("endpoint", "local/endpoint/hunts")
    if git("-C", str(repo), "status", "--porcelain", "--", *paths):
        raise ValueError("legacy or project files have uncommitted changes")
    head    = git("-C", str(repo), "rev-parse", "HEAD")
    history = patches(repo)
    records: dict[str, Report] = {}
    aliases: dict[str, str] = {}
    audit    = []
    review   = []
    mapping  = []
    recovery = []
    counts   = Counter()
    runs     = {}
    for run in ("001", "002"):
        folder = source / run
        lines  = read(folder / "findings.md")
        runs[run] = lines
        questions = {
            key: (q, a) for key, q, a in table(lines, "Questions", QUESTION_COLUMNS)
        }
        modules   = {}
        for path in sorted((folder / "modules").glob("*.md")):
            for finding in parse_findings(read(path)):
                if finding.ident in modules:
                    raise ValueError(f"ambiguous module heading {finding.ident}")
                modules[finding.ident] = (path, finding)
        for number, cells in tracker(folder):
            if run == "001":
                cells.insert(5, "none")
            link, title, severity, old, depends, after, commit, note = cells
            key    = link.split("]")[0][1:]
            alias  = f"HUNT-{run}/{key}"
            origin = f"local/endpoint/hunts/{run}/findings.md:{number}"
            path, finding = modules.pop(key)
            if link != f"[{key}](modules/{path.name})" or alias in aliases:
                raise ValueError(f"{origin} inconsistent report link {link}")
            meta     = finding.fields
            location = f"local/endpoint/hunts/{run}/modules/{path.name}"
            location += f":{finding.start + 1}"
            kind  = meta["Type"]
            ident = allocate(records, kind)
            aliases[alias] = ident
            counts[run, old] += 1
            status = "deferred" if old == "declined" else old
            note   = "" if note == "none" else note
            question, answer = questions.pop(key, ("", ""))
            if answer == "none":
                answer = ""
            if old == "declined":
                note = "Legacy declined. " + note
            if old == "rejected" and "worth" in note:
                review.append(f"{alias} retained rejected. Review intent at {origin}")
            if meta.get("Status", old) != old:
                prior = meta["Status"]
                audit.append(f"{alias} module {prior} -> tracker {old} at {origin}")
            if finding.title != title or meta.get("Severity") != severity:
                review.append(f"{alias} title or severity differs at {location}")
            if meta.get("Note", "none") != "none" and meta["Note"] not in note:
                audit.append(f"{alias} module note {location}: {meta["Note"]}")
            parts = {part: finding.parts.get(part, "") for part in PARTS}
            parts["Context"] += f"\n\nLegacy {alias} · {origin} · {location}"
            parts["Context"] += "\n\n" + meta["Where"]
            snapshot = header(lines, "Commit")
            parts["Context"] += f"\n\nBaseline {snapshot}. Recorded outcome {old}."
            if run == "001":
                parts["Context"] += f" See original/modules/{path.name}, trace.md."
            if old == "declined":
                parts["Context"] += " Owner retained the documented behavior."
            if alias == "HUNT-001/adapters.generics-03":
                parts["Context"] += " Revert 6eff4b2. Narrower successor "
                parts["Context"] += "HUNT-002/adapters.generics-02."
                review.append(f"{alias} verify residual instance scope")
            if alias == "HUNT-002/adapters.generics-02":
                parts["Context"] += " Follows HUNT-001/adapters.generics-03."
            commits = []
            if old == "fixed":
                gaps = []
                for short in words_in(commit):
                    matches = [oid for oid in history if oid.startswith(short)]
                    if len(matches) != 1:
                        gaps.append(short + " ambiguous or unreachable")
                        continue
                    oid = matches[0]
                    commits.append(oid)
                    gaps.extend(survival(repo, history[oid]))
                parts["Context"] += f" Legacy commits {commit}."
                if gaps or not commits or note.startswith("Partly"):
                    status = "unverified"
                    reason = ", ".join(gaps) or note
                    why    = f"{alias} verify survival of {commit}: {reason}"
                    review.append(why)
                    note    = "Check historical fix. " + note
                    commits = []
                else:
                    audit.append(f"{alias} surviving postimages {commit}")
            where = re.search(r"endpoint/([^\s:\x60]+:\d+(?:-\d+)?)", meta["Where"])
            if where:
                place = where[1]
            else:
                file, symbol = re.findall(r"\x60([^\x60]+)\x60", meta["Where"])[:2]
                line = next(i for i, text in enumerate(read(repo / file), 1)
                            if text.startswith(f"def {symbol}("))
                place = file.removeprefix("endpoint/") + f":{line}"
                parts["Context"] += f" Location resolved at {head}."
            files = [p[9:] for p in finding.files if p.startswith("endpoint/")]
            if len(files) != len(finding.files):
                review.append(f"{alias} external files require review: {finding.files}")
                parts["Context"] += "\n\nOriginal files " + meta["Files"]
            symbols = re.findall(r"\x60([\w.]+)\x60", meta["Where"])
            fields = dict(id=ident, title=title, type=kind, severity=severity,
                          status=status, where=place,
                          symbol=symbols[0] if symbols else "", question=question,
                          answer=answer, note=note, duplicate_of="")
            lists = dict(files=files, known_as=[alias], commits=commits,
                         depends=words_in(depends), after=words_in(after))
            records[ident] = Report(fields, lists, parts)
            outcome = f"tracker {old}, evidence {location}"
            mapping.append((alias, origin, ident, status, outcome))
            if old in ("open", "blocked", "unverified", "declined"):
                recovery.append((run, ident, alias, *recover(note, status, repo), note))
        if modules or questions:
            raise ValueError(f"unmatched records {list(modules)} {list(questions)}")
    for item in records.values():
        prefix = item.lists["known_as"][0].split("/")[0]
        for field in ("depends", "after"):
            item.lists[field] = [aliases[f"{prefix}/{k}"] for k in item.lists[field]]
    leads = reconcile(source, records, aliases, mapping, review)
    validate(records, repo)
    root = output / "issues"
    for key, item in records.items():
        write(root / "reports" / f"{key}.md", item.render())
    for run, lines in runs.items():
        items   = [r for r in records.values()
                   if r.lists["known_as"][0].startswith(f"HUNT-{run}/")]
        start   = next(i for i, line in enumerate(lines) if line.startswith("## "))
        content = [f"# HUNT-{run}", *lines[1:start]]
        content.extend(["## Baseline", "", segment(lines, "Baseline"), "",
                        "## Areas", "", segment(lines, "Areas"), "",
                                        segment(lines, "Skipped"), "", "## Lanes", "",
                        "| " + " | ".join(HANDOFF) + " |", "|---|---|---|---|---|"])
        for number, ident, alias, branch, commits, check, action, note in recovery:
            if run == number:
                row = [ident, branch, commits, check, action]
                content.append("| " + " | ".join(row) + " |")
        content.extend(["", "## Findings", ""])
        for item in items:
            link = f"[{item.ident}](../reports/{item.ident}.md)"
            content.append(f"- {link} · " + item.lists["known_as"][0])
        content.extend(["", "## Questions", ""])
        for item in items:
            if item.fields["question"]:
                link = f"[{item.ident}](../reports/{item.ident}.md)"
                content.append(f"- {link} · " + item.fields["question"])
        content.extend(["", "## Legacy follow-up", "", *leads[run]])
        write(root / "hunts" / f"HUNT-{run}.md", "\n".join(content))
    staged = registry(root, repo)
    write(root / "index.md", index(list(staged.values())))
    write(output / "resume.md", plan(root, staged))
    write(output / "review.md", "\n".join("- " + line for line in review))
    write(output / "audit.md", "\n".join("- " + line for line in audit))
    for name, columns, rows in (
        ("crosswalk", ["source key", "reference", "proposed ID",
                       "status", "disposition"], mapping),
        ("recovery", ["run", "issue", "source", *HANDOFF[1:], "detail"], recovery),
    ):
        with (output / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(columns)
            writer.writerows(rows)
    totals = Counter(item.fields["status"] for item in records.values())
    rows   = sum(counts.values())
    summary = [f"Snapshot {head}", f"Source rows {dict(counts)}",
               f"Reports {dict(totals)}",
               f"{rows} tracker rows + {len(records)-rows} additional reports"
               f" = {len(records)} reports. {len(mapping)-rows} follow-up rows.",
               f"{len(review)} review items. No dangling report edges."]
    write(output / "summary.md", "\n\n".join(summary))
    print("\n".join(summary))
