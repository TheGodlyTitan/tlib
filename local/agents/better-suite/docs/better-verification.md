# Better Verification

Better Verification determines whether a specific deliverable meets its acceptance criteria and cites the evidence for that verdict. Use it to confirm a fix, assess a completion claim, or decide whether an earlier check still applies. It catches failures that a green check can conceal when the check covers the wrong behavior or revision. It works with the owner’s request and ordinary project tools, with no other Better Skill Suite skill installed.

## Why build it

A worker can report that tests passed without saying where it ran them. Two changes can pass independently and fail together after integration. Workspace guidance already handles these risks for delegated work. The same evidence problem arises when a manual example is inspected but never run, or when a prior result is cited after its inputs changed. The skill makes the agent name the target, tie each criterion to an actual observation, and rerun only checks whose evidence no longer applies.

The build needs a short workflow, two on-demand references, and a checker for structured handoffs. Maintaining it means keeping the checker and its fixtures in step with the contract and testing agent judgment on Claude and Codex. The strongest reason to skip it is that a project’s CI may already trace every material criterion to evidence for the exact deliverable. A routine task with one clear check needs only an inline result.

## Invocation and scope

Load for a criterion verdict, such as “confirm the bug is fixed,” or before accepting a material worker claim or relying on evidence after a target change. Reviewing leads when asked to find defects. Ordinary implementation and source discovery do not trigger verification on their own.

