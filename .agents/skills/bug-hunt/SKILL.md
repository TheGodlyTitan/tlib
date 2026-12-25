---
name: bug-hunt
description: >
  Plan, run or resume a bug sweep across a project, package or module. Use for a bug hunt, audit for bugs, checking hunt coverage or verifying reported issues in a project registry. Excludes diff reviews, debugging one failure and implementing fixes.
metadata:
  version: "3.1.0"
---

# Bug hunt

Run or resume `bug-hunt <path> [--focus <topic>] [--agents <n>]`. Default
to four concurrent agents at most. Resolve the package that owns the
scope. Its `issues/` holds the reports, `open.md`, `closed.md` and hunt records.

Read `references/project-hunt.md` for the run and `references/registry.md`
for the shared lifecycle and commands. Use `scripts/issues.py` from the
workspace root. For a legacy run, match the project and hunt number and
recover the namespaced aliases in the reports. Preserve archived files.
If no mapping exists, flag it before assigning new IDs to old findings.

## Coordinate the hunt

1. Check the scope for uncommitted work. Pin a clean revision and prepare
   `assets/hunt.md`. Resume an unfinished hunt at its recorded snapshot.
   Prove test isolation, list coverage and limits, and get owner approval
   for the areas, depth, models and concurrency before dispatch.
2. Start deep areas first. Give each hunter `references/standards.md`,
   `references/hunting.md`, `assets/report.md` and a private scratch copy.
   Publish each handed-off draft once and link it from the hunt. As each
   area finishes, assign a different verifier with `references/verifying.md`
   and the same standards. Verify clean deep areas too.
3. Reconcile by cause across the project. Keep evidence, duplicate IDs
   and the owner's exact decisions. Run the combined check in scratch.
   Run `issues.py PROJECT check` and confirm all coverage and handoffs
   for this run before closing it.
4. Report severity counts, the worst effects, rejections, gaps and skips.
   Group decisions affecting working behavior separately. Record replies
   with `set`. Leave unanswered questions pending.

Only the coordinator updates the registry. Do not change source or tests
in the checkout, commit or begin fixing as part of a hunt.
