"""Self-check for findings.py: one whole run in a throwaway repository."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import findings as cli
from checks import check_report
from constants import (
    FIELDS,
    FINDINGS_TEMPLATE,
    MODULE_TEMPLATE,
    MOVES,
    PARTS,
    SETTLED,
    STATUSES,
)
from entry import Entry
from finding import parse_findings
from lanes import is_test, make_lanes, select


def finding(ident: str, verdict: str = "confirmed", **fields: str) -> str:
    """Return a valid finding whose evidence holds text that looks like one."""
    values = {
        "Severity": "low",
        "Type": "bug",
        "Where": "`pkg/a.py:1`",
        "Files": "`pkg/a.py`",
        "Depends": "none",
        "After": "none",
        "Question": "none",
        "Note": "none",
        "Verdict": verdict,
    } | fields
    head  = "\n".join(f"- {name}: {value}" for name, value in values.items())
    fence = "```python\n## fake-99: not a heading\n### Fix\n```"
    texts = dict.fromkeys(PARTS, "Text | é.") | {"Evidence": fence}
    parts = "\n\n".join(f"### {name}\n\n{text}" for name, text in texts.items())
    return f"## {ident}: Title a|b\n\n{head}\n\n{parts}\n"


def report(name: str, *blocks: str, stage: str = "verified") -> str:
    """Return a module report."""
    tail = f"## Checked\n\n- held up in {name}\n"
    return "\n".join([f"# Module: {name}\n\n- Stage: {stage}\n", *blocks, tail])


def git(*args: str) -> str:
    """Run git with a throwaway identity and return its output."""
    identity = ["-c", "user.name=t", "-c", "user.email=t@t"]
    result   = subprocess.run(
        ["git", *identity, *args],
        check=True,
        capture_output=True,
        encoding="utf-8",
    )
    return result.stdout.strip()


def output(*args: str) -> tuple[int, str]:
    """Run the command line and return its exit code and output."""
    result = subprocess.run(
        [sys.executable, str(Path(cli.__file__)), *args],
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    return result.returncode, result.stdout + result.stderr


def test_words() -> None:
    """The word lists agree with each other."""
    assert set(SETTLED) <= set(STATUSES)
    assert all(set(moves) <= set(STATUSES) for moves in MOVES.values())


def test_template() -> None:
    """The report template and the parser agree on the format."""
    text     = MODULE_TEMPLATE.read_text(encoding="utf-8")
    [parsed] = parse_findings(text.replace("<module>-", "x.y-").splitlines())
    assert tuple(parsed.fields) == FIELDS
    assert tuple(parsed.parts) == PARTS
    tracker = FINDINGS_TEMPLATE.read_text(encoding="utf-8").splitlines()
    assert [line[3:] for line in tracker if line.startswith("## ")] == [
        "Baseline", "Areas", "Skipped", "Findings", "Questions",
    ]


def test_report_checks(base: Path) -> None:
    """Each broken report fails with its own message."""
    path = base / "one.md"
    good = finding("one-01").replace("### Fix\n```", "<item id='1'>\n```")
    [template] = parse_findings(
        MODULE_TEMPLATE.read_text(encoding="utf-8")
        .replace("<module>-", "x-")
        .splitlines(),
    )
    cause = template.parts["Cause"]
    cases = {
        "Severity must be": good.replace("Severity: low", "Severity: minor"),
        "Type must be": good.replace("Type: bug", "Type: oops"),
        "Verdict must be": good.replace("Verdict: confirmed", "Verdict: open"),
        "no '- Files:' line": good.replace("- Files: `pkg/a.py`\n", ""),
        "path in backticks": good.replace("Files: `pkg/a.py`", "Files: pkg/a.py"),
        "no such file": good.replace("Files: `pkg/a.py`", "Files: `pgk/a.py`"),
        "no text under '### Fix'": good.replace("### Fix\n\nText | é.", "### Fix"),
        "'Recommended:'": good.replace("Question: none", "Question: Do it?"),
        "needs a reason": good.replace("Verdict: confirmed", "Verdict: rejected"),
        "Type still has": good.replace("Type: bug", "Type: <type>"),
        "'### Cause' still has": good.replace(
            "### Cause\n\nText | é.",
            "### Cause\n\n" + cause,
        ),
        "must start with": good.replace("one-01", "two-01"),
        "listed twice": good + good,
        "no Verdict in a verified": good.replace("Verdict: confirmed", "Verdict: none"),
        "1 finding headings": good + good.replace("## one-01:", "## one-2"),
    }
    path.write_text(report("one", good), encoding="utf-8")
    assert check_report(path, base) == []
    for message, text in cases.items():
        path.write_text(report("one", text), encoding="utf-8")
        problems = check_report(path, base)
        assert any(message in problem for problem in problems), (message, problems)
    path.write_text(report("one", stage="done"), encoding="utf-8")
    assert "Stage must be" in check_report(path, base)[0]
    path.unlink()


def entry(ident: str, files: str, **values: str) -> Entry:
    """Return an open low entry."""
    fields = {"severity": "low", "status": "open"} | values
    return Entry(ident, "modules/x.md", "Title", files=files.split(), **fields)


def test_lanes() -> None:
    """Lanes share no source file and keep dependencies in order."""
    entries = [
        entry("a-01", "x.py tests/t.py"),
        entry("a-02", "u.py", severity="high", depends="a-01"),
        entry("a-03", "y.py", question="Q? Recommended: yes"),
        entry("a-04", "z.py", depends="a-03"),
        entry("a-05", "w.py", depends="a-04"),
        entry("a-06", "x.py", status="fixed", commit="abc"),
        *(entry(f"b-{n:02d}", "big.py tests/t.py") for n in range(1, 11)),
        *(entry(f"c-{n:02d}", f"c{n}.py") for n in range(1, 8)),
    ]
    ready, skipped = select(entries, set())
    lanes = make_lanes(ready)
    assert set(skipped) == {"a-03", "a-04", "a-05"}
    files = [
        {p for batch in lane for e in batch for p in e.files if not is_test(p)}
        for lane in lanes
    ]
    assert sum(map(len, files)) == len(set().union(*files))
    ids = [[[e.ident for e in batch] for batch in lane] for lane in lanes]
    assert ids[0][0][:2] == ["a-01", "a-02"]
    [big] = [lane for lane in ids if lane[0][0] == "b-01"]
    assert [len(batch) for batch in big] == [8, 2]
    assert sum(len(batch) for lane in ids for batch in lane) == len(ready) == 19
    assert set(select(entries, {"high"})[0]) == set()
    assert set(select(entries, {"a-01", "high"})[0]) == {"a-01", "a-02"}
    levels = ("low", "serious", "medium", "high")
    graded = [entry(level, "x.py", severity=level) for level in levels]
    ranked = sorted(graded, key=lambda e: e.rank)
    assert [e.severity for e in ranked] == ["serious", "high", "medium", "low"]


def test_order() -> None:
    """`Depends` holds a finding back, and `After` only orders it."""
    declined = entry("a-01", "x.py", status="declined", note="kept")
    after    = entry("b-01", "y.py", severity="serious", after="a-01")
    depends  = entry("c-01", "z.py", depends="a-01")
    ready, skipped = select([declined, after, depends], set())
    assert set(ready) == {"b-01"} and "c-01" in skipped
    ready, _ = select([entry("a-01", "x.py"), after], set())
    [[batch]] = make_lanes(ready)
    assert [e.ident for e in batch] == ["a-01", "b-01"]
    unchecked = entry("d-01", "w.py", status="unverified")
    assert select([unchecked], set()) == ({}, {"d-01": "not checked yet"})


def set_table(path: Path, title: str, rows: str) -> None:
    """Replace the rows of one table by hand, as the main agent does."""
    head, mark, rest = path.read_text(encoding="utf-8").partition(f"## {title}\n")
    before, rule, after = rest.partition("---|\n")
    after = after[after.find("\n## ") :] if "\n## " in after else ""
    path.write_text(head + mark + before + rule + rows + after, encoding="utf-8")


def test_prepare() -> Path:
    """No area is hunted before every module is placed and the owner agrees."""
    code, text = output("new", "local/pkg/hunts", "pkg")
    assert code == 0, text
    path = Path(text.strip())
    run  = path.parent
    assert run.as_posix() == "local/pkg/hunts/001"
    assert output("plan", str(path))[0] == 1

    set_table(path, "Baseline", "| tests | `a \\| b` | ok |\n")
    set_table(path, "Areas", "| 2 | one | `a`, `x` | odd | gpt | opus | none |\n")
    code, text = output("prepare", str(run))
    assert code == 1
    for message in (
        "number 1",
        "Depth must be",
        "Hunter must be",
        "sub.c: in no area",
        "x: no such module",
    ):
        assert message in text, (message, text)
    rows = "| 1 | one | `a`, `b`, `sub` | deep | opus | sonnet | none |\n"
    set_table(path, "Areas", rows)
    assert "reports: a b sub.c" in output("prepare", str(run))[1]
    # The owner moves a module out before agreeing. Its empty report goes too.
    rows  = "| 1 | one | `a`, `sub` | deep | opus | sonnet | none |\n"
    rows += "| 2 | whole | `cross` | deep | opus | opus | none |\n"
    set_table(path, "Areas", rows)
    set_table(path, "Skipped", "| `b` | only re-exports |\n")
    assert "changed since prepare" in output("approve", str(run))[1]
    code, text = output("prepare", str(run))
    assert code == 0 and "one: 3 lines, deep, hunter opus" in text, text
    names = {p.name for p in (run / "modules").iterdir()}
    assert names == {"a.md", "sub.c.md", "cross.md"}
    empty = (run / "modules" / "a.md").read_text(encoding="utf-8")
    assert "- File: pkg/a.py" in empty and "## Checked" in empty
    assert "<" not in empty and "{" not in empty and "### " not in empty
    brief = (run / "briefs" / "one.md").read_text(encoding="utf-8")
    assert "`modules/sub.c.md`: pkg/sub/c.py" in brief and "| tests |" in brief
    assert "{" not in brief

    assert "not approved" in output("combine", str(run))[1]
    assert output("approve", str(run))[0] == 0
    assert "- Status: in progress" in path.read_text(encoding="utf-8")
    assert output("prepare", str(run))[0] == 1
    return path


def test_hunt(path: Path) -> None:
    """A hunt completes only when every finding has a verdict."""
    run     = path.parent
    modules = run / "modules"
    asked   = {"Question": "Q? Recommended: yes"}
    text    = report("a", finding("a-01", "none", **asked), stage="hunted")
    (modules / "a.md").write_text(text, encoding="utf-8")
    assert output("combine", str(run))[0] == 0
    assert "| unverified |" in path.read_text(encoding="utf-8")
    code, text = output("set", str(path), "a-01", "--status", "open")
    assert code == 1 and "unverified cannot become open" in text

    # The verifier changes the severity too, and that wins until the verdict.
    text = report("a", finding("a-01", Severity="medium", **asked))
    (modules / "a.md").write_text(text, encoding="utf-8")
    assert "run combine" in output("check", str(run))[1]
    assert output("lesson", str(run), "try the\n oldest")[0] == 0
    assert "- try the oldest" in (run / "briefs/one.md").read_text(encoding="utf-8")
    code, text = output("complete", str(run))
    assert code == 1 and "one: sub.c: todo" in text and "whole: cross: todo" in text
    assert "| medium | open |" in path.read_text(encoding="utf-8")

    text = finding("sub.c-01", Files="`pkg/sub/c.py`", Severity="high")
    (modules / "sub.c.md").write_text(report("sub.c", text), encoding="utf-8")
    text = finding("cross-01", "rejected", Note="Intended")
    (modules / "cross.md").write_text(report("cross", text), encoding="utf-8")
    assert "Combined run" in output("complete", str(run))[1]
    body = path.read_text(encoding="utf-8")
    body = body.replace("- Combined run: none", "- Combined run: 9 passed")
    path.write_text(body, encoding="utf-8")
    code, text = output("complete", str(run))
    assert code == 0, text
    body = path.read_text(encoding="utf-8")
    assert "- Status: complete" in body
    assert "3 findings: 1 open, 1 waiting, 1 rejected" in body
    assert "Title a\\|b" in body and "### Evidence" not in body
    assert body.index("[sub.c-01]") < body.index("[a-01]") < body.index("[cross-01]")


def test_fix(path: Path) -> None:
    """The tracker records fixes, and refuses what would make it wrong."""
    text = output("plan", str(path))[1]
    assert "not planned: a-01, waiting" in text and "fixer: none" in text
    assert output("assign", str(path), "1", "--fixer", "gpt")[0] == 2
    assert output("assign", str(path), "seven", "--fixer", "opus")[0] == 2
    assert output("assign", str(path), "one", "2", "--fixer", "sonnet")[0] == 0
    # The owner may type an answer into the table by hand.
    body = path.read_text(encoding="utf-8")
    ask  = "| Q? Recommended: yes |"
    body = body.replace(f"{ask} none |", f"{ask} ok |")
    path.write_text(body, encoding="utf-8")
    text = output("plan", str(path))[1]
    assert "Lane 1" in text and "a-01" in text and "not planned" not in text
    assert "fixer: sonnet" in text

    assert output("set", str(path), "a-01", "--status", "fixed")[0] == 1
    head = git("rev-parse", "HEAD")
    # A real commit that no branch holds, as after a batch that was dropped.
    lost = git("commit-tree", "HEAD^{tree}", "-m", "lost")
    for commit in ("abc", f"{head} {lost}"):
        code, text = output("set", str(path), "a-01", "--commit", commit)
        assert code == 1 and "is not on the branch" in text
    both = f"{head[:9]} {head}"
    done = ("--status", "fixed", "--commit", both, "--note", "x | y")
    assert output("set", str(path), "a-01", *done)[0] == 0
    body = path.read_text(encoding="utf-8")
    assert f"| fixed | none | none | {both} | x \\| y |" in body
    assert output("combine", str(path.parent))[0] == 0
    assert path.read_text(encoding="utf-8") == body
    assert output("set", str(path), "a-01", "--status", "open")[0] == 1

    text = output("show", str(path), "sub.c-01")[1]
    assert "| tests |" in text and "### Evidence" in text and "## a-01" not in text
    assert output("show", str(path), "a-77")[0] == 2
    assert output("plan", str(path), "--only", "hihg")[0] == 2
    assert output("set", str(path), "a-01", "--depends", "sub.c-01")[0] == 0
    code, text = output("set", str(path), "sub.c-01", "--after", "a-01")
    assert code == 1 and "depends on itself" in text
    ask = "Really? Recommended: no"
    assert output("set", str(path), "sub.c-01", "--answer", "old")[0] == 0
    assert output("set", str(path), "sub.c-01", "--question", ask)[0] == 0
    assert "not planned: sub.c-01, waiting" in output("plan", str(path))[1]
    assert output("set", str(path), "sub.c-01", "--status", "declined")[0] == 1
    kept = ("--status", "declined", "--note", "The owner keeps it")
    assert output("set", str(path), "sub.c-01", *kept)[0] == 0
    # The owner may think again. A fix that is committed stays.
    for status, code in (("open", 0), ("declined", 0), ("fixed", 1)):
        assert output("set", str(path), "sub.c-01", "--status", status)[0] == code


def test_add(path: Path) -> None:
    """A bug met while fixing joins the same hunt and is checked there."""
    draft = Path("draft.md")
    draft.write_text(finding("a-00", "confirmed"), encoding="utf-8")
    assert "already has a Verdict" in output("add", str(path), str(draft))[1]
    draft.write_text(finding("gone-00", "none"), encoding="utf-8")
    assert "no such module" in output("add", str(path), str(draft))[1]
    # `b` was skipped, so it has no report yet.
    text = finding("a-00", "none") + "\n" + finding("b-00", "none")
    draft.write_text(text, encoding="utf-8")
    code, text = output("add", str(path), str(draft))
    assert code == 0 and text.split() == ["a-02", "b-01", "ok"], text
    assert "not planned: a-02, not checked yet" in output("plan", str(path))[1]
    assert "| fixed |" in path.read_text(encoding="utf-8")

    for name in ("a", "b"):
        report_path = path.parent / "modules" / f"{name}.md"
        body        = report_path.read_text(encoding="utf-8")
        assert body.index("### Evidence") < body.index("## Checked")
        body = body.replace("- Verdict: none", "- Verdict: confirmed")
        body = body.replace("- Stage: hunted", "- Stage: verified")
        report_path.write_text(body, encoding="utf-8")
    assert output("combine", str(path.parent))[0] == 0
    assert output("check", str(path.parent)) == (0, "ok\n")
    assert "a-02" in output("plan", str(path))[1]
    body = path.read_text(encoding="utf-8")
    path.write_text(body.replace("| fixed |", "|"), encoding="utf-8")
    assert "needs 8 columns" in output("plan", str(path))[1]


def test_dirty_scope(base: Path) -> None:
    """A run refuses code that is not committed."""
    (base / "pkg" / "a.py").write_text("changed\n", encoding="utf-8")
    code, text = output("new", "local/pkg/hunts", "pkg")
    assert code == 1 and "uncommitted" in text
    assert not Path("local/pkg/hunts/002").exists()


def main() -> None:
    """Run every check in a temporary repository."""
    start = Path.cwd()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        base = Path(folder)
        (base / "pkg" / "sub").mkdir(parents=True)
        for name in ("a.py", "b.py", "sub/c.py"):
            (base / "pkg" / name).write_text("one\n", encoding="utf-8")
        (base / "pkg" / "a.py").write_text("one\ntwo\n", encoding="utf-8")
        try:
            os.chdir(base)
            git("init", "-q")
            git("add", ".")
            git("commit", "-qm", "x")
            test_words()
            test_template()
            test_report_checks(base)
            test_lanes()
            test_order()
            path = test_prepare()
            test_hunt(path)
            test_fix(path)
            test_add(path)
            test_dirty_scope(base)
        finally:
            os.chdir(start)
    print("ok")


if __name__ == "__main__":
    main()
