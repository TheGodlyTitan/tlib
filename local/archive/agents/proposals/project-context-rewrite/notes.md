# Notes — project context rewrite

## Source ideas

- `agent-rules.md` §Progressive Rule Loading → "Always loaded - Universal and
  critical constraints." `CLAUDE.md` is the only always-loaded file; it should
  hold only that.
- `skills-vs-rules.md` → "Rules should be concise, explicit and actionable."
- `agent-skills/SKILL.md` §1.3 → "Extract rules that apply only to certain
  tasks so global context stays lean."
- `references/knowledge-separation.md` → the "Model knowledge … Omit unless
  evidence shows a reliability gap" row applies directly.
- `session-retrospection.md` §Context engineering → "What information should I
  have received before starting? What context did I load but never use?"

## Evidence gathered

```
$ wc -l .claude/CLAUDE.md
104
$ diff <(tail -n +20 .claude/CLAUDE.md) \
       <(tail -n +8 ~/.claude/plugins/cache/karpathy-skills/.../karpathy-guidelines/SKILL.md)
2,4c2      ## Guidelines  /  "Behavioral guidelines to reduce common LLM coding mistakes..."
8c6        ### 1. Think Before Coding   vs   ## 1. Think Before Coding
15c13      "- If a simpler approach exists, say so."  vs  "... say so. Push back when warranted."
18c16      ### 2. ...  vs  ## 2. ...
30c28      ### 3. ...
46c44      ### 4. ...
63,86d60   (sections 5 and 6 — present in CLAUDE.md only)
```

Sections 1–4 differ from the installed `karpathy-guidelines` plugin skill only
in heading depth and one dropped clause. That is ~45 of 90 always-loaded lines.

The duplicated content is also *already in this session's system prompt* — the
`andrej-karpathy-skills:karpathy-guidelines` skill is listed as available, and
`ponytail` (active every response) covers §2 "Simplicity First" more forcefully.

## Defects in the remaining content

```markdown
# AGENTS.md            ← file is named CLAUDE.md
...
├── .local/            → Development docs, scripts, and plans.
├── docs/              → Private development documentation.
```

- Title mismatch.
- `docs/` is the **committed** documentation (14 files, referenced from 42
  Python docstrings). `.local/` is the **gitignored** one. The map has them
  backwards in spirit: calling `docs/` "private" is wrong.
- Missing from the map: `.claude/`, `examples/`, `graft/`, `endpoint/`,
  `build/`, `__main__.py`.
- `src/` described as "Core project source, and developer tools" — developer
  tools are in `.local/scripts/` and `.claude/skills/*/scripts/`, not `src/`.

## What a new session actually needs and does not get

Nothing in `CLAUDE.md` states:

1. **The verification commands.** `ruff check src tests examples`, `mypy`,
   `pytest tests/unit -q --cov --cov-fail-under=97`. All three are in
   `ci.yml`, which is not loaded.
2. **That `pytest tests/integration` spends the owner's money.** Stated at
   length in `ci.yml`'s header and in two `pyproject.toml` markers; absent from
   the one always-loaded file.
3. **Where branch work is recorded.** `.local/claude/branches/<branch>/` with
   five named documents. An agent has to discover this.
4. **That `scrydex.db` is 1.7 GB.** Reading it is a context catastrophe.
5. **Which skills govern what.** §6 says "check whether an existing skill
   applies" without naming one.
6. **That no formatter runs** and that `ruff format`/Black must never be
   adopted (`python-standards/SKILL.md` states this, but only once loaded).

Items 1–4 are facts no amount of model intelligence supplies. Items 5–6 are
pointers that make the skills discoverable.

## Sizing

Sections 5 (Pushback Is Welcome) and 6 (Skills and Specialized Workflows) are
owner-original, meet admission criteria, and are ~24 lines together. Adding the
six facts above costs ~20 lines. Dropping the plugin copy saves ~45. Net: 90 →
~45 lines, with strictly more project-specific content.
