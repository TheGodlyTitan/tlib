# Shared formats

Generated from the suite design. Change the source, not this copy.

## Change target

<!-- MAP.md # Change target @ sha256:8a3fea531eb8181386754827da7bd3e91cf2d3905e612fd9ebd51afa994f386c -->

Better Git owns the Git handoff. It has `repository_ref`, `workspace_ref`, full `base_revision`, and `target`. A clean target is `repo:<repository-id>@<full-candidate-revision>:clean`. A dirty target is `repo:<repository-id>@<full-candidate-revision>:snapshot:<view>:<tree-id>`, where `view` is `staged` or `worktree` and `tree-id` is the full Git tree ID. For dirty state, `artifact_ref` points to the tree and recorded scope. Use `sha256:<hex-digest>` for a single file outside Git or an immutable artifact revision for another non-Git target. Better Git defines how to produce these IDs.
