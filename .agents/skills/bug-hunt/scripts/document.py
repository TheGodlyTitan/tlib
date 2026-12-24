"""Markdown files: reading, writing, sections, bullets, fields and tables."""

import os
from collections.abc import Iterator
from pathlib import Path

from constants import CELL, COMMAS, FENCE, TICKED


def read(path: Path) -> list[str]:
    """Return the lines of a text file."""
    return path.read_text(encoding="utf-8").splitlines()


def write(path: Path, lines: list[str]) -> None:
    """Replace a file in one step, so a stopped run leaves no half file."""
    temporary = path.with_suffix(".tmp")
    temporary.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    os.replace(temporary, path)


def is_none(value: str) -> bool:
    """Return whether a field is empty or says none."""
    return value.strip().lower() in ("", "none")


def words_in(value: str) -> list[str]:
    """Return the words of a list written with commas or spaces."""
    return [] if is_none(value) else [w for w in COMMAS.split(value) if w]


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


def section_spans(lines: list[str]) -> list[tuple[int, int]]:
    """Return the start and end of every level-two section."""
    starts = [i for i, line in prose_lines(lines) if line.startswith("## ")]
    return list(zip(starts, [*starts[1:], len(lines)], strict=True))


def section(lines: list[str], title: str) -> tuple[int, int]:
    """Return the start and end of a level-two section, or (-1, -1)."""
    for start, end in section_spans(lines):
        if lines[start].strip() == f"## {title}":
            return start, end
    return -1, -1


def required_section(lines: list[str], title: str) -> tuple[int, int]:
    """Return the start and end of a section findings.md must have."""
    start, end = section(lines, title)
    if start < 0:
        raise ValueError(f"findings.md has no '## {title}' section")
    return start, end


def header(lines: list[str], name: str) -> str:
    """Return a `- Name: value` line from the top of findings.md."""
    prefix = f"- {name}: "
    values = [line[len(prefix) :] for line in lines[:12] if line.startswith(prefix)]
    if not values:
        raise ValueError(f"findings.md has no '- {name}:' line")
    return values[0].strip().strip("`")


def with_header(lines: list[str], name: str, value: str) -> list[str]:
    """Return the document with one `- Name: value` line replaced."""
    header(lines, name)
    prefix = f"- {name}: "
    place  = next(i for i, line in enumerate(lines) if line.startswith(prefix))
    return [*lines[:place], prefix + value, *lines[place + 1 :]]


def append(lines: list[str], title: str, fresh: list[str]) -> None:
    """Add bullets at the end of a section, skipping those already there."""
    fresh  = [line for line in fresh if line not in lines]
    _, end = required_section(lines, title)
    while not lines[end - 1].strip():
        end -= 1
    # The first bullet needs a blank line after the paragraph.
    if fresh and not lines[end - 1].startswith(("- ", "  ")):
        fresh.insert(0, "")
    lines[end:end] = fresh


def table(
    lines:   list[str],
    title:   str,
    columns: tuple[str, ...],
) -> list[list[str]]:
    """Return the rows of a section's table, refusing a damaged one."""
    start, end = required_section(lines, title)
    rows: list[list[str]] = []
    for number, line in enumerate(lines[start:end], start + 1):
        if line.startswith("|"):
            cells = CELL.split(line.strip())[1:-1]
            if len(cells) != len(columns):
                raise ValueError(
                    f"findings.md:{number}: needs {len(columns)} columns",
                )
            rows.append([cell.strip().replace("\\|", "|") for cell in cells])
    return rows[2:]


def with_table(lines: list[str], title: str, rows: list[list[str]]) -> list[str]:
    """Return the document with the rows of one table replaced."""
    start, end = section(lines, title)
    old = [i for i in range(start, end) if lines[i].startswith("|")]
    text = [
        "| " + " | ".join(cell.replace("|", "\\|") for cell in row) + " |"
        for row in rows
    ]
    return [*lines[: old[0] + 2], *text, *lines[old[-1] + 1 :]]
