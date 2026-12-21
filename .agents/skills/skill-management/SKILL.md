---
name: skill-management
description: >
  How this project finds, writes, validates, tests, maintains and retires
  Agent Skills. Use when creating a skill, editing or reviewing an existing
  one, changing a skill's description or workflow, trimming a skill that
  teaches what the model already knows, splitting or merging overlapping
  skills, wiring a deterministic check into scripts, moving rules out of
  AGENTS.md or CLAUDE.md into a skill, or retiring one. Also use when asked
  where a rule belongs -- skill, project docs, linter or AGENTS.md -- whether
  a skill is worth keeping, or how to test that a skill actually improves the
  agent's output.
metadata:
  version: "2.0.0"
---

# Skill Management

A skill prescribes how the agent must perform a task. It is not a tutorial and
not a second copy of the project documentation. Model intelligence is an
existing dependency: spend the instruction budget only where behaviour would
otherwise be wrong.

This skill governs the skills themselves -- their content, structure,
validation, testing and lifecycle. It does not decide what any individual
skill's subject matter should be.

## Layout

```text
<skill-name>/
├── SKILL.md       # Required. Frontmatter, standards, workflow. Under 500 lines.
├── references/    # Read on demand.
├── scripts/       # Executed, with a test_ sibling beside each rule-bearing one.
└── assets/        # Copied, not read.
```

One fact, one home. `references/` is read, `assets/` is copied, `scripts/` is
executed, and project documentation is cited rather than copied.

## Routing

| Doing | Read |
|---|---|
| Deciding whether an instruction earns its place | `references/knowledge-separation.md` |
| Proving a skill changes the agent's output | `references/testing.md` |
| Drafting a new `SKILL.md` | `assets/skill-template.md` |

## Standards

Every skill in this project satisfies all of these. A review that cannot point
at each one has not happened.

- **Purpose.** One sentence names the mistake it prevents or the result it
  produces. No sentence, no skill.
- **Scope.** One subject, stated with its exclusions. What the skill does *not*
  own is written down, so the next agent does not fill the gap with invention.
- **Trigger.** The `description` names the concrete words a prompt would
  contain, and does not compete with another skill's description for the same
  prompt.
- **Standards before workflow.** What must be true of the result is separable
  from the steps that get there. A reader checking a diff needs the first and
  not the second.
- **Determinism.** Anything a script can decide is in `scripts/`, not prose.
- **Single authority.** No requirement appears in two places.
- **Progressive disclosure.** `SKILL.md` carries the workflow and the rules;
  detail lives in `references/`, loaded by the routing table. Moving redundant
  model knowledge into a reference is not disclosure -- delete it instead.
- **Minimalism.** No instruction can be removed without changing the output,
  dropping a mandatory policy, or losing an approval boundary.
- **Portability.** No machine paths, usernames or secrets. Project-specific
  constraints are legitimate in a project-scoped skill; a hardcoded absolute
  path is not.
- **Testability.** Success and failure are observable conditions, not
  intentions.

## 1. Find

Audit, in this order, and report what was unavailable rather than inventing
findings:

1. **Repeated corrections.** "Do it this way instead", recurring across
   sessions or review comments.
2. **Repeatable multi-step work.** Checklists and command chains run across
   tasks.
3. **Rules in global context.** `AGENTS.md`, `CLAUDE.md`, runbooks. A rule that
   applies to *some* tasks is paying global context rent; move it into a skill.
4. **Knowledge gaps.** Decisions and constraints the agent cannot infer from
   the model or the repository.

Frequency and difficulty are not reasons to create a skill. Require behavioural
control, deterministic automation, or a measured reliability gain. Report
candidates with: proposed name, trigger scenario, the gap and its evidence, the
expected behavioural change, and which steps are code rather than prose.

## 2. Build

1. Copy `assets/skill-template.md`.
2. **Frontmatter.** `name` is 1-64 characters, lowercase with single hyphens,
   and equals the directory name. `description` is under 1,024 characters and
   states what the skill does *and* when to trigger it.
3. Apply `references/knowledge-separation.md` to every substantive line.
4. **Assign each step an executor** -- owner, agent, or code. Implement every
   code step as a script and state its invocation, expected output and failure
   handling in `SKILL.md`.
5. Write imperatives that can be checked. Define the stop and approval
   conditions.

## 3. Verify

Run in order. A later level does not excuse a skipped earlier one.

1. **Structure.** `scripts/check_skill.py`, below. Resolve every error; judge
   every warning rather than silencing it.
2. **Scripts.** Run each script against a valid input, an invalid input and an
   edge case. Confirm a non-zero exit and a message that names the file and the
   rule. Run its `test_` sibling.
3. **Routing.** Three prompts that must load the skill, three near-misses that
   must not.
4. **Behaviour.** The real task, with the skill and without it:
   `references/testing.md`. Required for a new skill, a changed workflow, or
   any trim.

Report blocked or inconclusive levels explicitly. An unverified skill is not
described as verified.

## 4. Change

Change a skill on evidence: an observed failure, a changed requirement, a
measured inefficiency, or a new capability. Better wording is not evidence.

- **Extend** when the new material shares the existing triggers. **Split** only
  when a second trigger set fires independently of the first -- a second skill
  the agent must remember to load is a reliability cost.
- **Merge** two skills whose descriptions compete for the same prompt. They
  already fire unpredictably.
- **Trim** against `references/testing.md`, not against taste. Removing an
  instruction is a behavioural change and is tested as one.
- Record the version in `metadata.version`. Never in a filename: a `SKILL_v2.md`
  beside `SKILL.md` creates two authorities over one rule set.
- After any `description` edit, rerun level 3. After any workflow edit, rerun
  levels 1 and 4.

## 5. Retire

Delete the directory in its own change set and update every reference to it in
the same commit, including hooks and settings. A superseded skill left in place
still loads, and the agent obeys whichever it read last. Move the record to
`local/`, not to a sibling directory of the live skills.

## Scripts

Stdlib only, no project imports, and no path in them assumes this repository --
every target is an argument. Run from the repository root.

| Script | Checks | Self-check |
|---|---|---|
| `scripts/check_skill.py` | Frontmatter, name/directory match, layout, broken file and skill references, uncited resources, untested scripts | `scripts/test_check_skill.py` |

```bash
python .agents/skills/skill-management/scripts/check_skill.py .agents/skills
python .agents/skills/skill-management/scripts/check_skill.py .agents/skills --strict --cost
python -I .agents/skills/skill-management/scripts/test_check_skill.py
```

A target is a skill directory or a directory of them. Exit 0 is clean, 1 is a
finding, 2 is a path with no `SKILL.md` under it. Warnings alone exit 0;
`--strict` fails on them too. `--cost` reports each file's share of context,
splitting the always-loaded `SKILL.md` from the on-demand references -- use it
before arguing that a skill is too large, and after trimming one.

## Done when

- `check_skill.py` exits 0 on the skill, and its scripts' self-checks pass.
- Routing was measured against positive and near-miss prompts, not assumed.
- A new skill, a changed workflow or a trim has `references/testing.md`
  evidence behind it, or an explicit statement of why it was skipped.
- Owner approval is held for anything that changes a mandatory policy, an
  approval boundary, or which skill owns a subject.
