"""Exercise the read-only history checks."""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from legacy import passed, recover, retained, survival, tracker


def test_history() -> None:
    """Distinguish applied and reverted changes and reject malformed rows."""
    with tempfile.TemporaryDirectory() as folder:
        repo = Path(folder)
        path = repo / "x"
        diff = "\ndiff --git a/x b/x\n@@ -1 +1 @@\n-old\n+new\n"
        path.write_text("new\n", encoding="utf-8")
        assert not survival(repo, diff)
        path.write_text("old\n", encoding="utf-8")
        assert survival(repo, diff) == ["x"]
        assert survival(repo, "") == ["missing diff"]
        hunk = " context\n-old\n+new\n"
        assert retained("\nchanged context\nnew\n", hunk)
        assert not retained("\ncontext\nold\nnew\n", hunk)
        assert not retained("\nother\n", hunk)
        case = '<testcase classname="tests.a" name="test_x[1]"/>'
        skip = '<testcase classname="tests.a" name="test_x[2]"><skipped/></testcase>'
        for version in ("3.12", "3.14"):
            xml = repo / f"tests-{version}.xml"
            xml.write_text(f"<suite>{case}</suite>", encoding="utf-8")
        assert passed(repo) == {"tests.a.test_x"}
        xml.write_text(f"<suite>{case}{skip}</suite>", encoding="utf-8")
        assert not passed(repo)
        assert "confirm" in recover("STATE: not started", "open", repo)[-1]
        assert "independent" in recover("", "unverified", repo)[-1]
        (repo / "findings.md").write_text("## Findings\n| bad |\n", encoding="utf-8")
        try:
            tracker(repo)
        except ValueError as error:
            assert "columns" in str(error)
        else:
            raise AssertionError("accepted malformed row")


if __name__ == "__main__":
    test_history()
    print("ok")
