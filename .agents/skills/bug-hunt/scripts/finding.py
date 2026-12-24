"""The report format: how a finding is written in a module report."""

from dataclasses import dataclass

from constants import FIELD, HEADING
from document import is_none, paths_in, prose_lines, section_spans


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
    def verdict(self) -> str:
        """Return the verifier's verdict, or an empty string before it."""
        value = self.fields.get("Verdict", "")
        return "" if is_none(value) else value


def parse_finding(lines: list[str], start: int, end: int) -> Finding | None:
    """Return the finding in one section, or `None` if it holds none."""
    match = HEADING.match(lines[start])
    if not match:
        return None
    body  = lines[start + 1 : end]
    prose = list(prose_lines(body))
    heads = [(i, line[4:].strip()) for i, line in prose if line.startswith("### ")]
    top   = heads[0][0] if heads else len(body)
    fields = {
        field[1]: field[2].strip()
        for i, line in prose
        if i < top and (field := FIELD.match(line))
    }
    stops = [i for i, _ in heads[1:]] + [len(body)]
    parts = {
        name: "\n".join(body[i + 1 : stop]).strip()
        for (i, name), stop in zip(heads, stops, strict=True)
    }
    return Finding(match[1], match[2], start, end, fields, parts)


def parse_findings(lines: list[str]) -> list[Finding]:
    """Return every finding in a document, in order."""
    parsed = (parse_finding(lines, *span) for span in section_spans(lines))
    return [finding for finding in parsed if finding]
