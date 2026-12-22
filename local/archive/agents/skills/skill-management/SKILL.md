---
name: skill-management
description: Discover, draft, review, and test Agent Skills (SKILL.md). Use when auditing workflows for new skill candidates, creating a new skill from scratch, refactoring bloated AGENTS.md rules into skills, or reviewing and testing existing skills for spec compliance and reliability.
metadata:
  version: "1.1.0"
---

# Skill Lifecycle Playbook

Use this skill to manage the full lifecycle of Agent Skills: finding high-value candidates, writing clean `SKILL.md` files, reviewing them for portability and determinism, and testing them before rollout.

## Recommended Directory Structure

```text
<skill-name>/
├── SKILL.md          # Required: YAML frontmatter + core instructions (< 500 lines)
├── scripts/          # Optional: Deterministic checks, linters, and scaffolders
├── references/       # Optional: Detailed schemas, style guides, and SDK docs
└── assets/           # Optional: Boilerplate templates and static files to copy
```

---

## 1. Finding Skills

When asked to identify opportunities for new skills in a repository or workflow, audit these three sources in order:

1. **Repeated Prompt Corrections:** Review recent agent chat logs and PR review comments for recurring "do it this way instead" feedback (e.g., preferred libraries, naming rules, error wrappers).
2. **Multi-Step, Repeatable Workflows:** Look for checklists, scaffolding sequences, or CLI command chains run repeatedly across tasks.
3. **Codebase Standards & Conventions:** Inspect global `AGENTS.md` (or `CLAUDE.md`) files, internal wikis, and architectural runbooks. Extract domain-specific rules that only apply to certain tasks so global context stays lean.

Output a prioritized list of candidate skills with:
- Proposed `name` (lowercase, hyphens only)
- Trigger scenario (when it should activate)
- Whether deterministic `scripts/` should accompany it

---

## 2. Writing Skills

When drafting a new `SKILL.md`:

1. **Start from the Boilerplate:** Copy `assets/skill-template.md` as the starting structure and populate each section.
2. **Enforce Spec-Compliant Frontmatter:**
   - `name`: 1–64 chars, lowercase alphanumeric and hyphens only, matching the parent directory name.
   - `description`: Up to 1,024 chars. Explicitly state **what** the skill does and **when** the agent should trigger it using concrete keywords.
3. **Use Progressive Disclosure:**
   - Keep `SKILL.md` focused on workflow steps and core rules.
   - Move large schemas, API specs, or lengthy examples into `references/` (for reading) and reusable boilerplate into `assets/` (for copying).
4. **Write Actionable Imperatives:**
   - Use direct, testable rules ("Use `zod` for request validation; do not use `yup`") instead of vague advice ("Write clean validation").
   - Define explicit stop/verification conditions so the agent knows when the task is complete.

---

## 3. Reviewing Skills

Before approving or merging a skill, run through this review checklist:

- [ ] **Deterministic Logic into Scripts:** Are regex checks, file scaffolding, or validation steps written as executable scripts in `scripts/` rather than fragile prose instructions?
- [ ] **Workflow Ordering:** Are steps ordered in a strict, dependency-safe sequence (e.g., `validate -> generate -> verify`)?
- [ ] **Project-Agnostic Portability:** Are hardcoded local paths, personal usernames, secrets, or single-repo assumptions removed (unless the skill is explicitly scoped to one service)?
- [ ] **Scope & Trigger Isolation:** Does the `description` avoid overlapping or colliding with existing skills or duplicating universal `AGENTS.md` rules?
- [ ] **Cross-Model Resilience:** Are instructions clear without relying on brittle, model-specific prompt hacks?

---

## 4. Testing Skills

Validate every new or modified skill across four levels before considering it complete:

1. **Frontmatter & Structure Check:** Run `python3 scripts/check_skill.py <path-to-skill-dir>` (or verify `name`, `description` length, and directory match). Add `--strict` to fail on warnings.
2. **Script Checking:** Execute every script in `scripts/` directly against valid inputs, invalid inputs, and edge cases. Confirm non-zero exit codes on failure and clear error messages. A skill whose scripts encode rules ships a self-check beside them, named with a `test_` prefix, that asserts each rule fires on a fixture breaking it and stays quiet on one that does not.
3. **Trigger & Routing Evals:** Test 3–5 sample prompts against the `description`:
   - *Positive prompts:* Tasks that must trigger the skill.
   - *Negative/near-miss prompts:* Adjacent tasks that must **not** trigger the skill.
4. **End-to-End Dry Run:** Run the skill on a real task or fixture repository, inspect the resulting diff against every rule in `SKILL.md`, and refine any ambiguous steps.