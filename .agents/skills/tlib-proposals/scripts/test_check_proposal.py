"""Self-check for check_proposal.py: one valid proposal, one break per check."""

import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_proposal as cp


def make_root(base: Path) -> Path:
    """Return a small repository with one project and one committed file."""
    (base / "pkg").mkdir()
    (base / "pkg" / "pyproject.toml").write_text("")
    (base / "pkg" / "a.py").write_text("one\ntwo\n")
    for args in (["init", "-q"], ["add", "."], ["commit", "-qm", "x"]):
        subprocess.run(
            [
                "git",
                "-C",
                str(base),
                "-c",
                "user.name=t",
                "-c",
                "user.email=t@t",
                *args,
            ],
            check=True,
        )
    return base


def filled(path: Path) -> str:
    """Return the new proposal at path with every placeholder filled."""
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith(("**", "- **")):
            line = line.split("<")[0] + "value"
        elif line.startswith("<"):
            line = "Text `pkg/a.py:1-2`."
        lines.append(line)
    return "\n".join(lines) + "\n"


def run() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = make_root(Path(tmp).resolve())
        for short in (True, False):
            path = cp.new(root, "pkg", f"Thing {short}", short)
            assert cp.check(path), "an unfilled template must fail"
            path.write_text(filled(path), encoding="utf-8")
            assert cp.check(path) == [], cp.check(path)

        path = root / "local/pkg/tasks/001-thing-true.md"
        good = path.read_text(encoding="utf-8")
        review = "\n## Review\nReviewer: x\n- [ ] F1\n"
        breaks = {
            "metadata field missing": good.replace("status: draft\n", ""),
            "three digits in quotes": good.replace('"001"', "001"),
            "does not match the filename": good.replace('"001"', '"009"'),
            "title must be": good.replace(": Thing True Proposals", ": Other"),
            "priority line missing": good.replace("- **Priority:** value", ""),
            "status must be one of": good.replace("status: draft", "status: Draft"),
            "section missing": good.replace("## §2 - Proposed Upgrade", "### x"),
            "unexpected section": good + "\n## Extra\ntext\n",
            "section repeated": good + "\n## §1 - Current State Summary\ntext\n",
            "out of order": good.replace("## §1 - Current State Summary", "## TMP")
            .replace("## §2 - Proposed Upgrade", "## §1 - Current State Summary")
            .replace("## TMP", "## §2 - Proposed Upgrade"),
            "reviewed needs section: Review": good.replace("draft", "reviewed"),
            "approved needs section: Decision": good.replace("draft", "approved"),
            "needs section: Result": good.replace("status: draft", "status: complete"),
            "empty or a placeholder": good + "\n## Remarks\n<x>\n",
            "placeholder left in": good.replace(
                "Text `pkg/a.py:1-2`.",
                "Text `pkg/a.py:1-2`.\n<the change, the files it touches, "
                "alternatives rejected, what is left out>",
                1,
            ),
            "alignment field missing": good.replace("**Goal:** value", ""),
            "alignment field is empty": good.replace("**Goal:** value", "**Goal:**"),
            "open finding": good.replace("draft", "reviewed") + review,
            "cites no code": good.replace("`pkg/a.py:1-2`", "x"),
            "cited file not found": good.replace("pkg/a.py", "pkg/b.py"),
            "cited lines do not exist": good.replace("1-2", "1-9"),
        }
        for expected, text in breaks.items():
            path.write_text(text, encoding="utf-8")
            assert any(expected in p for p in cp.check(path)), (
                expected,
                cp.check(path),
            )
        path.write_text(good + review, encoding="utf-8")
        assert cp.state(path) == "(draft, 1 open finding(s))", cp.state(path)
        assert cp.check(path) == [], "a draft may hold open findings"
        rejected = good.replace("draft", "rejected") + review + "\n## Decision\nno\n"
        path.write_text(rejected, encoding="utf-8")
        assert cp.check(path) == [], "a rejected proposal may hold open findings"
        path.write_text(good, encoding="utf-8")

        def fails(name: str, expected: str) -> None:
            other = root / name
            other.parent.mkdir(parents=True, exist_ok=True)
            other.write_text(good, encoding="utf-8")
            assert any(expected in p for p in cp.check(other)), (name, cp.check(other))
            other.unlink()

        fails("local/pkg/tasks/Bad_Name.md", "filename must be")
        fails("local/pkg/001-x.md", "location must be")
        fails("local/nope/tasks/001-x.md", "not a project")

        legacy = root / "local/pkg/tasks/completed/001-old.md"
        legacy.parent.mkdir()
        legacy.write_text("x")
        assert any("also used by" in p for p in cp.check(path)), cp.check(path)
        legacy.unlink()

        # Numbers: task folders, completed, archive and deleted files all count.
        (root / "local/pkg/tasks/007-folder").mkdir()
        assert cp.next_number(root, "pkg") == "008"
        (root / "local/archive/pkg").mkdir(parents=True)
        (root / "local/archive/pkg/020-old.md").write_text("x")
        assert cp.next_number(root, "pkg") == "021"
        cp.git(root, "add", ".")
        cp.git(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "y")
        (root / "local/archive/pkg/020-old.md").unlink()
        assert cp.next_number(root, "pkg") == "021", "a deleted number was reused"

        try:
            cp.new(root, "nope", "x", True)
        except ValueError:
            pass
        else:
            raise AssertionError("unknown project accepted")

        assert cp.changed(path) == []
        (root / "pkg/a.py").write_text("one\nTWO\n")
        assert cp.changed(path) == ["pkg/a.py"]

    print("OK")


if __name__ == "__main__":
    run()
