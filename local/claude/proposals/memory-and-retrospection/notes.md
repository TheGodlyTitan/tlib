# Notes — memory and retrospection

## Source ideas

- `memory-management.md` (58 lines) — the rules and a four-subtree directory
  proposal. Its own directory block is **malformed**: an empty fenced block
  followed by unfenced text, headings mixed with paths.
- `session-retrospection.md` (104 lines) — **76 questions in 10 categories**.
  The most substantive source document in the set, and almost none of it
  reached the skill.
- `branch-workflow.md` §6 Retrospection — "Retrospection should occur after
  every work session, with a final branch-level retrospective upon completion."
- `agent-rules.md`, `agent-vs-skills.md`, `skills-vs-rules.md` — all three end
  with a "Continuous Improvement" section listing what the retrospective should
  detect. Combined, ~35 detection targets.

## Evidence gathered

### The store

```
$ find .claude/memory -type f
.claude/memory/retrospectives/.gitkeep
.claude/memory/retrospectives/code-standardization.md
```

One document. No index. No `lessons/`, `improvements/` or `decisions/`.

### Three authorities for one path

`agent-retrospective/SKILL.md` step 5:

> In the relevant implementation directory, create `retrospective.md` if absent
> … If no relevant directory exists, use
> `.agent/retrospectives/<UTC-date>-<unique-session-id>.md`

`collect_evidence.py:10,27`:

```python
RETRO_DIR = '.claude/memory/retrospectives'
...
'retrospective_path': f'{RETRO_DIR}/{slug}.md',
```

Actual file: `.claude/memory/retrospectives/code-standardization.md` — the
script's answer. The skill names two others, one of them (`.agent/`) a
directory that does not exist.

### The broken template reference

```
$ python check_skill.py .claude/skills/agent-retrospective/ --strict
[FAIL] SKILL.md references missing file: 'references/retrospective-template.md'
$ ls .claude/skills/agent-retrospective/assets/
retrospective-template.md
```

The retrospective that *rewrote this skill* shipped this `[FAIL]`.

### Open findings nothing surfaces

The one retrospective's Improvement backlog:

- **I-01** shebangs on four `python-standards` scripts — **still open**
  (re-confirmed by running `check_skill.py --strict` during this audit)
- **I-02** `code-simplification`'s `examples/` directory — **still open**
- **I-03** `collect_evidence.py` captures no test or verification results —
  still open

Three P2/P3 items, open since the only retrospective was written, visible only
to someone who opens that file. A new session has no reason to.

### The question bank, discarded

`session-retrospection.md`'s 10 categories: Execution and workflow (8 questions),
Deterministic execution and scripts (8), Skills (8), Context engineering (8),
Rules and standards (7), Agent delegation and orchestration (8), Verification
and reliability (8), Owner interaction (7), Token and computational efficiency
(7), Memory and knowledge retention (7).

`SKILL.md` step 3 compresses all of it into one sentence:

> Examine workflow ordering, scripts, skills, context discovery, token usage,
> orchestration, verification, tooling, owner interaction, documentation,
> standards and recovery.

A list of 12 nouns replacing 76 questions. The nouns name the categories; the
questions are what actually produce findings. Several are sharp enough to earn
their place on their own:

- "What did I do that did not actually require intelligence?"
- "Did I repeatedly construct similar commands?"
- "Could I achieve the same outcome with half the tokens, and what would need
  to change?"
- "At what earliest point could [the mistake] have been detected?"
- "Did the owner correct behaviour that should have been governed by a rule?"
- "What knowledge did I rediscover that should already have been recorded?"

That last one is the loop's whole purpose, and it is absent.

### `collect_evidence.py` — what it does and does not capture

Captures: UTC timestamp, branch, HEAD, `status --porcelain`, `diff --stat`
(unstaged and staged), optional base diff, a computed `retrospective_path`, and
an explicit `limitations` list.

Does not capture: test results, checker results, token usage, retries, elapsed
time, delegation records. The skill is honest about this ("Mark unavailable
evidence explicitly") and the one retrospective duly says "Execution metrics:
Unknown — no instrumentation."

I-03 proposes fixing this and names the obstacle: "no project-wide verification
command is recorded anywhere the script could read." **That obstacle disappears
if `project-context-rewrite` lands** — its Verify section records exactly those
commands. Though a script reading prose from `CLAUDE.md` is fragile; CI's run
lines are the better source.

## What NOT to build

`memory-management.md` proposes 11 directories and 12 files. For one document.
`lessons/{codebase,workflow,tooling,context}.md`,
`improvements/{backlog.md,in-progress/,complete/}`,
`decisions/{architecture,owner-preferences,agent-infrastructure}.md`,
`retrospectives/{sessions/,branches/}`.

Build what has content: an index, and a decision record (this overhaul alone
generates 55 owner decisions and 12 architectural ones). `lessons/` has no
content yet — a retrospective's findings *are* the lessons, and splitting them
into four topic files before there are four topics is a taxonomy without data.
