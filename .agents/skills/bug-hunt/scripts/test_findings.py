"""Self-check for findings.py: one whole run in a throwaway repository."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import findings as cli
from checks import check_report
from finding import FIELDS, PARTS, parse_findings
from lanes import is_test, make_lanes, select
from tracker import Entry

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def finding(ident: str, status: str = "open", **fields: str) -> str:
    """Return a valid finding whose evidence holds text that looks like one."""
    values = {
        "Severity": "low",
        "Type": "bug",
        "Where": "`pkg/a.py:1`",
        "Files": "`pkg/a.py`",
        "Depends": "none",
        "Status": status,
        "Question": "none",
        "Note": "none",
    } | fields
    head  = "\n".join(f"- {name}: {value}" for name, value in values.items())
    fence = "```python\n## fake-99: not a heading\n### Fix\n```"
    texts = dict.fromkeys(PARTS, "Text | é.") | {"Evidence": fence}
    parts = "\n\n".join(f"### {name}\n\n{text}" for name, text in texts.items())
    return f"## {ident}: Title a|b\n\n{head}\n\n{parts}\n"


def report(name: str, *blocks: str, stage: str = "verified") -> str:
    """Return a module report."""
    tail = f"## Minor\n\n- small in {name},\n  continued\n\n## Unproven\n\n- none\n"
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


def test_template() -> None:
    """The report template and the parser agree on the format."""
    text     = (ASSETS / "report.md").read_text(encoding="utf-8")
    [parsed] = parse_findings(text.replace("<module>-", "x.y-").splitlines())
    assert set(parsed.fields) == set(FIELDS)
    assert tuple(parsed.parts) == PARTS


def test_report_checks(base: Path) -> None:
    """Each broken report fails with its own message."""
    path = base / "one.md"
    good = finding("one-01").replace("### Fix\n```", "<item id='1'>\n```")
    [template] = parse_findings(
        (ASSETS / "report.md").read_text(encoding="utf-8")
        .replace("<module>-", "x-")
        .splitlines(),
    )
    cause = template.parts["Cause"]
    cases = {
        "Severity must be": good.replace("Severity: low", "Severity: minor"),
        "Type must be": good.replace("Type: bug", "Type: oops"),
        "Status must be": good.replace("Status: open", "Status: fixed"),
        "no '- Files:' line": good.replace("- Files: `pkg/a.py`\n", ""),
        "path in backticks": good.replace("Files: `pkg/a.py`", "Files: pkg/a.py"),
        "no such file": good.replace("Files: `pkg/a.py`", "Files: `pgk/a.py`"),
        "no text under '### Fix'": good.replace("### Fix\n\nText | é.", "### Fix"),
        "'Recommended:'": good.replace("Question: none", "Question: Do it?"),
        "needs a reason": good.replace("Status: open", "Status: rejected"),
        "Type still has": good.replace("Type: bug", "Type: <type>"),
        "'### Cause' still has": good.replace(
            "### Cause\n\nText | é.",
            "### Cause\n\n" + cause,
        ),
        "must start with": good.replace("one-01", "two-01"),
        "listed twice": good + good,
        "unverified in a verified": good.replace("Status: open", "Status: unverified"),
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


def test_hunt() -> Path:
    """A run cannot finish until every module is verified and combined."""
    code, text = output("new", "local/pkg/hunts", "pkg")
    assert code == 0, text
    path = Path(text.strip())
    run  = path.parent
    assert run.as_posix() == "local/pkg/hunts/001"
    assert output("plan", str(path))[0] == 1

    code, text = output("split", str(run))
    assert code == 1 and "pkg/a.py: in no area" in text
    checks = "| Check | Command | Result |\n|---|---|---|\n"
    areas  = "| Area | Depth | Files |\n|---|---|---|\n"
    body   = path.read_text(encoding="utf-8")
    body   = body.replace(checks, f"{checks}| tests | `a \\| b` | ok |\n")
    rows   = "| one | deep | `pkg/a.py`, `pkg/b.py`, `pkg/sub` |\n"
    rows  += "| cross | deep | all |\n"
    path.write_text(body.replace(areas, areas + rows), encoding="utf-8")
    assert "reports: a b sub.c" in output("split", str(run))[1]
    (run / "modules" / "b.md").unlink()
    body = path.read_text(encoding="utf-8")
    skip = "| skipped | none | `pkg/b.py` |\n"
    path.write_text(body.replace(areas, areas + skip), encoding="utf-8")
    code, text = output("split", str(run))
    assert code == 0 and "one: 3 lines, reports: a sub.c" in text, text
    modules = run / "modules"
    assert {p.name for p in modules.iterdir()} == {"a.md", "sub.c.md", "cross.md"}

    empty = (modules / "a.md").read_text(encoding="utf-8")
    assert "- File: pkg/a.py" in empty and "## Considered" in empty
    assert "<" not in empty and "{" not in empty and "### " not in empty

    text = finding("a-01", Question="Q? Recommended: yes")
    (modules / "a.md").write_text(report("a", text), encoding="utf-8")
    assert output("split", str(run))[0] == 0
    assert "a-01" in (modules / "a.md").read_text(encoding="utf-8")
    code, text = output("finish", str(run))
    assert code == 1 and "one: sub.c: todo" in text and "cross: cross: todo" in text
    # The verified module is already usable, though the run is not finished.
    assert "[a-01](modules/a.md)" in path.read_text(encoding="utf-8")

    text = finding("sub.c-01", Files="`pkg/sub/c.py`", Severity="high")
    (modules / "sub.c.md").write_text(report("sub.c", text), encoding="utf-8")
    text = finding("cross-01", "duplicate", Note="Repeats sub.c-01")
    (modules / "cross.md").write_text(report("cross", text), encoding="utf-8")
    code, text = output("finish", str(run))
    assert code == 0, text
    body = path.read_text(encoding="utf-8")
    assert "- Hunt: finished" in body
    assert "3 findings: 1 open, 1 waiting, 1 duplicate" in body
    assert body.count("- a: small in a, continued") == 1
    assert "Title a\\|b" in body and "### Evidence" not in body
    assert body.index("[sub.c-01]") < body.index("[a-01]") < body.index("[cross-01]")
    return path


def test_fix(path: Path) -> None:
    """The tracker records fixes, and refuses what would make it wrong."""
    assert "not planned: a-01, waiting" in output("plan", str(path))[1]
    # The owner may type an answer into the table by hand.
    body = path.read_text(encoding="utf-8")
    ask  = "| Q? Recommended: yes |"
    body = body.replace(f"{ask} none |", f"{ask} ok |")
    path.write_text(body, encoding="utf-8")
    text = output("plan", str(path))[1]
    assert "Lane 1" in text and "a-01" in text and "not planned" not in text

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
    assert f"| fixed | none | {both} | x \\| y |" in body
    assert output("combine", str(path.parent))[0] == 0
    assert path.read_text(encoding="utf-8") == body

    text = output("show", str(path), "sub.c-01")[1]
    assert "| tests |" in text and "### Evidence" in text and "## a-01" not in text
    assert output("show", str(path), "a-77")[0] == 2
    assert output("plan", str(path), "--only", "hihg")[0] == 2
    assert output("set", str(path), "a-01", "--depends", "sub.c-01")[0] == 0
    code, text = output("set", str(path), "sub.c-01", "--depends", "a-01")
    assert code == 1 and "depends on itself" in text
    ask = "Really? Recommended: no"
    assert output("set", str(path), "sub.c-01", "--answer", "old")[0] == 0
    assert output("set", str(path), "sub.c-01", "--question", ask)[0] == 0
    assert "not planned: sub.c-01, waiting" in output("plan", str(path))[1]
    body = path.read_text(encoding="utf-8")
    path.write_text(body.replace("| fixed |", "|"), encoding="utf-8")
    assert "needs 7 columns" in output("plan", str(path))[1]


def test_unproven(path: Path) -> None:
    """New entries are numbered after the highest one in the file."""
    assert output("unproven", str(path), "one\n  more", "two")[0] == 0
    code, text = output("unproven", str(path), "three")
    assert code == 0 and text.strip() == "- **U-03**: three"
    [*_, first, second, third] = cli.bullets(cli.read(path), "Unproven")
    assert first == "- **U-01**: one more"
    assert (second, third) == ("- **U-02**: two", "- **U-03**: three")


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
            test_template()
            test_report_checks(base)
            test_lanes()
            path = test_hunt()
            test_unproven(path)
            test_fix(path)
            test_dirty_scope(base)
        finally:
            os.chdir(start)
    print("ok")


if __name__ == "__main__":
    main()
