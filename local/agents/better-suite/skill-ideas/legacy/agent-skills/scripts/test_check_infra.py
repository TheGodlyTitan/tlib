#!/usr/bin/env python3
"""Self-check: each check_infra rule fires on a breaking fixture and stays quiet otherwise."""
import json
import tempfile
from pathlib import Path

from check_infra import (
    CHECK_SKILL,
    SHEBANG,
    fix_shebangs,
    format_stale_section,
    pass1_per_skill,
    pass2_cross_reference,
    pass3_scripts_table,
    pass3_settings,
    pass3_skill_registry,
    pass3_stale_references,
)

SKILL_MD = """---
name: {name}
description: Demo skill used by the self-check of check_infra.
---

# Demo

{body}
"""


def make_skill(skills_dir, name, body="See `references/guide.md`."):
    skill = skills_dir / name
    (skill / "scripts").mkdir(parents=True)
    (skill / "references").mkdir()
    (skill / "references" / "guide.md").write_text("guide\n", encoding="utf-8")
    (skill / "scripts" / "run.py").write_text("#!/usr/bin/env python3\n", encoding="utf-8")
    (skill / "scripts" / "test_run.py").write_text("#!/usr/bin/env python3\n", encoding="utf-8")
    write_skill_md(skill, name, body)
    return skill


def write_skill_md(skill, name, body):
    (skill / "SKILL.md").write_text(SKILL_MD.format(name=name, body=body), encoding="utf-8")


