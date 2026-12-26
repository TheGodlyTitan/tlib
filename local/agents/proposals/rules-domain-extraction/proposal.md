# Rules Domain Extraction

> **This proposal overturns architectural decision A-1** from the first pass,
> which declined `.claude/rules/`. A-1 rested on a factual error — it assumed
> `.claude/rules/` was an inert user convention — and on reasoning that does not
> survive the portability requirement. Both corrections are in `notes.md` §2.

## 1. Overview

**Implement** `.claude/rules/` with four domains — `project/`, `python/`,
`agents/`, `engineering/` — using the harness's native rule loading and its
`paths:` frontmatter for path scoping. **Relocate** the five
`python-standards` routing parents into `rules/python/` and three
agent standards into `rules/agents/`. **Leave** every workflow, and the ten
sub-references only a routing table can gate, in the skill. **Create**
`rules/project/` as the first written home for constraints currently recorded
only in a CI comment and a completed branch document.

**Problem solved.** Standards and workflows are bundled in the same skill
directories, so a standard cannot be reused by another project without dragging
a project skill with it, and a standard cannot be auto-loaded for the files it
governs because only a skill trigger can reach it.

**Why necessary.** It is the precondition for everything in
`project-agnostic-infrastructure.md`. Portability, domain organization and
path-scoped loading are all one structural change: separate *what must be true*
from *how it is achieved*, and file the former by applicability.

## 2. Current state

### `.claude/rules/` does not exist, and the harness loads it if it does

Documented behaviour, `code.claude.com/docs/en/claude-directory.md`:

- Every `.md` under `.claude/rules/` loads at session start **if it carries no
  `paths` frontmatter**.
- A rule declaring `paths:` loads **only when Claude reads, writes or edits a
  matching file**.
- **`~/.claude/rules/` behaves identically at user scope** — which is what makes
  `infrastructure-portability` route A possible.

A `paths:`-scoped rule exists in the wild, in the `addy-agent-skills`
repository, but that file is only on this machine because the whole marketplace
repo was cloned and `plugin.json` has no `rules` key — so it demonstrates the
*convention*, not the loader. **The documentation is the evidence; the file is
not.** An earlier draft of this proposal had that the wrong way round.

Two things the documentation does **not** state, and the design avoids relying
on either: `paths:` glob semantics (brace expansion, the behaviour of a glob
matching nothing) and whether `description:` is a valid rule frontmatter field —
the reference table lists only `paths`. No minimum CLI version is documented, so
step 1 confirms the behaviour on the installed build before anything is moved.

That gives **two** native tiers, not the three `agent-rules.md` asked for:
always, and path-scoped. The third — on-demand — has no native mechanism, which
is why the sub-references stay in the skill (§3).

### Standards are filed under a project skill

`python-standards` bundles three separable things:

| Part | Size | Answers | Project-specific? |
|---|---|---|---|
| `SKILL.md` | 200 lines | *How*: route, read the file first, apply while typing, run the checkers, walk the checklist | Only the `--isolated` game list |
| `references/` ×15 | 2,799 lines | *What must be true*: column limits, the underscore rule, `ClassVar`, `__all__` form | **Mostly** — but see below: three files carry project facts |
| `scripts/` ×11 | 2,974 lines | Enforcement | Only two CLI arguments |

**Three of the fifteen references are not portable as written**, and an earlier
draft of this proposal claimed otherwise on the strength of a `grep -ril`, which
prints filenames and cannot tell an example from a normative line:

| File | Line | What |
|---|---|---|
| `references/imports.md` | 114-116 | *"In this repository: `<root>` is `scrydex`, `<shared>` is `lib`, and `<isolated>` is `pokemon`, `lorcana`, `mtg`, `gundam` and `one_piece`"* — a project fact inside the flagship portable standard, **and it is stale**: `src/scrydex/riftbound/` exists and is absent from the list |
| `references/docs/audit.md` | 121 | *"For Scrydex Pydantic changes use the same interpreter…"* — a project instruction |
| `references/layout.md` | 267 | `python scripts/check_style.py --strict src/scrydex/core` — a project path in an invocation block |

