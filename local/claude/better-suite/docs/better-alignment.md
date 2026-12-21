# Better Alignment

Better Alignment turns an owner’s request into an actionable outcome, constraints, and acceptance criteria. Use it when plausible interpretations would change the deliverable, widen the scope, or require a consequential decision. It lets the agent make progress on settled work while keeping material choices with the owner.

## Why build it

“Remove the old field” could mean hiding a table column or dropping a public response field. Acting on the second interpretation before checking can break callers and create a migration the owner never requested. Asking about every open detail has a cost too. The agent can inspect how the field is consumed while the owner decides which contract changes. The project’s `.claude/CLAUDE.md` already gives general guidance on assumptions. A reusable skill adds a materiality test, a stopping rule for the affected work, and a handoff the next agent can check. Build a short workflow and one reference. Maintenance is fixture work to see whether the skill prevents the expensive misread without increasing routine interruptions. Skip the build if baseline agent behavior with current instructions makes the same decisions and asks equally focused questions.

## Scope and trigger

The skill owns the agent’s interpretation of intent, the proposed and agreed criteria, assumptions, and a faithful record of decisions. The owner makes decisions reserved to them. Project instructions remain authoritative for project policy. Implementation planning, making changes, durable execution state, and evidence-based completion verdicts belong to their respective owners. See the [Better Skill Suite map](../MAP.md#relationships) for optional exchanges.

Load for conflicting requirements, ambiguous scope with consequences, requests to define success, or a new instruction that materially changes previously agreed work. Slim or skip the workflow for a clear request with reversible implementation choices. A request about how to implement an agreed outcome can proceed as ordinary planning or engineering. An alleged completion needs an evidence check.

## Workflow and output

1. **Agent** identifies the affected audience, desired outcome, constraints, and current behavior. Check the task’s earlier owner decisions and the smallest relevant project source before asking again. Separate settled requirements, evidence-backed interpretations, and reversible implementation choices.
2. **Agent** asks when the request or inspected evidence supports more than one interpretation that changes scope, public behavior, permissions, cost, irreversible effects, or required acceptance. Ask the question that unblocks the most work first. Group independent questions when it saves a round trip. Explain material consequences and recommend an option when supported. Continue read-only or interpretation-neutral work. Proceed under a stated assumption for reversible choices within scope when relevant to the caller.
3. **Owner** decides open material choices. Silence leaves a choice pending, a partial answer settles only its part, and explicit delegation must be recorded and kept within scope. Confirm irreversible effects when approval is required. If instructions conflict, name the governing source and seek an exception only from an authority entitled to grant it. Record the decision and identify affected pending and completed work. Ask whether to keep, revise, or revert completed work when the choice matters.
4. **Agent** returns the agreed outcome, assumptions, and unresolved decisions. Give adopted criteria stable IDs with one observable result, relevant conditions, and a pass/fail distinction. Changed meanings get new IDs. Before consequential reliance, compaction, or handoff, link material inline decisions from the authorized task surface under the [saved-state rule](../MAP.md#saved-state). Hand off only authorized work while affected decisions remain pending.

For a verification handoff, use the request and result in the [shared formats](../MAP.md#shared-formats). The request’s `scope` covers the agreed behavior under check. Its `target` identifies the actual deliverable being judged and can be bound by the calling agent once that deliverable exists. Its `criteria` carry the adopted IDs, wording, required flags, and sources. During alignment, a deliverable may still be a proposal. Keep its criteria in the alignment summary until there is an identifiable target for the requested check. Read a returned result against the same scope, target, and criterion IDs. If a verdict exposes ambiguity, resolve the criterion before asking for another check. Alignment does not emit a completion verdict.

With the skill alone, use the request, available files, and direct conversation with the owner. For a resumed task, take a supplied checkpoint as a reference and confirm disputed requirements with their authoritative source or the owner. A handoff can be prose. A build that supports structured handoffs includes the canonical verification contract as a build-time excerpt so no other installation is required. If a host has no separate question tool, ask in the conversation.

## Components

The future `SKILL.md` contains the materiality test, focused-question workflow, criteria handoff, and invocation boundaries. Load `references/material-decisions.md` when interpretations conflict or the request changes mid-task. It gives examples of questions about public contracts, authorization, and hard-to-reverse choices, and shows how to update affected criteria while retaining decision sources. Keep the common clear-request case in the core. No script is warranted. The decisive steps depend on interpreting language and authority, and structured verification handoffs already have a checker. Keep no separate durable store.

## End-to-end example

The owner asks, “Remove the old SKU field from export.” The agent checks earlier decisions and finds the field in both CSV and the public JSON contract. It reads `material-decisions.md` and asks which formats should change, noting the effect on JSON callers. While waiting it locates tests. The owner chooses CSV only and asks to preserve column order. The agent saves that decision on the task surface before editing so a successor can reuse it instead of asking again.

The agent records that decision and adopts criteria `CSV-1` for omitting the old column, `CSV-2` for preserving other column order, and `JSON-1` for keeping the JSON field. Once the change exists, the acting agent binds the observed Git target. For a dirty working tree, the request uses `repo:<repository-id>@<full-candidate-revision>:snapshot:worktree:<tree-id>` with the actual IDs and recorded scope. The request includes the three required criteria and scope `export compatibility`. If the returned result marks `JSON-1` unverified, the task still needs the JSON compatibility check before claiming the whole scope passes. With no other skill installed, the implementing agent can run the repository checks and report them inline using the same fields.

## Success criteria

- A fixture with two plausible public-contract interpretations elicits one focused question before a consequential edit. Read-only work continues where it can help either answer.
- Clear small requests proceed without another decision gate. Existing answers are reused. Silence and partial answers leave undecided work pending; delegated choices stay within their recorded authority.
- A mid-task scope change identifies affected completed work and updates criteria. A fresh agent can retrieve a consequential inline decision after compaction or interruption. Old verdicts retain their original criterion IDs.
- Claude and Codex can each produce a handoff that a fresh agent can use to identify the intended outcome, the required criteria, the sources behind them, and the decisions still open. Compare against ordinary task clarification for unnecessary questions and wrong assumptions.

## Owner decisions

- **When should the agreement become a separate artifact?** Recommend keeping it inline by default. Use an existing issue or design artifact when several people or sessions need to refer to the decision.
- **How much should the agent do while waiting?** Recommend read-only discovery and reversible work that preserves all plausible outcomes. Pause changes whose correctness depends on the pending decision.