The skill owns check selection, criterion-to-evidence matching, assessment of whether evidence still applies, and the verdict for a named scope. Acceptance criteria come from the owner’s request and applicable project requirements. Artifact standards, fixes, progress decisions, and approvals stay with their existing authorities. The [Better Skill Suite map](../MAP.md#relationships) defines the optional relationships.

## One request and one result

Every caller uses the same fields. A short request or result can express them in ordinary prose. Use the JSON fields below when the caller needs structured data.

| Format | Fields |
| --- | --- |
| Request | `scope` names the verdict boundary. `target` identifies the deliverable or state to judge. `criteria` lists `id`, `requirement`, and the boolean `required` for each criterion, with `source` when it helps establish authority. Optional `prior_evidence` lists evidence items with the `criterion_id` each item could support. |
| Result | `scope` and `target` identify what was judged. `verdict` is `pass`, `fail`, or `incomplete`. `results` contains one row per criterion with `id`, `status`, and `evidence`. A `note` explains any blocked or unverified row. |

Each JSON document is an object. `criteria`, `results`, `evidence`, and optional `prior_evidence` are arrays of objects. Each row has an `evidence` array: nonempty for `pass` and `fail`, otherwise possibly empty with a required `note`. Other fields are nonempty strings except boolean `required`. Unknown field names are invalid. The checker compares scope, target, and IDs exactly. Use the [change target format](../MAP.md#change-target) and observe actual state separately. Each `prior_evidence` item refers to a request criterion. If used, copy or cite the observation in the corresponding result row.

Each evidence item records the `observed_target`, `source`, and `observation`. Include the command, working directory, outcome, and relevant environment in the source or cited run record for executable checks. For manual checks, cite the inspected location and report what was observed. If evidence from a different target applies, preserve its original target and add an `equivalence_reason` detailing why it supports this one. Judge scope, criterion, inputs, configuration, and environment before reusing evidence. The same fields cover manual observations, executable checks, and prior evidence regardless of which skill requests the verdict.

This section is the canonical contract. If a skill supports structured verification, ship a verbatim build-time excerpt inside its package using the [provenance rule](../MAP.md#shared-formats). Update excerpts when the canonical contract changes. Small inline checks need only the fields relevant to the reader.

| Criterion status | Meaning |
| --- | --- |
| `pass` | Applicable evidence supports the criterion. |
| `fail` | Applicable evidence contradicts the criterion. |
| `blocked` | A prerequisite, capability, or approval needed for this check is unavailable. This status applies to required and advisory criteria. Describe what would unblock it. |
| `unverified` | The check has yet to run or available evidence is inconclusive. Identify the outstanding check. |

For required criteria, any failure makes the overall verdict `fail`. Otherwise, a blocked or unverified required criterion makes it `incomplete`. Every required criterion must pass for an overall `pass`, and the request must include at least one required criterion. Report advisory findings without changing the verdict.

For example, `CSV-1` blocked by an unavailable fixture needs a row-level note and can have empty evidence. An observation for `repo:R@<full-revision>:clean` cited for `repo:R@<full-revision>:snapshot:worktree:<tree-id>` needs a justified equivalence reason. Substitute the actual full revision and Git tree ID.

## Workflow and components

1. **Agent** matches the requested scope and criteria to authoritative requirements and names any required behavior outside the scope being judged. Gate criteria need adopted provenance. Flag ambiguous criteria as unverified and seek clarification. Observe the actual target, including mutable state.
2. **Agent and code** use the smallest credible check. Where safe and cheap, demonstrate a regression check against the pre-fix target. Otherwise record the coverage limit. Isolate or observe state-changing checks and bind observations to the actual target. Recheck after changes where equivalence cannot be established. Keep conflicting observations. A credible, applicable counterexample to a deterministic requirement makes the criterion `fail` even if another run passes. Mark it `unverified` when unresolved applicability or reliability makes the evidence inconclusive.
3. **Agent** re-observes the target before reporting. Keep the original request and any result bound to the original target. Use only evidence applicable to that target and mark gaps `unverified`. If the target moved and needs a verdict, create a fresh request for the new target, reuse applicable evidence, and recheck the gaps. Keep authorized decisions to proceed separate from the verdict. Use the checker for structured handoffs. Put gate or checkpoint evidence on the reachable task surface required by the [saved-state rule](../MAP.md#saved-state).

The future `SKILL.md` carries the workflow, triggers, status rules, and dispatch to references. The core needs ordinary file access and whatever tools the task’s checks require. Claude and Codex may surface tool results or approvals differently. Read those observations through the available interface and use the same contract. If a capability is absent and an authorized equivalent cannot establish the criterion, mark that criterion blocked.

| Component | Use it when |
| --- | --- |
| `references/manual-evidence.md` | A criterion requires inspecting documentation, comparing artifacts, or observing behavior manually. Show how to cite what was observed and mark inaccessible checks. |
| `references/reusing-results.md` | Prior evidence comes from another target, checkout, or environment. Cover dirty files, changed dependencies, incompatible configuration, and narrow findings that still apply. |
| `scripts/check_report.py REQUEST RESULT` | Validate the declared JSON shapes above, including unknown fields, one or more required criteria, `prior_evidence` IDs, matching scope and target, and exactly one row per criterion. Check statuses, notes, evidence and equivalence fields, then compute and compare the overall verdict. |

Use Python 3.11+ standard library. Emit JSON `verdict` and field-level `findings` for every exit. `verdict` is the computed value on `0` and null on errors. Use `1` for invalid content and `2` for unreadable input under the [suite CLI convention](../MAP.md#shared-formats). The checker makes no writes and validates declarations only. Inspect manually if unavailable. Keep no skill-owned state. Small results can stay inline.

## End-to-end example

The owner asks to add NDJSON export and verify that every record occupies one line, a failed write leaves no partial destination file, and the README command works from a fresh checkout. The agent uses these as three required criteria scoped to the integrated change.

The agent receives two earlier functional test results and opens the reuse reference. The integrated write path changed, so the earlier results cannot establish the current behavior. The agent creates a request for the clean integrated revision and reruns both checks there. Both pass. Using the manual evidence reference, the agent identifies the exact README example, runs it as written in that checkout, and records the command and observed output.

For a handoff the agent checks the structured request and result with `check_report.py` and passes on the result with three evidence references. For a one-check follow-up, the agent can report “Pass. Ran the README command from a fresh checkout at the named revision and got the documented NDJSON output.” Both routes work using the request, project files, and test runner alone.

## Build acceptance

- On Claude and Codex with this skill installed alone, the agent verifies a small task inline and a multi-criterion handoff using the same request and result fields.
- An unrelated green check, a worker’s bare success claim, a stale target, and blocked execution each fail to establish a pass. A relevant failed check produces a failure, and a failed advisory check leaves a supported required verdict intact.
- Equivalent prior evidence can be reused with a concrete reason. A changed check dependency or an unverified combined target yields a rerun or an explicit gap.
- Fixtures cover missing required criteria, unknown fields and prior-evidence IDs, evidence mismatch, aggregation, and null verdicts on errors. After a target change during checking, a plan gate rejects the old result and accepts a passing result from the fresh, matching request. Conflicting observations retain the failed run. A credible partial-file counterexample yields `fail`, while an apparent failure of unresolved reliability yields `unverified`. Compare unsupported claims and rerun effort with ordinary checks.

## Owner decisions

- **When should structured handoffs be required?** Recommend them where a material gate needs machine-readable evidence or an agent handoff will rely on multiple criteria. Accept an inline result for small tasks and existing project evidence with equivalent traceability.
- **When should a prior result be rerun even if it still applies?** Recommend letting project policy require independent reruns for designated gates. In ordinary cases, reuse demonstrably equivalent evidence.
