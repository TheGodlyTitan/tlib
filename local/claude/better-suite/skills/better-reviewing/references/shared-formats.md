# Shared formats

Generated from the suite design. Change the source, not this copy.

## Shared formats

<!-- MAP.md # Shared formats @ sha256:7389ca565dc0b8a6461985e94e45a12d1edb0c7f97b0ce5d816113b04ef337d2 -->

A format is defined once. Short handoffs may use prose with the same semantics. For structured handoffs, include only the needed format and reachable sources. At build time, ship required excerpts verbatim inside the package. Better Skills records their canonical source revisions and checks the packaged text in its build record. Design links do not become runtime links to siblings. Fields are required unless marked optional. IDs and references are nonempty strings. Use a stable `project_id` from project configuration or the task system across worktrees and agents. Reuse the task system’s `task_id`, or assign one and record it on the task surface. Qualify exported criterion and finding references with project and task context when applicable. Keep local IDs readable and stable while their meaning is unchanged.

Suite CLIs use `0` for success, `1` for invalid content or a missing requested record, `2` for an invocation that could not run or read its input, and `3` for a state conflict. Keep tool-specific payloads. A CLI with a `status` field uses `ok`, `invalid`, `unavailable`, or `conflict` accordingly.

## Change target

<!-- MAP.md # Change target @ sha256:8a3fea531eb8181386754827da7bd3e91cf2d3905e612fd9ebd51afa994f386c -->

Better Git owns the Git handoff. It has `repository_ref`, `workspace_ref`, full `base_revision`, and `target`. A clean target is `repo:<repository-id>@<full-candidate-revision>:clean`. A dirty target is `repo:<repository-id>@<full-candidate-revision>:snapshot:<view>:<tree-id>`, where `view` is `staged` or `worktree` and `tree-id` is the full Git tree ID. For dirty state, `artifact_ref` points to the tree and recorded scope. Use `sha256:<hex-digest>` for a single file outside Git or an immutable artifact revision for another non-Git target. Better Git defines how to produce these IDs.

## Review finding

<!-- MAP.md # Review finding @ sha256:0ea68aac044381d7fa23b040bbdf3347a126876b07d5548c327f89ab3ee807c2 -->

Better Reviewing owns a finding. It has `id`, `target`, `location`, `severity` (`blocking`, `major`, or `minor`), `observation`, `impact`, and `evidence_refs` (one or more). Optional `suggestion` describes a correction and optional `criterion_id` points to an adopted criterion. A confirmed failure of a required criterion in scope is blocking, as is a defect that makes progression unsafe. A major finding is a material defect with narrower impact. A minor finding is a local issue worth correcting. Keep the original finding and record disposition separately by ID. Prove a fix with a verification request on the repaired target.
