# Better Refactoring

Better Refactoring changes the structure of working code while preserving its agreed observable behavior. Use it when reorganizing a module, consolidating duplicate logic, or extracting a safer boundary. It gives the agent a method for making and checking small transformations without folding unrelated behavior changes into the cleanup.

## Case, scope, and trigger

Deduplicating two functions can merge distinct exceptions their callers rely on. Refactoring owns structural moves, preserved behavior, and reversibility. Python owns conventions, Performance owns measurement, and Verification judges preservation. Load for material moves such as extracting shared logic across error paths, including within feature work. Skip routine renames and simple extractions with adequate checks. Route intentional behavior changes to the acting workflow.

Workspace `python-standards` overlaps on language-specific cleanup. Keep those rules with Python. The implementation needs a short workflow and a reference on high-risk transformations. Maintain fixtures for exception, ordering, and side-effect preservation. The strongest case against a standalone skill is that clear scope plus ordinary regression checks suffice for simple renames or extractions. The design earns its cost on changes where choosing the wrong transformation order makes a regression hard to find.

## Workflow and components

1. **Agent** names the behavior boundary and identifies public and relevant internal consumers. Use task requirements and project tests or observations to capture current results, errors, ordering, and side effects when applicable. Resolve deliberate deviations with the owner. Where the scope is an optimization, keep functional invariants explicit and leave performance evaluation to its owner.
2. **Agent and code** establish the baseline and record existing failures and flaky observations. Characterize high-risk gaps. Before each material move, capture an authorized, scoped restore point such as a commit or saved patch. Keep deliberate fixes separate.
3. **Agent and code** rerun affected checks on each candidate. Compare to the documented baseline and keep flaky behavior unproven. If necessary, isolate and undo only the run’s own move when safe and authorized. Preserve unrelated edits. If work stops, return the last checked state and remaining moves. Hand off surfaces, criteria, exact targets, evidence, and gaps through the [shared verification format](../MAP.md#verification-request-and-result).

The future `SKILL.md` carries this workflow. Load `references/behavior-boundaries.md` when merging different implementations or touching public interfaces, observable ordering, shared mutable state, or error paths. It supplies characterization cases and ways to split structural work. Existing test and comparison tooling does the mechanical work. A new generic refactoring script would need assumptions about the project and language. Keep no separate state. The [map](../MAP.md#relationships) defines optional exchanges. On either host, with no other skills, read project conventions and run the available tests. Missing baseline coverage is a reported limitation and a reason to keep risky transformations small.

## End-to-end example

Profiling identifies repeated normalization in a Python export path. The agent establishes an ordering baseline and reads the behavior-boundary reference because two callers have distinct error handling. It extracts the shared normalization while preserving the wrappers and their errors. The project’s Python conventions shape the implementation. Regression checks compare output order and error cases on the changed target. Performance can now remeasure the candidate under the original benchmark conditions.

## Success criteria

- Fixtures detect error, ordering, or side-effect regressions and distinguish existing failures from new evidence. A scoped reversal preserves concurrent or pre-existing edits. Compare regressions, reversal effort, and time with ordinary restructuring.
- The diff separates structural work from any deliberate behavior change. The handoff carries baseline and candidate references and the preserved invariants.
- A language convention can change how code is written without changing this skill’s method. Missing coverage is visible to the caller.

## Owner decision

**How much uncovered behavior blocks a refactor?** Require a baseline or characterization for material public or side-effect boundaries. Allow local reversible changes with documented limits where the risk is small.
