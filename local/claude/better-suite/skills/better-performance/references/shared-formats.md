# Shared formats

Generated from the suite design. Change the source, not this copy.

## Change target

<!-- MAP.md # Change target @ sha256:8a3fea531eb8181386754827da7bd3e91cf2d3905e612fd9ebd51afa994f386c -->

Better Git owns the Git handoff. It has `repository_ref`, `workspace_ref`, full `base_revision`, and `target`. A clean target is `repo:<repository-id>@<full-candidate-revision>:clean`. A dirty target is `repo:<repository-id>@<full-candidate-revision>:snapshot:<view>:<tree-id>`, where `view` is `staged` or `worktree` and `tree-id` is the full Git tree ID. For dirty state, `artifact_ref` points to the tree and recorded scope. Use `sha256:<hex-digest>` for a single file outside Git or an immutable artifact revision for another non-Git target. Better Git defines how to produce these IDs.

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
