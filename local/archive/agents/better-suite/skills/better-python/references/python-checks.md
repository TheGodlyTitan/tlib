# Python checks

## Selecting

Use the commands the project documents or CI runs, with the project's own
interpreter and configuration. Do not add a tool the project does not use.

| Change | Run |
|---|---|
| Any code | The configured linter on the touched files |
| Annotations or signatures | The configured type checker at its configured scope, since callers elsewhere can break |
| Behavior | The tests that cover it |
| Formatting | The configured formatter in check mode, only on touched files |
| Syntax or library choice near the version limit | Tests on the oldest supported version |

A type checker's scope in configuration may be narrower than the files you
changed. Confirm they are included before citing a clean run.

Before a test run, check for markers or directories that reach a network, a paid
service or production. Do not run those without authorization.

## Overrides

Read the comment beside an ignored rule before judging it. Projects often disable
a rule because it conflicts with a deliberate convention. Keep per-file and inline
exceptions unless the change removes their reason.

Assertions vanish under `python -O`, so keep side effects and
required validation out of `assert`.

## Existing findings

1. Run the same command, interpreter and configuration on the unchanged baseline,
   in a separate worktree if the current one is dirty.
2. Compare by rule and location, allowing for moved lines.
3. Fix what the change introduced. Report older findings and leave them alone.

## Reading the result

- A check on a newer interpreter does not establish support for an older one.
- "No issues" from zero matched files is not a pass. Confirm files were checked.
- If a tool is missing, inspect the code and name the check that did not run.
