"""Read archived seven- and eight-column findings tables."""

from pathlib import Path

from constants import FINDING_COLUMNS, LINK, QUESTION_COLUMNS
from document import read, section, table
from entry import Entry
from finding import parse_findings


def load(lines: list[str]) -> list[Entry]:
    """Return every tracked finding, without its files."""
    entries: list[Entry] = []
    start, end = section(lines, "Findings")
    header  = next((s for s in lines[start:end] if s.startswith("|")), "")
    columns = FINDING_COLUMNS if "After" in header else FINDING_COLUMNS[:-1]
    for ident, *rest in table(lines, "Findings", columns):
        if columns != FINDING_COLUMNS:
            rest.insert(4, "none")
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
