#!/usr/bin/env python3
"""Validate Agent Skill content, directory structure, and packaging.

Usage:
    python3 scripts/check_skill.py <path/to/skill-dir-or-archive> [--strict]

Exit codes:
    0: Validation passed (warnings allowed unless --strict is passed)
    1: Validation failed
    2: Invalid CLI arguments
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

NAME_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_TOP_LEVEL_DIRS = {"scripts", "references", "assets"}
ALLOWED_TOP_LEVEL_FILES = {"SKILL.md", "LICENSE", "LICENSE.txt", "LICENSE.md"}
ALLOWED_FRONTMATTER_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}
IGNORED_FILES = {".DS_Store", "Thumbs.db"}
IGNORED_DIRS = {"__pycache__", ".pytest_cache", ".ruff_cache"}


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Extract top-level YAML frontmatter keys and return (metadata, body)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must start with '---' YAML frontmatter.")

    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break

    if end_idx is None:
        raise ValueError("Closing '---' for YAML frontmatter not found.")

    data: dict[str, str] = {}
    current_key: str | None = None
    multiline_lines: list[str] = []

    for line in lines[1:end_idx]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if not line.startswith((" ", "\t")) and ":" in line:
            if current_key and multiline_lines:
                data[current_key] = " ".join(multiline_lines).strip()
                multiline_lines = []

            key, val = line.split(":", 1)
            key = key.strip()
            val = val.strip()
            current_key = key

            if val in {"|", ">", "|-", ">-"}:
                data[key] = ""
            else:
                data[key] = val.strip('"').strip("'")
        elif current_key and line.startswith((" ", "\t")):
            multiline_lines.append(stripped)

    if current_key and multiline_lines:
        data[current_key] = " ".join(multiline_lines).strip()

    body = "\n".join(lines[end_idx + 1 :])
    return data, body


def resolve_target(target: Path) -> tuple[Path, Path | None]:
    """Return (skill_dir, temp_dir_to_cleanup) for a directory or .zip/.skill archive."""
    if target.is_dir():
        return target.resolve(), None

    if target.is_file() and target.suffix.lower() in {".zip", ".skill"}:
        tmp_dir = Path(tempfile.mkdtemp(prefix="check_skill_"))
        try:
            with zipfile.ZipFile(target, "r") as zf:
                zf.extractall(tmp_dir)
        except zipfile.BadZipFile as exc:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            raise ValueError(f"Corrupt archive '{target}': {exc}") from exc

        entries = [
            p for p in tmp_dir.iterdir()
            if p.name not in IGNORED_FILES and not p.name.startswith("__MACOSX")
        ]
        if len(entries) == 1 and entries[0].is_dir():
            return entries[0], tmp_dir
        return tmp_dir, tmp_dir

    raise ValueError(f"Target must be a skill directory or .zip/.skill archive: {target}")


def check_skill(target: Path) -> tuple[list[str], list[str]]:
    """Validate skill structure, frontmatter, scripts, and references."""
    errors: list[str] = []
    warnings: list[str] = []

    try:
        skill_dir, tmp_dir = resolve_target(target)
    except ValueError as exc:
        return [str(exc)], []

    try:
        # 1. Check SKILL.md presence
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"Missing required file: {skill_md.name}")
            return errors, warnings

        # 2. Check top-level packaging & directory hygiene
        for entry in sorted(skill_dir.iterdir()):
            if entry.name in IGNORED_DIRS:
                warnings.append(f"Build cache present in package: {entry.name}/")
                continue

            if entry.name in IGNORED_FILES:
                warnings.append(f"Junk file present in package: {entry.name}")
                continue

            if entry.is_dir():
                if entry.name not in ALLOWED_TOP_LEVEL_DIRS:
                    warnings.append(
                        f"Non-standard top-level directory '{entry.name}/' "
                        f"(expected only {sorted(ALLOWED_TOP_LEVEL_DIRS)})"
                    )
                elif not any(entry.iterdir()):
                    warnings.append(f"Empty resource directory: '{entry.name}/'")
            elif entry.is_file():
                if entry.name not in ALLOWED_TOP_LEVEL_FILES:
                    warnings.append(
                        f"Unexpected top-level file '{entry.name}' "
                        "(move docs to references/ or templates to assets/)"
                    )

        # 3. Validate YAML frontmatter
        raw_content = skill_md.read_text(encoding="utf-8")
        try:
            fm, body = parse_frontmatter(raw_content)
        except ValueError as exc:
            errors.append(str(exc))
            return errors, warnings

        unknown_keys = set(fm.keys()) - ALLOWED_FRONTMATTER_KEYS
        if unknown_keys:
            warnings.append(f"Non-standard frontmatter keys: {sorted(unknown_keys)}")

        name = fm.get("name", "")
        desc = fm.get("description", "")

        if not name:
            errors.append("Missing required frontmatter field: 'name'")
        else:
            if not (1 <= len(name) <= 64):
                errors.append(f"'name' must be 1–64 characters (got {len(name)})")
            if not NAME_PATTERN.match(name):
                errors.append(
                    f"'name' must use lowercase letters, numbers, and single hyphens (got '{name}')"
                )
            if name != skill_dir.name:
                errors.append(
                    f"'name' ('{name}') must match parent directory name ('{skill_dir.name}')"
                )

        if not desc:
            errors.append("Missing required frontmatter field: 'description'")
        else:
            if len(desc) > 1024:
                errors.append(f"'description' must be <= 1024 characters (got {len(desc)})")
            if len(desc) < 20:
                warnings.append("'description' is very short; include clear trigger keywords")

        # 4. Validate Markdown body & progressive disclosure
        line_count = len(raw_content.splitlines())
        if not body.strip():
            errors.append("SKILL.md body is empty below frontmatter")
        if line_count > 500:
            warnings.append(
                f"SKILL.md is {line_count} lines (recommended <= 500; move details to references/)"
            )

        # 5. Validate bundled resources & cross-references
        for subdir_name in ALLOWED_TOP_LEVEL_DIRS:
            subdir = skill_dir / subdir_name
            if not subdir.is_dir():
                continue

            scripts_seen: list[str] = []
            tests_seen: list[str] = []

            for file_path in sorted(subdir.rglob("*")):
                if not file_path.is_file() or file_path.name in IGNORED_FILES:
                    continue
                if IGNORED_DIRS.intersection(file_path.relative_to(subdir).parts):
                    continue

                rel_path = file_path.relative_to(skill_dir).as_posix()
                is_test = file_path.name.startswith("test_")

                if subdir_name == "scripts":
                    (tests_seen if is_test else scripts_seen).append(file_path.name)

                # Check that bundled resource is mentioned in SKILL.md
                if not is_test and rel_path not in body and file_path.name not in body:
                    warnings.append(
                        f"Unreferenced resource '{rel_path}' is not mentioned in SKILL.md"
                    )

                # Extra checks for executable scripts
                if subdir_name == "scripts":
                    first_line = file_path.read_text(encoding="utf-8", errors="replace").splitlines()[:1]
                    if not first_line or not first_line[0].startswith("#!"):
                        warnings.append(f"Script '{rel_path}' is missing a '#!' shebang line")
                    if os.name != "nt" and not os.access(file_path, os.X_OK):
                        warnings.append(f"Script '{rel_path}' is not marked executable (chmod +x)")

            # Scripts that encode rules must ship a test_ sibling (see SKILL.md step 5.2)
            if subdir_name == "scripts" and scripts_seen and not tests_seen:
                warnings.append(
                    f"scripts/ has no 'test_' self-check for {sorted(scripts_seen)}"
                )

        # 6. Check for broken relative links to scripts/, references/, or assets/
        for match in re.finditer(r"\b(?:scripts|references|assets)/[A-Za-z0-9_./-]+", body):
            ref = match.group(0).rstrip(".,:;)`'\"")
            if "<" in ref or ">" in ref or "*" in ref:
                continue
            if not (skill_dir / ref).exists():
                errors.append(f"SKILL.md references missing file: '{ref}'")

        return errors, warnings
    finally:
        if tmp_dir is not None:
            shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate an Agent Skill directory or .zip/.skill archive."
    )
    parser.add_argument("target", help="Path to skill directory or packaged archive")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as failures (exit code 1)",
    )
    args = parser.parse_args()

    errors, warnings = check_skill(Path(args.target))

    for warn in warnings:
        print(f"[WARN] {warn}", file=sys.stderr)
    for err in errors:
        print(f"[FAIL] {err}", file=sys.stderr)

    if errors or (args.strict and warnings):
        return 1

    print("[OK] Skill and packaging passed validation.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
