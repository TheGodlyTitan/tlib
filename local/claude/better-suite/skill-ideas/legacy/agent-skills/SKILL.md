---
name: agent-skills
description: >
  How this project finds, writes, organizes, reviews and tests Agent Skills.
  Use when auditing a workflow for skill candidates, creating a skill from
  scratch, splitting or retiring an existing skill, refactoring AGENTS.md or
  CLAUDE.md rules into a skill, trimming a skill that teaches what the model
  already knows, wiring a deterministic check into scripts, or reviewing and
  testing a skill for spec compliance, trigger isolation and reliability.
  Also use when asked where a rule belongs -- skill, project docs, linter or
  AGENTS.md -- or whether a skill is worth keeping.
metadata:
  version: "2.0.0"
---

# Agent Skills

A skill prescribes how the agent must perform a task. It is not a tutorial,
and it is not a place to restate what the project documentation already says.
Treat model intelligence as an existing dependency and spend the instruction
budget only where behavior would otherwise be wrong.

## Layout

```text
<skill-name>/
├── SKILL.md          # Required: YAML frontmatter + workflow and rules (target < 500 lines)
├── scripts/          # Optional: Deterministic checks, scaffolders, and their test_ siblings
├── references/       # Optional: Schemas, style guides, procedures the agent reads on demand
└── assets/           # Optional: Boilerplate the agent copies
```

Put a fact in exactly one place. `references/` is read, `assets/` is copied,
`scripts/` is executed, and project documentation is cited rather than copied.

## Routing

| Doing | Read |
|---|---|
| Deciding whether an instruction earns its place | `references/knowledge-separation.md` |
| Testing a skill beyond its structural check | `references/testing.md` |
| Drafting a new `SKILL.md` | `assets/skill-template.md` |

## 1. Finding skills

Audit these sources in order:

1. **Repeated prompt corrections.** Recurring "do it this way instead" feedback in available chat logs and PR review comments: preferred libraries, naming rules, error wrappers.
2. **Multi-step repeatable workflows.** Checklists, scaffolding sequences, or CLI chains run across tasks.
3. **Codebase standards.** `AGENTS.md` / `CLAUDE.md`, internal wikis, architectural runbooks. Extract rules that apply only to certain tasks so global context stays lean.
4. **Knowledge gaps.** Decisions, constraints, implementation preferences and workflow requirements the agent cannot reliably infer from model knowledge or project context.
5. **Prior retrospectives.** Findings the `agent-retrospective` skill routed to "existing or new skill", especially those recurring across sessions.

Do not propose a skill because a task is common or technically complex. Require
meaningful behavioral control, deterministic automation, or improved execution
reliability. Report unavailable evidence rather than inventing findings.

Output a prioritized candidate list with: proposed `name`; trigger scenario;
knowledge gap and supporting evidence; intended workflow or standard and the
expected behavioral improvement; Owner-Agent-Code step mapping and required
deterministic scripts.

## 2. Writing skills

1. **Start from `assets/skill-template.md`** and populate each applicable section. If it is unavailable, report that and use the layout above.
2. **Spec-compliant frontmatter.**
   - `name`: 1-64 characters, lowercase alphanumeric and single hyphens, matching the parent directory name; no leading, trailing or consecutive hyphens.
   - `description`: non-empty, up to 1,024 characters. State what the skill does and when to trigger it, using the concrete words a prompt would contain.
3. **Apply the admission criteria and removal test** in `references/knowledge-separation.md` to every substantive instruction.
4. **Progressive disclosure.** Keep `SKILL.md` to workflow steps and core rules. Move schemas, long procedures and necessary long examples to `references/`; boilerplate to `assets/`. Relocating redundant model knowledge is not progressive disclosure -- delete it.
5. **Assign an executor to each step** -- Owner (approval and decisions outside delegated authority), Agent (reasoning, judgment, discovery), Code (deterministic execution and verification). Implement deterministic steps as scripts and specify invocation, expected output and failure handling in `SKILL.md`.
6. **Write actionable imperatives.** "Use `zod` for request validation; do not use `yup`", not "write clean validation". Define explicit stop, approval and verification conditions.

