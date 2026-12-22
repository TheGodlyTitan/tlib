---
name: better-verification
description: >
  Decides whether a named deliverable meets its acceptance criteria and cites
  the evidence for that verdict. Use when asked to confirm a fix works, verify
  or prove a completion claim, check work against acceptance criteria, accept a
  worker's "tests pass" report, or decide whether an earlier check still
  applies after an edit, merge or rebase. Not for finding unknown defects in a
  patch or document, which is a review.
metadata:
  version: "1.0.0"
---

# Better Verification

Give a verdict on one named target under named criteria, from evidence that
was observed on that target. A green check is only evidence for the behavior
and revision it actually covered.

## When to slim down

For one clear check, run it and answer inline: the verdict, the target, the
command or observation, and the outcome. Use the structured request and result
when a material gate or another agent will rely on several criteria.

## Workflow

### 1. Fix the question (Agent)

- Take criteria from the owner's request, an authoritative project requirement,
  or a proposal the owner approved. A criterion that decides a gate must have
  one of those sources. An ambiguous criterion is `unverified` until clarified.
- Name the target and observe it, including uncommitted and other mutable
  state. A branch name or "the latest version" does not identify a target.
- Name any required behavior that lies outside the scope being judged.

### 2. Gather evidence (Agent and Code)

- Run the smallest check that could credibly fail if the criterion were false.
  Confirm it exercises that criterion before citing it.
- For a regression check, show it failing on the unfixed target when that is
  safe and cheap. Otherwise state the coverage limit.
- Isolate or observe any check that changes state.
- Record the command, working directory, outcome and relevant environment.
- Treat a worker's "done, tests pass" as a claim. It becomes evidence only with
  a target, a source and an observation you can attribute.
- Keep conflicting observations. A credible, applicable counterexample to a
  deterministic requirement makes it `fail` even if another run passed. Use
  `unverified` when you cannot settle whether the failure applies or is
  reliable.

Read `references/manual-evidence.md` when a criterion needs inspection or
manual observation. Read `references/reusing-results.md` when evidence comes
from another target, checkout or environment.

### 3. Report (Agent)

- Observe the target again. If it moved, leave the original request and result
  bound to the original target. Make a new request for the new target, reuse
  what still applies, and recheck the rest.
- Give every criterion exactly one status:

| Status | Use when |
|---|---|
| `pass` | Applicable evidence supports it. |
| `fail` | Applicable evidence contradicts it. |
| `blocked` | A prerequisite, capability or approval is missing. Say what would unblock it. |
| `unverified` | The check has not run or is inconclusive. Name the outstanding check. |

- Compute the verdict from required criteria only. Any `fail` gives `fail`.
  Otherwise any `blocked` or `unverified` gives `incomplete`. Only all `pass`
  gives `pass`. Report advisory failures without changing the verdict.
- Put evidence for a gate or handoff where the next agent can open it without
  this session.

### 4. Check a structured handoff (Code)

Write the request and result in the format in `references/shared-formats.md`,
then run:

`python <skill-dir>/scripts/check_report.py REQUEST RESULT`

It prints JSON with the computed `verdict` and `findings`. Exit 0 means both
documents are valid and the declared verdict is right. Exit 1 means invalid
content, so fix the findings and rerun. Exit 2 means it could not read the
input. It validates what was declared and never proves an observation true. If
Python 3.11+ is unavailable, check the same rules by hand and say so.

## Boundaries

- Do not fix the target, set its criteria, or decide whether work proceeds. The
  verdict informs whoever holds that decision.
- Project policy can demand a fresh run even when old evidence would apply.
- When no available tool can establish a criterion, mark it `blocked`. Do not
  substitute a weaker check and call it a pass.
