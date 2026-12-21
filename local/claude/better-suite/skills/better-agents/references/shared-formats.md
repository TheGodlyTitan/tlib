# Shared formats

Generated from the suite design. Change the source, not this copy.

## Shared formats

<!-- MAP.md # Shared formats @ sha256:7389ca565dc0b8a6461985e94e45a12d1edb0c7f97b0ce5d816113b04ef337d2 -->

A format is defined once. Short handoffs may use prose with the same semantics. For structured handoffs, include only the needed format and reachable sources. At build time, ship required excerpts verbatim inside the package. Better Skills records their canonical source revisions and checks the packaged text in its build record. Design links do not become runtime links to siblings. Fields are required unless marked optional. IDs and references are nonempty strings. Use a stable `project_id` from project configuration or the task system across worktrees and agents. Reuse the task system’s `task_id`, or assign one and record it on the task surface. Qualify exported criterion and finding references with project and task context when applicable. Keep local IDs readable and stable while their meaning is unchanged.

Suite CLIs use `0` for success, `1` for invalid content or a missing requested record, `2` for an invocation that could not run or read its input, and `3` for a state conflict. Keep tool-specific payloads. A CLI with a `status` field uses `ok`, `invalid`, `unavailable`, or `conflict` accordingly.

## One request and one result

<!-- docs/better-verification.md # One request and one result @ sha256:7fa717f0c622a2881e273b0bfd1b7de4ce16b74fec66c6e22a029e461c55b1f1 -->

Every caller uses the same fields. A short request or result can express them in ordinary prose. Use the JSON fields below when the caller needs structured data.

| Format | Fields |
| --- | --- |
| Request | `scope` names the verdict boundary. `target` identifies the deliverable or state to judge. `criteria` lists `id`, `requirement`, and the boolean `required` for each criterion, with `source` when it helps establish authority. Optional `prior_evidence` lists evidence items with the `criterion_id` each item could support. |
| Result | `scope` and `target` identify what was judged. `verdict` is `pass`, `fail`, or `incomplete`. `results` contains one row per criterion with `id`, `status`, and `evidence`. A `note` explains any blocked or unverified row. |

Each JSON document is an object. `criteria`, `results`, `evidence`, and optional `prior_evidence` are arrays of objects. Each row has an `evidence` array: nonempty for `pass` and `fail`, otherwise possibly empty with a required `note`. Other fields are nonempty strings except boolean `required`. Unknown field names are invalid. The checker compares scope, target, and IDs exactly. Use the change target format and observe actual state separately. Each `prior_evidence` item refers to a request criterion. If used, copy or cite the observation in the corresponding result row.

Each evidence item records the `observed_target`, `source`, and `observation`. Include the command, working directory, outcome, and relevant environment in the source or cited run record for executable checks. For manual checks, cite the inspected location and report what was observed. If evidence from a different target applies, preserve its original target and add an `equivalence_reason` detailing why it supports this one. Judge scope, criterion, inputs, configuration, and environment before reusing evidence. The same fields cover manual observations, executable checks, and prior evidence regardless of which skill requests the verdict.

This section is the canonical contract. If a skill supports structured verification, ship a verbatim build-time excerpt inside its package using the provenance rule. Update excerpts when the canonical contract changes. Small inline checks need only the fields relevant to the reader.

| Criterion status | Meaning |
| --- | --- |
| `pass` | Applicable evidence supports the criterion. |
| `fail` | Applicable evidence contradicts the criterion. |
| `blocked` | A prerequisite, capability, or approval needed for this check is unavailable. This status applies to required and advisory criteria. Describe what would unblock it. |
| `unverified` | The check has yet to run or available evidence is inconclusive. Identify the outstanding check. |

For required criteria, any failure makes the overall verdict `fail`. Otherwise, a blocked or unverified required criterion makes it `incomplete`. Every required criterion must pass for an overall `pass`, and the request must include at least one required criterion. Report advisory findings without changing the verdict.

For example, `CSV-1` blocked by an unavailable fixture needs a row-level note and can have empty evidence. An observation for `repo:R@<full-revision>:clean` cited for `repo:R@<full-revision>:snapshot:worktree:<tree-id>` needs a justified equivalence reason. Substitute the actual full revision and Git tree ID.
