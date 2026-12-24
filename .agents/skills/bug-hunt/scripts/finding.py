"""The report format: how a finding is written in a module report."""

import re
from collections.abc import Iterator
from dataclasses import dataclass

FIELDS = (
    "Severity",
    "Type",
    "Where",
    "Files",
    "Depends",
    "Status",
    "Question",
    "Note",
)
PARTS = (
    "Problem",
    "Evidence",
    "Cause",
    "Context",
    "Fix",
    "Test",
    "Verified",
)

HEADING = re.compile(r"^## ([A-Za-z_][\w.]*-\d{2,}): (.+)$")
FIELD   = re.compile(r"^- ([A-Z][a-z]+):\s*(.*)$")
FENCE   = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
TICKED  = re.compile(r"`([^`]+)`")


@dataclass
class Finding:
    """One finding in a module report, with the lines it covers."""

    ident:  str
    title:  str
    start:  int
    end:    int
    fields: dict[str, str]
    parts:  dict[str, str]

    @property
    def files(self) -> list[str]:
        """Return the files the fix is expected to change."""
        return paths_in(self.fields.get("Files", ""))

    @property
    def status(self) -> str:
        """Return the status word."""
        return self.fields.get("Status", "")


def is_none(value: str) -> bool:
    """Return whether a field is empty or says none."""
    return value.strip().lower() in ("", "none")


def paths_in(cell: str) -> list[str]:
    """Return the backticked paths in a cell, in one spelling."""
    paths = (path.replace("\\", "/").rstrip("/") for path in TICKED.findall(cell))
    return [path.removeprefix("./") for path in paths]


def prose_lines(lines: list[str]) -> Iterator[tuple[int, str]]:
    """Yield (index, line) for each line outside a code fence."""
    fence = ""
    for index, line in enumerate(lines):
        match = FENCE.match(line)
        if fence:
            closes = match and match[1].startswith(fence) and not match[2].strip()
            fence  = "" if closes else fence
        elif match:
            fence = match[1]
        else:
            yield index, line


def section(lines: list[str], title: str) -> tuple[int, int]:
    """Return the start and end of a level-two section, or (-1, -1)."""
    starts = [i for i, line in prose_lines(lines) if line.startswith("## ")]
    for start, end in zip(starts, [*starts[1:], len(lines)], strict=True):
        if lines[start].strip() == f"## {title}":
            return start, end
    return -1, -1


def parse_findings(lines: list[str]) -> list[Finding]:
    """Return every finding in a document, in order."""
    prose  = list(prose_lines(lines))
    starts = [i for i, line in prose if line.startswith("## ")]
    found: list[Finding] = []
    for start, end in zip(starts, [*starts[1:], len(lines)], strict=True):
        match = HEADING.match(lines[start])
        if not match:
            continue
        inside = [(i, line) for i, line in prose if start < i < end]
        heads  = [
            (i, line[4:].strip()) for i, line in inside if line.startswith("### ")
        ]
        top    = heads[0][0] if heads else end
        fields: dict[str, str] = {}
        for i, line in inside:
            if i < top and (field := FIELD.match(line)):
                fields[field[1]] = field[2].strip()
        stops = [i for i, _ in heads[1:]] + [end]
        parts = {
            name: "\n".join(lines[i + 1 : stop]).strip()
            for (i, name), stop in zip(heads, stops, strict=True)
        }
        finding = Finding(
            match[1],
            match[2],
            start,
            end,
            fields,
            parts,
        )
        found.append(finding)
    return found
