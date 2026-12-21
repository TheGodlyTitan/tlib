# Skill Inventory Cleanup

## 1. Overview

**Remove** `.claude/skills/code-simplification/` — a 229-line fork of an
installed plugin skill whose objective two active plugins already pursue.
**Resolve** the `agent-skills` name collision with the installed plugin
namespace. **Record** the resulting boundary rule in `agent-skills/SKILL.md` §3
so the next skill does not repeat it. **Delete** the three stale copies of
retired skills held under `.local/`.

**Problem solved.** Four skills compete for "simplify this code" prompts in
every session, one of them a project fork of another. Trigger collision makes
which one fires unpredictable; the project's own `agent-skills` §3 names that
as a reliability cost and forbids it.

**Why necessary.** `agent-skills` v2.0.0 states the rules — disjoint
descriptions, no duplication across audiences, retire supersession rather than
stacking it, check the namespace. The repository violates all four in one
directory. An infrastructure that does not obey its own meta-skill cannot be
trusted to govern the skills added after it.

## 2. Current state

### `code-simplification`

`.claude/skills/code-simplification/` holds a 229-line `SKILL.md`, forked from
the 331-line `addy-agent-skills:code-simplification` plugin skill. The first
three description sentences are byte-identical; the body shares "## Overview",
"## When to Use", "## The Five Principles", "### 1. Preserve Behavior Exactly"
and the "ASK BEFORE EVERY CHANGE" block verbatim. The project version drops the
plugin's attribution line and moves examples into `examples/`.

```
$ ls .claude/skills/code-simplification/examples/
python.md  react.md  typescript.md
$ find src tests -name '*.ts' -o -name '*.tsx' -o -name '*.jsx' | wc -l
0
```

Two of three example files are for languages this repository does not contain.

```
$ python check_skill.py .claude/skills/code-simplification/ --strict
[WARN] Non-standard top-level directory 'examples/'
```

