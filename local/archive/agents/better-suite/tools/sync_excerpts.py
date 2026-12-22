#!/usr/bin/env python3
"""Copy the canonical shared formats into the packages that need them.

``MAP.md`` ("Required package excerpts") lists which package needs what.
Markdown links are reduced to their text, since an installed package cannot
open the design documents. Everything else is copied verbatim.

Usage:
    python tools/sync_excerpts.py            write every excerpt file
    python tools/sync_excerpts.py --check    exit 1 on a missing or stale one
    python tools/sync_excerpts.py --digests  print one SHA-256 per package
"""
from __future__ import annotations
from pathlib import Path
import argparse
import hashlib
import re
import sys


SUITE  = Path(__file__).resolve().parents[1]
MAP    = "MAP.md"
VERIFY = "docs/better-verification.md"

SAVED    = (MAP, "Saved state")
FORMATS  = (MAP, "Shared formats")
ADOPTED  = (MAP, "Verification request and result")
PLAN     = (MAP, "Active plan")
TARGET   = (MAP, "Change target")
FINDING  = (MAP, "Review finding")
ENTRY    = (MAP, "Knowledge entry")
CONTRACT = (VERIFY, "One request and one result")

PACKAGES = {
    "better-agents":        (FORMATS, CONTRACT),
    "better-alignment":     (SAVED, FORMATS, ADOPTED, CONTRACT),
    "better-git":           (TARGET,),
    "better-memory":        (SAVED, FORMATS, ENTRY),
    "better-performance":   (TARGET, CONTRACT),
    "better-planning":      (SAVED, FORMATS, ADOPTED, PLAN, CONTRACT),
    "better-python":        (CONTRACT,),
    "better-recovery":      (SAVED, FORMATS, CONTRACT),
    "better-refactoring":   (TARGET, CONTRACT),
    "better-retrospection": (FORMATS, ENTRY),
    "better-reviewing":     (FORMATS, TARGET, FINDING),
    "better-skills":        (FORMATS, CONTRACT),
    "better-verification":  (SAVED, FORMATS, ADOPTED, TARGET, CONTRACT),
    "better-writing":       (),
}


def read_section(source: str, heading: str) -> str:
    """Return the text under a heading, stopping at the next heading."""
    text    = (SUITE / source).read_text(encoding="utf-8")
    pattern = rf"^#+ {re.escape(heading)}\n(.*?)(?=^#+ |\Z)"
    match   = re.search(pattern, text, re.M | re.S)
    if match is None:
        raise SystemExit(f"{source}: no section named {heading!r}")
    return match.group(1).strip()


def render(sections: tuple[tuple[str, str], ...]) -> str:
    """Return the excerpt file for one package."""
    parts = [
        "# Shared formats\n\n"
        "Generated from the suite design. Change the source, not this copy.\n",
    ]
    for source, heading in sections:
        body   = read_section(source, heading)
        digest = hashlib.sha256(body.encode()).hexdigest()
        plain  = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", body)
        parts.append(
            f"\n## {heading}\n\n"
            f"<!-- {source} # {heading} @ sha256:{digest} -->\n\n"
            f"{plain}\n",
        )
    return "".join(parts)


def digest_package(package: Path) -> str:
    """Return one SHA-256 over the names and bytes of a package's files."""
    total = hashlib.sha256()
    for path in sorted(package.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            name = path.relative_to(package).as_posix()
            data = hashlib.sha256(path.read_bytes()).hexdigest()
            total.update(f"{name}\0{data}\n".encode())
    return total.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync shared-format excerpts.")
    mode   = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--digests", action="store_true")
    args  = parser.parse_args()
    stale = 0
    for name, sections in PACKAGES.items():
        package = SUITE / "skills" / name
        if args.digests:
            print(f"{digest_package(package)}  {name}")
            continue
        if not sections:
            continue
        path = package / "references" / "shared-formats.md"
        text = render(sections)
        if not args.check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
        elif not path.is_file() or path.read_text(encoding="utf-8") != text:
            print(f"stale or missing: {path.relative_to(SUITE).as_posix()}")
            stale = 1
    if args.check and not stale:
        print("Every required excerpt matches its source.")
    return stale


if __name__ == "__main__":
    sys.exit(main())
