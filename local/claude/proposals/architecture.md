# Target Architecture

The destination is not a larger `.claude/`. It is the same skills, four new
scripts, one settings file, two CI steps, and a `rules/` tree that mostly holds
relocated files — arranged so that every fact has one home, every check runs
without being remembered, and the half that is not about this project can
eventually leave it.

Two axes govern every placement decision:

- **Responsibility** — is this a rule (what must be true), a workflow (how it is
  achieved), a script (deterministic execution), or a fact about the project?
- **Applicability** — does this belong to the project, to a language, to how
  agents operate, or to engineering in general?

The first axis decides *what kind of file* it is. The second decides *which
directory*, and therefore whether it can ever be shared.

---

## 1. The executor model

Three executors, in cost order. Every workflow step belongs to exactly one.

| Executor | Supplies | Cost | Use when |
|---|---|---|---|
| **Code** | Deterministic, repeatable execution | Near zero, repeatable | The operation has one correct answer computable from inputs |
| **Agent** | Probabilistic reasoning and generation | Tokens, variance | The operation requires judgment, interpretation or synthesis |
| **Owner** | Intent, authority, preference, approval | Human time, scarce | The decision is consequential, irreversible, or a matter of preference |

The rule this architecture enforces: **a step that Code can perform and an
Agent currently performs is a defect**, not a style choice. §5 of `audit.md`
lists the ten instances found.

The inverse rule matters as much: **a judgment the Owner must make and an Agent
currently makes is also a defect**. Merging to `main`, spending API credits,
changing a standard, and approving a schema difference are Owner steps.

---

## 2. Responsibilities

| Concept | Defines | Lives in | Loaded | Portable |
|---|---|---|---|---|
| **Project context** | What this repository is, and which infrastructure it expects | `.claude/CLAUDE.md` | Always | No |
| **Project rules** | WHAT must be true *here*: boundaries, game list, retained exceptions, cost | `.claude/rules/project/` | Always or `paths:`-scoped | No |
| **Language rules** | WHAT must be true of Python, anywhere | `.claude/rules/python/` | `paths: ["**/*.py"]` | **Yes** |
| **Agent rules** | WHAT must be true of how agents operate | `.claude/rules/agents/` | Always | **Yes** |
| **Engineering rules** | Language-agnostic standards. Empty today | `.claude/rules/engineering/` | By domain | **Yes** |
| **Skills** | HOW work is performed — the workflow, which rules it needs, and the sub-references only it can gate | `skills/<name>/SKILL.md` + `references/` | On trigger match | **Yes** |
| **Scripts** | Deterministic operations and verification | `<skill>/scripts/` | Executed, never read | **Yes** |
| **Settings** | Permission boundaries, hook and plugin registration | `.claude/settings.json` | Harness, always | No — plugins cannot ship permissions |
| **Hooks** | WHEN a deterministic check fires | `settings.json`, or a plugin's `hooks.json` | Harness, on event | **Yes**, via a plugin |
| **Memory** | Accumulated operational knowledge | `.claude/memory/` | On index demand | Split — see §8 |
| **Branch records** | The lifecycle state of one implementation | `.local/claude/branches/<branch>/` | By the workflow skill | No |
| **Project documentation** | What is being built | `docs/` | Cited, never absorbed | No |

The Portable column is the axis `project-agnostic-infrastructure.md` adds. It is
not a directory — it is a property each row either has or does not, and it
decides what can eventually leave this repository (`infrastructure-portability`).

### `.claude/rules/`, in four domains — A-1 overturned

**The first version of this document declined `.claude/rules/` as decision A-1.
That was wrong on both of its grounds, and the revision is recorded here rather
than quietly edited away.**

The factual ground was wrong: A-1 assumed `.claude/rules/` was an inert user
convention. It is documented harness behaviour —
`code.claude.com/docs/en/claude-directory.md`: rules without `paths:`
frontmatter load at session start; rules with `paths:` load when Claude reads,
writes or edits a matching file. **Both `.claude/rules/` and `~/.claude/rules/`
behave this way**, which also settles where portable rules live.

Two caveats the documentation does *not* cover, and neither should be assumed:
`paths:` glob semantics (brace expansion, `**`, behaviour on a glob that matches
nothing) and whether `description:` is a valid rule frontmatter field — the
reference table lists only `paths`. A rule file seen in the wild
(`addy-agent-skills`) carries `description:` as well, so it is at least
tolerated, but nothing here depends on it.

