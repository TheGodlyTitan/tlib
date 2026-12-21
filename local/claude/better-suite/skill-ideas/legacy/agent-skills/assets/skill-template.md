---
name: <skill-name>
description: >
  <What this skill makes the agent do.> Use when <concrete trigger scenario>,
  <second trigger>, or when asked <the words a prompt would actually contain>.
metadata:
  version: "1.0.0"
---

# <Skill Title>

<One or two sentences: the standard this skill enforces and its scope. No
background, no motivation.>

## Routing

<Delete if the skill has no references. Otherwise one row per reference file,
so the agent loads only what the task needs.>

| Doing | Read |
|---|---|
| <task> | `references/<guide>.md` |

## Prerequisites

- <Required tool, CLI, input or approval. Delete the section if there are none.>

## Workflow

### 1. <Step> — Owner | Agent | Code

<What to inspect or decide. Name the authoritative source for any project fact
rather than restating it.>

### 2. <Step> — Code

Run `python <skill-dir>/scripts/<script>.py <args>`. <Expected output, and what
to do when it fails.>

### 3. Verify — Code

<The command that proves the work is done, and the condition that counts as
passing.>

## Rules

- **Always:** <Required pattern, stated as an imperative that can be checked.>
- **Never:** <Prohibition or forbidden shortcut.>
- **Escalate:** <The decision that belongs to the owner, not the agent.>

## Completion criteria

- <Observable condition, not an intention.>
- <What must be reported, including skipped or blocked steps.>
