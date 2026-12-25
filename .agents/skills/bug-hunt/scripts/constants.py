"""Every word, table shape and limit the scripts share."""

import re
from pathlib import Path


# ── Hunt ─────────────────────────────────────────────────────────────────────

STAGES = ("todo", "hunted", "verified")
TODO, HUNTED, VERIFIED = STAGES

DEPTHS = ("light", "standard", "deep")

# Model names recorded in archived areas.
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

# Historical spellings used only when checking the old trackers.
VERDICTS = ("confirmed", "rejected")
STATUSES = (
    "unverified", "open", "fixed", "declined", "deferred",
    "blocked", "stale", "duplicate", "rejected",
)

# Nothing to fix, so these sort last.
CLOSED = ("declined", "duplicate", "rejected")
# The code is right already, so a finding that depends on one can go ahead.
SETTLED = ("fixed", "stale", "rejected")
# Every other status needs a reason in Note.
UNEXPLAINED = ("unverified", "open", "fixed")


# ── Files ────────────────────────────────────────────────────────────────────

ASSETS          = Path(__file__).resolve().parent.parent / "assets"
MODULE_TEMPLATE = ASSETS / "module-template.md"

TRACKER = "findings.md"
REPORTS = "modules"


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

# Fields shown from the historical tracker.
TRACKED_FIELDS = (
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
COMMAS  = re.compile(r"[,\s]+")


# ── Limits ───────────────────────────────────────────────────────────────────

# Findings one fix agent handles.
BATCH = 8
