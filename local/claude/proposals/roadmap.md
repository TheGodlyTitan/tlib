# Implementation Roadmap

Eleven proposals. Six phases (0 through 5). The ordering is driven by three things: what
other proposals need in place, what is cheap enough to do immediately
regardless, and — new in this revision — whether a benefit can be realized at
all before a second project exists.

---

## Dependency graph

```
project-settings-and-permissions ──┬──► standards-enforcement-automation (hook half)
   (hooks block + deny rules)       └──► infrastructure-integrity-checks (hook half)
                                           │
                                           │ verifies
                                           ▼
                                    ┌──────────────────────────────┐
                                    │ project-context-rewrite      │
                                    │ skill-inventory-cleanup      │  independent
                                    │ memory-and-retrospection     │  of each other
                                    │ progressive-rule-retrieval   │
                                    └──────────────────────────────┘

branch-workflow-restoration (steps 1-4) ──► scope-verification-runner
         ▲                                            │
         └──────── steps 5-9 need ────────────────────┘

standards-enforcement-automation (step 1: invocation fix)
         └──► scope-verification-runner  (its gates invoke those checkers)

skill-inventory-cleanup (step 4) ──must not run before──► branch-workflow-restoration (step 2)

infrastructure-integrity-checks ──verifies──► rules-domain-extraction
                                                      │
                                      hard prerequisite│
                                                      ▼
                                           infrastructure-portability
                                                (gated on project #2)

rules-domain-extraction ──supersedes most of──► progressive-rule-retrieval
                        ──reshapes──► memory-and-retrospection (scope column)
                                      project-context-rewrite  (Rules row)
                                      branch-workflow-restoration (cite final addresses)
```

Five hard constraints:

1. `project-settings-and-permissions` before either hook. Nothing else can
   register a project hook.
2. `branch-workflow-restoration` steps 1–4 before `scope-verification-runner`
   (which needs `check_proposal.py` at a stable path), and that proposal before
   `branch-workflow-restoration` steps 5–9 (whose dry run needs the gate). **The
   two interleave; they do not stack.**
3. `skill-inventory-cleanup` step 4 must not delete
   `.local/claude/old-skills/dev-workflow/` before `branch-workflow-restoration`
   step 2 has consumed it.
4. `rules-domain-extraction` before `infrastructure-portability`. Packaging
   skills whose references are still project-coupled would ship this project's
   standards to every future one.
5. `rules-domain-extraction` before `branch-workflow-restoration` steps 2–3, so
   the restored references cite standards at their final address instead of
   being repointed twice.

Five shared files. The first two are append-only; the last three are edited by
more than one proposal in different sections and need their edits sequenced:

| File | Touched by | How |
|---|---|---|
| `.github/workflows/ci.yml` | `standards-enforcement-automation`, `infrastructure-integrity-checks` | Append a step each. First to land creates the pattern |
| `.claude/settings.json` `hooks` | the same two | Append an entry each |
| `agent-skills/SKILL.md` | `infrastructure-integrity-checks` (§5), `skill-inventory-cleanup` (§3 **and the directory rename**) | Different sections. Do the §-edits first, the rename last |
| `python-standards/SKILL.md` | `standards-enforcement-automation` (§Scripts), `progressive-rule-retrieval` (§Routing + sub-reference inventory) | Different sections, no conflict |
| `.claude/CLAUDE.md` | `project-context-rewrite` (rewrite), Phase 0 (`git add`) | Commit before rewriting |

The `agent-skills` → `skill-authoring` rename is the one that needs care: it
moves the directory holding `check_infra.py`, whose path is hard-coded into
`ci.yml` and the `settings.json` hook command — **neither of which
`check_infra.py` pass 2 scans**, since pass 2 reads `.claude/**/*.md` only. That
is why the rename is last, and why its step 6 greps those files explicitly.

---

## Phase 0 — Quick wins (hours, no dependencies)

Fixes to live defects. Each is minutes of work with a deterministic check, and
each is worth doing even if the rest of the roadmap is rejected.

| Fix | From | Verify |
|---|---|---|
| **`git add .claude/CLAUDE.md`** — the only always-loaded file has never been committed | `audit.md` §3.10a | `git ls-files .claude/CLAUDE.md` is non-empty |
| Remove `.claude/skills/code-simplification/` | `skill-inventory-cleanup` steps 1–2 | The `examples/` WARN is gone, so Phase 1's gate is reachable (closes I-02) |
| `agent-retrospective` template path `references/` → `assets/` | `memory-and-retrospection` step 1 | `check_skill.py --strict` → `[OK]` (closes a committed `[FAIL]`) |
| Shebangs on four `python-standards` scripts | `memory-and-retrospection` step 3 / `infrastructure-integrity-checks` step 2 | `check_skill.py --strict` → `[OK]` (closes I-01) |
| `python-standards/SKILL.md` §Scripts: root-relative invocation, document `--root` | `standards-enforcement-automation` step 1 | The printed command stops producing 42 false errors |
| Remove the 5 orphaned worktrees | `branch-workflow-restoration` step 1 | `git worktree list` shows one entry |
| Single-source the retrospective output path | `memory-and-retrospection` step 2 | `grep '\.agent/'` returns nothing |

