---
name: better-reviewing
description: >
  Inspects an artifact for defects and reports findings ranked by impact, with
  evidence and locations. Use when asked to review, audit or critique a patch,
  pull request, document, proposal, design or set of instructions, or to find
  its bugs, gaps or weak points. Not for proving that a specific fix or claim
  meets known criteria, and not for making the fixes.
metadata:
  version: "1.0.0"
---

# Better Reviewing

Look for what is wrong, not for confirmation that it works. Passing tests show
what someone already thought of.

## Workflow

### 1. Set the frame (Agent)

Name the exact target and its baseline, the intended behavior, the scope, and the
standards that apply. Record any part you played in making it, so the caller can
judge independence. If the request only says "review this", infer the scope from
the change and state it.

### 2. Inspect (Agent)

- Read the surrounding behavior and consumers, not only the changed lines.
- Try to break it: boundary and empty inputs, error paths, ordering, repeated or
  concurrent use, and callers that rely on the old behavior.
- Confirm a suspected defect with the smallest reproduction you can, in scratch
  space or an isolated copy. Never change the reviewed target.
- What you could not confirm is an open question, not a finding.

Read `references/code-review.md` for API changes, boundary inputs, integration
effects or regression risk. Read `references/prose-and-instructions.md` for
documents, proposals and agent instructions.

### 3. Report (Agent)

Put findings first, most severe at the top. Each has an ID, location, severity,
what you observed, its impact, and evidence. Use the fields in
`references/shared-formats.md` for a handoff, and the same content in prose
otherwise.

| Severity | Use when |
|---|---|
| `blocking` | A required criterion in scope fails, or it is unsafe to proceed. |
| `major` | A material defect with narrower impact. |
| `minor` | A local issue worth correcting. |

Then state the target, what was inspected, what was not and why, your
involvement, and open questions. If you found nothing, say so explicitly beside
the limits of the inspection. An incomplete inspection is not a clean review.

## Rules

- Report a defect only if you can name who it affects and how. Leave out
  preferences that no standard supports.
- Merge findings with one root cause.
- Judge the artifact against its own requirements, not the design you would have
  chosen. Raise a better approach once, separately from defects.
- Do not edit a finding after a fix. The caller records its disposition by ID: a
  fix with a verification reference, a reasoned rejection, or a deferral the owner
  approved. A repaired target needs its own check.