So the work is not "move fifteen files unchanged". It is **move five parents,
extracting their project facts into `rules/project/` as you go** — which is
exactly the separation this proposal exists to make, applied to itself.

The same split exists in the agent skills:
`agent-skills/references/knowledge-separation.md` is a standard (admission
criteria, the counterfactual test); `agent-skills/SKILL.md` is a workflow
(find → write → organize → review → test). `agent-orchestration`'s tier table
and `agent-retrospective`'s `improvement-criteria.md` are standards wearing
skill clothing.

### Limitations

1. **Not portable.** Taking these standards to a TypeScript project, or a second
   Python project, means copying a skill directory and letting the copies
   diverge — the outcome the owner's document names as the thing to avoid.
2. **Not path-scoped.** `naming.md` governs every `.py` file and loads only when
   the skill triggers and its routing table sends the agent there. A `paths:`
   rule would load it when a `.py` file is opened, with no trigger-matching in
   the loop.
3. **Project constraints are unwritten as rules, and two are stale.** The
   game-isolation list lives in `python-standards/SKILL.md:178` and
   `references/imports.md:115` — inside the skill this proposal calls portable —
   and **both omit `riftbound`**, which `docs/architecture.md:13` lists as a game
   package. The 14 retained import exceptions live only in a completed branch
   document. The credit constraint lives in a CI comment and two
   `pyproject.toml` markers. None is a rule anything loads.
4. **`rules/engineering/` has no content at all.** No separation-of-concerns,
   error-handling, testing-principle or security standard is written down
   anywhere in the repository.

Evidence: `audit.md` §1.1, §2, §6; `notes.md`.

## 3. Proposed solution

### Target layout

```text
.claude/rules/
├── project/                        ← stays in this repository, never portable
│   ├── architecture.md             paths: ["src/**"]  — boundaries; cites docs/architecture.md
│   ├── imports.md                  paths: ["src/scrydex/storage/migrations/**"]
│   │                               — the 14 retained IMP001/IMP003 exceptions and why
│   ├── games.md                    paths: ["src/scrydex/**"]  — the isolation rule and
│   │                               the authoritative game list (incl. riftbound)
│   └── cost.md                     (no paths — always loaded) tests/integration spends
│                                   credits; scrydex.db is 1.7 GB
├── python/                         ← portable. ONLY the five routing parents
│   ├── layout.md                   paths: ["**/*.py"]
│   ├── naming.md                   paths: ["**/*.py"]
│   ├── imports.md                  paths: ["**/*.py"]
│   ├── docs.md                     paths: ["**/*.py"]
│   └── typing.md                   paths: ["**/*.py"]
├── agents/                         ← portable
│   ├── knowledge-separation.md     (no paths) admission criteria, counterfactual test
│   ├── delegation.md               (no paths) the tier table, delegate/do-not conditions
│   └── improvement-criteria.md     (no paths) routing and priority for findings
└── engineering/                    ← portable, EMPTY on day one

.claude/skills/python-standards/
├── SKILL.md                        §Routing, §Precedence, §Boundaries, §Workflow, §Scripts
├── references/                     ← the 10 sub-references STAY. 1,324 lines.
│   ├── docs/{examples,special-cases,audit}.md
│   ├── imports/{edge-cases,packages,tooling}.md
│   └── naming/{visibility,attributes,examples,checks}.md
└── scripts/                        unchanged
```

Four deliberate choices in that tree, one of them a correction:

- **Load tier is a frontmatter field, not a directory.** `agent-rules.md`
  proposed `rules/` + `standards/` as separate trees to control loading. With
  `paths:` the split is unnecessary; a domain directory is for *applicability*,
  which is what the owner's document actually asks for.
