---
name: better-refactoring
description: >
  Changes the structure of working code in small checked moves while preserving
  its observable behavior. Use when asked to refactor, restructure, extract,
  consolidate duplicated logic, split a module or untangle dependencies,
  especially across error handling, ordering, shared state or a public
  interface. Not for routine renames, intended behavior changes, or speed work
  without a structural job.
metadata:
  version: "1.0.0"
---

# Better Refactoring

Two pieces of code that look alike may differ where it matters. Establish what
must stay the same before moving anything.

Skip this for a rename or simple extraction that existing checks already cover.

## Workflow

### 1. Draw the boundary (Agent)

- Find public and relevant internal consumers.
- List what must not change: results, exceptions, ordering, side effects, and the
  number of external calls where they cost something.
- Take an intended deviation to the owner before starting.

Read `references/behavior-boundaries.md` when merging different implementations,
or touching a public interface, observable ordering, shared mutable state or an
error path.

### 2. Establish a baseline (Agent and Code)

- Run the checks that cover the boundary on the unchanged code. Record existing
  failures and flaky results.
- Add a characterization check where a risky behavior has none. For a public or
  side-effect boundary, do this before the move. For local, reversible changes, a
  stated limit is enough.

### 3. Move in small steps (Agent and Code)

- Before each material move, make a restore point limited to your own changes,
  such as an authorized commit or a saved patch.
- Make one kind of move at a time, and rerun the affected checks after it.
- Compare with the baseline. A flaky result proves nothing either way.
- If a step breaks something, undo that step before trying another. Undo only your
  own edits.

Keep behavior changes out, including fixes for bugs you notice. Report them, or
make them in a separate change if they are authorized.

### 4. Hand over (Agent)

Return what changed, the behaviors preserved, the baseline and candidate targets,
the checks on each, existing failures, and what is not covered. If you stopped
early, give the last checked state and the remaining moves. Use
`references/shared-formats.md` for a structured handoff.

## Boundaries

- Language conventions shape how code is written, not this method.
- For an optimization, preserve behavior here and leave measurement to the
  performance work.
- Do not widen the refactor to neighboring code because it could also be better.