The reasoning ground was wrong too. A-1 said a `rules/` tree would create "two
authorities over the leading underscore" alongside
`python-standards/references/naming.md`. That is true only if the references
stay where they are. The owner's `project-agnostic-infrastructure.md` asks for a
**relocation** — one authority, new address — which A-1 mistook for a
duplication. Under the portability requirement, which the first pass did not
have, relocation is the whole point: `references/` is the property of a project
skill; `rules/python/` is not.

Rules are organized by **applicability**, not by load tier — load tier is a
frontmatter field, so the `rules/` + `standards/` directory pair
`agent-rules.md` proposed is unnecessary:

| Domain | Holds | Portable |
|---|---|---|
| `rules/project/` | This repository's constraints: architecture boundaries, the game-isolation list, the 14 retained import exceptions, the credit cost | **No** |
| `rules/python/` | The 5 relocated routing parents — layout, naming, imports, docs, typing. Their 10 sub-references stay in the skill, which is the only thing that can load them on demand | Yes |
| `rules/agents/` | `knowledge-separation.md`, the delegation tier table, `improvement-criteria.md` | Yes |
| `rules/engineering/` | Language-agnostic standards. **Empty on day one** — none is written down anywhere yet | Yes |

The distinction the documents reach for survives intact, and now has an address:

