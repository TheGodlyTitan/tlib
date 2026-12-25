"""Stage the two Endpoint hunt formats without writing to either source."""

from __future__ import annotations

from collections import Counter
from itertools import groupby
from pathlib import Path
from xml.etree import ElementTree
import ast
import csv
import re

from findings import parse_findings
from helpers import (
    FINDING_COLUMNS,
    HANDOFF,
    PARTS,
    QUESTION_COLUMNS,
    allocate,
    git,
    header,
    is_on_branch,
    read,
    section,
    table,
    words_in,
)
from issues import plan, publish_views, registry, validate
from leads import reconcile
from report import Report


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


def imports(text: str) -> set[tuple[str | None, str, str | None]]:
    """Collect imported names, including multiline imports."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set()
    return {
        (node.module, alias.name, alias.asname)
        for node in tree.body if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }


def retained(text: str, hunk: str) -> bool:
    """Check additions independently of unrelated neighboring edits."""
    lines   = hunk.splitlines()
    before  = "\n".join(s[1:] for s in lines if s.startswith((" ", "-")))
    after   = "\n".join(s[1:] for s in lines if s.startswith((" ", "+")))
    removed = [s[1:] for s in lines if s.startswith("-") and s[1:].strip()]
    if removed and "\n" + before + "\n" in text:
        return False
    if after.strip() and "\n" + after + "\n" in text:
        return True
    blocks = []
    for added, group in groupby(lines, lambda row: row.startswith("+")):
        if added:
            block = "\n".join(line[1:] for line in group).strip("\n")
            if block.strip():
                blocks.append(block)
    if not blocks:
        return False
    for block in blocks:
        if "\n" + block + "\n" in text:
            continue
        if all(s.startswith("from ") for s in block.splitlines()):
            names = imports(block)
            if names and names <= imports(text):
                continue
        return False
    return True


def survival(repo: Path, patch: str) -> list[str]:
    """Check each postimage and retain changed hunks for review."""
    gaps = []
    for diff in patch.split("\ndiff --git ")[1:]:
        name = diff.splitlines()[0].split(" b/")[-1]
        path = repo / name
        if not path.is_file():
            gaps.append(name)
            continue
        text  = "\n" + path.read_text(encoding="utf-8") + "\n"
        hunks = re.split(r"(?m)^@@ .*?@@.*\n", diff)[1:]
        if not hunks or not all(retained(text, hunk) for hunk in hunks):
            gaps.append(name)
    return gaps if "diff --git " in patch else ["missing diff"]


def passed(results: Path) -> set[str]:
    """Require every collected parameterization to pass on both Pythons."""
    runs = []
    for version in ("3.12", "3.14"):
        suite  = ElementTree.parse(results / f"tests-{version}.xml")
        names  = set()
        failed = set()
        for case in suite.iter("testcase"):
            name = case.attrib["classname"] + "." + case.attrib["name"].split("[")[0]
            names.add(name)
            tags = ("failure", "error", "skipped")
            if any(case.find(tag) is not None for tag in tags):
                failed.add(name)
        runs.append(names - failed)
    return runs[0] & runs[1]


def test_bodies(text: str) -> dict[str, str]:
    """Compare test definitions including decorators and assertions."""
    return {
        node.name: ast.dump(node)
        for node in ast.parse(text).body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test_")
    }


def regressions(
    repo:    Path,
    commits: list[str],
    history: dict[str, str],
    passing: set[str],
) -> list[str]:
    """Match the original regression tests by file, body and outcome."""
    matches = []
    for oid in commits:
        previous = len(matches)
        for diff in history[oid].split("\ndiff --git ")[1:]:
            path = diff.splitlines()[0].split(" b/")[-1]
            if not path.startswith("endpoint/tests/") or not path.endswith(".py"):
                continue
            added = re.findall(r"(?m)^\+(?:async )?def (test_\w+)\(", diff)
            if not added:
                continue
            if not (repo / path).is_file():
                return []
            current = test_bodies((repo / path).read_text(encoding="utf-8"))
            then    = test_bodies(git("-C", str(repo), "show", f"{oid}:{path}"))
            for name in added:
                target = path[9:-3].replace("/", ".") + "." + name
                if target not in passing or name not in then:
                    return []
                if current.get(name) != then[name]:
                    return []
                matches.append(target)
        if len(matches) == previous:
            return []
    return matches


def recover(note: str, status: str, repo: Path) -> list[str]:
    """Distinguish held work from unchecked and failed candidate patches."""
    if status == "unverified":
        return ["-", "-", "unverified", "independent check and owner answer"]
    if status == "deferred":
        return ["-", "-", "owner decision", "hold for owner"]
    if status == "blocked" and "endpoint-002/" not in note:
        attempts = [git("-C", str(repo), "rev-parse", f"{sha}^{{commit}}")
                    for sha in ("5b35c06", "c259ffd", "6eff4b2")]
        for oid in attempts:
            git("-C", str(repo), "merge-base", "--is-ancestor", oid, "HEAD")
        return ["-", " ".join(attempts[:2]), "two failures, reverted " + attempts[2],
                "review residual scope"]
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
        if is_on_branch(repo, oid):
            raise ValueError(f"candidate already integrated. Reconcile {oid}")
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


def migrate(
    project: Path,
    source:  Path,
    output:  Path,
    results: Path | None,
) -> None:
    """Build a review package from a clean Endpoint integration snapshot."""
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
    tree    = git("-C", str(repo), "rev-parse", "HEAD:endpoint")
    passing = set()
    if results:
        if read(results / "endpoint-tree.txt") != [tree]:
            raise ValueError("test results belong to a different Endpoint tree")
        passing = passed(results)
    records: dict[str, Report] = {}
    aliases: dict[str, str] = {}
    audit    = []
    review   = []
    mapping  = []
    recovery = []
    counts   = Counter()
    runs     = {}
    trace    = {}
    for i, row in enumerate(read(source / "001/trace.md"), 1):
        if re.match(r"^\| [\w.]+-\d+ ", row):
            key, *data = row[2:-2].split(" | ")
            trace[key] = (i, data)
    originals = {}
    for path in sorted((source / "001/original/modules").glob("*.md")):
        for i, row in enumerate(read(path), 1):
            if match := re.match(r"^## ([\w.]+-\d+):", row):
                originals[match[1]] = f"original/modules/{path.name}:{i}"
    for run in ("001", "002"):
        folder = source / run
        lines  = read(folder / "findings.md")
        runs[run] = lines
        questions = {
            key: (q, a) for key, q, a in table(lines, "Questions", QUESTION_COLUMNS)
        }
        modules   = {}
        for path in sorted((folder / "modules").glob("*.md")):
            body = read(path)
            if run == "002":
                for i, row in enumerate(body, 1):
                    for name in re.findall(r"\b(Minor|Unproven|Considered)\b", row):
                        if f"## {name}" not in body:
                            ref = f"002/modules/{path.name}:{i}"
                            review.append(f"{ref} missing {name} section")
            for finding in parse_findings(body):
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
            if meta.get("Question", "none") != (question or "none"):
                review.append(f"{alias} question differs. Kept tracker {origin}")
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
            if meta.get("Note", "none") != "none" and meta["Note"] not in note:
                review.append(f"{alias} see additional module note at {location}")
            parts = {part: finding.parts.get(part, "") for part in PARTS}
            parts["Context"] += f"\n\nLegacy {alias} · {origin} · {location}"
            parts["Context"] += "\n\n" + meta["Where"]
            snapshot = header(lines, "Commit")
            parts["Context"] += f"\n\nBaseline {snapshot}. Recorded outcome {old}."
            if run == "001":
                row, data = trace.pop(key)
                category, raised, tracked, verdict, outcome, check, changed, side = data
                if (category, tracked, outcome) != (kind, severity, old):
                    review.append(f"{alias} trace.md:{row} differs. Kept {origin}")
                fallback = "combined finding, see original/elsewhere.md"
                original = originals.pop(key, fallback)
                parts["Context"] += (
                    f" See {original}, trace.md:{row}. Raised {raised}, "
                    f"verdict {verdict}, first check {check}, changes {changed}, "
                    f"side effect {side}. Converted scope is historical."
                )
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
                gaps      = []
                uncertain = []
                for short in words_in(commit):
                    matches = [oid for oid in history if oid.startswith(short)]
                    if len(matches) != 1:
                        gaps.append(short + " ambiguous or unreachable")
                        continue
                    oid = matches[0]
                    commits.append(oid)
                    if missing := survival(repo, history[oid]):
                        gaps.extend(missing)
                        uncertain.append(oid)
                parts["Context"] += f" Legacy commits {commit}."
                if gaps and passing and len(commits) == len(words_in(commit)):
                    tests = regressions(repo, uncertain, history, passing)
                    if tests and not note.startswith("Partly"):
                        detail = ", ".join(tests)
                        audit.append(f"{alias} matched regression bodies: {detail}")
                        parts["Verified"] += (
                            f"\n\nMigration check on Endpoint tree {tree}. "
                            f"Original regression tests passed on Python 3.12 "
                            f"and 3.14. {detail}"
                        )
                        gaps = []
                if gaps or not commits or note.startswith("Partly"):
                    status = "unverified"
                    reason = ", ".join(gaps) or note
                    why    = f"{alias} verify survival of {commit}: {reason}"
                    review.append(why)
                    note    = "Check historical fix. " + note
                    commits = []
                else:
                    audit.append(f"{alias} applied evidence for {commit}")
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
                handoff = recover(note, status, repo)
                if handoff[0] != "-":
                    touched = set()
                    for oid in handoff[1].split():
                        names = git("-C", str(repo), "diff-tree", "--no-commit-id",
                                    "--name-only", "-r", oid)
                        touched.update(p.removeprefix("endpoint/")
                                       for p in names.splitlines())
                    if touched != set(files):
                        review.append(f"{alias} candidate scope differs. See {ident}")
                        parts["Context"] += "\n\nProposed " + meta["Files"]
                        files.extend(sorted(touched - set(files)))
                    actual = ", ".join(sorted(touched))
                    parts["Context"] += "\n\nCandidate paths " + actual
                    if "owner" in note.lower():
                        review.append(f"{alias} owner caveat. See {ident}")
                if status == "unverified":
                    review.append(f"{alias} needs check and owner answer. See {ident}")
                recovery.append((run, ident, alias, *handoff, note))
        if modules or questions:
            raise ValueError(f"unmatched records {list(modules)} {list(questions)}")
    if trace or originals:
        raise ValueError(f"unmatched evidence {list(trace)} {list(originals)}")
    for item in records.values():
        prefix = item.lists["known_as"][0].split("/")[0]
        for field in ("depends", "after"):
            item.lists[field] = [aliases[f"{prefix}/{k}"] for k in item.lists[field]]
    leads = reconcile(source, records, aliases, mapping, review, passing)
    for key, item in records.items():
        locations = [item.fields["where"].split(":")[0], *item.lists["files"]]
        for path in dict.fromkeys(locations):
            if not (project / path).is_file():
                review.append(f"{key} missing path {path}. Resolve before work")
    validate(records, repo)
    root = output / "issues"
    for key, item in records.items():
        write(root / "reports" / f"{key}.md", item.render())
    for run, lines in runs.items():
        items   = [r for r in records.values()
                   if r.lists["known_as"][0].startswith(f"HUNT-{run}/")]
        start    = next(i for i, line in enumerate(lines) if line.startswith("## "))
        original = [line for line in lines[1:start] if not line.startswith("- Count:")]
        content  = [f"# HUNT-{run}", *original]
        content.extend(["Historical run. See ../open.md and ../closed.md for current counts.", ""])
        if run == "001":
            content.extend(["Approval and combined check not recorded here.", ""])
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
    publish_views(root, staged)
    write(output / "resume.md", plan(root, staged))
    review_header = (
        "# Review before publication\n\n"
        "See audit.md for tracker overrides and fix evidence. "
        "Locations and callers refer to historical snapshots. Recheck proposed "
        "paths before scheduling. See recovery.csv for incomplete checks.\n\n"
    )
    items_text = "\n".join("- " + line for line in review)
    write(output / "review.md", review_header + items_text)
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
    totals  = Counter(item.fields["status"] for item in records.values())
    rows    = sum(counts.values())
    follow  = [row[2].split(", ") for row in mapping[rows:] if row[2]]
    hits    = Counter(key for links in follow for key in links)
    summary = [f"# Snapshot {head}", f"Endpoint tree {tree}"]
    for run in runs:
        states = [f"{n} {s}" for (r, s), n in sorted(counts.items()) if r == run]
        summary.append(f"HUNT-{run} recorded " + ", ".join(states))
    summary.extend([
        f"{rows} tracker rows + {len(records)-rows} additional reports"
        f" = {len(records)} reports.",
        "Proposed " + ", ".join(f"{n} {s}" for s, n in sorted(totals.items())),
        f"{len(mapping)-rows} follow-up rows. {len(follow)} linked to {len(hits)} "
        f"distinct reports. {sum(len(ids)>1 for ids in follow)} rows link to multiple "
        f"reports. {sum(n>1 for n in hits.values())} reports have multiple sources. "
        f"{len(mapping)-rows-len(follow)} rows retain lead dispositions only.",
        f"{len(review)} review items. No dangling report edges.",
    ])
    write(output / "summary.md", "\n\n".join(summary))
    print("\n".join(summary))
