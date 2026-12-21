# Infrastructure Portability

## 1. Overview

**Implement** a personal Claude Code plugin — provisionally
`albie-engineering` — distributed from a private personal marketplace
repository, carrying the portable half of `.claude/`: the `python`, `agents`
and `engineering` rule domains, the four workflow skills, and their scripts.
**Keep** in this repository only what is genuinely project-specific:
`rules/project/`, the permission deny rules, and project memory. **Declare** the
dependency in the committed `.claude/settings.json` via `enabledPlugins`.

**Problem solved.** Starting a second project means copying `.claude/` and
letting the copies diverge — the outcome the owner's document names as the thing
to avoid. There is currently no mechanism by which an improvement made here
reaches another repository.

**Why necessary.** It is the goal. Everything else in both proposal sets
improves the infrastructure *in this repository*; this is the one that makes
the improvements reusable, which is the stated objective: "I should not need to
reinvent how my agents write software every time I start a new project."

## 2. Current state

### The platform already solves this, and it is already in use — for other people's work

Four plugins are installed at user scope, from five registered GitHub
marketplaces:

```
addy-agent-skills       → github:addyosmani/agent-skills        (25 skills)
ponytail                → github:DietrichGebert/ponytail        (skills + hooks)
karpathy-skills         → github:forrestchang/andrej-karpathy-skills
superpowers-marketplace → github:obra/superpowers-marketplace
```

Installation is versioned and pinned to a commit:

```json
"ponytail@ponytail": [{
  "scope": "user",
  "installPath": "...\\plugins\\cache\\ponytail\\ponytail\\4.10.0",
  "version": "4.10.0",
  "gitCommitSha": "e3ba2aa6f1e6f0bc4d69eb09c9f0d0a93af56156"
}]
```

One upstream, N consumers, each at a known revision, with an update path. That
is the precise opposite of divergent copies.

**The owner has authored four plugins' worth of infrastructure — 8,266 lines
across five skills, 14 checkers, 1,201 lines of retired workflow — and has never
packaged any of it.**

### What a plugin can carry (verified)

`plugin.json` declares `skills`, `commands`, `agents`, `hooks`, `mcpServers`,
`lspServers`, `outputStyles` and `userConfig`.

Hooks travel, and can run the plugin's own scripts:

```json
"command": "node \"${CLAUDE_PLUGIN_ROOT}/hooks/ponytail-activate.js\""
```

`${CLAUDE_PLUGIN_ROOT}` is the install directory; `${CLAUDE_PLUGIN_DATA}` is a
directory that survives updates. This is how ponytail's SessionStart hook fires
in this session.

### What a plugin cannot carry (verified)

| Cannot | Consequence here |
|---|---|
| **Permissions** (`allow`/`deny`) | Project/user/managed settings only |
| **A `rules` manifest key** | No declaration for rule content — the open question |
| **Arbitrary shared reference directories** | `references/` is a per-skill convention, not a manifest concept |

The permissions limit is not a loss: the deny rules name `tests/integration` and
`scrydex.db`, which are project facts and belong in the repository.

### Limitations of the status quo

- Nothing in `.claude/` is packaged, so nothing is reusable.
- An improvement made here — a fixed checker, a sharpened rule — reaches no
  other repository ever.
- `.claude/CLAUDE.md` is not even committed (`audit.md` §3.10a), so the
  infrastructure is not yet reliably portable *within* this repository, let
  alone beyond it.
- The one piece of genuinely reusable work already extracted —
  `python-standards` — is filed under a project skill whose references the
  extraction proposal has to relocate first.

Evidence: `notes.md`; `audit.md` §1.4, §3.10a.

## 3. Proposed solution

### Two repositories, one authority each

```text
github:<owner>/claude-infrastructure          ← private marketplace + plugin
├── .claude-plugin/
│   ├── marketplace.json                      the marketplace manifest
│   └── plugin.json                           skills, hooks, agents
├── skills/                                   the five that exist AFTER phases 0-3:
│   ├── python-standards/                     SKILL.md + references/ + scripts/
│   ├── agent-skills/                         the meta-skill
│   ├── agent-orchestration/
│   ├── agent-retrospective/
│   └── branch-workflow/                      created by #4; code-simplification
│                                             was removed in Phase 0
├── rules/
│   ├── python/                               ← installed to ~/.claude/rules/ (route A)
│   ├── agents/
│   └── engineering/
├── hooks/
│   └── hooks.json                            PostToolUse: the standards checkers
└── scripts/                                  shared machinery only

scrydex.py/.claude/                           ← what stays, and only this
├── CLAUDE.md                                 ~25 lines: this project, and which
│                                             infrastructure it expects
├── settings.json                             enabledPlugins + the deny rules
├── rules/project/                            game list, import exceptions,
│                                             architecture boundaries, cost
└── memory/                                   project retrospectives and findings
```

