---
name: better-retrospection
description: >
  Analyzes how agent work was carried out, finds where execution went wrong, and
  turns that into a measurable improvement proposal. Use when asked for a
  retrospective or post-mortem, why a session failed, wasted effort or keeps
  repeating a mistake, or whether a workflow change helped, and after repeated
  corrections, exhausted retries, reverted accepted work, or a gate passed on
  the wrong evidence. Not for debugging product code or routine status updates.
metadata:
  version: "1.0.0"
---

# Better Retrospection

Explain what happened from evidence, and propose a change that can be tested. Do
not invent evidence, metrics or memories of earlier sessions.

Use a short report for one material failure. Use the full analysis for a repeated
or contested cause, a consequential incident or a planned experiment. Routine
successful work with no question to answer needs none.

## Workflow

### 1. Carry forward what is open (Agent)

Find the project's existing report location and read its earlier reports before
writing. List every unresolved finding with its original ID, status and how often
it has recurred. If this session reproduced one, count the recurrence. Never file
it again under a new ID.

If the project supplies its own collector, report template or validator, use them.
With no report location, return the report inline and say that later sessions may
not find it.

### 2. Gather evidence (Agent)

Set the failure and the time window. Collect plan revisions, results with their
targets, retries, corrections and owner decisions. Name what is unavailable. Do
not save raw logs, transcripts, credentials or other sensitive content.

### 3. Analyze (Agent)

- Compare what was expected with what happened. Find the earliest supported point
  where they diverged.
- Separate observation from hypothesis. If the evidence fits more than one cause,
  keep them all open.
- Say what would support or disprove the causal claim.
- Note a practice worth keeping when the evidence shows it helped.

Read `references/failure-analysis.md` for a recurring, contested or cross-handoff
cause.

### 4. Propose (Agent)

Give each proposal:

| Field | Content |
|---|---|
| ID and status | `proposed`, `approved`, `rejected`, `implemented` or `verified` |
| Evidence | The observation that motivates it |
| Target owner | Who owns the rule, skill, script or document that would change |
| Change | The smallest change that addresses the cause |
| Comparison | The check that fails today and should pass afterwards |

Prefer changing what exists to adding something. Prefer a script, test or linter
over an instruction when the rule is mechanical. If nothing warrants a change, say
so. Do not manufacture a proposal.

### 5. Record and route (Agent)

Write the report at the existing location without overwriting earlier entries.
Offer a durable lesson as a knowledge candidate in the format in
`references/shared-formats.md`. Send a proposal to the owner of what it changes.

### 6. Approve and follow up (Owner, then Agent)

The owner approves each change, and its rule owner applies it as separate work.
This skill never edits skills, rules or project code. Link the approval and later
results to the proposal ID. Mark it `verified` only with a comparable
before-and-after observation. Until then, follow-up is pending evidence. Claim no
savings that were not measured.

Close a finding explicitly as verified, rejected or superseded. Do not let it
lapse.
