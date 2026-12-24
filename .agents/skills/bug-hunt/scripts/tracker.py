"""The tracker: the rows of findings.md, which hold every finding's state."""

import re
from dataclasses import dataclass, field

from finding import is_none, section

COLUMNS   = ("ID", "Finding", "Severity", "Status", "Depends", "Commit", "Note")
QUESTIONS = ("ID", "Question", "Answer")
CLOSED    = ("rejected", "duplicate")
LEVELS    = ("high", "medium", "low")

LINK = re.compile(r"^\[([^\]]+)\]\(([^)]+)\)$")


@dataclass
class Entry:
    """One finding's row, its question, and the files its report lists."""

    ident:    str
    report:   str
    title:    str
    severity: str
    status:   str
    depends:  str = "none"
    commit:   str = "none"
    note:     str = "none"
    question: str = "none"
    answer:   str = "none"
    files:    list[str] = field(default_factory=list)

    @property
    def needs(self) -> list[str]:
        """Return the IDs that must be fixed first."""
        return [] if is_none(self.depends) else re.split(r"[,\s]+", self.depends)

    @property
    def is_waiting(self) -> bool:
        """Return whether the fix needs an answer the owner has not given."""
        asked = not is_none(self.question)
        return self.status == "open" and asked and is_none(self.answer)

    @property
    def rank(self) -> tuple[bool, int, str]:
        """Return the sort key: closed last, worst first, then ID."""
        known = self.severity in LEVELS
        place = LEVELS.index(self.severity) if known else len(LEVELS)
        return self.status in CLOSED, place, self.ident


def table(lines: list[str], title: str, width: int) -> list[list[str]]:
    """Return the rows of a section's table, refusing a damaged one."""
    start, end = section(lines, title)
    if start < 0:
        raise ValueError(f"findings.md has no '## {title}' section")
    rows: list[list[str]] = []
    for number, line in enumerate(lines[start:end], start + 1):
        if line.startswith("|"):
            cells = re.split(r"(?<!\\)\|", line.strip())[1:-1]
            if len(cells) != width:
                raise ValueError(f"findings.md:{number}: needs {width} columns")
            rows.append([cell.strip().replace("\\|", "|") for cell in cells])
    return rows[2:]


def with_table(lines: list[str], title: str, rows: list[list[str]]) -> list[str]:
    """Return the document with the rows of one table replaced."""
    start, end = section(lines, title)
    old  = [i for i in range(start, end) if lines[i].startswith("|")]
    text = [
        "| " + " | ".join(cell.replace("|", "\\|") for cell in row) + " |"
        for row in rows
    ]
    return [*lines[: old[0] + 2], *text, *lines[old[-1] + 1 :]]


def load(lines: list[str]) -> list[Entry]:
    """Return every tracked finding, without its files."""
    entries: list[Entry] = []
    for ident, *rest in table(lines, "Findings", len(COLUMNS)):
        link = LINK.match(ident)
        if not link:
            raise ValueError(f"findings.md: ID is not a link: {ident}")
        entries.append(Entry(link[1], link[2], *rest))
    by_id = {entry.ident: entry for entry in entries}
    for ident, question, answer in table(lines, "Questions", len(QUESTIONS)):
        if ident not in by_id:
            raise ValueError(f"findings.md: question for unknown {ident}")
        by_id[ident].question = question
        by_id[ident].answer   = answer
    return entries


def store(lines: list[str], entries: list[Entry]) -> list[str]:
    """Return the document with its tables and count rebuilt."""
    ranked = sorted(entries, key=lambda entry: entry.rank)
    states = ["waiting" if entry.is_waiting else entry.status for entry in ranked]
    count  = ", ".join(f"{states.count(s)} {s}" for s in dict.fromkeys(states))
    asked  = [entry for entry in ranked if not is_none(entry.question)]
    lines  = with_table(
        lines,
        "Findings",
        [
            [
                f"[{entry.ident}]({entry.report})",
                entry.title,
                entry.severity,
                entry.status,
                entry.depends,
                entry.commit,
                entry.note,
            ]
            for entry in ranked
        ],
    )
    lines = with_table(
        lines,
        "Questions",
        [[entry.ident, entry.question, entry.answer] for entry in asked],
    )
    total = f"- Count: {len(ranked)} findings: {count}" if ranked else "- Count: none"
    return [total if line.startswith("- Count: ") else line for line in lines]
