---
name: agent-retrospective
description: Reviews completed, interrupted or failed agent sessions and converts execution lessons into evidence-backed improvements to workflows, scripts, skills and tooling. Use before ending every work session or handing off work.
---

# Agent Retrospective

## Standard

Every work session ends with a retrospective. Improve the environment, not merely the feature. Do not invent evidence, metrics or access to prior sessions. Do not change global instructions, skills, scripts or product code without owner approval. Never delay an urgent stop request to complete this workflow.

## Workflow

### 1. Collect evidence — Code

Run `python <skill-dir>/scripts/collect_evidence.py --repo <repo-root> --output <temporary-evidence.json>`.
If a verified session-start Git revision is available, add `--base <revision>`. The script captures repository state, not session attribution. Review available conversation history, tool results, test failures, retries, delegation and owner decisions separately. Do not collect secrets or persist raw transcripts. Mark unavailable evidence explicitly.

### 2. Select review depth — Agent

Use a lightweight review for routine sessions without significant friction: summarize outcome, evidence limitations and any actionable lesson. Use a full review for substantial changes, failures, repeated work, costly retries, multi-agent execution or significant owner decisions. Never manufacture a recommendation to fill the report.

### 3. Analyze execution — Agent

Reconstruct the intended workflow and actual execution. Compare them using observed evidence. Identify root causes, not just symptoms. Examine workflow ordering, scripts, skills, context discovery, token usage, orchestration, verification, tooling, owner interaction, documentation, standards and recovery. Preserve effective practices. Separate observed facts from hypotheses and measured benefits from expected benefits.

### 4. Design improvements — Agent

Map relevant workflow steps to Owner (judgment and approval), Agent (reasoning), or Code (deterministic execution). Move deterministic operations into reusable scripts wherever practical; explain exceptions. A skill must enforce how work is done, not merely describe a topic. Inspect existing mechanisms before proposing additions. Prefer improving an existing mechanism to duplicating it. Read `references/improvement-criteria.md` for routing and prioritization.

For each finding, specify evidence, root cause, proposed change, target path, executor, scope, priority, effort, expected benefit, risk, acceptance criteria and approval status. Include a baseline and measurement method where possible.

### 5. Record — Agent + Code

Use `assets/retrospective-template.md`. Write to the `retrospective_path` reported by step 1's evidence JSON — that script is the only authority on the path; never choose one yourself. If the file already exists, append a dated session section without overwriting earlier reviews. For lightweight reviews, keep each required section brief. Use `None identified` where appropriate. Never store raw logs, credentials or sensitive data. If writing is unavailable, return the report inline and disclose the limitation.

Run `python <skill-dir>/scripts/validate_retrospective.py <report-path>` and fix structural failures. This check validates headings only; the agent must review factual accuracy and actionability.

### 6. Close session — Agent

Report the outcome, report path, top improvements, evidence gaps and decisions needed. Clearly distinguish proposals from implemented changes. Do not recursively review the retrospective itself.

### 7. Approve and improve — Owner, Agent, Code

Owner approves specific proposals. Agent implements approved changes in a separate change set. Code runs relevant tests and validation; compare against baseline when feasible. Record results and status in the retrospective. Do not claim savings without measurement. If approval is deferred, retain proposals as pending; do not block normal session closure.

## Completion criteria

- Evidence and limitations recorded.
- Review depth appropriate to session.
- Findings actionable or explicitly absent.
- Deterministic opportunities routed to code.
- Report preserved and structurally checked, or limitation disclosed.
- No unapproved changes to shared agent infrastructure.
