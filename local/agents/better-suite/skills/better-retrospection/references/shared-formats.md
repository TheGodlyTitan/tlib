# Shared formats

Generated from the suite design. Change the source, not this copy.

## Shared formats

<!-- MAP.md # Shared formats @ sha256:7389ca565dc0b8a6461985e94e45a12d1edb0c7f97b0ce5d816113b04ef337d2 -->

A format is defined once. Short handoffs may use prose with the same semantics. For structured handoffs, include only the needed format and reachable sources. At build time, ship required excerpts verbatim inside the package. Better Skills records their canonical source revisions and checks the packaged text in its build record. Design links do not become runtime links to siblings. Fields are required unless marked optional. IDs and references are nonempty strings. Use a stable `project_id` from project configuration or the task system across worktrees and agents. Reuse the task system’s `task_id`, or assign one and record it on the task surface. Qualify exported criterion and finding references with project and task context when applicable. Keep local IDs readable and stable while their meaning is unchanged.

Suite CLIs use `0` for success, `1` for invalid content or a missing requested record, `2` for an invocation that could not run or read its input, and `3` for a state conflict. Keep tool-specific payloads. A CLI with a `status` field uses `ok`, `invalid`, `unavailable`, or `conflict` accordingly.

## Knowledge entry

<!-- MAP.md # Knowledge entry @ sha256:b85c06ebbd50ae9dcc3d10a791aef9720eb0f24302c7463540a016016a6e9fce -->

Better Memory owns the knowledge entry. A candidate has `statement`, `scope` (`global`, `project`, or `task`), `confidence` (`supported` or `provisional`), and one or more `source_refs`. Project and task scopes require `project_id`. Task scope also requires `task_id`. Other scope keys are omitted. Optional `applicability` records use conditions. Optional UTC `verified_at` records a documented evidence check, distinct from editing. Storage assigns `id`, positive integer `revision` starting at 1, UTC `created_at` and `updated_at`, and `state` (`active`, `provisional`, or `archived`). Only active entries appear by default. Archived entries have a `reason` and require explicit history access within authorized scope. Source references keep their own access controls. Execution state stays with the task.
