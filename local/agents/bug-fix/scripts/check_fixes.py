"""Check that fixes.md accounts for every finding in a hunt run."""

import re
import sys
from pathlib import Path


STATUSES = ("todo", "fixed", "stale", "blocked", "decision", "deferred", "closed")
HEADING  = re.compile(r"^#{2,3} ([a-z_][\w.]*-E?\d+):", re.MULTILINE)


def main(argv: list[str]) -> int:
    """Print each problem and return 0 if clean, 1 if not, 2 on bad input."""
    if len(argv) != 1:
        print("usage: check_fixes.py <run-dir>")
        return 2
    run     = Path(argv[0])
    tracker = run / "fixes.md"
    reports = sorted((run / "modules").glob("*.md"))
    if not tracker.is_file() or not reports:
        print(f"{run}: needs fixes.md and modules/*.md")
        return 2

    found: set[str] = set()
    for report in reports:
        found |= set(HEADING.findall(report.read_text(encoding="utf-8")))
    if not found:
        print(f"{run}: no finding headings found in modules/*.md")
        return 2

    problems: list[str] = []
    seen:     set[str]  = set()
    for number, line in enumerate(tracker.read_text(encoding="utf-8").splitlines(), 1):
        cells = [cell.strip(" `") for cell in line.strip().strip("|").split("|")]
        if len(cells) != 6 or cells[0] not in found:
            continue
        ident, _, _, status, commit, note = cells
        where = f"{tracker}:{number}: {ident}"
        if ident in seen:
            problems.append(f"{where} is listed twice")
        seen.add(ident)
        if status not in STATUSES:
            problems.append(f"{where} has unknown status '{status}'")
        if status == "fixed" and not commit:
            problems.append(f"{where} is fixed with no commit")
        if status in ("stale", "blocked", "deferred", "closed") and not note:
            problems.append(f"{where} is {status} with no reason")
    problems += [f"{tracker}: {ident} has no row" for ident in sorted(found - seen)]

    print("\n".join(problems) if problems else f"ok: {len(seen)} findings")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))