#!/usr/bin/env python3
"""Check a skill package's front matter and the resources it points to.

Usage: python check_package.py PACKAGE [--suite]

Prints JSON with ``findings``, each with a path, line, severity and message.
Exits 0 when there are no errors (warnings alone pass), 1 on an error, and 2
when the package or PyYAML is unavailable. Never runs packaged content.
"""
from __future__ import annotations
from typing import Any, NoReturn
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import unquote
import argparse
import json
import re
import sys

try:
    import yaml
except ImportError:
    yaml = None


NAME       = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SUITE_NAME = re.compile(r"better-[a-z]+")
SPAN       = re.compile(r"(`+)(.+?)\1")
LINK       = re.compile(r"\]\(\s*<?([^)\s>]+)>?[^)]*\)|^\s*\[[^\]]+\]:\s*<?([^\s>]+)")
INLINE     = re.compile(
    r"(?:(?<=<skill-dir>/)|(?<![\w./>-]))(?:\./)?"
    r"((?:scripts|references|assets)/[^\s\"',;:)]+)",
)
REMOTE      = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]+:|//")
PLACEHOLDER = re.compile(r"[<>*{}$]|\.\.\.")
IMPORT      = re.compile(r"^\s*(?:from|import)\s+(\w+)", re.M)
IGNORED     = {"__pycache__", ".pytest_cache", ".ruff_cache"}
NAME_LIMIT  = 64
"""Characters allowed in a skill name."""
TEXT_LIMIT  = 1024
"""Characters allowed in a skill description."""


class JsonParser(argparse.ArgumentParser):
    """Report a usage error in the same JSON shape as every other exit."""

    def error(self, message: str) -> NoReturn:
        sys.exit(fail(message))


def fail(message: str) -> int:
    """Report that the check could not run."""
    finding = {"path": "", "line": None, "severity": "error", "message": message}
    print(json.dumps({"findings": [finding]}, indent=2))
    return 2


class Package:
    """Collect findings from one skill directory."""

    def __init__(self, root: Path, suite: bool) -> None:
        self.root  = root.resolve()
        self.suite = suite
        self.seen:     set[Path] = set()
        self.findings: list[dict[str, Any]] = []

    def add(
        self,
        path:     Path,
        line:     int | None,
        message:  str,
        severity: str = "error",
    ) -> None:
        """Record one finding."""
        self.findings.append({
            "path":     path.relative_to(self.root).as_posix(),
            "line":     line,
            "severity": severity,
            "message":  message,
        })

    def read(self, path: Path) -> str | None:
        """Return a file's text, or `None` after reporting it."""
        try:
            return path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as error:
            self.add(path, None, f"cannot be read as UTF-8: {error}")
            return None

    def check(self) -> list[dict[str, Any]]:
        """Return every finding for the package."""
        entry = self.root / "SKILL.md"
        if not entry.is_file():
            self.add(entry, None, "is missing")
            return self.findings
        self.check_matter(entry)
        self.visit(entry)
        self.check_files()
        return self.findings

    def check_matter(self, entry: Path) -> None:
        """Check the name and description in the front matter."""
        text = self.read(entry)
        if text is None:
            return
        match = re.match(r"---[ \t]*\n(.*?)^---[ \t]*$", text, re.M | re.S)
        if match is None:
            self.add(entry, 1, "has no closed front matter")
            return
        try:
            matter = yaml.safe_load(match.group(1))
        except yaml.YAMLError as error:
            self.add(entry, 1, f"front matter is not valid YAML: {error}")
            return
        if not isinstance(matter, dict):
            self.add(entry, 1, "front matter must be a mapping")
            return
        name  = matter.get("name")
        about = matter.get("description")
        if not isinstance(name, str) or not name.strip():
            self.add(entry, 1, "name must be a nonempty string")
        else:
            if name != self.root.name:
                self.add(entry, 1, f"name {name!r} does not match the directory")
            if not NAME.fullmatch(name) or len(name) > NAME_LIMIT:
                self.add(entry, 1, "name must be short lowercase words and hyphens")
            if self.suite and not SUITE_NAME.fullmatch(name):
                self.add(entry, 1, "a suite name must be better-<word>")
        if not isinstance(about, str) or not about.strip():
            self.add(entry, 1, "description must be a nonempty string")
        elif len(about) > TEXT_LIMIT:
            self.add(entry, 1, f"description is over {TEXT_LIMIT} characters")

    def visit(self, path: Path) -> None:
        """Follow the local references out of one reachable file."""
        if path in self.seen:
            return
        self.seen.add(path)
        if path.is_dir():
            for child in path.iterdir():
                if child.name not in IGNORED:
                    self.visit(child)
        elif path.suffix.lower() == ".md":
            text = self.read(path)
            for line, target, base in find_references(text or ""):
                found = self.resolve(path, line, target, base)
                if found is not None:
                    self.visit(found)
        elif path.suffix.lower() == ".py":
            for module in IMPORT.findall(self.read(path) or ""):
                sibling = path.with_name(f"{module}.py")
                if sibling.is_file():
                    self.visit(sibling)

    def resolve(
        self,
        source:    Path,
        line:      int,
        target:    str,
        from_root: bool,
    ) -> Path | None:
        """Return the packaged path a reference names, or report why not."""
        base  = self.root if from_root else source.parent
        named = base / target
        found = named.resolve()
        if not found.is_relative_to(self.root):
            self.add(source, line, f"{target} leaves the package")
        elif not found.exists():
            self.add(source, line, f"{target} does not exist")
        else:
            if not matches_case(self.root, base, target):
                self.add(source, line, f"{target} differs in case from the file")
            return found
        return None

    def check_files(self) -> None:
        """Check symlink targets and warn on unreachable runtime files."""
        for path in sorted(self.root.rglob("*")):
            local = path.relative_to(self.root)
            if IGNORED.intersection(local.parts):
                continue
            if not path.resolve().is_relative_to(self.root):
                self.add(path, None, "is a link that leaves the package")
                continue
            exempt = (
                local.parts[0] == "assets"
                or path.name.startswith("test_")
                or path.stem.upper() == "LICENSE"
            )
            if path.is_file() and not exempt and path.resolve() not in self.seen:
                self.add(path, None, "is not reachable from SKILL.md", "warning")


