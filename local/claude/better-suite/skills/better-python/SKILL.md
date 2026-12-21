---
name: better-python
description: >
  Applies portable Python conventions and picks the right language checks for a
  change, in projects that have no Python skill of their own. Use when writing
  or editing Python there, when choosing typing or syntax for the oldest
  supported version, changing a public signature, or deciding which lint, type
  or format check to run. If the project ships its own Python standards skill,
  use that one instead.
metadata:
  version: "1.0.0"
---

# Better Python

The project's rules, configuration and supported runtime decide. This skill fills
the gaps and keeps a change inside the surface it was asked to touch.

## Precedence

1. Correct behavior at runtime.
2. The project's Python skill, written rules and enforced configuration.
3. The pattern in the surrounding module.
4. The defaults below.

If a project Python skill exists, load it and stop here unless it leaves a gap.
If two project sources conflict materially, report the conflict and follow the
one with authority.

## Workflow

### 1. Read the constraints (Agent)

Find the supported versions, such as `requires-python` and the CI matrix, the
configured tools and their settings, and nearby code that does something similar.
The interpreter on this machine is not the supported runtime.

### 2. Make the change (Agent)

- Use only syntax and APIs the oldest supported version has.
- Keep public signatures, return types and raised exceptions unless the task
  authorizes a change.
- Follow the project's formatter. If the project aligns code by hand or has no
  formatter, do not introduce one or run one with default settings.
- Convert only what you are already editing. Never sweep unrelated files.
- Add no dependency for what the standard library or an installed package does.
- Write docstrings in the project's style. State what callers rely on, and keep
  units, conditions and failure cases.

Read `references/interfaces-and-types.md` when changing annotations, exports or
signatures, or when the supported version limits a choice.

### 3. Check it (Agent and Code)

Run the project's own checks on the touched scope. Read
`references/python-checks.md` to select them, or when results include older
findings.

Report the tool, interpreter version, configured target version, command, files
checked and outcome. Separate new findings from existing ones. If there is no
baseline to compare with, say their origin is unknown. If a check could not run,
name it. For a structured handoff, use the evidence fields in
`references/shared-formats.md`.

## Boundaries

- Restructuring method, and whether behavior was preserved, are separate jobs.
- A clean lint or type check does not show that the code works.
- Do not loosen a configured rule or add a blanket ignore to pass a check.
