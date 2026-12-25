"""Check legacy reads, refused writes and the shared lane planner."""

import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import findings as cli
from checks import check_report
from constants import FIELDS, MODULE_TEMPLATE, PARTS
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
    text     = MODULE_TEMPLATE.read_text(encoding="utf-8")
    [parsed] = parse_findings(text.replace("<module>-", "x.y-").splitlines())
    assert tuple(parsed.fields) == FIELDS
    assert tuple(parsed.parts) == PARTS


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


def test_archive(base: Path) -> None:
    """Both historical formats remain readable without a write command."""
    modules = base / "modules"
    modules.mkdir()
    path   = base / "findings.md"
    body   = modules / "one.md"
    sample = finding("one-01").replace("pkg/a.py", body.as_posix())
    body.write_text(report("one", sample), encoding="utf-8")
    assert output("check", str(body))[0] == 0
    for after in ("", "After | "):
        text = (
            "## Baseline\n\nHistorical baseline\n\n## Findings\n\n"
            f"| ID | Finding | Severity | Status | Depends | {after}Commit | Note |\n"
            + "|---" * (8 if after else 7) + "|\n"
            "| [one-01](modules/one.md) | title | low | fixed | none | "
            + ("none | " if after else "") + "abc | none |\n\n"
            "## Questions\n\n| ID | Question | Answer |\n|---|---|---|\n"
        )
        path.write_text(text, encoding="utf-8")
        code, message = output("show", str(path), "one-01")
        assert code == 0 and "status: fixed" in message and "### Evidence" in message
        commands = ("new", "prepare", "approve", "lesson", "combine", "complete",
                    "add", "set", "assign", "plan")
        for name in commands:
            code, message = output(name, str(path))
            assert code == 2 and "invalid choice" in message, message
        assert path.read_text(encoding="utf-8") == text


def main() -> None:
    """Run format and workflow checks from the existing test entry point."""
    from test_issues import test_registry

    test_template()
    test_lanes()
    test_order()
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder)
        (base / "pkg").mkdir()
        (base / "pkg/a.py").touch()
        test_report_checks(base)
        test_archive(base)
    test_registry()
    print("ok")


if __name__ == "__main__":
    main()
