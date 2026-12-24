"""The tracker: the rows of findings.md, which hold every finding's state."""

from pathlib import Path

from constants import FINDING_COLUMNS, LINK, QUESTION_COLUMNS
from document import is_none, read, table, with_header, with_table
from entry import Entry
from finding import parse_findings


def load(lines: list[str]) -> list[Entry]:
    """Return every tracked finding, without its files."""
    entries: list[Entry] = []
    for ident, *rest in table(lines, "Findings", FINDING_COLUMNS):
        link = LINK.match(ident)
        if not link:
            raise ValueError(f"findings.md: ID is not a link: {ident}")
        entries.append(Entry(link[1], link[2], *rest))
    by_id = {entry.ident: entry for entry in entries}
    for ident, question, answer in table(lines, "Questions", QUESTION_COLUMNS):
        if ident not in by_id:
            raise ValueError(f"findings.md: question for unknown {ident}")
        by_id[ident].question = question
        by_id[ident].answer   = answer
    return entries


def tracked(path: Path) -> list[Entry]:
    """Return the tracker's entries, each with the files its report lists."""
    entries = load(read(path))
    files: dict[str, list[str]] = {}
    for report in {entry.report for entry in entries}:
        for finding in parse_findings(read(path.parent / report)):
            files[finding.ident] = finding.files
    for entry in entries:
        entry.files = files.get(entry.ident, [])
    return entries


def pick(entries: list[Entry], idents: list[str]) -> list[Entry]:
    """Return the named findings, refusing an unknown ID."""
    by_id = {entry.ident: entry for entry in entries}
    if unknown := [ident for ident in idents if ident not in by_id]:
        raise ValueError(f"unknown ID: {", ".join(unknown)}")
    return [by_id[ident] for ident in idents]


def count(entries: list[Entry]) -> str:
    """Return the findings counted by status, such as `2 findings: 2 open`."""
    states = ["waiting" if entry.is_waiting else entry.status for entry in entries]
    parts  = [f"{states.count(state)} {state}" for state in dict.fromkeys(states)]
    return f"{len(entries)} findings: {", ".join(parts)}" if entries else "none"


def store(lines: list[str], entries: list[Entry]) -> list[str]:
    """Return the document with its tables and count rebuilt."""
    ranked = sorted(entries, key=lambda entry: entry.rank)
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
                entry.after,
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
    return with_header(lines, "Count", count(ranked))