The repository declares what it needs:

```json
{
  "enabledPlugins": { "albie-engineering@albie-infrastructure": true },
  "permissions": { "deny": ["Bash(*pytest*tests/integration*)", "..."] }
}
```

### The one unresolved design question

A plugin has no `rules` key, so portable rules need a route. Four candidates,
assessed in `notes.md`:

| Route | Divergent copies | Native `paths:` loading | Moving parts |
|---|---|---|---|
| **A. `~/.claude/rules/`** | No | **Yes — documented at user scope** | None |
| **B. Inside a plugin skill's `references/`**, reached by routing tables | No | No | None |
| **C. Generated into each repo's gitignored `.claude/rules/`** by a plugin hook | Generated, never edited | Yes | A generator + staleness |
| **D. git submodule per repo** | No | Yes | Per-repo ceremony, manual ref bumps |

**Recommendation: A.** `code.claude.com/docs/en/claude-directory.md` documents
`~/.claude/rules/` as loading on the same terms as `.claude/rules/` — rules
without `paths:` at session start, rules with `paths:` on matching file access.
So portable rules install once per machine, no repository carries a copy, and
native path scoping is preserved. B and C are fallbacks only if the user-scope
behaviour turns out to be version-gated (the docs state no minimum version).

Ponytail hedges this exact problem by generating five harness-specific rule
directories (`.agents/rules/`, `.cursor/rules`, `.clinerules`, `.windsurf`,
`.kiro`) from one source — route C across harnesses rather than across
repositories. It is evidence the pattern works, and evidence nobody has a clean
answer.

### What stays behind, and why it is a short list

| Item | Why not portable |
|---|---|
| `rules/project/*` | Game list, the 14 retained import exceptions, architecture boundaries, credit cost |
| `settings.json` deny rules | Name `tests/integration` and `scrydex.db`; plugins cannot ship permissions anyway |
| `check_imports.py --root scrydex --isolated <games>` | **The arguments, not the script.** The script ships; the invocation is a project fact and moves to `rules/project/games.md` |
| `branch-workflow`'s `.local/claude/branches/` root | A path convention — parameterize it or leave it as the plugin's default |
| `memory/retrospectives/*` | Project operational knowledge (see `memory-and-retrospection` revision) |

Three of five are arguments and paths rather than content. The infrastructure is
more portable than it looks; it is simply unpackaged.

### Components

| Component | Change |
|---|---|
| `<owner>/claude-infrastructure` repo | **New** — marketplace + plugin |
| 5 skills | **Moved** out of this repository into the plugin |
| `rules/{python,agents,engineering}/` | **Moved** — route per step 1 |
| `hooks/hooks.json` | **New** — the `PostToolUse` checker hook, now portable |
| `.claude/settings.json` | **Modified** — `enabledPlugins` added |
| `.claude/CLAUDE.md` | **Shrinks further** — ~45 lines to ~25 |
| `.claude/rules/project/`, `memory/` | **Stay** |
| `check_infra.py` | **Modified** — must resolve references across the plugin boundary |

## 4. Expected improvements

**Measurable:**

- `.claude/` in this repository goes from 5 skills + 15 references + 14 scripts
  to one settings file, one short `CLAUDE.md`, four project rules and `memory/`.
  Countable by `find .claude -type f`.
- A second project reaches the same standards with one `enabledPlugins` entry
  and one install, instead of a directory copy. Countable: copies of each
  standard = 1, for any N projects.
- Every consumer pins a commit SHA, so "which version of my standards is this
  project on" becomes answerable. Today it is unanswerable.

**Anticipated:**

- *Reusability:* the entire point. An improvement made once propagates by
  `/plugin update` rather than by remembering to copy it.
- *Maintainability:* one authority per standard across all projects.
- *Owner intervention:* lower on project N+1 — no re-deciding how agents write
  Python.
- *Reliability:* **possibly worse at first.** A plugin boundary is a new failure
  mode: an unresolved `${CLAUDE_PLUGIN_ROOT}`, a skill that loads with the wrong
  relative path, a project pinned to a stale SHA. Honest accounting.

**Explicitly not claimed:** no token saving, no quality change, and **no
measurement is possible until a second project exists.** This proposal's benefit
is structurally unverifiable in a one-repository world, which is the strongest
argument for keeping it small and reversible.