Four skills currently compete for the same prompts: the project skill, the
plugin it forked, `agent-skills:code-simplify` (the plugin's slash command), and
`ponytail:ponytail` — which is **active in every response of this session** and
pursues the same objective more aggressively. `ponytail:ponytail-review` makes
five.

Applying the project's own counterfactual removal test
(`references/knowledge-separation.md`), the skill fails all five questions —
worked through in `notes.md`.

### The `agent-skills` name collision

The project skill `agent-skills` shares its display name with the installed
plugin namespace `agent-skills:` (25 skills). The prior retrospective flagged
this in its Owner decisions section and left it unresolved:

> the installed plugin namespace `agent-skills:*` now shares the display name,
> which is legal but ambiguous when referring to either in conversation.

Unlike `code-simplification`, the *content* does not collide — the project skill
is a meta-skill about authoring skills, the plugin namespace is a collection of
development skills. This is a naming problem with a naming fix.

### Stale copies under `.local/`

| Path | Contents |
|---|---|
| `.local/claude/old-skills/dev-workflow/` | 13 files, 1,201 lines — the retired branch workflow |
| `.local/claude/old-skills/icollect-*/` | 5 retired skills |
| `.local/skill-ideas/legacy/legacy/` | A third copy of `docstring-writing`, `import-organizing`, `naming-conventions`, `code-style`, `skill-lifecycle` |
| `.local/.archive/import-organizing/` | A fourth copy of `import-organizing` |

`agent-skills` §3: "Retire supersession, do not stack it. … Leaving the old
skill in place means both load and the agent obeys whichever it read last." The
`.local/` copies are gitignored and therefore do not load — but they are four
competing authorities for a reader, and `dev-workflow` is about to be promoted
back out of there by a separate proposal.

Evidence: `audit.md` §3.2, §1.3; `notes.md`.

## 3. Proposed solution

### Remove `code-simplification`

Delete the directory in a dedicated change set, per `agent-skills` §3 ("delete
the superseded directories in a dedicated change set and update every reference
to them"). One reference remains: `.claude/memory/retrospectives/code-standardization.md:53`,
which raises I-02 against it. That is a historical record and is **left
unchanged** — `infrastructure-integrity-checks` D-4 rules such citations
`[STALE]` rather than errors. Closing I-02 happens in `memory/index.md`, not by
editing the retrospective.

Nothing replaces it. The capability is already installed four times over, and
one of those is active unconditionally.

### Rename or retain `agent-skills` — Owner decision D-2

Recommended: rename the project skill to **`skill-authoring`**. It describes
what the skill does, collides with no installed namespace, and reads
unambiguously in conversation ("use skill-authoring"). The rename touches:

- the directory name and the frontmatter `name` field, which `check_skill.py`
  requires to match;
- four prose references in
  `.claude/memory/retrospectives/code-standardization.md:5,38,62,63` — the only
  places in `.claude/` that name the skill (`grep -rn 'agent-skills'
  .claude/skills/agent-retrospective/` returns nothing);
- **files outside `check_infra.py` pass 2's scan**: the `ci.yml` step and the
  `settings.json` hook command, both of which hard-code
  `.claude/skills/agent-skills/scripts/check_infra.py`. Pass 2 reads
  `.claude/**/*.md` only, so the rename's own safety net does not cover the two
  files the rename would break. Step 6 must grep `ci.yml`, `settings.json` and
  `pyproject.toml` explicitly;
- `audit.md`, `architecture.md` and five proposals in this directory.

### Consolidate the `.local/` copies

Keep exactly one copy of each retired skill, under
`.local/claude/old-skills/`, and only until its successor lands:

- `dev-workflow/` — retained until `branch-workflow-restoration` ships, then
  removed. Git holds the history (`git show HEAD:.claude/skills/dev-workflow/`).
- `icollect-*/`, `.local/skill-ideas/legacy/legacy/`,
  `.local/.archive/import-organizing/` — removed. All five are superseded by
  `python-standards`, and `git log` holds them.

### Record the boundary rule

Add to `agent-skills/SKILL.md` §3, as one bullet:

> **Check the installed plugins first.** Before adding a project skill, list the
> installed plugin skills and read their descriptions. A project skill exists to
> encode *this project's* decisions; if the behaviour it prescribes is already
> installed, do not fork it — cite it, or write only the project-specific delta.

This meets an admission criterion ("establishes a constraint or prohibition")
and addresses an observed failure, so it earns its place under the skill's own
rules.

### Components

| Component | Change |
|---|---|
| `.claude/skills/code-simplification/` | **Removed** (4 files) |
| `.claude/skills/agent-skills/` | **Renamed** to `skill-authoring/` (D-2) |
| `agent-skills/SKILL.md` §3 | **Modified** — one bullet added |
| `.local/claude/old-skills/icollect-*/` | **Removed** |
| `.local/skill-ideas/legacy/legacy/` | **Removed** |
| `.local/.archive/import-organizing/` | **Removed** |
| `.local/claude/old-skills/dev-workflow/` | **Retained** until `branch-workflow-restoration` ships |

## 4. Expected improvements

**Measurable:**

- 4 files and 229 `SKILL.md` lines removed from `.claude/`.
- `check_skill.py --strict` WARN count for the repository drops by one
  (closes prior retrospective I-02).
- Competing triggers for "simplify this" drop from 4 project-and-plugin to 3
  plugin-only. The project stops contributing to the collision.

**Anticipated:**

- *Reliability:* which skill fires on a simplification prompt becomes a
  question about the installed plugins only, not about plugin-versus-project
  precedence. The harness's selection behaviour between a project skill and a
  same-named plugin skill is **unmeasured**, which is itself the argument for
  not depending on it.
- *Maintainability:* the forked skill will drift further from its upstream with
  every plugin update, and nothing tracks that. Removing it removes the drift.
- *Context:* a skill that does not fire costs nothing; a skill that fires
  instead of `ponytail` costs 229 lines of generic advice. Unmeasured, because
  it depends on which fires.

**Explicitly not claimed:** no change to code quality. `ponytail` and the
`python-standards` checkers do that work and are unaffected.

## 5. Executor mapping

| Step | Executor | Note |
|---|---|---|
| Decide whether the project needs its own simplification skill | **Owner** | A preference about their own tooling |
| Apply the counterfactual removal test | **Agent** | Judgment against stated criteria |
| Confirm no file references the skill | **Code** | `grep -r code-simplification .claude/` |
| Confirm git holds the retired copies | **Code** | `git log --diff-filter=D --name-only` |
| Delete the directories | **Code** | Mechanical |
| Choose the replacement name for `agent-skills` | **Owner** | Naming preference |
| Update every reference after the rename | **Code**, verified by `check_infra.py` | Path resolution |

**Converted to deterministic:** the reference sweep after a rename. The
`.agents/` → `.claude/` move produced three dead references because it was done
by hand; `check_infra.py` makes the sweep a command.

**Must stay probabilistic:** the admission judgment itself. Whether an
instruction resolves ambiguity between valid approaches is not computable.

**Must stay with the Owner:** both decisions. Removing a skill they chose to add
and renaming one they chose to name are preferences, not defects, however strong
the evidence.

## 6. Implementation plan

**Additions:** one bullet in `agent-skills/SKILL.md` §3.

**Modifications:** the `agent-skills` → `skill-authoring` rename and its
reference updates (D-2 only).

**Removals:** `code-simplification/` (4 files); three stale `.local/` copies.

**Steps:**

| # | Deliverable | Verify |
|---|---|---|
| 1 | `grep -r 'code-simplification' .claude/ .github/` matches only the skill itself and the retrospective that raises I-02 | Command output |
| 2 | Delete `.claude/skills/code-simplification/` in its own commit | `check_skill.py` sweep shows one fewer WARN |
| 3 | Add the plugin-boundary bullet to §3 | `check_skill.py agent-skills --strict` → `[OK]` |
| 4 | Confirm `git log` holds each `.local/` copy's content, then delete | `git show` retrieves each; directories gone |
| 5 | *(D-2)* Rename the skill directory and frontmatter `name` | `check_skill.py` name↔directory match passes |
| 6 | *(D-2)* Update all references, **including `ci.yml` and `settings.json`, which pass 2 does not scan** | `check_infra.py` pass 2 clean **and** `grep -rn 'skills/agent-skills' .github/ .claude/settings.json pyproject.toml` returns nothing |

Steps 1–4 are independent of steps 5–6. Each commit is reversible.

**Migration:** none for `code-simplification` — no consumer. For the rename,
conversational references in past branch records become stale; they are
historical and are left as `[STALE]` per `infrastructure-integrity-checks` D-4.

**Testing:** step 2's verification is the sweep. There is nothing to unit-test;
this proposal removes code rather than adding it.

**Documentation:** the §3 bullet. `audit.md` and `architecture.md` already
record the verdict.

## 7. Dependencies

- **Resolves** `infrastructure-integrity-checks` D-2 (the `examples/` WARN).
- **Blocks nothing.** Every other proposal is indifferent to it.
- **Coordinate with** `branch-workflow-restoration`: step 4 must not delete
  `.local/claude/old-skills/dev-workflow/` until that proposal has used it as
  its source.
- **Coordinate with** `infrastructure-integrity-checks`: the D-2 rename is much
  safer after `check_infra.py` exists, because it is the thing that proves no
  reference was missed. Recommended order: integrity checks first, rename
  second.
- **Conflicts:** none.
- **Platform:** how the harness resolves a project skill against a same-named
  plugin skill is undocumented here and unmeasured. This proposal removes the
  dependency on that behaviour rather than characterizing it.

## 8. Alternatives and trade-offs

| Alternative | Why not |
|---|---|
| Keep the skill, narrow its description to avoid collision | The content still fails all five counterfactual questions. A narrower description on redundant content is a smaller version of the same problem |
| Keep it, rewrite it as project-specific | Defensible — but nothing project-specific has been written down yet. That is a *new* skill with real content, not a retained fork. Offered as D-1b |
| Keep it, add `examples/` to `ALLOWED_TOP_LEVEL_DIRS` | Widening a checker rule to accommodate one skill that should not exist. Fixes the symptom the checker reports and none of the four real problems |
| Delete `examples/react.md` and `examples/typescript.md` only | Removes the most visible defect and leaves the trigger collision, the model-knowledge content, and the fork drift |
| Leave everything | Four competing triggers, with the active `ponytail` plugin among them, and a fork that drifts silently from upstream |

**Costs and risks:**

- **Capability loss if the plugins are uninstalled.** The project would lose its
  simplification skill with them. Low: `ponytail` is the owner's own active
  configuration, and the plugin skill is recoverable. Mitigated by git history.
- **The rename is churn.** Six reference sites plus every conversational habit.
  Mitigated by doing it after `check_infra.py` exists. This is why D-2 is
  recommended but separable.
- **Deleting `.local/` copies loses the only on-disk reference.** Verified
  against `git log` in step 4 before any deletion. `dev-workflow` is explicitly
  exempted until its successor ships.

**Improving existing infrastructure instead?** Improving
`code-simplification` would mean writing the project-specific simplification
decisions that do not yet exist. That is worth doing *as its own task* if the
owner wants it — and is strictly better than editing a plugin fork into shape.

## 9. Acceptance criteria

1. `.claude/skills/code-simplification/` does not exist.
2. `grep -r 'code-simplification' .claude/ .github/` matches only
   `.claude/memory/retrospectives/code-standardization.md` (the I-02 record,
   left as history) and `.claude/memory/index.md` (where I-02 is closed).
3. `check_skill.py` across every remaining skill reports no `examples/` WARN.
4. `agent-skills/SKILL.md` §3 contains the plugin-boundary rule, and
   `check_skill.py agent-skills --strict` exits 0.
5. `.local/claude/old-skills/icollect-*`, `.local/skill-ideas/legacy/legacy/`
   and `.local/.archive/import-organizing/` do not exist, and `git show`
   retrieves each deleted skill's former content.
6. *(D-2)* No directory or frontmatter `name` under `.claude/skills/` matches an
   installed plugin namespace; `check_infra.py` pass 2 is clean; and
   `grep -rn 'skills/agent-skills' .github/ .claude/settings.json pyproject.toml`
   returns nothing — the three files pass 2 does not read.

Criteria 1–5 are deterministic. Criterion 6 depends on D-2.

## 10. Priority and effort

| Dimension | Assessment |
|---|---|
| Impact | **Moderate.** Removes a live reliability hazard (unpredictable trigger) and closes a deferred item. Does not add capability |
| Complexity | **Very low** for the removal; **low** for the rename |
| Effort | Removal: under an hour, mostly verification. Rename: an hour, mostly reference sweeping |
| Maintenance | **Negative** — this proposal reduces the surface to maintain |
| Risk | **Low.** Reversible from git. The rename's risk is a missed reference, which `check_infra.py` catches |
| Priority | **P1** for the removal (a quick win, and it unblocks a clean `--strict` sweep). **P2** for the rename — real, but cosmetic next to everything else |

## 11. Owner decisions

| # | Decision | Type | Recommendation |
|---|---|---|---|
| D-1 | Remove `code-simplification`? | Architectural + personal preference | **Remove.** It fails all five counterfactual questions, duplicates an installed plugin verbatim, ships examples for two absent languages, and competes with the `ponytail` plugin the owner runs in every session |
| D-1b | If removed, commission a small project-specific simplification skill to replace it? | Workflow preference | **Not now.** No project-specific simplification decisions are written down anywhere. Write them when a retrospective finds one; do not scaffold for it |
| D-2 | Rename `agent-skills` → `skill-authoring`? | Personal preference (naming) | **Yes, after `check_infra.py` lands.** The collision is real but benign; the rename is cheap and permanent, and `check_infra.py` is what makes it safe |
| D-3 | Delete the `.local/` copies of retired skills? | Workflow preference | **Yes**, except `dev-workflow` until its successor ships. Four copies of one retired skill is confusion, and git holds every one |

D-1 is the decision this proposal exists for. D-2 and D-3 are independent and
can be answered later.

## 12. References

**Source documents**

- `.claude/skills/agent-skills/SKILL.md` §3 — "Scope by audience", "Keep
  descriptions disjoint", "Retire supersession, do not stack it", "Check the
  namespace". Every rule this proposal applies is already written there
- `.claude/skills/agent-skills/references/knowledge-separation.md` — admission
  criteria and the counterfactual removal test
- `.claude/memory/retrospectives/code-standardization.md` — I-02, and the
  namespace collision left open under Owner decisions

**Codebase**

- `.claude/skills/code-simplification/` — the skill under review
- `~/.claude/plugins/cache/addy-agent-skills/agent-skills/0.6.11/skills/code-simplification/SKILL.md`
  — the upstream it was forked from
- The active session's skill listing — four competing triggers, `ponytail`
  active unconditionally

**Related proposals**

- `infrastructure-integrity-checks` — resolves its D-2; provides the rename's
  safety net
- `branch-workflow-restoration` — must consume `old-skills/dev-workflow/` before
  step 4 deletes its siblings
- `project-context-rewrite` — applies the same duplication finding to `CLAUDE.md`

**Supporting evidence** — `audit.md` §3.2, §1.3, §7; `notes.md`.
