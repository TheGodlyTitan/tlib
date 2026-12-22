# Notes — rules domain extraction

## Source idea

`project-agnostic-infrastructure.md` (supplied 2026-12-19, after the first
proposal set):

> - docs/ describes the project.
> - .claude/ defines how agents work on the project.
> - .claude/rules/ defines the standards agents must follow.

With four domains: `project/`, `python/`, `agents/`, `engineering/`.

Plus `agent-rules.md` §Proposed Structure and `skills-vs-rules.md`
§Directory Structure, both of which asked for the same thing and were declined
as A-1 in the first pass.

## Why A-1 was wrong

Two independent reasons, and I had neither right.

**1. The factual error.** A-1 assumed `.claude/rules/` was a user convention
that nothing loads, so a rule file would be inert unless a skill pointed at it.
It is documented harness behaviour, `code.claude.com/docs/en/claude-directory.md`:

- Every `.md` under `.claude/rules/` loads at session start **if it has no
  `paths` frontmatter**.
- A rule with `paths:` loads **only when Claude reads, writes or edits a
  matching file**.
- **`~/.claude/rules/` behaves identically at user scope.**

A `paths:`-scoped rule does exist in the wild, at
`~/.claude/plugins/marketplaces/addy-agent-skills/.claude/rules/skills-contributing.md`.
An earlier draft of these notes cited it as corroboration of the loader. **It is
not**: that file is on this machine only because the whole marketplace repo was
cloned, and `plugin.json` has no `rules` key, so nothing ships or loads it here.
It demonstrates the convention; the documentation is the evidence.

That gives **two** native tiers, not the three `agent-rules.md` asked for:
always, and path-scoped. There is no native on-demand tier, which is what
decides how much of `references/` can move (see below). Undocumented and
therefore not relied on: `paths:` glob semantics, and whether `description:` is
a valid rule frontmatter field.

**2. The reasoning error.** A-1 said a `rules/` tree would create "two
authorities over the leading underscore" alongside
`python-standards/references/naming.md`. That is only true if the references
*stay*. The owner's document asks for a **relocation** — one authority, new
address — which A-1 treated as a duplication. Under the portability
requirement (which I did not have when I wrote A-1), relocation is the point:
`references/` is coupled to a project skill; `rules/python/` is not.

## The real question the extraction answers

`python-standards` currently bundles two different things:

| Part | Lines | Answers | Portable? |
|---|---|---|---|
| `SKILL.md` | 200 | *How* — route, read the file first, apply while typing, run the checkers, walk the checklist | Yes, and already project-agnostic except the `--isolated` game list |
| `references/` ×15 | 2,799 | *What must be true* — the column limit, the underscore rule, `ClassVar`, `__all__` form | **Mostly** — three files carry normative project facts; see below |
| `scripts/` ×11 | 2,974 | Enforcement | Yes, except `check_imports.py`'s `--root`/`--isolated` arguments |

**Corrected.** An earlier draft claimed, as a measurement, that
`grep -ril 'scrydex' references/` showed the project appearing in examples only.
`grep -ril` prints filenames and cannot distinguish an example from a normative
line. `grep -rn` shows three files with normative project coupling:
`imports.md:114-116` (the `<root>`/`<shared>`/`<isolated>` mapping, and it is
stale — `riftbound` is missing), `docs/audit.md:121`, and `layout.md:267`. The
standards are *mostly* portable; three project facts must be extracted as part
of the move, not assumed absent.

## The domain split, applied to what exists

| Owner's domain | What goes there, from today's tree | Portable |
|---|---|---|
| `rules/python/` | the **5 routing parents** only: `layout`, `naming`, `imports`, `docs`, `typing`. Their 10 sub-references stay in the skill | **yes** |
| `rules/agents/` | `agent-skills/references/knowledge-separation.md`, `agent-orchestration`'s tier table and delegate conditions, `agent-retrospective`'s `improvement-criteria.md` | **yes** |
| `rules/engineering/` | **nothing exists yet** — no separation-of-concerns, error-handling, testing-principles or security rules are written down anywhere | yes, when written |
| `rules/project/` | the architecture boundaries in `docs/architecture.md`, the game-isolation list, the credit-spend constraint, the `IMP003` migration exception | **no** |

`rules/engineering/` is empty on day one. That is worth saying out loud: three
of the four domains have content, one is an aspiration. Do not scaffold it.

## What must NOT move

- **`SKILL.md` workflow.** "Read the file first and copy its alignment columns",
  "run the checkers for the domains you touched", "walk the Validation
  checklist" — that is a procedure, not a standard. Skills keep it.
- **`§Precedence` and `§Boundaries that catch people`.** An earlier draft moved
  these into `rules/python/precedence.md`. They stay in `SKILL.md`: they are read
  together with the routing table, and as a sixth always-loaded rule they would
  cost context on every session including ones that touch no Python.
- **The 10 sub-references** under `references/{docs,imports,naming}/` — 1,324
  lines. `.claude/rules/` has no on-demand tier, so a sub-reference filed there
  loads either always or on every Python edit. The only mechanism that gives
  genuine on-demand loading is a routing table gating a directory the harness
  does not auto-load, which is exactly what `references/` is.
- **The Validation checklists** at the end of each reference. They are "what no
  script can see" — judgment prompts, which is skill material, not standard
  material. This is the one genuinely awkward split and it is flagged as an
  Owner decision.

## The IMP003 problem, revisited

The first pass found `check_imports.py` reports 14 retained exceptions whose
only record is a completed branch document. Under the domain split those
exceptions have an obvious home for the first time: `rules/project/imports.md`,
path-scoped to `src/scrydex/storage/migrations/**`. That is a project
constraint on a portable standard — precisely the distinction the owner's
document draws.

## The unknown that shaped this, now answered

**Does `~/.claude/rules/` load the same way `.claude/rules/` does?** **Yes** -
documented at `code.claude.com/docs/en/claude-directory.md` on identical terms.
So portable rules install once per machine, no repository carries a copy, and
`infrastructure-portability` needs no rule-syncing generator. Step 1 now only
confirms it on the installed CLI build, since the docs state no minimum version.

**What is still unknown:** `paths:` glob semantics. Brace expansion, `**`
behaviour and what happens when a glob matches nothing are all undocumented. The
design therefore uses only plain `**/*.py` and `src/scrydex/**` forms, and treats
a silently non-matching glob as the primary failure mode - a rule that never
loads and never complains.

## Rejected while drafting

- **A parallel `standards/` tree beside `rules/`** (`agent-rules.md` §Proposed
  Structure). The native `paths:` frontmatter makes the physical split
  unnecessary — load tier is a field, not a directory.
- **Moving the `scripts/`.** They are invoked, not read, and already portable
  but for two CLI arguments. An earlier draft justified this with "`agent-skills`
  requires a script to ship beside its self-check" - **false**: only 4 of the 11
  have one. The real reason is that `SKILL.md` documents their invocation, and
  splitting a script from its invocation contract helps nobody.
- **Writing `rules/engineering/` now.** Four empty files is the
  `memory-management.md` mistake repeated. Write one when a retrospective
  produces the first engineering rule worth stating.
