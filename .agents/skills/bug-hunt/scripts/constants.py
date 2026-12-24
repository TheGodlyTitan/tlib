"""Every word, table shape and limit the scripts share."""

import re
from pathlib import Path


# ── Hunt ─────────────────────────────────────────────────────────────────────

HUNT_STATUSES = ("prepared", "in progress", "complete")
PREPARED, IN_PROGRESS, COMPLETE = HUNT_STATUSES

STAGES = ("todo", "hunted", "verified")
TODO, HUNTED, VERIFIED = STAGES

DEPTHS = ("light", "standard", "deep")

# Strongest first, because a batch takes the strongest model its areas name.
MODELS = ("opus", "sonnet", "haiku")
ROLES  = ("hunter", "verifier", "fixer")

# The area that looks between modules. It has one report and owns no file.
CROSS = "cross"


# ── Findings ─────────────────────────────────────────────────────────────────

# Worst first, because the order is what ranks findings.
SEVERITIES = ("serious", "high", "medium", "low")

TYPES = (
    "bug",
    "contract",
    "security",
    "concurrency",
    "resource",
    "performance",
    "compatibility",
    "typing",
    "test",
    "docs",
    "simplicity",
    "boundary",
    "naming",
    "other",
)

# What a verifier writes, and the status it gives the finding.
VERDICTS = {"confirmed": "open", "rejected": "rejected"}

# Each status, and the ones `set` may move it to. A verdict moves `unverified`.
MOVES = {
    "unverified": (),
    "open":       ("fixed", "declined", "deferred", "blocked", "stale", "duplicate"),
    "deferred":   ("open",),
    "blocked":    ("open",),
    "fixed":      (),
    "stale":      (),
    "declined":   ("open",),
    "duplicate":  ("open",),
    "rejected":   (),
}
STATUSES = tuple(MOVES)

# Nothing to fix, so these sort last.
CLOSED = ("declined", "duplicate", "rejected")
# The code is right already, so a finding that depends on one can go ahead.
SETTLED = ("fixed", "stale", "rejected")
# Every other status needs a reason in Note.
UNEXPLAINED = ("unverified", "open", "fixed")


# ── Files ────────────────────────────────────────────────────────────────────

ASSETS            = Path(__file__).resolve().parent.parent / "assets"
FINDINGS_TEMPLATE = ASSETS / "findings-template.md"
MODULE_TEMPLATE   = ASSETS / "module-template.md"
BRIEF_TEMPLATE    = ASSETS / "brief-template.md"

TRACKER = "findings.md"
REPORTS = "modules"
BRIEFS  = "briefs"


# ── Module report ────────────────────────────────────────────────────────────

FIELDS = (
    "Severity",
    "Type",
    "Where",
    "Files",
    "Depends",
    "After",
    "Question",
    "Note",
    "Verdict",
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


# ── findings.md ──────────────────────────────────────────────────────────────

FINDING_COLUMNS = (
    "ID",
    "Finding",
    "Severity",
    "Status",
    "Depends",
    "After",
    "Commit",
    "Note",
)
QUESTION_COLUMNS = ("ID", "Question", "Answer")
BASELINE_COLUMNS = ("Check", "Command", "Result")
SKIPPED_COLUMNS  = ("Modules", "Reason")
AREA_COLUMNS     = (
    "#",
    "Area",
    "Modules",
    "Depth",
    "Hunter",
    "Verifier",
    "Fixer",
)

# The fields `set` can change.
EDITABLE = (
    "severity",
    "status",
    "depends",
    "after",
    "question",
    "answer",
    "commit",
    "note",
)


# ── Patterns ─────────────────────────────────────────────────────────────────

IDENT   = re.compile(r"[A-Za-z_][\w.]*-\d{2,}")
HEADING = re.compile(rf"^## ({IDENT.pattern}): (.+)$")
FIELD   = re.compile(r"^- ([A-Z][a-z]+):\s*(.*)$")
FENCE   = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
TICKED  = re.compile(r"`([^`]+)`")
LINK    = re.compile(r"^\[([^\]]+)\]\(([^)]+)\)$")
CELL    = re.compile(r"(?<!\\)\|")
RUN     = re.compile(r"\d{3}")
COMMAS  = re.compile(r"[,\s]+")


# ── Limits ───────────────────────────────────────────────────────────────────

# Findings one fix agent handles.
BATCH = 8
