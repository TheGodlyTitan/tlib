# AGENTS.md

## Project About

This is a workspace, not a product. Several packages are developed side by
side here so a change can cross their boundaries in one commit. A package
leaves for its own repository once it has a releasable version; until then it
lives in a directory below.

| Package     | What it is                                               |
|-------------|----------------------------------------------------------|
| `endpoint`  | Reusable infrastructure for hand-written API clients.    |
| `scrydex`   | Async Python SDK for the Scrydex API. Built on endpoint. |
| `integrity` | Data-integrity checks for Scrydex API data, via scrydex. |

The dependency direction is one way and never the other:
`endpoint -> scrydex -> integrity`.

## Directory Map

```
tlib/
├── AGENTS.md         → This file. Shared rules for every agent.
├── CLAUDE.md         → Points here, plus Claude Code's own setup.
├── .agents/skills/   → Skills. The real files, shared by every agent.
├── .claude/          → Claude Code: settings and hooks.
├── local/            → Agnostic documents: plans, notes, scripts, archive.
├── endpoint/         → Endpoint package  (docs, examples, src, tests)
├── integrity/        → Integrity package (src, tests)
└── scrydex/          → Scrydex package   (docs, examples, src, tests)
```

Every package owns its own `pyproject.toml`, and there is no root one. A bare
`mypy` or `pytest` at the workspace root has nothing to read -- run them from
inside the package, or name the path. Install the workspace in dependency
order:

```
pip install -e "./endpoint[dev]" -e "./scrydex[dev]"
pip install -e "./integrity[dev]" --no-deps
```

A package's development notes -- roadmaps, issue lists, outlines -- live under
`local/<package>/`, not beside its `src/`. What ships with the package is its
`README`, `LICENSE`, `docs/` and `examples/`.

## Agent Files

`AGENTS.md` (this file) holds the rules every agent follows. `CLAUDE.md` points
here and adds only what is specific to Claude Code. Skills live in
`.agents/skills/`; read the relevant `SKILL.md` before changing code it covers,
and run their scripts by that path, not through a per-agent alias.

## Guidelines

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

### 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so.
- If something is unclear, stop. Name what's confusing. Ask.

### 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

### 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

Report full target identifiers and explain why rejected evidence falls short. Reuse evidence without rerunning its check when the target and conditions are unchanged, unless project rules require a rerun.

### 5. Pushback Is Welcome

**Disagree with me when you have reason to. Say why, then let me decide.**

I trust you to see patterns I can't. If something I ask for or recommend looks
wrong, say so before acting, with specifics: what it conflicts with and what
you'd do instead. Raise it once. If I confirm, do it my way. Don't manufacture
disagreement; agreement is fine. For anything irreversible (data loss, leaked
secrets), confirm explicitly before proceeding.

### 6. Skills and Specialized Workflows

**Use the right expertise for the task. Don't reinvent established workflows.**

- Before starting a task, check whether a skill in `.agents/skills/` applies.
- Read and follow relevant skills before implementing changes.
- Prefer existing skills over duplicating their instructions in prompts or creating redundant skills.
- If multiple skills apply, use only those relevant to the task.
- If a skill conflicts with project instructions, surface the conflict before proceeding.
- If a recurring workflow lacks a suitable skill, suggest creating one rather than introducing unnecessary process overhead.
- Don't load unrelated skills or follow workflows that don't apply to the task.

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.