"""Self-check for findings.py: one whole run in a throwaway repository."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import findings as cli
from checks import check_area
from finding import FIELDS, PARTS, parse_findings
from lanes import make_lanes, select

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
        "Answer": "none",
        "Commit": "none",
        "Note": "none",
    } | fields
    head  = "\n".join(f"- {name}: {value}" for name, value in values.items())
    fence = "```python\n## fake-99: not a heading\n### Fix\n```"
    texts = dict.fromkeys(PARTS, "Text | é.") | {"Evidence": fence}
    parts = "\n\n".join(f"### {name}\n\n{text}" for name, text in texts.items())
    return f"## {ident}: Title a|b\n\n{head}\n\n{parts}\n"


def area(name: str, *blocks: str, stage: str = "verified") -> str:
    """Return an area report."""
    tail = f"## Minor\n\n- small in {name},\n  continued\n\n## Unproven\n\n- none\n"
    return "\n".join([f"# Area: {name}\n\n- Stage: {stage}\n", *blocks, tail])


def git(*args: str) -> None:
    """Run git with a throwaway identity."""
    identity = ["-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", *identity, *args], check=True, capture_output=True)


def output(*args: str) -> tuple[int, str]:
    """Run the command line and return its exit code and output."""
    script = Path(cli.__file__)
    result = subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    return result.returncode, result.stdout + result.stderr


def test_template() -> None:
    """The template and the parser agree on the format."""
    text     = (ASSETS / "area.md").read_text(encoding="utf-8")
    [parsed] = parse_findings(text.replace("<area>-", "x-").splitlines())
    assert set(parsed.fields) == set(FIELDS)
    assert tuple(parsed.parts) == PARTS


def test_area_checks(base: Path) -> None:
    """Each broken report fails with its own message."""
    path = base / "one.md"
    good = finding("one-01")
    cases = {
        "severity must be": good.replace("Severity: low", "Severity: minor"),
        "type must be": good.replace("Type: bug", "Type: oops"),
        "status must be": good.replace("Status: open", "Status: fixed"),
        "no '- Files:' line": good.replace("- Files: `pkg/a.py`\n", ""),
        "path in backticks": good.replace("Files: `pkg/a.py`", "Files: pkg/a.py"),
        "no such file": good.replace("Files: `pkg/a.py`", "Files: `pgk/a.py`"),
        "no text under '### Fix'": good.replace("### Fix\n\nText | é.", "### Fix"),
        "'Recommended:'": good.replace("Question: none", "Question: Do it?"),
        "needs a reason": good.replace("Status: open", "Status: rejected"),
        "still a placeholder": good.replace("Where: `pkg/a.py:1`", "Where: <path>"),
        "must start with": good.replace("one-01", "two-01"),
        "listed twice": good + good,
        "unverified in a verified": good.replace("Status: open", "Status: unverified"),
        "1 finding headings": good + good.replace("## one-01:", "## one-2"),
    }
    path.write_text(area("one", good), encoding="utf-8")
    assert check_area(path, base) == []
    for message, text in cases.items():
        path.write_text(area("one", text), encoding="utf-8")
        problems = check_area(path, base)
        assert any(message in problem for problem in problems), (message, problems)
    path.write_text(area("one", stage="done"), encoding="utf-8")
    assert "Stage must be" in check_area(path, base)[0]
    path.unlink()


def test_lanes() -> None:
    """Lanes share no file, keep dependency order and hold back the rest."""
    text = [
        finding("a-01", Files="`x.py`, `t.py`"),
        finding("a-02", Files="`t.py`", Severity="high", Depends="a-01"),
        finding("a-03", Files="`y.py`", Question="Q? Recommended: yes"),
        finding("a-04", Files="`z.py`", Depends="a-03"),
        finding("a-05", Files="`w.py`", Depends="a-04"),
        finding("a-06", "fixed", Commit="abc"),
        *(finding(f"b-{n:02d}", Files="`big.py`") for n in range(1, 11)),
        *(finding(f"c-{n:02d}", Files=f"`c{n}.py`") for n in range(1, 8)),
    ]
    found = parse_findings("\n".join(text).splitlines())
    ready, skipped = select(found, set())
    lanes = make_lanes(ready)
    assert set(skipped) == {"a-03", "a-04", "a-05"}
    files = [{p for batch in lane for f in batch for p in f.files} for lane in lanes]
    assert sum(map(len, files)) == len(set().union(*files))
    ids = [[[f.ident for f in batch] for batch in lane] for lane in lanes]
    assert ids[0][0][:2] == ["a-01", "a-02"]
    [big] = [lane for lane in ids if lane[0][0] == "b-01"]
    assert [len(batch) for batch in big] == [8, 2]
    assert sum(len(batch) for lane in ids for batch in lane) == len(ready) == 19
    assert set(select(found, {"high"})[0]) == set()
    assert set(select(found, {"a-01", "high"})[0]) == {"a-01", "a-02"}


def test_run(base: Path) -> None:
    """A run goes from new to planned, and refuses what it should."""
    code, text = output("new", "local/pkg/hunts", "pkg")
    assert code == 0, text
    path = Path(text.strip())
    run  = path.parent
    assert run.as_posix() == "local/pkg/hunts/001"
    assert output("plan", str(path))[0] == 1

    body  = path.read_text(encoding="utf-8")
    body  = body.replace("| <check> |", "| tests | `a \\| b` | ok |\n| <check> |")
    areas = "| one | deep | `pkg/a.py` |\n| cross | deep | `pkg` |\n| <area> |"
    body  = body.replace("| <area> |", areas)
    path.write_text(body, encoding="utf-8")
    one  = run / "areas" / "one.md"
    text = area("one", finding("one-01", Question="Q? Recommended: yes"))
    one.write_text(text, encoding="utf-8")
    cross = run / "areas" / "cross.md"
    cross.write_text(area("cross", stage="hunted"), encoding="utf-8")
    code, text = output("finish", str(run))
    assert code == 1
    assert "area cross: hunted" in text and "pkg/b.py: in no area" in text

    skipped = "| skipped | none | `pkg/b.py` |\n| <area> |"
    body    = path.read_text(encoding="utf-8").replace("| <area> |", skipped)
    path.write_text(body, encoding="utf-8")
    text = area("cross", finding("cross-01", Files="`pkg/b.py`"))
    cross.write_text(text, encoding="utf-8")
    code, text = output("finish", str(run))
    assert code == 0, text
    body = path.read_text(encoding="utf-8")
    assert "- Hunt: finished" in body
    assert body.count("- one: small in one, continued") == 1
    assert "not planned: one-01, waiting" in output("plan", str(path))[1]

    # A second combine must not undo what bug-fix recorded.
    assert output("set", str(path), "one-01", "--answer", "recommended")[0] == 0
    assert output("set", str(path), "one-01", "--status", "fixed")[0] == 1
    done = ("--status", "fixed", "--commit", "abc")
    assert output("set", str(path), "one-01", *done)[0] == 0
    body = path.read_text(encoding="utf-8")
    assert output("combine", str(run))[0] == 0
    assert path.read_text(encoding="utf-8") == body
    code, text = output("plan", str(path))
    assert code == 0 and "cross-01" in text and "one-01" not in text

    shown = output("show", str(path), "cross-01")[1]
    assert "| tests |" in shown and "## cross-01" in shown and "## one-01" not in shown
    assert output("show", str(path), "one-77")[0] == 2
    assert output("plan", str(path), "--only", "hihg")[0] == 2
    assert output("set", str(path), "one-01", "--depends", "cross-01")[0] == 0
    code, text = output("set", str(path), "cross-01", "--depends", "one-01")
    assert code == 1 and "depends on itself" in text

    ask = "Really? Recommended: no"
    assert output("set", str(path), "cross-01", "--answer", "old")[0] == 0
    assert output("set", str(path), "cross-01", "--question", ask)[0] == 0
    assert "not planned: cross-01, waiting" in output("plan", str(path))[1]

    (base / "pkg" / "a.py").write_text("changed\n", encoding="utf-8")
    code, text = output("new", "local/pkg/hunts", "pkg")
    assert code == 1 and "uncommitted" in text and not (run.parent / "002").exists()


def main() -> None:
    """Run every check in a temporary repository."""
    start = Path.cwd()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        base = Path(folder)
        (base / "pkg").mkdir()
        for name in ("a.py", "b.py"):
            (base / "pkg" / name).write_text("one\n", encoding="utf-8")
        try:
            os.chdir(base)
            git("init", "-q")
            git("add", ".")
            git("commit", "-qm", "x")
            test_template()
            test_area_checks(base)
            test_lanes()
            test_run(base)
        finally:
            os.chdir(start)
    print("ok")


if __name__ == "__main__":
    main()
