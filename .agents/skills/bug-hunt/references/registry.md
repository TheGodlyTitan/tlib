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
