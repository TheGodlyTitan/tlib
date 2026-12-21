#!/usr/bin/env python3
"""Validate skill structure, frontmatter, and internal references.

Accepts skill directories (any directory holding a ``SKILL.md``) or a parent
directory of them, in which case every child skill is checked. Sibling skills
of each target form the registry that ``` `name` skill ``` mentions resolve
against, so a cross-skill reference to a deleted skill is caught.

Usage:
    python check_skill.py TARGET [TARGET ...] [--strict] [--cost]

Exit codes:
    0: no errors (warnings allowed unless --strict)
    1: at least one error, or a warning under --strict
    2: no skill found at a target path
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# A bundled resource cited anywhere in the skill's prose.
RESOURCE_RE = re.compile(r"(?<![\w./-])(?:scripts|references|assets)/[\w./<>-]+")
# A markdown link with a relative target. Only ever matched against prose:
# PEP 695 generics (`class A[T: B](C[T])`) read as links inside a code fence.
LINK_RE = re.compile(r"\]\(\s*(?!https?:|mailto:|#)([^)\s]+)")
FENCE_RE = re.compile(r"^```.*?^```", re.DOTALL | re.MULTILINE)
# "`other-skill` skill" -- a cross-skill reference strict enough not to
# misfire on prose. Unquoted mentions are left alone deliberately.
MENTION_RE = re.compile(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`\s+skill")

RESOURCE_DIRS = ("scripts", "references", "assets")
ALLOWED_FILES = {"SKILL.md", "LICENSE", "LICENSE.md", "LICENSE.txt"}
ALLOWED_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
SKIP_DIRS = {"__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache"}
SKIP_FILES = {".DS_Store", "Thumbs.db"}
MAX_SKILL_LINES = 500
MAX_DESC = 1024
MIN_DESC = 20
CHARS_PER_TOKEN = 4  # Rough estimate; good enough to compare files and budgets.


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Return (top-level frontmatter keys, body). Raises ValueError if absent."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must open with '---' YAML frontmatter")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        raise ValueError("SKILL.md frontmatter has no closing '---'")

    data: dict[str, str] = {}
    key: str | None = None
    folded: list[str] = []
    for line in lines[1:end]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not line[:1].isspace() and ":" in line:
            if key and folded:
                data[key] = " ".join(folded).strip()
                folded = []
            key, _, value = line.partition(":")
            key, value = key.strip(), value.strip()
            data[key] = "" if value in {"|", ">", "|-", ">-"} else value.strip("\"'")
        elif key and line[:1].isspace():
            folded.append(stripped)
    if key and folded:
        data[key] = " ".join(folded).strip()
    return data, "\n".join(lines[end + 1 :])


def iter_files(skill: Path):
    """Yield every packaged file under the skill, skipping caches and junk."""
    for path in sorted(skill.rglob("*")):
        if not path.is_file() or path.name in SKIP_FILES:
            continue
        if SKIP_DIRS.intersection(path.relative_to(skill).parts):
            continue
        yield path


def find_skills(target: Path) -> list[Path]:
    """Resolve a target to skill directories: itself, or its skill children."""
    if (target / "SKILL.md").is_file():
        return [target]
    if target.is_dir():
        return sorted(d for d in target.iterdir() if (d / "SKILL.md").is_file())
    return []


def check_frontmatter(skill: Path, text: str) -> tuple[list[str], list[str], str]:
    """Validate frontmatter. Returns (errors, warnings, body)."""
    errors: list[str] = []
    warnings: list[str] = []
    try:
        front, body = parse_frontmatter(text)
    except ValueError as exc:
        return [str(exc)], [], ""

    if unknown := sorted(set(front) - ALLOWED_KEYS):
        warnings.append(f"non-standard frontmatter keys: {unknown}")

    name = front.get("name", "")
    if not name:
        errors.append("frontmatter is missing 'name'")
    else:
        if not NAME_RE.match(name) or len(name) > 64:
            errors.append(f"'name' must be 1-64 chars, lowercase and single hyphens: {name!r}")
        if name != skill.name:
            errors.append(f"'name' {name!r} does not match directory {skill.name!r}")

    description = front.get("description", "")
    if not description:
        errors.append("frontmatter is missing 'description'")
    elif len(description) > MAX_DESC:
        errors.append(f"'description' is {len(description)} chars (max {MAX_DESC})")
    elif len(description) < MIN_DESC:
        warnings.append("'description' is too short to route on; name concrete triggers")

    if not body.strip():
        errors.append("SKILL.md has no body below the frontmatter")
    return errors, warnings, body


def check_layout(skill: Path) -> list[str]:
    """Warn about anything outside the SKILL.md + scripts/references/assets layout."""
    warnings: list[str] = []
    for entry in sorted(skill.iterdir()):
        if entry.name in SKIP_DIRS or entry.name in SKIP_FILES:
            continue
        if entry.is_dir():
            if entry.name not in RESOURCE_DIRS:
                warnings.append(f"non-standard directory {entry.name}/ (expected {list(RESOURCE_DIRS)})")
            elif not any(iter_files(entry)):
                warnings.append(f"empty directory {entry.name}/")
        elif entry.name not in ALLOWED_FILES:
            warnings.append(f"unexpected top-level file {entry.name} (move it under references/ or assets/)")
    return warnings


def check_references(skill: Path, registry: set[str]) -> tuple[list[str], list[str], set[str]]:
    """Resolve every path and skill cited by the skill's prose.

    Returns (errors, warnings, cited resource paths).
    """
    errors: list[str] = []
    warnings: list[str] = []
    cited: set[str] = set()

    for md in [p for p in iter_files(skill) if p.suffix == ".md"]:
        rel = md.relative_to(skill).as_posix()
        text = md.read_text(encoding="utf-8", errors="replace")
        targets = {m.group(0) for m in RESOURCE_RE.finditer(text)}
        targets |= {m.group(1) for m in LINK_RE.finditer(FENCE_RE.sub("", text))}
        for raw in targets:
            ref = raw.rstrip(".,:;)`'\"")
            if any(ch in ref for ch in "<>*"):  # a placeholder, not a path
                continue
            base = md.parent if not ref.startswith(RESOURCE_DIRS) else skill
            resolved = (base / ref).resolve()
            if not resolved.exists():
                errors.append(f"{rel}: cites missing file {ref!r}")
            elif skill.resolve() in resolved.parents:
                cited.add(resolved.relative_to(skill.resolve()).as_posix())
        for name in MENTION_RE.findall(text):
            if name != skill.name and name not in registry:
                errors.append(f"{rel}: cites skill {name!r}, which does not exist")
    return errors, warnings, cited


def check_resources(skill: Path, cited: set[str]) -> list[str]:
    """Warn about dead weight: uncited resources and untested rule scripts."""
    warnings: list[str] = []
    scripts: list[str] = []
    tested = False
    for path in iter_files(skill):
        rel = path.relative_to(skill).as_posix()
        if not rel.startswith(RESOURCE_DIRS):
            continue
        if path.name.startswith("test_"):
            tested = True
            continue
        if rel.startswith("scripts/") and path.suffix == ".py":
            scripts.append(path.name)
        if rel not in cited:
            warnings.append(f"{rel} is never cited; delete it or route to it from SKILL.md")
    if scripts and not tested:
        warnings.append(f"scripts/ has no test_ self-check for {sorted(scripts)}")
    return warnings


def report_cost(skill: Path) -> list[str]:
    """Report the context cost of the always-loaded core against on-demand files."""
    core = (skill / "SKILL.md").read_text(encoding="utf-8", errors="replace")
    on_demand = [p for p in iter_files(skill) if p.suffix == ".md" and p.name != "SKILL.md"]
    rows = [("SKILL.md", len(core), "always loaded")]
    rows += [
        (rel, p.stat().st_size, "copied" if rel.startswith("assets/") else "on demand")
        for p, rel in ((p, p.relative_to(skill).as_posix()) for p in on_demand)
    ]
    rows.append(("all prose", sum(size for _, size, _ in rows), ""))
    width = max(len(name) for name, _, _ in rows) + 2
    return [
        f"  {name:<{width}}~{size // CHARS_PER_TOKEN:>6} tokens{f' ({note})' if note else ''}"
        for name, size, note in rows
    ]


def check_skill(skill: Path, registry: set[str]) -> tuple[list[str], list[str]]:
    """Run every check over one skill directory."""
    text = (skill / "SKILL.md").read_text(encoding="utf-8", errors="replace")
    errors, warnings, _ = check_frontmatter(skill, text)
    if len(text.splitlines()) > MAX_SKILL_LINES:
        warnings.append(
            f"SKILL.md is {len(text.splitlines())} lines (over {MAX_SKILL_LINES}; move detail to references/)"
        )
    warnings += check_layout(skill)
    ref_errors, ref_warnings, cited = check_references(skill, registry)
    errors += ref_errors
    warnings += ref_warnings + check_resources(skill, cited)
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("targets", nargs="+", type=Path, help="skill directory, or a directory of them")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--cost", action="store_true", help="also report each skill's context cost")
    args = parser.parse_args()

    skills: list[Path] = []
    for target in args.targets:
        found = find_skills(target)
        if not found:
            print(f"[FAIL] no SKILL.md at or below {target}", file=sys.stderr)
            return 2
        skills.extend(found)

    failed = False
    for skill in skills:
        registry = {d.name for d in skill.parent.iterdir() if (d / "SKILL.md").is_file()}
        errors, warnings = check_skill(skill, registry)
        status = "FAIL" if errors or (args.strict and warnings) else "OK"
        failed = failed or status == "FAIL"
        print(f"[{status}] {skill.name}")
        for warning in warnings:
            print(f"  [WARN] {warning}")
        for error in errors:
            print(f"  [FAIL] {error}")
        if args.cost:
            print("\n".join(report_cost(skill)))

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
