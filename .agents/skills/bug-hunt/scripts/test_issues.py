"""Exercise registry commands on disposable projects and branches."""

import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import ASSETS
from issues import revision
from report import load, parse


def test_registry() -> None:
    """Check isolation, updates and interrupted publication."""
    with tempfile.TemporaryDirectory() as folder:
        project = Path(folder)
        root    = project / "issues"
        script  = Path(__file__).with_name("issues.py")

        def run(*args: str, error: str = "") -> str:
            result = subprocess.run(
                [sys.executable, str(script), str(project), *args],
                capture_output=True, encoding="utf-8",
            )
            assert result.returncode == (1 if error else 0), (args, result.stderr)
            assert error in result.stderr, result.stderr
            return result.stdout

        def git(*args: str) -> str:
            return subprocess.check_output(
                ["git", "-c", "user.name=test", "-c", "user.email=test@test", *args],
                cwd=project, encoding="utf-8",
            ).strip()

        def update(key: str, *args: str, error: str = "") -> str:
            item = load(root / "reports" / f"{key}.md")
            return run("set", key, "--expected", revision(item), *args, error=error)

        git("init", "-q")
        draft = parse((ASSETS / "report.md").read_text(encoding="utf-8"))
        draft.fields.update(title="Sample failure", where="x.py:1")
        draft.lists["files"] = ["x.py"]
        draft.parts = dict.fromkeys(draft.parts, "Recorded behavior")
        draft.parts["Verified"] = ""
        path = project / "draft.md"
        path.write_text(draft.render(), encoding="utf-8")
        add = ("add", str(path), "--submission")
        first, rev = run(*add, "one").split()
        assert first == "BUG-0001"
        index    = root / "open.md"
        original = index.read_bytes()
        index.unlink()
        assert run(*add, "one").split()[0] == first
        assert original == index.read_bytes()
        run("index")
        assert original == index.read_bytes()
        run("check")
        run("show", first)
        early = ("--status", "fixed", "--check-result", "early")
        update(first, *early, error="legal transition")
        update(first, "--status", "open", "--check-result", "independent check")
        run("set", first, "--expected", rev, "--note", "lost", error="stale revision")
        update(first, "--question", "Proceed? Recommended: yes")
        update(first, "--answer", "yes")
        update(first, "--question", "Change? Recommended: no")
        assert "waiting" in run("plan")
        update(first, "--answer", "yes")
        update(first, "--files", "../bad", error="invalid files")
        update(first, "--depends", "BUG-1000", error="unknown references")
        update(first, "--after", first, error="cycle")
        second = run(*add, "two").split()[0]
        update(second, "--status", "duplicate", "--duplicate-of", first,
               "--check-result", "same")
        assert first in run("plan", "--only", second)
        index.write_text("stale", encoding="utf-8")
        assert first in run("plan")
        run("check", error="stale index")
        run("index")
        # Interrupt after handoff. A new issue cannot join the saved selection.
        hunts = root / "hunts"
        hunts.mkdir()
        book = (ASSETS / "hunt.md").read_text(encoding="utf-8")
        book = book.replace("HUNT-NNN", "HUNT-001")
        row  = "| BUG-0001 | batch | abcd012 | partial | finish check |"
        book = book.replace("## Findings", row + "\n\n## Findings")
        link = "- [BUG-0001](../reports/BUG-0001.md)"
        book = book.replace("## Questions", link + "\n\n## Questions")
        (hunts / "HUNT-001.md").write_text(book, encoding="utf-8")
        resume = run("plan", "--hunt", "HUNT-001")
        assert "abcd012 | partial | finish check" in resume
        third = run(*add, "discovery").split()[0]
        update(third, "--status", "open", "--check-result", "checked")
        assert third in run("plan")
        assert third not in run("plan", "--only", first)
        assert third not in run("plan", "--hunt", "HUNT-001")
        (project / "x.py").write_text("fixed\n", encoding="utf-8")
        git("add", "x.py")
        git("commit", "-qm", "test BUG-0001")
        fix = ("--status", "fixed", "--check-result", "tested", "--commits")
        update(first, *fix, "f" * 40, error="full commit")
        update(first, *fix, git("rev-parse", "HEAD"))
        assert "Selected: none" in run("plan", "--only", first)
        run("check")
        # Prune waits for a commit, then keeps the row, ID and references.
        closed  = root / "closed.md"
        reports = root / "reports"
        update(third, "--depends", first)
        update(first, "--title", r"Sample a | b")
        assert "Commit these first" in run("prune")
        assert (reports / f"{first}.md").exists()
        git("add", "issues")
        git("commit", "-qm", "close")
        update(second, "--note", "edited since the commit")
        assert second in run("prune").split("first, then")[1]
        assert not (reports / f"{first}.md").exists()
        assert (reports / f"{second}.md").exists()
        assert (reports / f"{third}.md").exists()
        assert first in closed.read_text(encoding="utf-8")
        assert first not in index.read_text(encoding="utf-8")
        assert "[BUG-0001](../closed.md)" in (hunts / "HUNT-001.md").read_text("utf-8")
        run("check")
        before = closed.read_bytes()
        run("index")
        assert before == closed.read_bytes()
        assert third in run("plan").split("\n")[0]
        assert "Selected: none" in run("plan", "--hunt", "HUNT-001")
        run(*add, "one", error="belongs to pruned")
        run("set", first, "--expected", "x", error="Restore: git")
        # The last ID is not reused once its report is gone.
        update(third, "--status", "stale", "--note", "gone", "--check-result", "ran")
        git("add", "-A")
        git("commit", "-qm", "close the rest")
        run("prune")
        assert not list(reports.glob("*.md"))
        assert run(*add, "four").split()[0] == "BUG-0004"
        # Restoring by the printed command makes the report live again.
        git("add", "-A")
        git("commit", "-qm", "prune")
        source = run("show", first).split("--source=")[1].split()[0]
        git("restore", f"--source={source}", "--", f"issues/reports/{first}.md")
        update(first, "--status", "open", "--check-result", "came back")
        assert "Sample a" not in closed.read_text(encoding="utf-8")
        run("check")
        # Losing a list or an unpruned report must not free its ID.
        update(first, "--status", "rejected", "--note", "no", "--check-result", "x")
        (reports / f"{first}.md").unlink()
        run("index", error="never pruned")
        closed.unlink()
        run("index", error="restore it from git")
        run("import", str(project), str(project / "bad"), error="fresh scratch")
        project = project / "another"
        project.mkdir()
        assert run(*add, "one").split()[0] == first


if __name__ == "__main__":
    test_registry()
    print("ok")
