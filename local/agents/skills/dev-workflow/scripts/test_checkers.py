#!/usr/bin/env python3
"""Exercise proposal and report checks against temporary branch records."""
from unittest import TestCase, main
from tempfile import TemporaryDirectory
from pathlib import Path
import hashlib
import subprocess
import sys


SCRIPTS = Path(__file__).resolve().parent


class CheckerTests(TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.records = Path(directory.name) / ".local/branches/demo"
        self.records.mkdir(parents=True)

    def check_exit(self, script: str, path: Path, expected: int) -> None:
        """Check the command's exit code and show diagnostics on failure."""
        args = [sys.executable, str(SCRIPTS / script)]
        if script == "check_proposal.py":
            args.append("--strict")
        result = subprocess.run([*args, path], capture_output=True)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)

    def test_proposal(self) -> None:
        sections = "".join(
            f"## {heading}\nEvidence\n"
            for heading in (
                "§1 - Current State Summary",
                "§2 - Principle Evaluations",
                "§3 - Proposed Upgrade",
                "§4 - Upgrade Roadmap",
                "§5 - Risks and Open Questions",
                "Remarks",
            )
        )
        proposal = (
            "# Cache Proposals\n## Overview\nCache reads.\n### Alignment\n"
            "**Goal:** Fewer calls\n**Done when:** Tests pass\n"
            f"**Assumptions:** None\n{sections}"
        )
        path = self.records / "proposal.md"
        path.write_text(proposal, encoding="utf-8")
        self.check_exit("check_proposal.py", path, 0)
        for invalid in (
            f"# Extra Proposals\n{proposal}",
            proposal.replace("Evidence", "<todo>", 1),
            proposal.replace("Fewer calls", "(TODO)"),
        ):
            with self.subTest(invalid=invalid):
                path.write_text(invalid, encoding="utf-8")
                self.check_exit("check_proposal.py", path, 1)

        evidence = self.records / "evidence.md"
        digest = hashlib.sha256(b"Counts").hexdigest()
        appendix = f"[Supporting evidence](evidence.md)\nEvidence SHA-256: `{digest}`"
        linked = proposal.replace("Evidence", appendix, 1)
        path.write_text(linked, encoding="utf-8")
        self.check_exit("check_proposal.py", path, 1)
        for content, expected in ((b"", 1), (b"Counts", 0), (b"Changed", 1)):
            evidence.write_bytes(content)
            self.check_exit("check_proposal.py", path, expected)
        path.write_text(linked.replace("Evidence SHA-256:", "Removed"), encoding="utf-8")
        self.check_exit("check_proposal.py", path, 1)

    def test_phase_selection(self) -> None:
        """Keep fenced headings, exclude neighboring phases and reject ambiguity."""
        path = self.records / "proposal.md"
        args = [sys.executable, str(SCRIPTS / "check_proposal.py"), "--phase", "5b", path]
        section = "### Phase 5b — Lib\n```\n### Example\n```\n"
        for brief in (section, "", section * 2, "### Phase 5b — Lib\n"):
            with self.subTest(brief=brief):
                path.write_text(
                    f"## §4 - Upgrade Roadmap\n### Phase 5 — A\nBefore\n{brief}"
                    f"### Phase 5ba — B\nAfter\n## §5 - Risks and Open Questions\n{section}",
                    encoding="utf-8",
                )
                result = subprocess.run(args, capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, 0 if brief == section else 1)
                self.assertEqual(result.stdout, section if brief == section else "")

    def test_assembled_phase(self) -> None:
        """Only implementation workers receive the two shared blocks."""
        path = self.records / "proposal.md"
        args = [sys.executable, str(SCRIPTS / "check_proposal.py"), "--phase"]
        procedure = "### Shared procedure\nRead once.\n"
        gates = "### Shared gates\nCheck and return.\n"
        work = "### Phase 2 — Work\nLocal files.\n"
        final = "### Phase final — Review\nIndependent.\n"
        for blocks in (procedure + gates, procedure, gates, gates * 2, procedure * 2 + gates,
                       procedure + "### Shared gates\n"):
            with self.subTest(blocks=blocks):
                path.write_text(
                    "## §4 - Upgrade Roadmap\n" + blocks + work + final, encoding="utf-8"
                )
                result = subprocess.run([*args, "2", path], capture_output=True, encoding="utf-8")
                valid = blocks == procedure + gates
                self.assertEqual(result.returncode, 0 if valid else 1)
                self.assertEqual(result.stdout, procedure + work + gates if valid else "")
                if valid:
                    review = subprocess.run(
                        [*args, "final", path], capture_output=True, encoding="utf-8"
                    )
                    self.assertEqual(review.returncode, 0)
                    self.assertEqual(review.stdout, final)

    def test_report(self) -> None:
        path = self.records / "report.md"
        for status, row, valid in (
            ("complete", "| Tests | python tests.py | pass |", True),
            ("complete", "None.", False),
            ("partial", "| CI | hosted | not run: |", False),
            ("complete", "| CI | hosted | not run: pending |", False),
            ("partial", "| CI | hosted | not run: pending |", True),
            (
                "complete",
                "| CI | hosted | pass |\n" r"| Tests | test \| tee log | fail |",
                False,
            ),
            ("complete", r"| Tests | test \| tee log | pass |", True),
            ("complete", "| Tests | test | tee log | fail |", False),
            (
                "complete",
                "| Tests | test | pass |\n| Optional: CI | hosted | not run: pending |",
                True,
            ),
            (
                "complete",
                "| Tests | test | pass |\n| CI | hosted | not run: pending |",
                False,
            ),
        ):
            with self.subTest(status=status, row=row):
                report = (
                    "---\ntitle: Demo\ndate: 2026-12-17 12:00\nbranch: demo\n"
                    f"status: {status}\n---\n## Summary\nDone.\n## Objective\nDemo.\n"
                    "## Outcome\nDemo.\n## Changes\nNone.\n## Verification\n"
                    "| Check | Command or method | Result |\n|---|---|---|\n"
                    f"{row}\n## Decisions and deviations\nNone.\n## Open items\nNone."
                )
                path.write_text(report, encoding="utf-8")
                self.check_exit("verify_report.py", path, 0 if valid else 1)


if __name__ == "__main__":
    main()