- **Only the five routing parents move. The 10 sub-references stay in the
  skill.** This is a correction to an earlier draft of this proposal, which
  moved all 15. `.claude/rules/` has exactly two tiers — always (no `paths:`)
  and path-scoped (`paths:`). There is **no on-demand tier**. A sub-reference
  filed with no `paths:` would load on every session; filed with its parent's
  `paths:` it would load on every Python edit. Either way all 1,324 lines of
  sub-reference load unconditionally, which inverts the context benefit this
  proposal claims. The *only* mechanism that gives genuine on-demand loading is
  a skill routing table gating access to a directory the harness does not
  auto-load — which is what `references/` already is, and what
  `python-standards/SKILL.md` already says: *"Do not load a sub-reference until
  its parent sends you there."* Moving them into `rules/` would destroy that
  control to gain nothing.
- **`precedence.md` is not extracted.** It was going to be a sixth always-loaded
  rule. §Precedence and §Boundaries resolve conflicts *between* the parents and
  are read together with the routing table; they stay in `SKILL.md`, which is
  where an agent already is when it needs them.
- **`paths:` is deliberately coarse, and brace-free.** `**/*.py` for the Python
  rules, not `src/**`, because the standards govern tests and examples too; and
  `src/scrydex/**` for the game rule rather than a `{a,b,c}` brace list, because
  brace expansion in `paths:` is **undocumented** and a glob that silently
  matches nothing is the failure mode this proposal is least able to detect.
- **`rules/engineering/` ships empty and stays empty** until a retrospective
  produces the first engineering rule worth stating. Four placeholder files is
  the eleven-directory memory mistake in a new costume.

### What does not move

| Stays in the skill | Why |
|---|---|
| `python-standards/SKILL.md` §Workflow, §Scripts | A procedure and an invocation contract, not a standard |
| Each reference's **Validation checklist** | "What no script can see" — judgment prompts the workflow walks |
| `agent-skills/SKILL.md` §1–5 | The find/write/organize/review/test workflow |
| `agent-orchestration`'s brief and return contract | A procedure |
| `agent-retrospective`'s seven workflow steps | A procedure |
| All 11 `python-standards` scripts | Invoked, not read, and already portable but for two CLI arguments. (An earlier draft justified this by "`agent-skills` requires each to ship beside its self-check" — false: only 4 of the 11 have one. The real reason is that `SKILL.md` documents their invocation, and splitting a script from its invocation contract helps nobody) |
| The 10 sub-references under `references/` | Only a skill routing table gives on-demand loading; `.claude/rules/` has no such tier |
| `SKILL.md` §Precedence and §Boundaries | They resolve conflicts between the parents and are read with the routing table |

**Every skill keeps its routing table, repointed at `rules/`.** The table is the
skill's statement of which standards its workflow needs, which is what
`skills-vs-rules.md` asked for and what `agent-rules.md` wanted skills to
"declare". It already exists; it just changes its targets.

### The pivotal unknown

**Does `~/.claude/rules/` load the way `.claude/rules/` does?** Unverified, and
it decides the ergonomics:

- **If yes** — portable domains install once at user level; no repository carries
  a copy; `.claude/rules/project/` is the only rules directory in this repo.
- **If no** — portable domains ride inside the personal plugin and are reached by
  skill routing rather than native auto-loading, and only `project/` uses the
  native directory.

Both work and neither duplicates an authority. Step 1 of the plan settles it,
and `infrastructure-portability` carries the consequences.

### Components

| Component | Change |
|---|---|
| `.claude/rules/{project,python,agents,engineering}/` | **New** |
| `python-standards/references/*.md` ×5 (the routing parents) | **Moved** to `rules/python/` |
| `python-standards/references/{docs,imports,naming}/` ×10 | **Unchanged** — only a routing table gives on-demand loading |
| `agent-skills/references/knowledge-separation.md` | **Moved** to `rules/agents/` |
| `agent-retrospective/references/improvement-criteria.md` | **Moved** to `rules/agents/` |
| `agent-orchestration` §Tier, §Decide first | **Extracted** to `rules/agents/delegation.md` |
| Every affected `SKILL.md` routing table | **Modified** — repointed, not rewritten |
| `check_infra.py` | **Extended** — validate rule frontmatter and `paths:` globs. Created by `infrastructure-integrity-checks`; does not exist today |
| `python-standards/scripts/` ×11 | **Unchanged** |
| `docs/` | **Unchanged** — referenced by `rules/project/`, never absorbed |

