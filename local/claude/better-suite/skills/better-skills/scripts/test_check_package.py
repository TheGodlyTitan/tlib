#!/usr/bin/env python3
"""Self-check for check_package.py. Run: python test_check_package.py"""
from __future__ import annotations
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock
import io
import json
import os
import tempfile
import unittest

import check_package


MATTER = "---\nname: better-demo\ndescription: Does a thing. Use when asked.\n---\n"


@unittest.skipIf(check_package.yaml is None, "PyYAML is not installed")
class CheckPackage(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name, "better-demo")

    def write(self, name, text=""):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def run_check(self, *flags):
        out = io.StringIO()
        with redirect_stdout(out):
            code = check_package.main([str(self.root), *flags])
        return code, json.loads(out.getvalue())["findings"]

    def expect(self, code, says=None, *flags):
        actual, findings = self.run_check(*flags)
        self.assertEqual(actual, code, findings)
        if says is None:
            self.assertEqual(findings, [])
        else:
            self.assertIn(says, json.dumps(findings))

    def test_nested_reachable_files_are_clean(self):
        self.write("SKILL.md", MATTER + "See [a](references/a.md#top).\n"
                                        "Run `python <skill-dir>/scripts/run.py X`.\n")
        self.write("references/a.md", "Then [b](b.md) and `assets/t.md`.")
        self.write("references/b.md", "Done.")
        self.write("assets/t.md", "[gone](missing.md)")
        self.write("scripts/run.py", "import helper\nraise SystemExit('executed')\n")
        self.write("scripts/helper.py")
        self.write("scripts/test_run.py")
        self.write("scripts/__pycache__/run.pyc")
        self.write("LICENSE")
        self.expect(1, "missing.md")
        self.write("assets/t.md", "template")
        self.expect(0, None, "--suite")

    def test_front_matter(self):
        long = "d" * 1025
        for text, says in (
            ("# no matter", "no closed front matter"),
            ("---\nname: better-demo\n", "no closed front matter"),
            ("---\nname: [\n---\n", "not valid YAML"),
            ("---\n- a\n---\n", "must be a mapping"),
            ("---\nname: other\ndescription: d\n---\n", "does not match"),
            ("---\nname: better-demo\ndescription: ''\n---\n", "description must"),
            ("---\nname: better-demo\ndescription: 3\n---\n", "description must"),
            (f"---\nname: better-demo\ndescription: {long}\n---\n", "over 1024"),
        ):
            self.write("SKILL.md", text)
            self.expect(1, says)

    def test_suite_name(self):
        self.root = self.root.with_name("my-demo")
        self.write("SKILL.md", MATTER.replace("better-demo", "my-demo"))
        self.expect(0)
        self.expect(1, "better-<word>", "--suite")

    def test_missing_and_escaping_resources(self):
        for body, says in (
            ("[x](references/no.md)", "does not exist"),
            ("`scripts/no.py ARG`", "does not exist"),
            ("[x](../outside.md)", "leaves the package"),
            ("[x]: references/no.md", "does not exist"),
        ):
            self.write("SKILL.md", MATTER + body)
            self.expect(1, says)

    def test_examples_and_remote_links_are_skipped(self):
        self.write(
            "SKILL.md",
            MATTER + "[a](https://x.test/a) [b](#here) [c](mailto:a@x.test)\n"
            "`references/<name>.md` `scripts/*.py` `other-skill/scripts/x.py`\n"
            "`[d](no.md)`\n"
            "~~~\n[e](no.md)\n```\n`scripts/no.py`\n~~~\n",
        )
        self.expect(0)

    def test_unreachable_file_only_warns(self):
        self.write("SKILL.md", MATTER)
        self.write("references/orphan.md")
        self.expect(0, "not reachable")

    def test_case_mismatch(self):
        self.write("references/Guide.md")
        self.write("SKILL.md", MATTER + "[x](references/guide.md)")
        self.expect(1, "references/guide.md")

    def test_unreadable_reference(self):
        self.write("SKILL.md", MATTER + "[x](references/a.md)")
        self.write("references/a.md")
        (self.root / "references/a.md").write_bytes(b"\xff\xfe\xff")
        self.expect(1, "cannot be read")

    def test_escaping_symlink(self):
        self.write("SKILL.md", MATTER)
        outside = self.root.with_name("outside.md")
        outside.write_text("x", encoding="utf-8")
        try:
            os.symlink(outside, self.root / "link.md")
        except OSError:
            self.skipTest("symlinks need a privilege this account lacks")
        self.expect(1, "link that leaves")

    def test_unavailable(self):
        self.expect(2, "no package directory")
        self.write("other.md")
        self.expect(1, "is missing")
        with mock.patch.object(check_package, "yaml", None):
            self.expect(2, "PyYAML")


if __name__ == "__main__":
    unittest.main()