def demo():
    with tempfile.TemporaryDirectory() as tmp:
        repo_root = Path(tmp)
        skills_dir = repo_root / ".claude" / "skills"

        # Pass 1 -- wraps check_skill.py; must fire on a skill it rejects and
        # stay quiet on one it accepts.
        make_skill(skills_dir, "good-skill")
        _, ok = pass1_per_skill(skills_dir, CHECK_SKILL, strict=False)
        assert ok, "a valid skill must pass pass 1"
        (skills_dir / "good-skill" / "SKILL.md").write_text(
            "---\nname: good-skill\n---\n\nno description\n", encoding="utf-8"
        )
        _, ok = pass1_per_skill(skills_dir, CHECK_SKILL, strict=False)
        assert not ok, "a skill missing its description must fail pass 1"
        write_skill_md(skills_dir / "good-skill", "good-skill", "See `references/guide.md`.")

        # Pass 2 -- cross-reference prose inside .claude/**/*.md (warn-only).
        notes = repo_root / ".claude" / "notes.md"
        notes.write_text("See `.claude/skills/good-skill/references/guide.md`.\n", encoding="utf-8")
        assert not pass2_cross_reference(skills_dir, repo_root), "a reference that resolves must not warn"
        notes.write_text("See `.claude/skills/missing/references/guide.md`.\n", encoding="utf-8")
        warnings = pass2_cross_reference(skills_dir, repo_root)
        assert any("missing" in w for w in warnings), f"a dead cross-reference must warn: {warnings}"

        # Pass 3a -- skill named in another skill's prose must exist.
        make_skill(skills_dir, "citing-skill", body="See the `good-skill` skill for details.")
        assert not pass3_skill_registry(skills_dir, repo_root), "citing an existing skill must not fail"
        write_skill_md(skills_dir / "citing-skill", "citing-skill", "See the `missing-skill` skill for details.")
        errors = pass3_skill_registry(skills_dir, repo_root)
        assert any("missing-skill" in e for e in errors), f"citing a missing skill must fail: {errors}"
        write_skill_md(skills_dir / "citing-skill", "citing-skill", "See `references/guide.md`.")

        # Pass 3b -- every script cited in a '## Scripts' table must exist.
        table = "## Scripts\n\n| Script | Checks |\n|---|---|\n| `scripts/run.py` | demo |\n"
        write_skill_md(skills_dir / "citing-skill", "citing-skill", table)
        assert not pass3_scripts_table(skills_dir, repo_root), "a table citing an existing script must not fail"
        table = "## Scripts\n\n| Script | Checks |\n|---|---|\n| `scripts/missing.py` | demo |\n"
        write_skill_md(skills_dir / "citing-skill", "citing-skill", table)
        errors = pass3_scripts_table(skills_dir, repo_root)
        assert any("missing.py" in e for e in errors), f"a table citing a missing script must fail: {errors}"
        write_skill_md(skills_dir / "citing-skill", "citing-skill", "See `references/guide.md`.")

        # --skill scoping -- pass 1 limited to one skill must ignore a broken sibling
        # and still fire when the broken skill itself is the one named.
        (skills_dir / "citing-skill" / "SKILL.md").write_text(
            "---\nname: citing-skill\n---\n\nno description\n", encoding="utf-8"
        )
        _, ok = pass1_per_skill(skills_dir, CHECK_SKILL, strict=False, only="good-skill")
        assert ok, "scoping to good-skill must ignore citing-skill's break"
        _, ok = pass1_per_skill(skills_dir, CHECK_SKILL, strict=False, only="citing-skill")
        assert not ok, "scoping to the broken skill itself must still fire"
        write_skill_md(skills_dir / "citing-skill", "citing-skill", "See `references/guide.md`.")

        # --skill scoping -- pass 2's scan_root limited to one skill must ignore a dead
        # reference living in a sibling skill's own SKILL.md.
        write_skill_md(
            skills_dir / "citing-skill", "citing-skill", "See `.claude/skills/missing/references/guide.md`."
        )
        warnings = pass2_cross_reference(skills_dir, repo_root, scan_root=skills_dir / "good-skill")
        assert not warnings, f"scoping to good-skill must not see citing-skill's dead reference: {warnings}"
        warnings = pass2_cross_reference(skills_dir, repo_root, scan_root=skills_dir / "citing-skill")
        assert any("missing" in w for w in warnings), "scoping to citing-skill must still see its own dead reference"

        # --skill scoping -- pass 3a's `only` must ignore a sibling's broken mention
        # and still fire on the named skill's own.
        write_skill_md(skills_dir / "citing-skill", "citing-skill", "See the `missing-skill` skill for details.")
        errors = pass3_skill_registry(skills_dir, repo_root, only="good-skill")
        assert not errors, f"scoping to good-skill must not see citing-skill's broken mention: {errors}"
        errors = pass3_skill_registry(skills_dir, repo_root, only="citing-skill")
        assert any("missing-skill" in e for e in errors), "scoping to citing-skill must still fire on its own mention"
        write_skill_md(skills_dir / "citing-skill", "citing-skill", "See `references/guide.md`.")

        # Pass 3c -- settings.json must parse, and every hook command's file must exist.
        # The command cites a dot-prefixed path (".claude/...", matching the real hook
        # entry) rather than a bare "scripts/..." one: a regex anchored on a bare \b
        # word boundary drops a leading '.' and silently checks the wrong path.
        (repo_root / ".claude" / "hook.py").write_text("#!/usr/bin/env python3\n", encoding="utf-8")
        settings_path = repo_root / "settings.json"
        hooks = {"hooks": {"PostToolUse": [{"matcher": "Edit", "hooks": [
            {"type": "command", "command": "python .claude/hook.py"}
        ]}]}}
        settings_path.write_text(json.dumps(hooks), encoding="utf-8")
        assert not pass3_settings(settings_path, repo_root), "a hook citing an existing file must not fail"
        hooks["hooks"]["PostToolUse"][0]["hooks"][0]["command"] = "python .claude/missing.py"
        settings_path.write_text(json.dumps(hooks), encoding="utf-8")
        errors = pass3_settings(settings_path, repo_root)
        assert any("missing.py" in e for e in errors), f"a hook citing a missing file must fail: {errors}"
        settings_path.write_text("{not valid json", encoding="utf-8")
        errors = pass3_settings(settings_path, repo_root)
        assert any("invalid JSON" in e for e in errors), f"invalid JSON must fail: {errors}"

        # Pass 3d -- dead references inside historical records are [STALE], never failing.
        branches_root = repo_root / ".local" / "claude" / "branches"
        old_branch = branches_root / "__completed__" / "old-branch"
        old_branch.mkdir(parents=True)
        history = old_branch / "notes.md"
        history.write_text("See `.claude/skills/good-skill/references/guide.md`.\n", encoding="utf-8")
        assert not pass3_stale_references([branches_root], repo_root, skills_dir), (
            "a historical reference that resolves must not be STALE"
        )
        history.write_text("See `.claude/skills/missing-skill/references/guide.md`.\n", encoding="utf-8")
        findings = pass3_stale_references([branches_root], repo_root, skills_dir)
        assert any("missing-skill" in f for f in findings), f"a dead historical reference must be STALE: {findings}"

        # format_stale_section -- a one-line count by default, every line under --stale.
        assert format_stale_section([], verbose=False) == ["[OK] No stale historical references found."]
        assert format_stale_section([], verbose=True) == ["[OK] No stale historical references found."]
        two_findings = [
            "a.md: historical reference 'x' no longer exists",
            "b.md: historical reference 'y' no longer exists",
        ]
        assert format_stale_section(two_findings, verbose=False) == [
            "[STALE] 2 historical references in .local/claude/ (--stale to list)"
        ]
        assert format_stale_section(two_findings, verbose=True) == [f"[STALE] {f}" for f in two_findings]

        # fix_shebangs -- adds a missing shebang once and leaves an already-shebanged file alone.
        missing_shebang = skills_dir / "good-skill" / "scripts" / "no_shebang.py"
        missing_shebang.write_text("print('hi')\n", encoding="utf-8")
        fixed = fix_shebangs(skills_dir)
        assert "good-skill/scripts/no_shebang.py" in fixed, fixed
        assert missing_shebang.read_text(encoding="utf-8").startswith(SHEBANG)
        assert fix_shebangs(skills_dir) == [], "an already-shebanged file must not be reported again"

    print("OK: all rules fire on breaking fixtures and stay quiet on valid ones.")


if __name__ == "__main__":
    demo()