## 4. Expected improvements

**Measurable:**

- 8 standard files move into 4 domains with one authority each — 5 Python routing
  parents, 3 agent standards — from 3 skill directories. `check_infra.py`
  verifies no reference resolves to two places.
- Python standards become path-scoped: opening a `.ts` or `.md` file loads none
  of them. Verifiable by opening a non-Python file and observing what loads.
- Four project constraints that exist today only in `pyproject.toml`, a CI
  comment and a completed branch document become loadable rules. Count: 0 → 4.
- `python-standards/SKILL.md` keeps its 200 lines; the ~2,500 lines it routes to
  stop being its property.

**Anticipated:**

- *Portability:* the precondition for `infrastructure-portability`. On its own
  this proposal moves nothing between repositories — it only makes that possible.
- *Context consumption:* path-scoped loading should cut what a non-Python task
  loads. **Unmeasured**, and in this repository the effect is small — it is 299
  Python files and nothing else. The benefit is real in the *next* project, which
  is exactly the kind of claim that cannot be measured here.
- *Reliability:* a rule that auto-loads when a `.py` file is opened does not
  depend on a skill description matching the prompt.

**Explicitly not claimed:** no change to the standards themselves, no change to
enforcement, no token measurement.

## 5. Executor mapping

| Step | Executor | Note |
|---|---|---|
| Decide the domain boundaries | **Owner** | Their taxonomy; the document states it |
| Verify `.claude/rules/` and `~/.claude/rules/` loading behaviour | **Code / Agent** | Empirical test, step 1 |
| Classify each existing file: standard or workflow | **Agent** | The one genuinely hard judgment |
| Move a file and rewrite its header | **Code** | `git mv` + frontmatter |
| Verify no rule text changed in the move | **Code** | `git diff -M` shows pure renames |
| Repoint each routing table | **Agent** | Which rule a workflow step needs is judgment |
| Verify every routing target resolves | **Code** | `check_infra.py` pass 2 |
| Verify every `paths:` glob matches something | **Code** | New `check_infra.py` check |
| Split a reference's Validation checklist from its standard | **Agent**, escalating to **Owner** | The awkward case — D-3 |

**Converted to deterministic:** the moves themselves, the no-text-changed proof,
reference resolution, and glob validity. The last is new and matters: a `paths:`
typo produces a rule that silently never loads, which is worse than no rule.

**Must stay probabilistic:** the standard-versus-workflow classification. "Read
the file first and copy its alignment columns" is a procedure; "alignment
columns are preserved" is a standard; the same paragraph often contains both.

**Must stay with the Owner:** the taxonomy, and any case where splitting a
document would damage it (D-3).

## 6. Implementation plan

**Additions:** four domain directories; `rules/project/*` ×4;
`rules/agents/delegation.md`; two `check_infra.py` checks.

**Modifications:** 8 file headers; every affected routing table; `SKILL.md`
§Routing, §Precedence, §Boundaries, §Scripts; `check_infra.py` (**extended** by
`infrastructure-integrity-checks`, which creates it — a hard dependency, not a
modification of something that exists today).

**Removals:** none — every move is a `git mv`.

**Steps:**

