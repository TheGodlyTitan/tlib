#!/usr/bin/env python3
"""Validate cross-boundary references the agent infrastructure cannot check alone.

Runs ``check_skill.py`` over every directory under ``.claude/skills/`` (pass
1), then adds the checks that script cannot perform because it only ever
sees one skill directory at a time: references that cross from one skill
into another, from ``.claude/`` into the rest of the repository, and from a
retired or completed historical record into either (passes 2 and 3).

Usage:
    python3 scripts/check_infra.py [--strict] [--stale] [--skill NAME] [--fix-shebangs]

--skill limits passes 1, 3a and 3b to one skill directory, for the
PostToolUse hook: it skips the repo-wide settings and [STALE] sub-checks,
which are not about any one skill. --stale lists every [STALE] finding
instead of the one-line count printed by default, so neither a terminal run
nor the hook dumps the whole historical sweep into context by default.

Exit codes:
    0: Validation passed. Pass 2 and every [STALE] finding never fail the
       build, under --strict or not (Owner decisions D-1 and D-4).
    1: A pass 1 or pass 3 registry finding failed.
    2: Invalid CLI arguments.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
SKILLS_DIR = REPO_ROOT / ".claude" / "skills"
CHECK_SKILL = SKILLS_DIR / "agent-skills" / "scripts" / "check_skill.py"
SETTINGS_PATH = REPO_ROOT / ".claude" / "settings.json"
STALE_DIRS = (
    REPO_ROOT / ".local" / "claude" / "branches",
    REPO_ROOT / ".local" / "claude" / "old-skills",
)
SHEBANG = "#!/usr/bin/env python3\n"

ROOT_PREFIX_PATTERN = re.compile(r"(?<![\w./-])(\.(?:claude|agents|local)/[\w./-]+)")
SKILL_MENTION_PATTERN = re.compile(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`\s+skill(?:'s|s)?\b")
SKILL_MENTION_PATTERN_LOOSE = re.compile(r"\b([a-z0-9]+(?:-[a-z0-9]+)+)\s+skill(?:'s|s)?\b")
SECTION_HEADING_PATTERN = re.compile(r"^#{1,6}\s+.*\bScripts\b", re.IGNORECASE)
ANY_HEADING_PATTERN = re.compile(r"^#{1,6}\s+")
SCRIPT_CELL_PATTERN = re.compile(r"`([\w./-]+\.(?:py|ps1|sh))`")
COMMAND_FILE_PATTERN = re.compile(r"(?<![\w./-])([.\w/-]+\.(?:py|ps1|sh))\b")
TRAILING_PUNCTUATION = ".,:;)`'\""


def discover_skill_dirs(skills_dir: Path) -> list[Path]:
    """Return every direct subdirectory of skills_dir that holds a SKILL.md."""
    if not skills_dir.is_dir():
        return []
    return sorted(d for d in skills_dir.iterdir() if d.is_dir() and (d / "SKILL.md").is_file())


def extract_root_tokens(text: str) -> list[str]:
    """Extract path tokens whose first segment is .claude, .agents or .local."""
    tokens = []
    for match in ROOT_PREFIX_PATTERN.finditer(text):
        token = match.group(1).rstrip(TRAILING_PUNCTUATION)
        if "<" in token or ">" in token or "*" in token:
            continue
        tokens.append(token)
    return tokens


def extract_skill_prefixed_tokens(text: str, skill_names: list[str]) -> list[str]:
    """Extract tokens like '<skill-name>/scripts/x.py' naming another skill directly."""
    if not skill_names:
        return []
    pattern = re.compile(r"\b(?:" + "|".join(re.escape(n) for n in skill_names) + r")/[\w./-]+")
    tokens = []
    for match in pattern.finditer(text):
        token = match.group(0).rstrip(TRAILING_PUNCTUATION)
        if "<" in token or ">" in token or "*" in token:
            continue
        tokens.append(token)
    return tokens


def extract_skill_mentions(text: str, own_name: str, loose: bool = False) -> list[str]:
    """Extract 'name skill' mentions naming a skill other than the citing one.

    The strict (backtick-quoted) pattern is used where a false positive would
    fail the build. ``loose`` drops the backtick requirement for the
    [STALE] sweep, where a stray match only adds a harmless extra line.
    """
    pattern = SKILL_MENTION_PATTERN_LOOSE if loose else SKILL_MENTION_PATTERN
    return [name for name in pattern.findall(text) if name != own_name]


def extract_scripts_table_paths(text: str) -> list[str]:
    """Return script paths cited in a '## ... Scripts' section's table cells."""
    paths: list[str] = []
    in_section = False
    for line in text.splitlines():
        if SECTION_HEADING_PATTERN.match(line):
            in_section = True
            continue
        if in_section and ANY_HEADING_PATTERN.match(line):
            break
        if in_section and line.strip().startswith("|"):
            paths.extend(SCRIPT_CELL_PATTERN.findall(line))
    return paths


