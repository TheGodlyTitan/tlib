---
name: <skill-name>
description: >
  <What this skill makes the agent do.> Use when <concrete trigger>, <second
  trigger>, or when asked <the words a prompt would actually contain>.
metadata:
  version: "1.0.0"
---

# <Skill Title>

<One or two sentences: what this skill governs and what it does not. No
background, no motivation.>

## Routing

<Delete if there are no references. One row per file, so the agent loads only
what the task needs.>

| Doing | Read |
|---|---|
| <task> | `references/<file>.md` |

## Standards

<What must be true of the result, independent of how it is produced. Each one
checkable by reading the output.>

- **<Rule>.** <The imperative. No rationale unless it settles an edge case.>
- **Never** <prohibition>.

## Workflow

<How to get there. Delete any step the model would take anyway.>

1. **<Step>.** <What to inspect or decide. Name the authoritative source for a
   project fact rather than restating it.>
2. **<Step>.** Run `python <skill>/scripts/<script>.py <args>`. <What a pass
   looks like, and what to do when it fails.>
3. **Escalate.** <The decision that belongs to the owner.>

## Scripts

<Delete if there are none.>

| Script | Checks | Self-check |
|---|---|---|
| `scripts/<name>.py` | <what it enforces> | `scripts/test_<name>.py` |

<Exit-code meaning, and how to record a deliberate exception.>

## Done when

- <Observable condition, not an intention.>
- <What must be reported, including anything skipped or blocked.>
