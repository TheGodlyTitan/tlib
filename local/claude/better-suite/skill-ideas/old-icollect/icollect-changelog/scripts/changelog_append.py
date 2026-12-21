"""Append one entry to the iCollect changelog.

Writes a single line in the entry format SKILL.md defines:

    [<YYYY-MM-DD HH:MM:SS>] `<Module>` - <Action> `<Target>` <Description>

Backticks around MODULE and TARGET are added here, so pass bare names.
DESCRIPTION is optional; omit it for a version bump, where the version
is the target.

Usage:
    python changelog_append.py MODULE ACTION TARGET [DESCRIPTION]
    python changelog_append.py --dry-run MODULE ACTION TARGET [DESC]
    python changelog_append.py --date '2026-10-04 14:20:00' ...
    python changelog_append.py --file docs/CHANGELOG.md ...
    python changelog_append.py --self-check

Single-quote DESCRIPTION. Backticked identifiers inside double quotes
are command substitution in bash.

The file is resolved from --file, then ICOLLECT_CHANGELOG_FILE (the
environment, or a .env in the working directory), then CHANGELOG.md.

Exit codes:
    0  appended, or printed under --dry-run, or self-check passed
    1  refused, the identical entry is already the last line
    2  usage error, unknown action, unparseable date, or write failure
"""

import argparse
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ACTIONS = (
    "Created", "Deleted", "Updated", "Fixed",
    "Renamed", "Moved",   "Added",   "Removed",
)

DEFAULT_FILE = "CHANGELOG.md"
STAMP_FORMAT = "%Y-%m-%d %H:%M:%S"


def resolve_file(explicit: str | None) -> Path:
    """Return the changelog path from --file, the environment, or the default."""
    if explicit:
        return Path(explicit)
    try:
        from dotenv import load_dotenv
    except ImportError:
        pass
    else:
        load_dotenv()
    return Path(os.getenv("ICOLLECT_CHANGELOG_FILE", DEFAULT_FILE))


def build_entry(
    module:      str,
    action:      str,
    target:      str,
    description: str,
    stamp:       datetime,
) -> str:
    """Return the formatted entry line, with no trailing newline."""
    head = f"[{stamp.strftime(STAMP_FORMAT)}] `{module}` - {action} `{target}`"
    return f"{head} {description}" if description else head


def body_of(line: str) -> str:
    """Return an entry line without its timestamp prefix."""
    return line.split("] ", 1)[-1] if line.startswith("[") else line


def last_entry(path: Path) -> str | None:
    """Return the last non-blank line of path, or None when there is none."""
    if not path.exists():
        return None
    lines = [
        line for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return lines[-1] if lines else None


def append(path: Path, entry: str) -> None:
    """Append entry to path, repairing a missing final newline first."""
    prefix = ""
    if path.exists() and path.stat().st_size:
        if not path.read_text(encoding="utf-8").endswith("\n"):
            prefix = "\n"
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(f"{prefix}{entry}\n")


def self_check() -> int:
    """Assert the entry format, the duplicate guard and the newline repair."""
    stamp = datetime(2026, 10, 5, 5, 30, 0)
    entry = build_entry(
        "icollect.lib.enums.scope", "Updated", "ContentScope",
        "Added `is_expand`", stamp,
    )
    assert entry == (
        "[2026-10-05 05:30:00] `icollect.lib.enums.scope` - "
        "Updated `ContentScope` Added `is_expand`"
    ), entry

    bump = build_entry("icollect.cache", "Updated", "v3.0", "", stamp)
    assert bump == "[2026-10-05 05:30:00] `icollect.cache` - Updated `v3.0`", bump

    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "CHANGELOG.md"
        path.write_text(
            "[2026-10-01 00:00:00] `a` - Created `B` first\nno final newline",
            encoding="utf-8",
        )
        append(path, entry)
        lines = path.read_text(encoding="utf-8").splitlines()
        assert lines[1] == "no final newline", lines
        assert lines[2] == entry, lines
        assert body_of(last_entry(path)) == body_of(entry)

    print("OK: self-check passed")
    return 0


def main() -> int:
    if "--self-check" in sys.argv:
        return self_check()

    parser = argparse.ArgumentParser(
        description="Append one entry to the iCollect changelog.",
    )
    parser.add_argument("module", help="dotted path of the unit that changed")
    parser.add_argument("action", help=f"one of: {', '.join(ACTIONS)}")
    parser.add_argument("target", help="the identifier or batch that changed")
    parser.add_argument(
        "description",
        nargs   = "?",
        default = "",
        help    = "what changed; omit for a version bump",
    )
    parser.add_argument(
        "--date",
        help = "timestamp override, ISO 'YYYY-MM-DD[ HH:MM:SS]' (default: now)",
    )
    parser.add_argument(
        "--file",
        help = f"changelog file (default: $ICOLLECT_CHANGELOG_FILE, else {DEFAULT_FILE})",
    )
    parser.add_argument(
        "--dry-run",
        action = "store_true",
        help   = "print the entry and write nothing",
    )
    parser.add_argument(
        "--self-check",
        action = "store_true",
        help   = "run a temp-file sanity check and exit",
    )
    args = parser.parse_args()

    action = args.action.capitalize()
    if action not in ACTIONS:
        print(
            f"error: unknown action {args.action!r}; "
            f"expected one of: {', '.join(ACTIONS)}",
            file=sys.stderr,
        )
        return 2

    try:
        stamp = datetime.fromisoformat(args.date) if args.date else datetime.now()
    except ValueError as exc:
        print(
            f"error: --date {args.date!r} is not ISO "
            f"'YYYY-MM-DD[ HH:MM:SS]': {exc}",
            file=sys.stderr,
        )
        return 2

    path  = resolve_file(args.file)
    entry = build_entry(args.module, action, args.target, args.description, stamp)

    if args.dry_run:
        print(entry)
        return 0

    try:
        if (previous := last_entry(path)) and body_of(previous) == body_of(entry):
            print(
                f"refused: {path} already ends with this entry:\n  {previous}",
                file=sys.stderr,
            )
            return 1
        append(path, entry)
    except OSError as exc:
        print(f"error: could not write {path}: {exc}", file=sys.stderr)
        return 2
    except UnicodeDecodeError as exc:
        print(f"error: {path} is not UTF-8 text: {exc}", file=sys.stderr)
        return 2

    print(f"appended to {path}:\n  {entry}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