def subject_dirs(skills_dir: Path, only: str | None) -> list[Path]:
    """Skill directories to check: all of them, or just ``only`` by name."""
    if only is None:
        return discover_skill_dirs(skills_dir)
    skill_dir = skills_dir / only
    return [skill_dir] if (skill_dir / "SKILL.md").is_file() else []


def pass1_per_skill(
    skills_dir: Path, check_skill: Path, strict: bool, only: str | None = None
) -> tuple[list[str], bool]:
    """Pass 1: run check_skill.py over every skill directory, or just ``only``."""
    lines: list[str] = []
    ok = True
    for skill_dir in subject_dirs(skills_dir, only):
        cmd = [sys.executable, str(check_skill), str(skill_dir)]
        if strict:
            cmd.append("--strict")
        result = subprocess.run(cmd, capture_output=True, text=True)
        label = "[OK]" if result.returncode == 0 else "[FAIL]"
        lines.append(f"{label} {skill_dir.name}")
        for stream in (result.stdout, result.stderr):
            for line in stream.splitlines():
                if line.strip():
                    lines.append(f"    {line}")
        if result.returncode != 0:
            ok = False
    return lines, ok


def pass2_cross_reference(skills_dir: Path, repo_root: Path, scan_root: Path | None = None) -> list[str]:
    """Pass 2: prose path references inside .claude/**/*.md that resolve nowhere.

    Always reported as [WARN], never promoted to a failure even under
    --strict. Owner decision D-1: the false-positive rate of scanning prose
    for path-shaped tokens is unproven, so a noisy blocking gate is deferred
    until one clean sweep across the tree proves the rate is zero.

    ``scan_root`` narrows the *.md files scanned (to one skill's own
    directory, for the hook) without narrowing which skill names are valid
    resolution targets.
    """
    skill_names = [d.name for d in discover_skill_dirs(skills_dir)]
    warnings: list[str] = []
    for md_path in sorted((scan_root or (repo_root / ".claude")).rglob("*.md")):
        text = md_path.read_text(encoding="utf-8", errors="replace")
        rel = md_path.relative_to(repo_root).as_posix()
        for token in extract_root_tokens(text):
            if not (repo_root / token).exists():
                warnings.append(f"{rel}: possible dead reference '{token}'")
        for token in extract_skill_prefixed_tokens(text, skill_names):
            if not (skills_dir / token).exists():
                warnings.append(f"{rel}: possible dead reference '{token}'")
    return warnings


def pass3_skill_registry(skills_dir: Path, repo_root: Path, only: str | None = None) -> list[str]:
    """Pass 3a: every skill named '<name> skill' in another skill's prose exists."""
    errors: list[str] = []
    for skill_dir in subject_dirs(skills_dir, only):
        skill_md = skill_dir / "SKILL.md"
        text = skill_md.read_text(encoding="utf-8", errors="replace")
        rel = skill_md.relative_to(repo_root).as_posix()
        for name in extract_skill_mentions(text, skill_dir.name):
            if not (skills_dir / name).is_dir():
                errors.append(f"{rel}: references skill '{name}', not found under .claude/skills/")
    return errors


def pass3_scripts_table(skills_dir: Path, repo_root: Path, only: str | None = None) -> list[str]:
    """Pass 3b: every script cited in a SKILL.md Scripts table exists."""
    errors: list[str] = []
    for skill_dir in subject_dirs(skills_dir, only):
        skill_md = skill_dir / "SKILL.md"
        text = skill_md.read_text(encoding="utf-8", errors="replace")
        rel = skill_md.relative_to(repo_root).as_posix()
        for script_path in extract_scripts_table_paths(text):
            if not (skill_dir / script_path).exists():
                errors.append(f"{rel}: Scripts table cites missing file '{script_path}'")
    return errors


def pass3_settings(settings_path: Path, repo_root: Path) -> list[str]:
    """Pass 3c: settings.json parses, and every hook command's file reference exists."""
    if not settings_path.exists():
        return []
    rel = settings_path.relative_to(repo_root).as_posix()
    try:
        data = json.loads(settings_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"{rel}: invalid JSON: {exc}"]

    errors: list[str] = []
    for event_entries in data.get("hooks", {}).values():
        for entry in event_entries:
            for hook in entry.get("hooks", []):
                if hook.get("type") != "command":
                    continue
                for file_ref in COMMAND_FILE_PATTERN.findall(hook.get("command", "")):
                    if not (repo_root / file_ref).exists():
                        errors.append(f"{rel}: hook command references missing file '{file_ref}'")
    return errors


