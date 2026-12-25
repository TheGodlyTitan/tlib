"""Read, validate and render project issue reports."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
import json
import re

from helpers import PARTS, SEVERITIES, STATUSES, TYPES, prose_lines


LISTS = ("files", "depends", "after", "known_as", "commits")
WORDS = ("id", "severity", "type", "status")
FIELDS   = (
    "id", "title", "type", "severity", "status", "where", "symbol", "files",
    "depends", "after", "known_as", "question", "answer", "note",
    "commits", "duplicate_of",
)


def safe_path(name: str) -> bool:
    """Check a portable project-relative path."""
    return (
        not PureWindowsPath(name).anchor
        and not re.search(r'[\\:*?"<>|\x00-\x1f]', name)
        and all(part not in ("", ".", "..") for part in name.split("/"))
    )


def scalar(value: str) -> str:
    """Decode one single-line value."""
    text = json.loads(value) if value.startswith('"') else value
    if not isinstance(text, str) or any(c in text for c in "\r\n"):
        raise ValueError("expected a single line")
    return text


@dataclass
class Report:
    """Keep metadata separate from the original Markdown evidence."""

    fields: dict[str, str]
    lists:  dict[str, list[str]]
    parts:  dict[str, str]

    @property
    def ident(self) -> str:
        """Return the permanent issue ID."""
        return self.fields["id"]

    @property
    def number(self) -> int:
        """Return the ID's number, which sorts past four digits."""
        return int(self.ident.partition("-")[2])

    @property
    def is_pruned(self) -> bool:
        """Return whether only the row in closed.md is left."""
        return not self.parts

    def check(self, name: str) -> None:
        """Check a report before publication."""
        data   = self.fields
        status = data["status"]
        number = self.ident.partition("-")[2]
        if name != self.ident or not re.fullmatch("[0-9]+", number) or not int(number):
            raise ValueError(f"{name}: invalid id {self.ident}")
        if self.ident != f"{data["type"].upper()}-{int(number):04d}":
            raise ValueError(f"{name}: type and id disagree")
        options = {"type": TYPES, "severity": SEVERITIES, "status": STATUSES}
        for key, choices in options.items():
            if data[key] not in choices:
                raise ValueError(f"{name}: invalid {key}")
        if not data["title"].strip():
            raise ValueError(f"{name}: empty title")
        for key in PARTS:
            if key == "Verified" and status == "unverified":
                continue
            if not self.parts[key].strip():
                raise ValueError(f"{name}: missing {key}")
        location = data["where"].partition(":")
        valid    = re.fullmatch(r"[1-9]\d*(-[1-9]\d*)?", location[2])
        if not safe_path(location[0]) or not valid:
            raise ValueError(f"{name}: invalid where")
        if not self.lists["files"] or not all(map(safe_path, self.lists["files"])):
            raise ValueError(f"{name}: invalid files")
        if data["question"] and "Recommended:" not in data["question"]:
            raise ValueError(f"{name}: question needs Recommended:")
        if data["answer"] and not data["question"]:
            raise ValueError(f"{name}: answer without question")
        if status == "fixed" and data["question"] and not data["answer"]:
            raise ValueError(f"{name}: missing answer")
        if (status == "fixed") != bool(self.lists["commits"]):
            raise ValueError(f"{name}: only fixed issues require commits")
        if (status == "duplicate") != bool(data["duplicate_of"]):
            raise ValueError(f"{name}: invalid duplicate_of")
        explained = ("blocked", "deferred", "stale", "rejected")
        if status in explained and not data["note"].strip():
            raise ValueError(f"{name}: missing note")

    def render(self) -> str:
        """Serialize the report with stable field and section order."""
        lines = ["---"]
        for key in FIELDS:
            if key in LISTS:
                items = self.lists[key]
                lines.append(f"{key}:" if items else f"{key}: []")
                for item in items:
                    lines.append("  - " + json.dumps(item, ensure_ascii=False))
            else:
                value = self.fields[key]
                text  = value if key in WORDS else json.dumps(value, ensure_ascii=False)
                lines.append(f"{key}: {text}")
        lines.append("---")
        for name in PARTS:
            lines.extend(["", f"## {name}", "", self.parts[name]])
        return "\n".join(lines).rstrip() + "\n"


def parse(text: str) -> Report:
    """Parse flat frontmatter and fenced Markdown."""
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        raise ValueError("missing frontmatter")
    end = lines.index("---", 1)
    data: dict[str, str] = {}
    lists: dict[str, list[str]] = {}
    keys: list[str] = []
    for line in lines[1:end]:
        if line.startswith("  - ") and keys and keys[-1] in lists:
            lists[keys[-1]].append(scalar(line[4:]))
            continue
        key, mark, value = line.partition(":")
        if not mark or key in keys or key not in FIELDS:
            raise ValueError(f"invalid field {key}")
        keys.append(key)
        value = value.strip()
        if key in LISTS:
            if value not in ("", "[]"):
                raise ValueError(f"invalid list {key}")
            lists[key] = []
        else:
            data[key] = scalar(value)
    if tuple(keys) != FIELDS:
        raise ValueError(f"expected field order {FIELDS}")
    body  = lines[end + 1:]
    heads = [(i, line[3:]) for i, line in prose_lines(body) if line.startswith("## ")]
    if tuple(name for _, name in heads) != PARTS:
        raise ValueError(f"expected headings {PARTS}")
    stops = [i for i, _ in heads[1:]] + [len(body)]
    parts = {
        name: "\n".join(body[i + 1:stop]).strip()
        for (i, name), stop in zip(heads, stops, strict=True)
    }
    return Report(data, lists, parts)


def load(path: Path) -> Report:
    """Read a named report with a file-specific diagnostic."""
    try:
        report = parse(path.read_text(encoding="utf-8"))
        report.check(path.stem)
        return report
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error