| # | Deliverable | Verify |
|---|---|---|
| 1 | **Empirically confirm rule loading.** One throwaway always-loaded rule and one `paths:`-scoped rule; observe when each appears | Both behaviours confirmed, or the design branches to the plugin-routed form |
| 2 | `rules/project/` ×4, written from `pyproject.toml`, `ci.yml`, `docs/architecture.md` and the `code-standardization` record | Each cites its source rather than restating it; `cost.md` loads unconditionally |
| 3 | Move the 5 Python routing parents; add `paths:` frontmatter; extract their 3 project facts into `rules/project/` | Frontmatter-stripped diff is byte-identical except the 3 named extractions |
| 4 | Leave §Precedence and §Boundaries in `SKILL.md`; repoint their rule names | Every collision in the table still names a resolvable rule |
| 5 | Move the 3 agent standards; extract `delegation.md` | `check_skill.py --strict` clean on all affected skills |
| 6 | Repoint every routing table | `check_infra.py` pass 2 clean |
| 7 | `check_infra.py`: validate rule frontmatter, and that every `paths:` glob matches ≥1 file | Fails on a deliberately mistyped glob |
| 8 | Confirm no standard now has two homes | `check_infra.py` reports no duplicate-authority pair |

Step 1 gates everything. Steps 2–5 are each independently shippable; step 3 is
the largest and is a pure rename set.

**Migration.** Every branch record and retrospective citing
`python-standards/references/...` becomes stale. Per
`infrastructure-integrity-checks` D-4 those are historical and are reported
`[STALE]`, not rewritten. Live branches' records are repointed.

**Testing.** Step 1 is an empirical probe, not a unit test — the behaviour
belongs to the harness. Steps 3 and 7 are the deterministic gates. A routing
eval per affected skill confirms the workflow still reaches its standards.

**Documentation.** `project-context-rewrite`'s Skills table gains a Rules row.
`rules/README.md` is **not** created: the domain names are the documentation,
and a README would become a second index.

## 7. Dependencies

- **Blocks** `infrastructure-portability`. Nothing can be shared across
  repositories until standards are separated from project skills.
- **Depends on** `infrastructure-integrity-checks` for the validation in steps
  6–8. Shipping this first means 18 moved files and ~20 repointed references
  are asserted rather than proven — the same failure that retired `dev-workflow`.
- **Supersedes most of** `progressive-rule-retrieval`. `paths:` is the native
  answer to its problem; that proposal reduces to the `docs.md` split, which is
  still worth doing and is now a `rules/python/docs.md` split.
- **Reshapes** `memory-and-retrospection`: once rules have domains, findings
  route to a domain, and memory inherits the portable/project split.
- **Interacts with** `standards-enforcement-automation`: the checkers are
  unchanged and keep their paths, but `SKILL.md` §Scripts is edited by both.
  Sequence them.
- **Conflicts with** architectural decision **A-1**, which it overturns.
- **Platform:** `.claude/rules/` loading and `paths:` frontmatter are confirmed
  for project scope. **User-scope `~/.claude/rules/` is unverified** and step 1
  must settle it before `infrastructure-portability` commits to a shape.

## 8. Alternatives and trade-offs

| Alternative | Why not |
|---|---|
| Keep standards in `skills/*/references/` (the A-1 position) | Factually wrong about what `.claude/rules/` does, and it makes portability impossible: a standard cannot travel without its project skill |
| `rules/` + `standards/` as separate trees (`agent-rules.md`) | `paths:` makes load tier a field. Two trees for one taxonomy means deciding twice where a file goes |
| Organize by load tier instead of domain | Puts `naming.md` and `knowledge-separation.md` in the same directory because both are always-loaded. Applicability is the useful axis; the owner's document is right about this |
| One file per domain instead of a directory | `rules/python.md` would be ~2,500 lines, all of it loading whenever any `.py` file opens. The current 15-file split exists for a reason |
| Move the scripts too | They are invoked, not read; `agent-skills` requires each to ship beside its self-check; and `SKILL.md` documents their invocation |
| Symlink `rules/python/` at `references/` for compatibility | Two paths to one file is two authorities for every tool that resolves paths, and Windows symlinks need elevation |

**Costs and risks:**