## 3. Organizing skills

- **Scope by audience.** A rule that governs this repository belongs in a project skill under `.claude/skills/`. A rule that governs the agent everywhere belongs in the user-level skill directory. Never duplicate one into the other.
- **One subject per skill.** Split when a skill accumulates a second trigger set that fires independently of the first. Extend rather than split when the new material shares the existing triggers; a second skill the agent must also remember to load is a reliability cost.
- **Keep descriptions disjoint.** Two skills whose descriptions compete for the same prompt fire unpredictably. Before adding a skill, read the descriptions of the existing ones and state which prompts route to the new skill and which stay with the old.
- **Check the namespace.** A project skill named the same as an installed plugin namespace is legal but ambiguous in conversation. Prefer a name no plugin already claims, or confirm the collision with the owner.
- **Retire supersession, do not stack it.** When a new skill subsumes others, delete the superseded directories in a dedicated change set and update every reference to them. Leaving the old skill in place means both load and the agent obeys whichever it read last.
- **Version in frontmatter `metadata.version`, never in a filename.** A `SKILL_v*.md` beside `SKILL.md` creates two authorities over the same rules; git holds the history.

## 4. Reviewing skills

- [ ] **Deterministic logic in scripts.** Regex checks, scaffolding and validation are executable, not prose.
- [ ] **Workflow ordering.** Steps are dependency-safe (validate -> generate -> verify).
- [ ] **Portability.** No hardcoded local paths, usernames or secrets. Legitimate project-specific constraints stay, in explicitly scoped skills.
- [ ] **Trigger isolation.** The `description` does not collide with another skill or restate universal `AGENTS.md` rules.
- [ ] **Cross-model resilience.** No brittle, model-specific prompt hacks.
- [ ] **Model-knowledge redundancy.** The skill does not teach concepts the target model already understands.
- [ ] **Instruction necessity.** Each substantive instruction meets an admission criterion.
- [ ] **Project-knowledge separation.** Project facts are retrieved from authoritative sources, not duplicated.
- [ ] **Single authority.** Each requirement has exactly one source of truth.
- [ ] **Minimalism.** No instruction can be removed without degrading the outcome or dropping a mandatory policy.
- [ ] **Decision specificity.** The skill prescribes which valid approach to use rather than explaining how the approaches work.
- [ ] **Authority boundaries.** Deterministic steps are delegated to code; unresolved policy decisions are reserved for the owner.

## 5. Testing skills

1. **Structure check.** Run `python scripts/check_skill.py <path-to-skill-dir> --strict`. It validates frontmatter, name-to-directory match, description length, packaging, bundled-resource references and relative links. Run `python scripts/check_infra.py --strict` to apply it across every skill under `.claude/skills/` in one invocation and add the checks a single skill directory cannot see: references crossing from one skill into another, from `.claude/` into the rest of the repository, and from a historical record into either (the last never fails the build; it is reported `[STALE]`). If either script is unavailable, verify those manually and report the missing deterministic check. `scripts/test_check_skill.py` and `scripts/test_check_infra.py` self-check their checkers after any change to them.
2. **Script checking.** Execute every script in `scripts/` against valid inputs, invalid inputs and edge cases. Confirm non-zero exit codes and clear messages on failure. A skill whose scripts encode rules ships a `test_`-prefixed self-check beside them asserting each rule fires on a fixture that breaks it and stays quiet on one that does not.
3. **Trigger and routing evals.** Test 3-5 prompts against the `description`: positive prompts that must trigger it, and near-miss prompts that must not.
4. **End-to-end dry run.** Run the skill on a real task or fixture repository, inspect the diff against every rule in `SKILL.md`, and refine ambiguous steps.
5. **Baseline and ablation.** Follow `references/testing.md` when a skill's value over the model's default behavior is unproven, or when trimming instructions.

### Completion criteria

A skill is ready for approval when the applicable structural checks, script
tests, routing evals, dry runs and ablation evidence meet the predefined
acceptance criteria; review findings are resolved; and required owner decisions
are obtained. Report skipped, blocked or inconclusive evaluations explicitly.
Do not mark an untested skill as verified or merge it without approval.
