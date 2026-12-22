# Better Retrospection

Better Retrospection analyzes how work was carried out. Use it after a material execution-process failure, repeated friction, or a completed experiment. It returns an evidence-backed lesson and, where warranted, a testable proposal.

## Case, scope, and trigger

Two sessions can report passing integration while both cite worker-local tests. Comparing the plan, actual targets, and verdicts can identify the missing integration check. Retrospection owns execution analysis and the proposed lesson. Memory owns the durable entry. Better Skills changes packages after approval. Route plan or project-rule lessons to their owners. Reviewing judges artifacts. Verification checks outcomes against criteria. Load to explain a failure or recurrence in the execution process, or to assess a trial result. Skip routine updates and successful work without a learning question.

Replace the workspace `agent-retrospective` workflow after parity. Keep its collector and validator until Better Retrospection is built, then decide whether to retain them. The build needs a short workflow and one diagnostic reference. The main cost is maintaining evidence examples and calibrating causal claims. Existing logs and informal reflection suffice for an obvious local correction.

## Workflow and components

1. **Agent** defines the execution-process failure and comparison window. Look for related reports in the stable project report location, reusing the incumbent directory where available, and query Memory if useful. Gather plan revisions and verification evidence. Name gaps and avoid saving raw logs or sensitive content. Repeated corrections, exhausted retries, reverted accepted work, and wrong-evidence gate advances are cues to consider a retrospective.
2. **Agent** compares expected and observed actions and identifies the earliest supported point where execution diverged. Separate observation from hypothesis. Look for plausible alternatives and state the uncertainty when evidence cannot separate them. For a causal claim, describe what pattern or follow-up test would support or disconfirm it.
3. **Agent** records the failure, evidence, lesson, and measurable intervention at that existing report location. Give each proposal an ID, target owner, intended change, evidence and comparison, and status (`proposed`, `approved`, `rejected`, `implemented`, or `verified`). Link approvals and observed outcomes as they arrive. Submit durable lessons as [knowledge candidates](../MAP.md#knowledge-entry). The owner authorizes changes and the rule owner applies them.

The future `SKILL.md` carries the workflow. Load `references/failure-analysis.md` for recurring, contested, or cross-handoff causes. It covers timelines, alternatives, and comparison measures. Reuse task sources and the stable project location without an index, new collector, or new validator. With no report location available, return the report inline and flag that later retrieval is limited. See the [map](../MAP.md#relationships) for optional exchanges.

## End-to-end example

The owner asks why two runs called worker checks an integration pass. The agent compares the plans and results and sees that a valid worker result was accepted at a different gate. The evidence leaves open whether the combined-target runner was available at that point. The agent submits a scoped lesson to Memory and gives Better Skills a proposal reference naming Better Planning as the owner of gate application. The proposed fixture first attempts to reproduce the original failure, then checks a worker-local pass that must leave the gate blocked and a matching combined-target pass that must let it advance. Better Skills returns the observations with the proposal and fixture references so Retrospection can assess before/after evidence separately from package acceptance.

## Success criteria

- The report identifies the failure point, cites evidence, and distinguishes a supported explanation from an unconfirmed one.
- A known repeated failure produces a concrete, measurable intervention. A missing log does not become invented causality.
- A later run locates the report and adds measured follow-up by proposal ID. Compare adopted outcomes and overhead with informal reflection. Mark absent follow-up as pending evidence. Memory receives a candidate; Better Skills receives a proposal.

## Owner decision

**When is a full retrospective justified?** Recommend a short report for one material failure and the reference-guided analysis for recurrence, consequential incidents, or a planned improvement experiment.