def pass3_stale_references(stale_dirs: Iterable[Path], repo_root: Path, skills_dir: Path) -> list[str]:
    """Pass 3d: dead references inside historical records, reported [STALE].

    Owner decision D-4: a completed branch record or a retired skill
    describing the tree as it stood when it was written is accurate about
    the past. These findings never fail the build, under --strict or not.
    """
    skill_names = [d.name for d in discover_skill_dirs(skills_dir)]
    findings: list[str] = []
    for stale_dir in stale_dirs:
        if not stale_dir.is_dir():
            continue
        for file_path in sorted(stale_dir.rglob("*")):
            if not file_path.is_file():
                continue
            text = file_path.read_text(encoding="utf-8", errors="replace")
            rel = file_path.relative_to(repo_root).as_posix()
            for token in extract_root_tokens(text):
                if not (repo_root / token).exists():
                    findings.append(f"{rel}: historical reference '{token}' no longer exists")
            for token in extract_skill_prefixed_tokens(text, skill_names):
                if not (skills_dir / token).exists():
                    findings.append(f"{rel}: historical reference '{token}' no longer exists")
            for name in extract_skill_mentions(text, "", loose=True):
                if not (skills_dir / name).is_dir():
                    findings.append(f"{rel}: historical reference to skill '{name}' no longer exists")
    return findings


def format_stale_section(findings: list[str], verbose: bool) -> list[str]:
    """Render pass 3d's findings: a one-line count by default, every line under --stale.

    Printing all 142+ lines by default buried the pass headers that carry
    signal, and dumped the whole historical sweep into an agent's context on
    every hook run -- the exact context-pollution the proposal exists to cut.
    """
    if not findings:
        return ["[OK] No stale historical references found."]
    if verbose:
        return [f"[STALE] {finding}" for finding in findings]
    return [f"[STALE] {len(findings)} historical references in .local/claude/ (--stale to list)"]


def fix_shebangs(skills_dir: Path) -> list[str]:
    """Prepend a python3 shebang to every scripts/*.py file missing one."""
    fixed: list[str] = []
    for script_path in sorted(skills_dir.glob("*/scripts/*.py")):
        content = script_path.read_text(encoding="utf-8")
        if content.startswith("#!"):
            continue
        script_path.write_text(SHEBANG + content, encoding="utf-8")
        fixed.append(script_path.relative_to(skills_dir).as_posix())
    return fixed


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate cross-boundary references in the agent infrastructure."
    )
    parser.add_argument("--strict", action="store_true", help="Fail pass 1 on warnings too")
    parser.add_argument(
        "--stale", action="store_true", help="List every [STALE] finding instead of the one-line count"
    )
    parser.add_argument(
        "--skill",
        metavar="NAME",
        help="Limit passes 1, 3a and 3b to one skill directory; skip settings and [STALE] (for the hook)",
    )
    parser.add_argument(
        "--fix-shebangs",
        action="store_true",
        help="Add a missing '#!' shebang to every skills/*/scripts/*.py file and exit",
    )
    args = parser.parse_args()

    if args.fix_shebangs:
        fixed = fix_shebangs(SKILLS_DIR)
        if fixed:
            for path in fixed:
                print(f"[FIXED] {path}")
        else:
            print("[OK] No scripts were missing a shebang.")
        return 0

    only = args.skill
    if only is not None and not (SKILLS_DIR / only / "SKILL.md").is_file():
        print(f"[FAIL] No such skill: '{only}'")
        return 1

    ok = True

    pass1_lines, pass1_ok = pass1_per_skill(SKILLS_DIR, CHECK_SKILL, args.strict, only=only)
    print("# Pass 1 -- per-skill (check_skill.py)")
    print("\n".join(pass1_lines))
    ok = ok and pass1_ok

    scan_root = (SKILLS_DIR / only) if only else None
    pass2_warnings = pass2_cross_reference(SKILLS_DIR, REPO_ROOT, scan_root=scan_root)
    print("\n# Pass 2 -- cross-reference (warn-only, D-1)")
    if pass2_warnings:
        for warning in pass2_warnings:
            print(f"[WARN] {warning}")
    else:
        print("[OK] No dead cross-references found.")

    registry_errors = pass3_skill_registry(SKILLS_DIR, REPO_ROOT, only=only) + pass3_scripts_table(
        SKILLS_DIR, REPO_ROOT, only=only
    )
    if only is None:
        registry_errors += pass3_settings(SETTINGS_PATH, REPO_ROOT)
    print("\n# Pass 3 -- registry")
    if registry_errors:
        for error in registry_errors:
            print(f"[FAIL] {error}")
        ok = False
    else:
        print("[OK] Skill, script and hook registry checks passed.")

    if only is None:
        stale_findings = pass3_stale_references(STALE_DIRS, REPO_ROOT, SKILLS_DIR)
        print("\n# Pass 3 -- stale (historical, never fails, D-4)")
        print("\n".join(format_stale_section(stale_findings, args.stale)))

    if ok:
        print("\n[OK] Infrastructure integrity checks passed.")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
