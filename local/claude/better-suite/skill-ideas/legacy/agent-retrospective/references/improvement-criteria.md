# Improvement criteria

## Routing
- Deterministic repeated operation: script or existing automation.
- Repeatable reasoning workflow: existing or new skill.
- Universal agent behavior: AGENTS.md or equivalent.
- Technical knowledge: architecture or domain documentation.
- Preventable regression: automated test.
- Enforceable standard: linter, validator or CI check.
- Unresolved proposal: backlog.
- Architecture decision: decision record.

## Priority
- P0: observed serious correctness, security or data-loss risk.
- P1: recurring failures, significant rework or reliability bottleneck. A finding carried forward through three or more sessions is P1 by recurrence alone.
- P2: meaningful efficiency or maintainability improvement.
- P3: optional convenience or unproven opportunity.

Rank by evidence, recurrence, impact, effort and risk. Close a carried-forward finding explicitly -- verified, rejected or superseded -- rather than letting it lapse. Avoid speculative complexity, duplicate skills, excessive always-loaded context and one-off automation. Prefer small testable changes. Estimate benefits explicitly; measure comparable sessions before claiming improvement.