**Why first:** four of these are defects a prior session shipped and a prior
retrospective already recorded. Clearing them means the later phases start from
a `--strict`-clean tree, so a new warning is visible rather than lost in noise.

Two of these were originally scheduled later and are pulled forward for a
reason: `git add .claude/CLAUDE.md` is the precondition for every proposal that
treats that file as committed infrastructure, and removing
`code-simplification` is what makes Phase 1's gate (`check_infra.py --strict`
exits 0) reachable at all — the `examples/` WARN cannot otherwise clear until
Phase 4.

---

## Phase 1 — Foundations (enforcement layers 0 and 3)

| # | Proposal | Priority | Why here |
|---|---|---|---|
| 1 | `project-settings-and-permissions` | **P0** | Prevents an externally-billed, irreversible consequence. Unblocks every hook |
| 2 | `infrastructure-integrity-checks` (steps 1–7) | **P1** | Makes `.claude/` self-checking before more is added to it |
| 3 | `standards-enforcement-automation` (steps 2–3, 6) | **P1** | Wires 1,741 lines of existing checkers into CI |

Can run **in parallel after #1**: #2 and #3 touch different trees and share only
an append to `ci.yml`.

**Phase gate:** `check_infra.py --strict` exits 0 (reachable because Phase 0
removed `code-simplification`); the `Standards` CI step passes for
`check_style`, `check_naming` and `lint_docs`, with `check_imports` reporting
only; a deliberately-broken reference and a deliberately-introduced layout
violation each turn CI red.

---

## Phase 2 — Rules, then the development workflow

| # | Proposal | Priority | Why here |
|---|---|---|---|
| 3a | `rules-domain-extraction` | **P1** | Foundational for everything project-agnostic; lands after #2 so the 18 moves and ~20 repointed references are verified rather than asserted |

**Phase gate:** `.claude/rules/` holds four domains; `git diff -M` shows renames
only; every `paths:` glob matches at least one file; opening a non-Python file
loads no Python rule.

This sits before the workflow restoration deliberately: `branch-workflow`'s
restored references cite standards, and citing them at their final address
avoids repointing the same files twice.

---

## Phase 3 — The development workflow (the largest gap)

| # | Proposal | Priority | Why here |
|---|---|---|---|
| 4 | `branch-workflow-restoration` steps 1–4 | **P0** | 24 record directories and an active practice with no governing skill |
| 5 | `scope-verification-runner` (all) | **P1** | The gate that makes the restored workflow trustworthy |
| 6 | `branch-workflow-restoration` steps 5–9 | **P0** | Condense, re-planning procedure, dry run |

**Strictly sequential.** This is the interleave noted above, and the reason the
two proposals are not merged: #5 is independently reviewable and independently
valuable, and #4's first four steps are useful before it exists.

**Phase gate:** a real branch runs end to end — a `check_proposal.py`-valid
proposal, one phase through `verify_scope.py` with a passing gate, a
`verify_report.py`-valid report. `code-standardization`'s open `final` phase is
the recommended subject (it is planned, approved and unrun).

**Blocked on D-1 of `branch-workflow-restoration`:** was `dev-workflow` deleted
deliberately, or as collateral of the `.agents/` → `.claude/` move? If
deliberate, this entire phase is void.

---

## Phase 4 — Context and the improvement loop

| # | Proposal | Priority | Why here |
|---|---|---|---|
| 7 | `project-context-rewrite` | **P1** | Best after #2, so its layout and skills tables are CI-verified rather than asserted |
| 8 | `skill-inventory-cleanup` steps 3–4 (§3 bullet, delete the stale `.local/` copies) | **P1** | Steps 1–2 ran in Phase 0; step 4 waits until #4 step 2 has consumed `old-skills/dev-workflow/` |
| 9 | `memory-and-retrospection` (steps 4–9) | **P1** | The loop closes once there is something to record findings about |
| 10 | `skill-inventory-cleanup` steps 5–6 (the `agent-skills` rename) | **P2** | After `check_infra.py` exists to prove no reference was missed |

#7, #8 and #9 are mutually independent and can run in parallel. #10 is last
because it is the churniest and least urgent change in the set.

**Phase gate:** `CLAUDE.md` under 55 lines with no block shared with any
installed plugin; `check_memory.py` green in CI; no project skill competing
with an installed plugin's description.

---

## Phase 5 — Deferred, conditional, and gated on a second project