def matches_case(root: Path, base: Path, target: str) -> bool:
    """Return whether a target spells each directory entry exactly."""
    current = base
    for part in Path(target).parts:
        if part == "..":
            current = current.parent
            continue
        if current.is_relative_to(root) and part not in {
            entry.name for entry in current.iterdir()
        }:
            return False
        current = current / part
    return True


def find_references(text: str) -> Iterator[tuple[int, str, bool]]:
    """Find the local paths that Markdown text names outside its examples.

    Yields
    ------
    `tuple[int, str, bool]`
        The line number, the path, and whether it is relative to the package
        root instead of to the file.
    """
    fence = ""
    for number, line in enumerate(text.splitlines(), 1):
        mark = re.match(r"\s*(`{3,}|~{3,})", line)
        if fence:
            if mark and mark[1].startswith(fence) and not line.strip(" \t`~"):
                fence = ""
            continue
        if mark:
            fence = mark[1]
            continue
        for span in SPAN.finditer(line):
            for match in INLINE.finditer(span[2]):
                target = match[1].split("#")[0].rstrip(".")
                if not PLACEHOLDER.search(match[1]):
                    yield number, target, True
        for match in LINK.finditer(SPAN.sub("", line)):
            target = unquote((match[1] or match[2]).split("#")[0])
            if target and not REMOTE.match(target) and not PLACEHOLDER.search(target):
                yield number, target, False


def main(argv: list[str] | None = None) -> int:
    parser = JsonParser(description="Check a skill package.")
    parser.add_argument("package", type=Path)
    parser.add_argument("--suite", action="store_true")
    args = parser.parse_args(argv)
    if yaml is None:
        return fail("PyYAML is not installed, so inspect the package by hand")
    if not args.package.is_dir():
        return fail(f"no package directory at {args.package}")
    try:
        findings = Package(args.package, args.suite).check()
    except OSError as error:
        return fail(f"cannot inspect the package: {error}")
    print(json.dumps({"findings": findings}, indent=2))
    return int(any(finding["severity"] == "error" for finding in findings))


if __name__ == "__main__":
    sys.exit(main())
