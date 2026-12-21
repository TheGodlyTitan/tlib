#!/usr/bin/env python3
"""Exercise every check_skill rule with python -I test_check_skill.py."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_skill import check_skill, find_skills, parse_frontmatter

FRONT = """---
name: {name}
description: >
  A fixture skill used by the self-check. Use when exercising check_skill.
metadata:
  version: "1.0.0"
---

# Fixture

{body}
"""


class SkillCase(unittest.TestCase):
    def scratch(self):
        """Return a temporary directory removed when the test ends."""
        tmp = tempfile.TemporaryDirectory(prefix="check_skill_")
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def build(self, *, name="fixture", body="Nothing to see.", raw=None, files=(), registry=()):
        """Write a skill directory into a scratch registry and check it.

        ``body`` fills the fixture template; ``raw`` replaces SKILL.md whole,
        for the cases that break the frontmatter itself.
        """
        root = self.scratch()
        for sibling in registry:
            (root / sibling).mkdir(parents=True)
            (root / sibling / "SKILL.md").write_text(FRONT.format(name=sibling, body=""), encoding="utf-8")
        skill = root / name
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(raw if raw is not None else FRONT.format(name=name, body=body),
                                        encoding="utf-8")
        for rel, text in files:
            path = skill / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        names = {d.name for d in root.iterdir() if (d / "SKILL.md").is_file()}
        return check_skill(skill, names)

    def assertClean(self, errors, warnings):
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def assertFires(self, result, fragment):
        errors, warnings = result
        self.assertTrue(
            any(fragment in line for line in errors + warnings),
            f"no finding mentioned {fragment!r}; got {errors + warnings}",
        )

    # -- the quiet case ------------------------------------------------

    def test_clean_skill_is_silent(self):
        self.assertClean(*self.build(
            body="Read `references/guide.md`, then run `scripts/do.py`.",
            files=[
                ("references/guide.md", "# Guide\n"),
                ("scripts/do.py", "print(1)\n"),
                ("scripts/test_do.py", "pass\n"),
            ],
        ))

    def test_skill_with_no_resources_is_silent(self):
        self.assertClean(*self.build())

    # -- frontmatter ---------------------------------------------------

    def test_missing_frontmatter(self):
        self.assertFires(self.build(raw="# No frontmatter\n"), "must open with")

    def test_unclosed_frontmatter(self):
        self.assertFires(self.build(raw="---\nname: fixture\n"), "no closing")

    def test_name_must_match_directory(self):
        self.assertFires(self.build(raw=FRONT.format(name="other", body="")), "does not match directory")

    def test_name_must_be_kebab_case(self):
        result = self.build(name="Bad_Name", raw=FRONT.format(name="Bad_Name", body=""))
        self.assertFires(result, "lowercase")

    def test_missing_description(self):
        raw = '---\nname: fixture\nmetadata:\n  version: "1.0.0"\n---\n\n# Fixture\n'
        self.assertFires(self.build(raw=raw), "missing 'description'")

    def test_overlong_description(self):
        raw = f"---\nname: fixture\ndescription: {'x' * 1100}\n---\n\n# Fixture\n"
        self.assertFires(self.build(raw=raw), "max 1024")

    def test_short_description_warns(self):
        raw = "---\nname: fixture\ndescription: Does things.\n---\n\n# Fixture\n"
        self.assertFires(self.build(raw=raw), "too short to route")

    def test_empty_body(self):
        raw = "---\nname: fixture\ndescription: A fixture skill used by the self-check.\n---\n"
        self.assertFires(self.build(raw=raw), "no body")

    def test_unknown_frontmatter_key_warns(self):
        raw = ("---\nname: fixture\ndescription: A fixture skill used by the self-check.\n"
               "author: nobody\n---\n\n# Fixture\n")
        self.assertFires(self.build(raw=raw), "non-standard frontmatter")

    def test_overlong_skill_warns(self):
        self.assertFires(self.build(body="\n".join(["line"] * 520)), "move detail to references/")

    # -- layout --------------------------------------------------------

    def test_non_standard_directory_warns(self):
        self.assertFires(self.build(files=[("docs/extra.md", "# Extra\n")]), "non-standard directory")

    def test_unexpected_top_level_file_warns(self):
        self.assertFires(self.build(files=[("NOTES.md", "# Notes\n")]), "unexpected top-level file")

    def test_license_is_allowed(self):
        self.assertClean(*self.build(files=[("LICENSE", "MIT\n")]))

    # -- references ----------------------------------------------------

    def test_missing_resource_is_an_error(self):
        errors, _ = self.build(body="Read `references/gone.md` first.")
        self.assertTrue(any("references/gone.md" in e for e in errors))

    def test_missing_markdown_link_is_an_error(self):
        errors, _ = self.build(body="See [the guide](references/gone.md).")
        self.assertTrue(any("references/gone.md" in e for e in errors))

    def test_reference_file_links_are_checked_too(self):
        errors, _ = self.build(
            body="Read `references/guide.md`.",
            files=[("references/guide.md", "# Guide\n\nRun `scripts/absent.py`.\n")],
        )
        self.assertTrue(any("absent.py" in e for e in errors))

    def test_placeholder_paths_are_skipped(self):
        self.assertClean(*self.build(body="Run `scripts/<name>.py` and read `references/*.md`."))

    def test_placeholder_inside_a_filename_is_skipped(self):
        # `scripts/test_<name>.py` must not be truncated to `scripts/test_`
        # before the placeholder guard sees it. Found on assets/skill-template.md.
        self.assertClean(*self.build(body="Its self-check is `scripts/test_<name>.py`."))

    def test_relative_sibling_link_resolves(self):
        self.assertClean(*self.build(
            body="Read `references/a.md`, then `references/b.md`.",
            files=[("references/a.md", "# A\n\nNext: [b](b.md)\n"), ("references/b.md", "# B\n")],
        ))

    def test_generics_in_a_code_fence_are_not_links(self):
        # `class A[T: B](C[T])` matches the markdown-link pattern. Found on
        # python-coding/references/typing.md, where it reported two
        # "missing files" that were PEP 695 type parameters.
        self.assertClean(*self.build(body="```python\nclass A[T: B](C[T]): ...\n```\n"))

    def test_external_links_are_skipped(self):
        self.assertClean(*self.build(body="See [spec](https://example.com/a.md) and [top](#layout)."))

    def test_unknown_sibling_skill_is_an_error(self):
        errors, _ = self.build(body="Defer to the `python-coding` skill.")
        self.assertTrue(any("python-coding" in e for e in errors))

    def test_known_sibling_skill_passes(self):
        self.assertClean(*self.build(body="Defer to the `python-coding` skill.", registry=["python-coding"]))

    # -- dead weight ---------------------------------------------------

    def test_uncited_resource_warns(self):
        self.assertFires(self.build(files=[("references/orphan.md", "# Orphan\n")]), "never cited")

    def test_untested_script_warns(self):
        self.assertFires(
            self.build(body="Run `scripts/do.py`.", files=[("scripts/do.py", "print(1)\n")]),
            "no test_ self-check",
        )

    # -- helpers -------------------------------------------------------

    def test_find_skills_walks_a_registry(self):
        root = Path(tempfile.mkdtemp(prefix="check_skill_"))
        for name in ("alpha", "beta"):
            (root / name).mkdir()
            (root / name / "SKILL.md").write_text(FRONT.format(name=name, body=""), encoding="utf-8")
        (root / "not-a-skill").mkdir()
        self.assertEqual([d.name for d in find_skills(root)], ["alpha", "beta"])
        self.assertEqual(find_skills(root / "alpha"), [root / "alpha"])
        self.assertEqual(find_skills(root / "missing"), [])

    def test_folded_description_is_joined(self):
        front, body = parse_frontmatter(FRONT.format(name="fixture", body="x"))
        self.assertIn("Use when exercising check_skill.", front["description"])
        self.assertIn("# Fixture", body)


if __name__ == "__main__":
    unittest.main(verbosity=2)