- **A lossy classification.** The real risk: splitting a reference's standard
  from its Validation checklist can leave a rule that states a requirement with
  no prompt for the judgment it needs. D-3 covers it; step 3's rename-only proof
  does not catch it, because it is a question of what went where.
- **A `paths:` typo is silent.** A mistyped glob produces a rule that never
  loads, and nothing complains. Step 7's glob check is the only defence and is
  therefore not optional.
- **Churn across the records.** 8 moved files invalidate citations in 24
  branch records. Mitigated by the `[STALE]` policy, but the noise is real.
- **Always-loaded growth.** `precedence.md`, three `rules/agents/` files and
  `cost.md` all load unconditionally. That is new always-on context, partly
  offsetting what `project-context-rewrite` cuts from `CLAUDE.md`. The net
  always-loaded budget should be measured after both land, not assumed.

**Improving existing infrastructure instead?** This *is* a relocation of
existing infrastructure — 18 files move, none is rewritten, and every skill
keeps its workflow. The only new content is `rules/project/`, which records
constraints that already govern the repository but have never been written
where an agent would find them.

## 9. Acceptance criteria

1. `.claude/rules/` holds four domain directories; `engineering/` is empty.
2. For each of the 8 relocated files, `git diff -M` shows a rename whose only
   content change is the added `paths:` frontmatter block. Verified by stripping
   the frontmatter and diffing the remainder against the source — byte-identical,
   **except** the three project facts extracted per criterion 7, each of which is
   listed explicitly in the commit message.
3. No standard resolves to two locations; `check_infra.py` reports no
   duplicate-authority pair.
4. Every `rules/**/*.md` parses as YAML frontmatter plus body, and every `paths:`
   value is a plain glob — **no brace expansion**, since `paths:` glob semantics
   are undocumented. `check_infra.py` warns on any `paths:` glob matching no file
   in the repository (a warning, not a failure: a portable rule legitimately
   matches nothing here) and fails on a `paths:` value that is not a list of
   strings.
5. With `rules/python/*` carrying `paths: ["**/*.py"]` and nothing else in
   `rules/python/`, no Python rule can load for a non-Python file. Verified
   structurally — by the absence of any `rules/python/` file without `paths:` —
   because the harness exposes no "what loaded" output a checker could read.
6. `check_skill.py --strict` exits 0 for every skill, and every routing table
   entry resolves (`check_infra.py` pass 2).
7. `rules/project/` records the game list **including `riftbound`**, the 14
   retained import exceptions, the architecture boundaries and the credit-spend
   constraint, each citing its authoritative source rather than restating it. The
   game list cites `docs/architecture.md:13`, and the stale five-game lists in
   `SKILL.md:178` and `references/imports.md:115` are replaced by a reference to
   it.
8. `grep -rn scrydex .claude/rules/python .claude/rules/agents` returns matches
   only inside fenced example blocks. Checked by line, not by filename —
   `grep -ril` prints filenames and cannot tell an example from a normative line,
   which is how an earlier draft of this proposal got this wrong.
9. Total always-loaded line count is measured before and after. **The bound: it
   must not increase by more than the 59 lines `project-context-rewrite`
   removes from `CLAUDE.md`.** On the design above the figure is roughly +5
   (`cost.md`) plus the three relocated `rules/agents/` files, which were already
   reachable; if a later revision pushes it past the bound, the design is wrong
   rather than the bound.

1–4 and 6–9 are deterministic. Criterion 5 is structural rather than
observational, because nothing in the harness reports what loaded — stated
plainly because an earlier draft claimed it as an observation.

## 10. Priority and effort

