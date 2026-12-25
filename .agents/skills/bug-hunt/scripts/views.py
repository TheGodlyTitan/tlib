"""Build the open and closed lists, and read pruned issues back."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from helpers import ACTIVE, SEVERITIES, STATUSES, TYPES, read, table
from report import FIELDS, LISTS, Report


OPEN    = "open.md"
CLOSED  = "closed.md"
COLUMNS = ("ID", "Finding", "Status", "Outcome", "Known as")


def row(cells: list[str]) -> str:
    """Render one table row."""
    escaped = [cell.replace("|", r"\|").strip() for cell in cells]
    return "| " + " | ".join(escaped) + " |"


def link(item: Report) -> str:
    """Link an issue to its report, or name it once the report is gone."""
    ident = item.ident
    return ident if item.is_pruned else f"[{ident}](reports/{ident}.md)"


def summary(items: list[Report], statuses: tuple[str, ...]) -> list[str]:
    """Count the issues under each status."""
    totals = Counter(item.fields["status"] for item in items)
    lines  = ["| Status | Count |", "|---|---:|"]
    lines.extend(f"| {key} | {totals[key]} |" for key in statuses)
    return [*lines, f"| Total | {len(items)} |", ""]


def open_view(reports: list[Report]) -> str:
    """List the issues that still need action, worst first."""
    items = [item for item in reports if item.fields["status"] in ACTIVE]
    items.sort(key=lambda item: (
        SEVERITIES.index(item.fields["severity"]), item.fields["type"], item.number,
    ))
    lines = ["# Open issues", "", "Generated from reports. Closed issues: "
             f"[{CLOSED}]({CLOSED}).", "", *summary(items, ACTIVE),
             "| Type | Serious | High | Medium | Low | Total |",
             "|---|---:|---:|---:|---:|---:|"]
    for kind in TYPES:
        group  = [item.fields for item in items if item.fields["type"] == kind]
        counts = Counter(fields["severity"] for fields in group)
        values = " | ".join(str(counts[key]) for key in SEVERITIES)
        lines.append(f"| {kind} | {values} | {len(group)} |")
    for status in ACTIVE:
        lines.extend(["", "## " + status.title(), "",
                      "| ID | Finding | Type | Severity | Note |",
                      "|---|---|---|---|---|"])
        for item in items:
            data = item.fields
            if data["status"] == status:
                note = data["note"].split("STATE:")[0][:100]
                lines.append(row([link(item), data["title"], data["type"],
                                  data["severity"], note]))
    return "\n".join(lines) + "\n"


def closed_view(reports: list[Report]) -> str:
    """List closed issues, the only live record of a pruned one."""
    items = [item for item in reports if item.fields["status"] not in ACTIVE]
    items.sort(key=lambda item: (item.fields["type"], item.number))
    lines = ["# Closed issues", "", "Written by issues.py. An ID without a link "
             "has no report left: this row is its record,",
             "and `issues.py PROJECT show ID` says how to restore the report.", "",
             *summary(items, STATUSES[len(ACTIVE):]), "## Closed", "",
             "| " + " | ".join(COLUMNS) + " |", "|---|---|---|---|---|"]
    for item in items:
        data    = item.fields
        commits = " ".join(item.lists["commits"])
        outcome = commits or data["duplicate_of"] or data["note"]
        aliases = ", ".join(item.lists["known_as"])
        lines.append(row([link(item), data["title"], data["status"], outcome, aliases]))
    return "\n".join(lines) + "\n"


def read_pruned(root: Path) -> dict[str, Report]:
    """Read the closed issues whose reports were pruned."""
    path = root / CLOSED
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if not text.strip():
        # An empty list here would free every pruned ID for reuse.
        if (root / OPEN).exists():
            raise ValueError(f"{path}: missing, restore it from git")
        return {}
    records: dict[str, Report] = {}
    try:
        rows = table(read(path), "Closed", COLUMNS)
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error
    for ident, title, status, outcome, aliases in rows:
        if ident.startswith("["):
            name = ident[1:].partition("]")[0]
            if not (root / "reports" / f"{name}.md").exists():
                raise ValueError(f"{name}: report missing but never pruned, "
                                 "restore it from git")
            continue
        kind = ident.partition("-")[0].lower()
        if kind not in TYPES or status in ACTIVE or status not in STATUSES:
            raise ValueError(f"{path}: invalid row {ident}")
        if ident in records:
            raise ValueError(f"{path}: repeated row {ident}")
        fields: dict[str, str] = {key: "" for key in FIELDS if key not in LISTS}
        lists: dict[str, list[str]] = {key: [] for key in LISTS}
        fields.update(id=ident, type=kind, title=title, status=status)
        lists["known_as"] = aliases.split(", ") if aliases else []
        if status == "fixed":
            lists["commits"] = outcome.split()
        else:
            fields["duplicate_of" if status == "duplicate" else "note"] = outcome
        records[ident] = Report(fields, lists, {})
    return records