## 5. Executor mapping

| Step | Executor | Note |
|---|---|---|
| Decide what is personal vs project | **Owner** | Their standards; nobody else can draw the line |
| Verify user-scope rule loading | **Code / Agent** | Empirical probe, step 1 |
| Classify each file portable / project | **Agent**, approved by **Owner** | Judgment, with a short residue list to check |
| Author the marketplace and plugin manifests | **Agent** | Mechanical once the layout is decided |
| Move files between repositories | **Code** | `git mv` + a second repo |
| Verify every reference still resolves across the boundary | **Code** — `check_infra.py` | New: cross-repository resolution |
| Verify a clean clone works end to end | **Code** | Clone, install, run the checkers |
| Publish or keep private | **Owner** | Distribution authority |
| Bump the pinned version per project | **Owner** | An update changes how agents behave; not automatic |

**Converted to deterministic:** distribution, version pinning, and the
"does every project have the current standards" question — today a matter of
memory, afterwards a SHA comparison.

**Must stay probabilistic:** the portable/project classification, and judging
whether an upstream change is safe to adopt.

**Must stay with the Owner:** publication, and every version bump. A plugin
update silently changing how agents write code across every project is exactly
the kind of consequential action that needs a human. `/plugin update` must not
be automated.

## 6. Implementation plan

**Additions:** one repository; two manifests; `hooks/hooks.json`;
`enabledPlugins` in `settings.json`.

**Modifications:** `CLAUDE.md`; `check_infra.py`.

**Removals (from this repository):** 5 skill directories and 3 rule domains —
moved, not deleted.

**Steps:**

| # | Deliverable | Verify |
|---|---|---|
| 1 | **Settle the rules route.** Probe whether `~/.claude/rules/` loads, and whether a plugin-shipped rule is discovered | A, B or C chosen on evidence, recorded as a decision |
| 2 | Create the marketplace repo with manifests and **one** skill (`agent-orchestration` — no scripts and no project coupling, which is what makes it the safe pilot; it is not the shortest, `agent-retrospective` is) | `/plugin marketplace add`, `/plugin install`, and the skill triggers in a scratch project |
| 3 | Move the four remaining skills, with their scripts | Every script runs from the plugin install path; self-checks pass |
| 4 | Move the three portable rule domains by the chosen route | Rules load in a scratch project; `paths:` scoping behaves |
| 5 | Port the `PostToolUse` hook using `${CLAUDE_PLUGIN_ROOT}` | Editing a `.py` file in a scratch project runs the checkers |
| 6 | Add `enabledPlugins` to this repo; shrink `CLAUDE.md` to the project shim | A clean clone + install reaches the same standards |
| 7 | Teach `check_infra.py` to resolve references across the boundary | A reference from a project rule to a plugin rule validates |
| 8 | **Second-project proof:** initialize a scratch repository with nothing but `settings.json`, and confirm the full stack works | The real acceptance test. Nothing else proves portability |

Step 2 is the pilot and must not be skipped: one small skill proves the whole
mechanism for a fraction of the risk. Step 8 is the only step that actually
demonstrates the goal.

**Migration.** Every path in every branch record, retrospective and proposal
that names `.claude/skills/...` becomes stale. Historical records are left
`[STALE]`; live ones are repointed. This is the largest churn of any proposal in
either set.

**Testing.** Steps 2 and 8 are the real tests, and both require a scratch
repository rather than a fixture — a plugin boundary cannot be unit-tested from
inside the plugin. Script self-checks must pass *from the install path*, which
is the one thing most likely to break on relative-path assumptions.

**Documentation.** `CLAUDE.md` names the expected plugin and version. The
marketplace repo carries its own README. No document in this repository
describes the plugin's contents — that would be a second authority.

## 7. Dependencies

- **Hard prerequisite: `rules-domain-extraction`.** Packaging skills whose
  references are still project-coupled would ship scrydex's standards to every
  future project. Nothing here can start first.
- **Depends on** `infrastructure-integrity-checks` for cross-boundary reference
  validation (step 7), and on `project-settings-and-permissions` for the
  `settings.json` that `enabledPlugins` joins.
- **Depends on** Phase 0's `git add .claude/CLAUDE.md` — infrastructure that is
  not committed cannot be made portable.
- **Absorbs** `standards-enforcement-automation`'s hook half: once the hook
  ships in the plugin, every project gets it. The CI step stays per-project
  because CI is per-repository.
- **Reshapes** `memory-and-retrospection`: portable lessons belong upstream,
  project lessons stay. That proposal's `index.md` gains a scope column.