| Dimension | Assessment |
|---|---|
| Impact | **High.** The structural precondition for the entire project-agnostic goal, and it makes standards auto-load for the files they govern |
| Complexity | **Moderate.** Mostly `git mv` plus frontmatter. The judgment is the standard/workflow classification, concentrated in the Validation checklists |
| Effort | Step 1: an hour. Steps 2–5: a day, now that 8 files move rather than 18. Steps 6–8: half a day |
| Maintenance | **Lower than today** — one authority per standard, and a checker that proves it |
| Risk | **Moderate.** A lossy split and a silent `paths:` typo are the two failure modes; steps 3 and 7 address them directly |
| Priority | **P1, and foundational.** It gates `infrastructure-portability` and supersedes most of `progressive-rule-retrieval`. Land after `infrastructure-integrity-checks` so the moves are verified |

## 11. Owner decisions

| # | Decision | Type | Recommendation |
|---|---|---|---|
| D-1 | Adopt `.claude/rules/` with the four domains, overturning A-1? | Architectural | **Yes.** A-1 was factually wrong about what the directory does, and its reasoning assumed duplication where you asked for relocation |
| D-2 | Should the Python rules be `paths: ["**/*.py"]` or scoped narrower (e.g. `src/**`, `tests/**` separately)? | Architectural | **`**/*.py`.** The standards govern tests and examples too, and the valuable scoping is cross-language, not cross-directory |
| D-3 | Where do the Validation checklists go — with the standard, or with the skill workflow? | Architectural | **With the standard.** They are the non-mechanical half of the same requirement, and separating them leaves a rule whose judgment prompt lives elsewhere. This contradicts the clean "skills own procedure" line, and it is the one place I would accept being overruled |
| D-4 | Write `rules/engineering/` now, or leave it empty? | Workflow preference | **Leave it empty.** No engineering standard is written down anywhere yet. Create the directory so the taxonomy is visible; fill it when a retrospective produces the first rule |
| D-5 | Should `rules/project/cost.md` be always-loaded? | Workflow preference | **Yes.** It is three lines, it concerns real money, and path-scoping it would mean it loads only once an agent is already in the test directory |
| D-6 | Extract `agent-orchestration`'s tier table into `rules/agents/delegation.md`, or leave that skill whole? | Architectural | **Extract.** The tier table is a standard other workflows need to cite; the brief/return contract is a procedure that stays. This is the only skill the split makes smaller rather than clearer, so it is a close call |

D-1 is the decision this proposal exists for. D-3 and D-6 are the two where I
hold the recommendation loosely.

## 12. References

**Source documents**

- `project-agnostic-infrastructure.md` — the four domains, the
  project/`.claude`/`docs` separation, and the portability goal
- `.local/claude/agent-rules.md` §Proposed Structure, §Progressive Rule Loading
  — the three tiers, now native
- `.local/claude/skills-vs-rules.md` — "Skills should reference applicable rules,
  not duplicate them"

**Verified platform behaviour**

- `.claude/rules/**.md` loads at session start without `paths:`; loads on
  matching file access with it
- `~/.claude/plugins/marketplaces/addy-agent-skills/.claude/rules/skills-contributing.md`
  — a `paths:`-scoped rule in the wild
- `~/.claude/rules/` loading: **unverified**, step 1

**Codebase**

- `.claude/skills/python-standards/references/` ×15 — the files that move
- `.claude/skills/python-standards/SKILL.md` §Routing, §Precedence, §Boundaries
- `.claude/skills/agent-skills/references/knowledge-separation.md`
- `.claude/skills/agent-retrospective/references/improvement-criteria.md`
- `.claude/skills/agent-orchestration/SKILL.md` §Tier
- `pyproject.toml`, `.github/workflows/ci.yml`, `docs/architecture.md` — sources
  for `rules/project/`
- `.local/claude/branches/__completed__/code-standardization/evidence.md:72` —
  the 14 retained import exceptions

**Related proposals**

- `infrastructure-portability` — blocked on this
- `progressive-rule-retrieval` — largely superseded by `paths:`
- `infrastructure-integrity-checks` — validates the moves
- `memory-and-retrospection` — inherits the domain split

**Supporting evidence** — `audit.md` §1.1, §2, §6; `architecture.md` §2 (A-1,
overturned); `notes.md`.
