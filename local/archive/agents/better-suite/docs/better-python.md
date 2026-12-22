# Better Python

Better Python applies the conventions and language checks appropriate to the code a task touches. Use it for Python implementation or convention assessment where no project skill covers the work, or when asked to fill a gap. A project Python skill leads where present.

## Case, scope, and trigger

An agent can use a modern typing construct in a package whose declared runtime is older, or run a default formatter that rewrites alignment the project deliberately preserves. These are specific convention failures. Better Python owns portable Python implementation guidance and the choice of language checks under project policy. Refactoring owns the method for changing structure while preserving behavior. Writing owns general prose standards. Python controls Python docstring syntax and domain conventions. The task’s owner sets intended behavior, and Verification owns criterion verdicts. Skip this skill for no-code planning, general prose revision, or unrelated files.

Absorb portable guidance only. Keep the workspace `python-standards` skill as the project authority with its checkers at their current paths. If they move later, inventory and update all consumers, including `.github/workflows/ci.yml` and `.claude/settings.json`, before retiring any paths. The build needs a short workflow, references, and fixtures across projects with different runtimes or tooling. Configured project tools already cover many choices. Focus the portable layer on gaps.

## Workflow and components

1. **Agent** reads the relevant project Python rules and configuration, supported runtime declaration, and nearby patterns. Resolve which checks and conventions apply to the touched surface. If sources conflict materially, report the conflict and follow the authoritative project decision. Avoid sweeping unrelated files.
2. **Agent** writes or inspects the change within those constraints. Preserve public signatures and established error behavior unless the task authorizes a change. Use syntax and APIs compatible with the declared runtime. Write docstrings according to project rules, preserving conditions and using terms the caller recognizes.
3. **Agent and code** run project checks on the touched scope. Where a compatible baseline is available, distinguish existing findings from observed deltas; otherwise report unknown provenance. Return tool, interpreter version, configured analysis target, command, code target, and outcome as [verification evidence](../MAP.md#verification-request-and-result). Ground compatibility claims in supported-runtime tests or suitable compatibility checks and report remaining limits.

The future `SKILL.md` carries the precedence rule and touched-scope workflow. Load `references/interfaces-and-types.md` for changed annotations, exports, signatures, and runtime compatibility. Load `references/python-checks.md` when selecting necessary format, lint, type, or test checks and interpreting project overrides. Use existing project and language tools instead of wrapping them in a new script. Keep no separate state. The same files and command outputs are usable from either host. If tools are unavailable, inspect the touched code and identify the checks that could not run. The [map](../MAP.md#relationships) defines optional exchanges. With no other skills, the agent can still apply the project rules and report directly.

## End-to-end example

Parser and retry-logger workers use the same project rules. The parser worker chooses an annotation compatible with the declared runtime. The logger worker compares findings with the unchanged candidate baseline and leaves existing unrelated warnings alone. Both return commands, interpreters, analysis targets, and observed deltas. A check run on a newer runtime carries that limit into the parent’s integration assessment.

## Success criteria

- Fixtures with different supported runtimes or formatter rules produce project-appropriate edits and commands.
- Compare baseline and changed findings on the same runtime and configuration. Report interpreter and analysis targets, existing failures and missing checks. Compare wrong-runtime choices and rework against normal project instructions.
- Structural-change methods and functional acceptance remain outside the convention checker’s scope. The successor does not erase local `python-standards` requirements during migration.

## Owner decision

**How much default style should ship?** Recommend a short fallback for compatibility and scoped changes. Let project rules and configured tools decide formatting, typing strictness, and repo-specific documentation conventions.