- **Reshapes** `branch-workflow-restoration`: the record root becomes a
  parameter rather than a literal.
- **Conflicts:** none, but it **invalidates the file paths in both proposal
  sets**, which is why it is last.
- **Platform limits:** plugins cannot ship permissions. Skill relative-path
  resolution inside a plugin is **undocumented** — step 3 must verify it
  empirically rather than assume. Private-repo install depends on working `gh`
  or SSH credentials.

## 8. Alternatives and trade-offs

| Alternative | Why not |
|---|---|
| Copy `.claude/` into each new project | The stated problem. Divergence is immediate and silent |
| git submodule or subtree per repository | No versioned update path, per-repo ceremony, manual ref bumps, and submodules interact badly with worktrees — which this workflow uses heavily |
| Keep everything at `~/.claude/` only, no plugin | Works for one machine and is the simplest thing that could work. But nothing is versioned, nothing is pinned, and a project cannot declare what it needs. Worth considering as a **stage 0** |
| One plugin per domain | Three installs and three update cycles for content that changes together |
| A template repository (`gh repo create --template`) | Solves project *initialization*, not *synchronization*. Copies diverge from the moment they are made |
| Publish publicly as a marketplace | A separate decision about the owner's personal standards. Private works; public is opt-in later |
| Do nothing until a second project exists | **The strongest objection.** See below |

**Costs and risks:**

- **It is speculative.** There is one project. Every benefit is realized in a
  second one that does not yet exist, and `agent-skills`' own admission criteria
  say not to build for a need that has not appeared. The counter-argument is
  that the cost of *not* separating is paid at the moment project two starts,
  and the separation itself (`rules-domain-extraction`) is worth doing anyway —
  which is why that proposal is independent and this one is last.
- **A new failure surface.** `${CLAUDE_PLUGIN_ROOT}` resolution, undocumented
  relative-path behaviour in plugin skills, and a stale pinned SHA are three
  failure modes that do not exist today.
- **Enormous path churn.** Every record in both proposal sets names
  `.claude/skills/...`.
- **Update is a behaviour change.** A plugin update alters how agents write code
  across every project at once. This is why §5 reserves every bump for the Owner.
- **Two repositories to maintain.** The infrastructure repo needs its own CI,
  its own tests, and its own version discipline — infrastructure for the
  infrastructure.

**Improving existing infrastructure instead?** The honest answer is that
`rules-domain-extraction` delivers most of the structural benefit — single
authority, domain organization, path-scoped loading — with none of the plugin
risk. This proposal adds only *distribution*, and distribution has no consumer
yet. Recommended as the last thing, not the first.

## 9. Acceptance criteria

1. A scratch repository containing only `.claude/settings.json` with
   `enabledPlugins`, after one install, loads every skill the plugin ships, the
   `rules/python/` and `rules/agents/` domains, and the `PostToolUse` hook.
   (`rules/engineering/` ships empty by design — #10 D-4 — so there is nothing
   to observe there, and criterion 1 does not require it.)
2. Every plugin script's self-check passes when run from the plugin install
   path, not just from a source checkout.
3. `grep -ril scrydex` across the plugin returns matches in example blocks only.
4. This repository's `.claude/` contains no skill directory, no portable rule,
   and no checker — only `CLAUDE.md`, `settings.json`, `rules/project/` and
   `memory/`.
5. `check_infra.py` resolves references across the plugin boundary and fails on
   a reference to a rule the installed plugin does not contain.
6. The plugin version this repository expects is recorded **in a machine-readable
   field**, and `check_infra.py` compares it against
   `~/.claude/plugins/installed_plugins.json`'s `version` for that plugin,
   failing on a mismatch. `enabledPlugins` carries no version field, so the
   expected version needs a home — `settings.json` under a project-defined key,
   or the plugin's own `userConfig`. **Which, is an open implementation
   question**; a version named only in `CLAUDE.md` prose satisfies nothing.
7. The chosen rules route (A, B or C) is recorded in
   `memory/decisions/agent-infrastructure.md` with the evidence from step 1.
8. `grep -rn 'plugin update' .claude/ .github/` finds no hook, CI step or script
   invoking it, and the Owner-only policy is stated in `rules/agents/` where an
   agent will load it — not in a README no agent reads.

Criterion 1 is the only one that demonstrates the goal; criteria 2 and 5 are the
ones most likely to fail first.

## 10. Priority and effort