- A **rule** states what must be true (`naming.md`: "a leading underscore means
  non-public"). It auto-loads for the files it governs and contains no workflow.
- A **SKILL.md** states how to get there (route → read the file → apply while
  writing → run the checker → walk the checklist). It references, never
  restates, and its routing table is its declaration of which rules it needs.

`python-standards/SKILL.md` keeps its 200 lines of routing, precedence and
workflow. The 2,500 lines of standard it routes to stop being its property.

See `rules-domain-extraction/proposal.md`.

### Why there are no custom agents

`agent-vs-skills.md` proposes explorer / researcher / planner / implementer /
reviewer. The harness already ships `Explore`, `Plan` and `general-purpose`,
and `agent-orchestration` already instructs preferring built-ins. A custom
agent definition would add a file whose only content is a persona — which
`agent-developement.md` itself forbids.

Specialization in this architecture comes from the **brief**, not from an agent
definition. `agent-orchestration/assets/brief-template.md` plus a named
deliverable and a runnable check gives a `general-purpose` agent everything a
custom definition would, and the skill is reusable by any of them.

Revisit only if a concrete need appears for tool restriction (an agent that
must not write) or a committed model pin — both are agent-definition features
a brief cannot express.

---

## 3. The infrastructure after the proposals

### Stage 1 — after the first eight proposals plus the rules extraction

Everything still in one repository. `rules/` exists; nothing has left yet.

```text
.claude/
├── CLAUDE.md                   ~45 lines: what the project is, where things are,
│                               how to verify, what costs money, who approves what
├── settings.json               permissions (deny credit-spend, .env, the 1.7 GB db)
│                               + PostToolUse hook registration
├── rules/
│   ├── project/                architecture.md, imports.md, games.md, cost.md
│   ├── python/                 the 15 relocated references + precedence.md
│   ├── agents/                 knowledge-separation, delegation, improvement-criteria
│   └── engineering/            EMPTY — created so the taxonomy is visible
├── memory/
│   ├── index.md                the only always-cheap entry point: open items + pointers
│   ├── decisions/
│   │   └── agent-infrastructure.md
│   └── retrospectives/
│       └── <branch>.md         path computed by collect_evidence.py, by nothing else
└── skills/                     workflows only; every standard now lives in rules/
    ├── agent-orchestration/    − the tier table (→ rules/agents/delegation.md)
    ├── agent-retrospective/    + references/question-bank.md, path single-sourced
    ├── agent-skills/           + scripts/check_infra.py
    ├── branch-workflow/        restored from dev-workflow, repaired
    │   ├── SKILL.md
    │   ├── references/         proposals, designing, evaluating, roadmap,
    │   │                       prepare, run-phases, final-review, replanning
    │   ├── assets/             progress + report templates, approvals ledger
    │   └── scripts/            check_proposal.py, verify_report.py, verify_scope.py,
    │                           branch_state.py
    └── python-standards/       SKILL.md + scripts/ only; references/ became rules/python/

.github/workflows/ci.yml        + "Standards" step, + "Infrastructure" step
docs/                           unchanged — cited by rules/project/, never absorbed
.local/claude/branches/         unchanged layout; lifecycle now has a skill and a script
```

### Stage 2 — only if and when a second project exists

The portable half leaves; the project half stays. One upstream, N consumers.

```text
<owner>/claude-infrastructure           ← private marketplace + plugin, SHA-pinned
├── .claude-plugin/{marketplace,plugin}.json
├── skills/      all five                      ← portable
├── rules/       python/, agents/, engineering/ ← portable (route per D-2)
├── hooks/hooks.json                            ← the PostToolUse checkers
└── scripts/

scrydex.py/.claude/                     ← what a project actually owns
├── CLAUDE.md          ~25 lines: this project, and which plugin version it expects
├── settings.json      enabledPlugins + the deny rules (plugins cannot ship permissions)
├── rules/project/     the only rules a project owns
└── memory/            project retrospectives and findings
```

Net change at stage 1: one skill restored, one removed, four scripts added, one
settings file, two CI steps, one memory index, and a `rules/` tree that is 8
relocated files plus four new project rules. One new directory tree, and it is
the one the owner asked for. No new concept.

Stage 2 adds a repository and removes nothing from the system — it only changes
which repository holds it. It is deliberately gated on a second project
existing (A-12).

---

## 4. Enforcement layers

Each layer catches what the one below it cannot, and each is cheaper than the
one above it.

| Layer | Mechanism | Catches | Cost |
|---|---|---|---|
| 0. Permission | `settings.json` deny rules | Credit spend, secret reads, 1.7 GB writes | Zero |
| 1. Edit-time | `PostToolUse` hook on `src/**.py`, `tests/**.py` | Layout, naming, docs violations in the file just written | One checker run per edit |
| 2. Phase gate | `verify_scope.py` | Out-of-scope edits, AST drift, gate failures | One run per phase |
| 3. CI | ruff, mypy, pytest, standards, infrastructure | Everything above, plus cross-file and cross-version | One run per push |
| 4. Review | Independent reviewer agent, fresh context | Judgment: readability cost, intent, unstated requirement | One subagent |
| 5. Owner | Approval gates | Scope, merge, standard changes, credit spend | Human time |

Today only layer 3 exists, and only for ruff / mypy / pytest. Layers 0, 1 and 2
are the proposals with the highest ratio of reliability gained to effort spent.

A finding that reaches layer 4 or 5 and *could* have been caught at layer 1 is
the signal that drives layer 1's growth. That is the continuous-improvement
loop, and it is the retrospective's job to detect it.

---

## 5. The improvement loop

```
  Owner intent ──► notes.md
                      │
                      ▼
            [Agent]  proposal.md ──► Owner approval (digest bound by Code)
                      │
                      ▼
            [Agent]  phases dispatched ──► [Code] verify_scope.py per phase
                      │                            │
                      │                     fails ─┘ (one retry, then block)
                      ▼
            [Agent]  independent review ──► report.md ──► [Owner] merge
                      │
                      ▼
            [Agent]  retrospective ──► .claude/memory/retrospectives/<branch>.md
                      │                 findings routed by improvement-criteria.md
                      ▼
                 memory/index.md  ◄── open items surfaced to the next session
                      │
                      ▼
      script │ skill │ CLAUDE.md │ test │ hook │ decision record │ backlog
                      │
                      └──► next branch starts with the defect already impossible
```

The loop closes only if two things hold, and neither holds today:

1. **The retrospective's output path is computed, not chosen.** Three
   authorities compete for it (`audit.md` §3.4). One must win — the script's.
2. **Open findings are visible without reading every retrospective.**
   `memory/index.md` is the entire mechanism. I-01 and I-02 have been open since
   the only retrospective was written and nothing surfaces them.

---

## 6. Context budget

Always-loaded context after the proposals:

| Source | Now | After | Delta |
|---|---|---|---|
| `.claude/CLAUDE.md` | 104 lines | ~45 lines, then ~25 once a plugin carries the rest | −59, then −79 |
| `.claude/rules/project/cost.md` | — | ~5 lines, always | +5 |
| `.claude/rules/agents/*` ×3 | — | always-loaded (relocated, not new) | net 0 |
| `.claude/rules/python/*` ×5 | — | `paths:`-scoped: 0 unless a `.py` file is open | — |
| `.claude/settings.json` | — | ~30 lines (harness-parsed, not prose) | — |
| `.claude/memory/index.md` | — | ~20 lines, on demand | — |

On-demand context is unchanged in volume and improved in routing: no skill in
the target architecture loads a reference it was not routed to, and
`python-standards`' existing routing table remains the model for how that is
done.

The one measurable claim: the always-loaded file goes from 104 lines to roughly
45, of which 56 lines are a verbatim duplicate of an installed plugin skill.
Both figures come from `wc -l` on the current file and a `diff` against the
plugin. Everything else in this section is an anticipated benefit, not a
measurement.

---

## 7. Architectural decisions recorded

| # | Decision | Rationale |
|---|---|---|
| ~~A-1~~ | ~~No `.claude/rules/` or `.claude/standards/` tree~~ | **OVERTURNED.** `.claude/rules/` is a native harness concept with `paths:` scoping, not an inert convention; and the owner asked for relocation, which A-1 mistook for duplication. Superseded by A-9 |
| A-2 | No custom agent definitions | Harness built-ins plus a brief cover every current need |
| A-3 | Standards enforcement is a hook plus a CI step, not a skill instruction | A check an agent must remember is a check that does not run |
| A-4 | Branch records stay in gitignored `.local/` | They hold owner notes and local paths; git already holds the code history |
| A-5 | The retrospective path is computed by `collect_evidence.py` and by nothing else | Three authorities produced three answers; one must be code |
| A-6 | Memory grows from two directories, not eleven | One document does not justify a taxonomy |
| A-7 | `verify_scope.py` takes its scope from the proposal, not from flags | The proposal is already the approved authority on scope |
| A-8 | Plugin-duplicating project skills are removed, not reconciled | A project skill exists to encode project decisions, not to re-ship a plugin |
| A-9 | `.claude/rules/` in four domains, organized by applicability | Native loading with `paths:` scoping; supersedes A-1 |
| A-10 | Load tier is frontmatter (`paths:`), not a directory | Makes `agent-rules.md`'s `rules/` + `standards/` split unnecessary |
| A-11 | Portable infrastructure ships as a personal plugin from a private marketplace, not as copied directories | The platform's native answer; versioned and SHA-pinned, so one upstream serves N projects |
| A-12 | Distribution waits for a second project; the structural split does not | The extraction is valuable alone; packaging without a consumer is speculative |

A-2, A-6 and A-12 each decline or defer a supplied design document, and A-1 was
reversed by one. Each is an Owner decision, surfaced in `index.md`
§Owner decisions with the reasoning above.

**On A-1's reversal.** It is recorded struck through rather than deleted so the
error is legible: the first pass declined the owner's largest structural idea on
a factual mistake about the platform. The lesson belongs in
`memory/decisions/agent-infrastructure.md` — verify what the harness actually
does before declining a design on the grounds that it is unnecessary.

---

## 8. Memory, split by applicability

`project-agnostic-infrastructure.md` applies the same axis to memory, and it is
the right call — a lesson about inefficient delegation is reusable; a lesson
about this cache's schema is not.

`memory/index.md` gains one column, `Scope`, with three values:

| Scope | Example from the existing retrospective | Lives | Promotes to |
|---|---|---|---|
| `project` | "the storage facade imports storage before migrations, so a step importing the facade risks a cycle" | this repo, permanently | `rules/project/` |
| `language` | "`check_skill.py --strict` finds stale `SKILL_v*.md` files that prose review misses" | this repo until stage 2, then upstream | `rules/python/` or a skill |
| `agent` | "R-01 Write-only retrospectives — the workflow had no mechanical step to read a prior report" | this repo until stage 2, then upstream | `rules/agents/` or a skill |

Two rules follow, and `check_memory.py` enforces the first:

1. **Every finding declares a scope.** A finding without one cannot be routed,
   and routing is the only thing that makes a retrospective more than a diary.
2. **Promotion follows scope.** A `project` finding never leaves; an `agent`
   finding that recurs is the strongest candidate for the portable rule set,
   because it has been observed in more than one context.

This also answers a question the first pass left open: what `lessons/` would
have been for. It was never a directory — it is a column.

---

## 9. What this architecture is not

Stated plainly, because each was proposed in a supplied document and declined:

- **Not a parallel `standards/` tree.** Load tier is `paths:` frontmatter (A-10).
- **Not five agent personas.** The harness ships `Explore`, `Plan` and
  `general-purpose`; specialization comes from the brief (A-2).
- **Not a `read_rule.py` retrieval system.** `paths:` scoping plus a routing
  table plus `Read offset=` cover it; see `progressive-rule-retrieval`.
- **Not an eleven-directory memory taxonomy.** Two directories and a scope
  column (A-6, §8).
- **Not a second copy of `docs/`.** `rules/project/` cites project
  documentation; it never absorbs it. A rule that restates `docs/architecture.md`
  is a second authority, which is the failure every one of these decisions is
  trying to avoid.
- **Not a plugin yet.** The structural split is now; distribution waits for a
  second project (A-12).
