# Notes — skill inventory cleanup

## Source ideas

- `agent-skills/SKILL.md` §3 (the project's own rule, already written):
  - "Scope by audience. … Never duplicate one into the other."
  - "Keep descriptions disjoint. Two skills whose descriptions compete for the
    same prompt fire unpredictably."
  - "Retire supersession, do not stack it."
  - "Check the namespace. A project skill named the same as an installed plugin
    namespace is legal but ambiguous in conversation."
- `references/knowledge-separation.md` — the admission criteria and the
  counterfactual removal test.
- Prior retrospective, Owner decisions section: the `agent-skills` namespace
  collision was flagged and left open.
- Prior retrospective I-02: `examples/` directory warning, pending.

## Evidence gathered

```
$ wc -l ~/.claude/plugins/cache/addy-agent-skills/.../code-simplification/SKILL.md
331
$ wc -l .claude/skills/code-simplification/SKILL.md
229
$ diff <plugin> <project> | head
1,331c1,229
< ---
< name: code-simplification
< description: Simplifies code for clarity. Use when refactoring code for clarity
<   without changing behavior. Use when code works but is harder to read,
<   maintain, or extend than it should be. Use when reviewing code that has
<   accumulated unnecessary complexity.
```

The project description is that string **plus** one appended sentence. The
body shares "## Overview", "## When to Use", "## The Five Principles",
"### 1. Preserve Behavior Exactly" and the "ASK BEFORE EVERY CHANGE" block
verbatim. The project version drops the plugin's attribution line to the
Claude Code Simplifier plugin and moves the examples into `examples/`.

```
$ ls .claude/skills/code-simplification/examples/
python.md  react.md  typescript.md
$ find src tests -name '*.ts' -o -name '*.tsx' -o -name '*.jsx' | wc -l
0
$ find src tests -name '*.py' | wc -l
299
```

```
$ python check_skill.py .claude/skills/code-simplification/ --strict
[WARN] Non-standard top-level directory 'examples/' (expected only ['assets', 'references', 'scripts'])
```

Competing triggers currently live in this session:

| Skill | Source | Overlap |
|---|---|---|
| `code-simplification` | **project** | — |
| `agent-skills:code-simplification` | plugin | same first 3 description sentences |
| `agent-skills:code-simplify` | plugin | slash command for the same |
| `ponytail:ponytail` | plugin, **active every response** | same objective, stronger |
| `ponytail:ponytail-review` | plugin | review-shaped version of the same |
| `superpowers` + `karpathy-guidelines` | plugins | simplicity rules |

## The `agent-skills` name collision

The project skill `agent-skills` shares its display name with the installed
plugin *namespace* `agent-skills:` (25 skills: `agent-skills:build`,
`agent-skills:review`, …). The prior retrospective raised this and left it for
the owner. It is legal — the plugin skills are addressed with the prefix — but
"use agent-skills" in conversation is ambiguous, and `/agent-skills:…` versus
the bare project skill is a distinction the owner has to hold in their head.

Unlike `code-simplification`, the *content* does not collide: the project skill
is a meta-skill about authoring skills; the plugin namespace is a grab-bag of
development skills. This is a naming problem, not a duplication problem, and
the fix is a rename, not a removal.

## Counterfactual test applied to `code-simplification`

1. Would the model already know this without the skill? **Yes** — every
   principle in it is general practice.
2. Would it reliably make the intended decision without the instruction?
   **Yes**, and more aggressively: `ponytail` is active in every response.
3. Would removing it materially change the outcome? **No.**
4. Is the information available from an authoritative source? **Yes** — two
   installed plugins.
5. Can the requirement be enforced deterministically? Partly — `ruff` and the
   `python-standards` checkers already cover the mechanical half.

Five for five. Under the project's own test the skill does not qualify.

## What would justify keeping a project simplification skill

Only project-specific simplification decisions: "in this repository, prefer a
module-level function over a one-method class", "collapse a namespace wrapper
rather than adding a layer". None of that is in the current file, and none of it
is written down anywhere yet. If the owner wants it, it is a **new, small,
project-specific** skill — not a retained fork of a plugin.