| Dimension | Assessment |
|---|---|
| Impact | **High in principle, zero today.** Realized entirely in the second project |
| Complexity | **High.** A second repository, an undocumented path-resolution behaviour, a new boundary for every reference |
| Effort | The largest in either set. Step 1 an hour; step 2 a day; steps 3–8 several days |
| Maintenance | **Higher.** Two repositories, two CI setups, a version discipline that does not exist today |
| Risk | **Moderate-high.** New failure surface, huge path churn, and an update mechanism that changes agent behaviour everywhere at once |
| Priority | **P2, and last.** It is the stated goal, and it is also the one proposal whose benefit cannot be measured until a second project exists. `rules-domain-extraction` captures most of the value at a fraction of the risk; do that first and let this wait for a real second consumer |

## 11. Owner decisions

| # | Decision | Type | Recommendation |
|---|---|---|---|
| D-1 | Package as a plugin at all, or wait for a second project? | Architectural | **Do `rules-domain-extraction` now; wait on the plugin until a second project is real.** The extraction is valuable on its own merits; distribution without a consumer is speculative, and `agent-skills`' own criteria argue against it. If project two is already planned, this flips |
| D-2 | Which rules route — A (`~/.claude/rules/`), B (plugin skill references), or C (generated per repo)? | Architectural | **Decide on step 1's evidence, not in advance.** A if user-scope rules load; B if they do not and auto-loading is not worth a generator; C only if path-scoped auto-loading proves worth the moving part |
| D-3 | Private marketplace, or public? | Authority | **Private.** These are personal standards. Public is an opt-in later decision, and it changes the review burden |
| D-4 | User scope or project scope for installation? | Workflow preference | **Project scope**, so each repository declares its own dependency in a committed file. User scope as a convenience on your own machine is fine alongside it |
| D-5 | Is the owner's user-level `~/.claude/` already serving this role informally? | Workflow preference | Worth checking before building anything. `~/.claude/skills/synced/` exists and is empty-ish. If you already sync `~/.claude/` by dotfiles, that is **stage 0** and may be enough for a long time |
| D-6 | Should a plugin update ever be automatic? | Authority | **Never.** An update changes how agents write code in every project simultaneously. Owner-initiated, with the diff reviewed |
| D-7 | Does `branch-workflow`'s record root become a parameter, or stay `.local/claude/branches/`? | Implementation | **Parameter with that default.** One `userConfig` entry; it is the only project coupling left in that skill |

D-1 is the decision that matters. I recommend **not** building this yet, and
saying so plainly even though it is the document's stated goal — the structural
half is what delivers the value, and it is a separate proposal.

### 11a. Owner answers
D-1 - Use Recommendation
D-2 - Use Recommendation
D-3 - Private
D-4 - Use Recommendation
D-5 - Use Recommendation
D-6 - Use Recommendation
D-7 - Use Recommendation

## 12. References

**Source documents**

- `project-agnostic-infrastructure.md` §Portability — the explicit instruction
  to investigate synchronization; §Principles — "Personal coding standards
  should be portable"

**Verified platform behaviour**

- `~/.claude/plugins/installed_plugins.json` — scope, install path, version,
  `gitCommitSha` per plugin
- `~/.claude/plugins/known_marketplaces.json` — five GitHub marketplaces, four of
  them with a plugin installed
- `~/.claude/plugins/marketplaces/addy-agent-skills/.claude-plugin/plugin.json`
  — `commands`, `skills`, `experimental.evals`
- `~/.claude/plugins/marketplaces/ponytail/hooks/claude-codex-hooks.json` —
  `${CLAUDE_PLUGIN_ROOT}` in a portable hook
- Plugins **cannot** ship permissions; there is **no** `rules` manifest key;
  skill relative-path resolution inside a plugin is **undocumented**
- `enabledPlugins` in `.claude/settings.json` supports project-scope declaration

**Codebase**

- `.claude/skills/` — today `agent-orchestration`, `agent-retrospective`,
  `agent-skills`, `code-simplification`, `python-standards`. The five that would
  move are those minus `code-simplification` (removed in Phase 0) plus
  `branch-workflow` (created by #4)
- `.claude/skills/python-standards/scripts/check_imports.py` — portable script,
  project-specific arguments
- `.github/workflows/ci.yml`, `pyproject.toml` — the project residue

**Related proposals**

- `rules-domain-extraction` — hard prerequisite
- `infrastructure-integrity-checks` — cross-boundary validation
- `project-settings-and-permissions` — the `settings.json` this extends
- `standards-enforcement-automation` — its hook half becomes portable
- `memory-and-retrospection` — gains a portable/project scope split
- `branch-workflow-restoration` — record root becomes a parameter

**Supporting evidence** — `notes.md`; `audit.md` §1.4, §3.10a.
