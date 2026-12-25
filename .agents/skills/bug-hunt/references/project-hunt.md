# Project hunt

## Standards

Use references/registry.md and references/standards.md for evidence and
severity. Apply the project paths, role boundaries and lifecycle here.
The coordinator owns the project reports, lists and hunt file. Hunters and
verifiers work independently in isolated copies. Keep source and tests
untouched. Leave fixes for an owner-requested fix run.

## Run

1. Find the project root. For a new run copy assets/hunt.md into issues/hunts
   using the next HUNT-NNN.md name. Initialize missing lists with
   `index`. Pin the clean source revision and scope.
   Reuse a matching in-progress hunt on resume. Check the existing reports
   and reconstruct a missing scratch snapshot from the recorded revision.
2. In a detached copy run the package baseline on supported Pythons and
   oldest dependencies. Demonstrate that an intentional failure in the copy
   fails its tests, then restore it. Record commands, results and limits.
   Assign each scoped module once, including clean and skipped modules.
   Group related modules into areas of roughly 1,000 lines. Use light
   for simple definitions, deep for complex or sensitive code and standard
   otherwise. Give cross-module behavior its own area.
   Record skipped reasons, depth, models and concurrency. Stop for the
   owner's approval of the plan before dispatch or after material changes.
3. Give each hunter its area, baseline and assets/report.md. Prove issues
   independently through public behavior or the relevant test, contract or
   performance check. Save one scratch draft per issue and coverage per
   module. Use the shared add command after each handoff with a stable token
   per draft. Link each ID in Findings. Mark modules hunted.
4. An independent verifier reruns the evidence, checks intended behavior,
   callers, severity, compatibility and fix in a fresh copy. Record its
   result through set. Hand new findings to another verifier. Preserve
   deep-area clean checks. Mark coverage verified as it finishes.
5. Compare causes, callers and patches across existing project reports
   and the rows in closed.md.
   Preserve both independent submissions. Link repeats to the canonical
   issue and retain unique evidence. Set hard and soft order across areas.
   Put owner questions on the report and link them from Questions.
6. Check proposed changes together on scratch, recording the full baseline
   and decision assumptions. Use recommendations only as scratch
   assumptions. Never record them as answers without owner agreement.
   Obtain owner acceptance for reduced coverage.
   Close only after checking coverage, skipped reasons, approval, the
   combined result and verification of this run's linked findings. Report
   severity, unresolved decisions and limits. On interruption resume the
   unfinished coverage and unverified submissions from this run only.
