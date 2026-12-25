# Project issues

Use one project-relative issues/ directory. Only the coordinator publishes.
Copy assets/report.md for a scratch draft and assets/hunt.md for a run.
scripts/report.py owns parsing and the index. Use UTF-8, LF and the template
field order. Use JSON strings for text, bare words for choices and IDs,
and indented list items (two spaces, dash, space) or []. Paths use / from
the project root. Where names the evidence location with a line or range.
List expected patch files separately. Explain unknown historical details
in Context. Preserve the source revision, provenance and legacy aliases.

Issue numbers start at 0001 per type per project. An ID stays with its
report. Retain a misclassified report as a duplicate pointing at the
corrected ID. Severity can change. Keep all closed reports.

Fill the seven headings in order. Give actual and expected behavior,
affected caller, runnable evidence or equivalent proof, environment and
output, cause, compatibility constraints, change and regression check.
Verified holds dated independent results and corrections. Append further
checks there. Keep owner questions with Recommended: and the exact answer.
Only the owner answers. A changed question needs a fresh decision.

Publish as unverified. An independent verifier confirms open or rejects a
wrong or intended claim. A duplicate names one canonical report. For open
issues record a reason when blocked by an obstacle, deferred by the owner
or stale on a later revision. Fixed requires independent checks, baseline
and surviving applied commits on this branch. Reopen under the same ID
with evidence or correction. Keep candidates in the hunt handoff. Use
depends for requirements and after for optional order. Never hand-edit
index.md. It is a view of reports and can be rebuilt at any time.

Hunts count from HUNT-001. Pin scope, focus, commit, phase and owner
approval. Record baseline commands, environment, copy isolation, coverage
limits and combined result. Assign every module a stage (todo, hunted,
verified or skipped with reason). Record clean coverage explicitly.
Link reports under Findings and owner decisions under Questions.
Lanes preserve branch, candidates, last check and next action by ID.
Record the selected IDs at fix start and retain that selection on resume.

## Commands

Both workflows use scripts/issues.py.

From the workspace root use
`python .agents/skills/bug-hunt/scripts/issues.py PROJECT COMMAND`.
PROJECT contains issues/. Exit 0 means success, 1 a data or file error,
2 incorrect arguments. Fix the cited issue and retry. Use these commands.

- `index` creates or regenerates the index. `check` compares it with the
  reports and validates their references and commit ancestry.
- `add DRAFT --submission TOKEN` publishes a draft and prints its ID and
  revision. Use a unique stable token such as HUNT-003/area1/draft2.
  Retry the same token after interruption. If a .publishing lock survives,
  confirm no coordinator is active before clearing the empty lock.
- `show ID` prints the report and revision. `set ID --expected REV`
  changes fields using --title, --severity, --files, --where, --symbol,
  --depends, --after, --note, --question, --answer or --duplicate-of.
  Use --status with --check-result for transitions and --commits for
  full hashes on a fixed report. List options accept space-separated values.
  Reread stale revisions and reconcile concurrent edits. Regenerate a
  missing index if interrupted after publishing the report.
- `plan [--hunt HUNT-NNN] [--only ID,ID]` prints selected IDs, lanes,
  candidate recovery steps and holds. The filter accepts severities too.
  Validate the patch files and check Git before acting on a handoff.
- `import local/endpoint/hunts SCRATCH` from the Endpoint integration
  checkout builds a migration package in a new external folder. Review the
  crosswalk, gaps, audit, recovery and resume plan before publication.
  scripts/legacy.py reads the trackers. scripts/leads.py holds the reviewed
  source mappings for this migration.

  For survival checks against recorded test runs, add --results DIR.
  Supply tests-3.12.xml and tests-3.14.xml from full pytest --junitxml
  runs there, plus endpoint-tree.txt from git rev-parse HEAD:endpoint.
  Without those results, uncertain changes stay unverified.

## Historical evidence

Use `scripts/findings.py show TRACKER ID` to inspect an archived finding
and `scripts/findings.py check PATH` for legacy format diagnostics.
`assets/module-template.md` remains a fixture for those diagnostics only.
Neither command writes. The active registry uses project IDs, even when
a request cites a historical alias. Preserve the original tracker for
provenance. Do not copy a historical status over a later report update.

## Maintaining the commands

- For incorrect order or lane membership inspect `scripts/lanes.py`
  and `scripts/entry.py`. For shared vocabulary, Markdown or Git input
  see `scripts/constants.py`, `scripts/document.py` and `scripts/repo.py`.
- For historical diagnostics, `scripts/collect.py` and `scripts/checks.py`
  compare `scripts/tracker.py` rows with `scripts/finding.py` blocks.
  `scripts/areas.py` maps archived coverage to `scripts/area.py` records.
- Run `python -I .agents/skills/bug-hunt/scripts/test_findings.py` for
  the legacy reader, shared planner and project command tests.