| # | Proposal | Priority | Status |
|---|---|---|---|
| 11 | `progressive-rule-retrieval` — the `docs.md` split only, now `rules/python/docs.md` | **P3** | Do when convenient. Nothing depends on it |
| 12 | `infrastructure-portability` (`index.md` #11) | **P2** | **Gated on a second project existing.** Its benefit is structurally unmeasurable until then; the structural half already shipped in Phase 2 |
| — | `read_rule.py` + generated index | — | **Not scheduled.** Re-entry condition in that proposal §3 |
| — | A parallel `.claude/standards/` tree | — | **Declined** (A-10) — load tier is `paths:` frontmatter |
| — | Custom agent definitions | — | **Declined** (A-2) |
| — | Full 11-directory memory tree | — | **Deferred** (A-6), condition stated |

---

## Quick wins, parallelizable work, and what needs more investigation

**Quick wins** — all of Phase 0, plus `project-settings-and-permissions` (one
JSON file) and `standards-enforcement-automation` step 3 (one CI step).

**Safely parallel:**

- Phase 1: #2 ∥ #3 (after #1)
- Phase 4: #7 ∥ #8 ∥ #9

**Strictly sequential:** all of Phase 3.

**Needs investigation before committing:**

| Question | Blocks | How to resolve |
|---|---|---|
| Does a project `deny` rule override a user `defaultMode: auto`? | #1's entire premise | Verify in #1 step 3, before relying on anything else |
| Does a `PostToolUse` hook receive the edited file path? | The hook half of #2 and #3 | Read the `update-config` skill; if not, CI alone carries enforcement |
| What is the per-edit cost of two checker runs? | Whether the hook ships at all | #3 step 4 measures it. Dropping the hook is an acceptable answer |
| Was `dev-workflow` deleted deliberately? | All of Phase 3 | Owner, D-1 |
| How often is `docs.md` loaded, and how much is used? | The deferred retrieval mechanism | A retrospective, once #9 makes such a finding recordable |

**May not justify implementation:**

- `read_rule.py` and the generated index — five of six capabilities already
  exist; the sixth is `Read offset=`. Declined with a re-entry condition.
- The `PostToolUse` hooks — genuinely conditional on measured latency. CI alone
  is sufficient; the hook is the optional half of both proposals.
- The `agent-skills` → `skill-authoring` rename — real but cosmetic. Last for a
  reason.
- `lessons/` and `improvements/` memory subtrees — no content to put in them.

---

## Coherence check: do these form a system?

The eleven proposals divide cleanly along the enforcement layers in
`architecture.md` §4, with no layer unowned and no layer owned twice:

| Layer | Owned by |
|---|---|
| 0. Permission | `project-settings-and-permissions` |
| 1. Edit-time hook | `standards-enforcement-automation` (src) + `infrastructure-integrity-checks` (.claude) |
| 2. Phase gate | `scope-verification-runner` |
| 3. CI | both of the above, one step each |
| 4. Independent review | `branch-workflow-restoration` (`final-review.md`) |
| 5. Owner approval | `project-settings-and-permissions` (enforced) + `branch-workflow-restoration` (procedural) |
| Always-loaded context | `project-context-rewrite`, and `rules-domain-extraction` for the always-loaded rule tier |
| Rule organization and path scoping | `rules-domain-extraction` |
| Cross-project distribution | `infrastructure-portability` (gated) |
| On-demand context | `progressive-rule-retrieval` |
| The loop | `memory-and-retrospection` |
| Inventory hygiene | `skill-inventory-cleanup` |

Three cross-cutting threads tie them together:

1. **Every proposal that adds a check also adds its self-check**, per
   `agent-skills` §5. Four new `test_*.py` files across the set.
2. **Every proposal routes its own findings** into
   `memory-and-retrospection`'s index, so the next retrospective inherits them.
3. **No proposal introduces a new concept.** The target architecture is the
   same five skills (minus one, plus one restored), four new scripts, one
   settings file and two CI steps. `architecture.md` §3 is the whole shape.

### Sequencing sanity

Phase 0 and Phase 1 make the tree verifiable. Phase 2 files the standards where
they can be loaded and shared. Phase 3 restores the workflow that produces the
work. Phase 4 makes the system learn from it. Phase 5 is optional and, for
`infrastructure-portability`, gated on a second project existing. (Roadmap row
numbers and `index.md` proposal numbers diverge from row 7 on; rows are cited by
name here for that reason.) Stopping after any phase leaves a coherent system — which is the
property that makes the ordering safe.

The one ordering that is *not* safe is Phase 3 before Phase 1: restoring a
workflow skill with four scripts into a tree that has no infrastructure checker
means the restored skill's repaired references are asserted, not proven — and
stale references are precisely why the skill rotted the first time. Phase 2
before Phase 3 matters for a smaller reason: the restored references cite
standards, and citing them at their final address avoids repointing twice.
