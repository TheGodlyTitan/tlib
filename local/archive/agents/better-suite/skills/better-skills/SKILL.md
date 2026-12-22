---
name: better-skills
description: >
  Designs, packages, evaluates, migrates and retires agent skills. Use when
  creating a skill, changing what a SKILL.md makes the agent do, editing a
  description or trigger, splitting or merging skills, replacing an old skill,
  checking a package for broken references, testing whether a skill fires and
  helps, or deciding whether a rule belongs in a skill, project docs, a linter
  or a script. Not for wording-only edits that leave behavior and triggers
  alone.
metadata:
  version: "1.0.0"
---

# Better Skills

A skill earns its place by changing what an agent does in a case where it would
otherwise go wrong. Start from that case.

## Workflow

### 1. Justify the change (Agent, then Owner)

- State the failure, its evidence and the behavior wanted instead.
- Reproduce the failure against the current setup when possible.
- Find who already owns the rule. Extend an existing skill when the new material
  shares its triggers. Split only when a second set of triggers fires on its own.
- Put each rule where it works best:

| Rule | Place |
|---|---|
| Can be decided mechanically | Script, linter or test |
| Applies to every task | Always-loaded project instructions |
| Fact about the project | Project docs, which a skill can cite |
| Judgment or workflow for certain tasks | Skill |

The owner authorizes a new skill, a material behavior change or a retirement.

### 2. Write the package (Agent)

- Keep an instruction only if removing it would change a decision, drop a
  constraint or approval, or bring back an observed failure. Do not teach what the
  model already knows.
- Write imperatives that can be checked. Say who acts in each step: Owner, Agent
  or Code.
- Keep `SKILL.md` to the common path. Move situational detail to `references/`,
  and name the moment to load each file.
- Use a script for repeatable mechanical work. State its invocation, output, exit
  codes and fallback.
- Follow the project's prose guidance. Without any, write plainly and preserve
  every condition and literal.
- Remove usernames, machine paths, secrets, and project names or commands that a
  portable skill should not carry.

Read `references/packaging.md` for a new package, a host difference or a
migration.

### 3. Check the structure (Code)

`python <skill-dir>/scripts/check_package.py PACKAGE [--suite]`

It checks front matter and every reachable local reference, without running
packaged content. `--suite` also requires a `better-<word>` name. Output is JSON
`findings`. Exit 0 means no errors, though there may be warnings. Exit 1 means
errors. Exit 2 means the package or PyYAML is unavailable, so inspect by hand. Run
the project's and the host's own validators too. Run each script's tests on valid,
invalid and edge inputs.

### 4. Evaluate the behavior (Agent)

Structure alone never shows that a skill works. Match the effort to the change:

| Change | Check |
|---|---|
| Typo | Structure |
| Reference edit | Links, and the behavior it affects |
| `description` edit, however small | Routing |
| Workflow change or new skill | Routing, behavior and a baseline |
| Replacement of another skill | All of these, plus its known failures, on every intended host |

Read `references/evaluation.md` before testing a trigger, a workflow or a
migration.

### 5. Record and release (Agent, then Owner)

- Keep one build record: the exact package tested, its digest or revision, the
  checks and outcomes by host, and what was not covered.
- If the package copies shared text, check for missing and stale copies against
  the source.
- Confirm that the installed package is the one that was tested.
- Report an untested skill as untested. If another agent will judge it, use
  `references/shared-formats.md`.

## Boundaries

- Never let two skills with competing triggers stay active.
- Keep a replaced skill restorable until its trial ends.
- Finding defects in a skill on request is a review. Editing only its wording is
  writing work.
