# Implement the Agent Infrastructure Upgrade

Implement the approved proposals in `.local/claude/proposals/` against the live
`.claude/` directory.

**The proposals are the specification. This file is the work order.** Where they
disagree, the proposal wins on *what* and this file wins on *sequencing and
authority*. Do not restate a proposal's content here or in a brief — route to it.

Read, in this order, before doing anything:

1. `.local/claude/proposals/index.md` — the map
2. `.local/claude/proposals/architecture.md` — the target, and the 12 recorded decisions
3. `.local/claude/proposals/roadmap.md` — phases, dependencies, shared files

Do **not** read all eleven proposals yourself. Each phase's subagent reads its own.

---

## 1. Scope

**In scope:** Phases 0 through 5 of `roadmap.md`, which is proposals #1–#10 plus
the `docs.md` split from #9.

**Out of scope:** `infrastructure-portability` (#11). Its own D-1 recommends
waiting for a second project, and that recommendation is adopted. Do not create a
marketplace repository, a plugin manifest, or `enabledPlugins`. If the owner
later says project two is real, that proposal is implemented on its own branch
and this file does not govern it.

**Also out of scope:** anything not named in a proposal. A proposal's §3
Components table is the exhaustive list of files it may touch. If work appears to
require a file outside every Components table, **stop and ask** — that is scope
growth, and `branch-workflow` treats it as a proposal amendment.

---

## 2. Authority

The owner has not answered the 55 decisions in the proposals' §11 sections.
**Apply every recommended default**, with these consequences made explicit
because they are the ones that change what gets built:

| Decision | Resolution applied |
|---|---|
| #10 D-1 — adopt `.claude/rules/`, overturning A-1 | **Yes.** Four domains, by applicability |
| #10 D-2 — Python rule scope | `paths: ["**/*.py"]`. No brace globs anywhere |
| #10 D-3 — Validation checklists | Travel **with the standard** |
| #10 D-4 — `rules/engineering/` | Created, left **empty** |
| #10 D-5 — `rules/project/cost.md` | **Always-loaded**, no `paths:` |
| #10 D-6 — `agent-orchestration` tier table | **Extracted** to `rules/agents/delegation.md` |
| #1 D-1/D-2/D-3 — credit spend, `git push`, `.env` | **Deny** all three |
| #1 D-4 — override `defaultMode` | **No** |
| #2 D-1 — prose path-reference checking | **Warn first**, promote to fail after one clean sweep |
| #2 D-3 — shebangs on 4 scripts | **Add them** |
| #3 D-1 — `Standards` CI step | **Blocks** for `check_style`/`check_naming`/`lint_docs`; `check_imports` reports only |
| #3 D-2 — `PostToolUse` hook | **Measure first** (its step 4), then decide. Dropping it is an acceptable outcome |
| #3 D-3 — cover `examples/` | **Yes**, after measuring the violation count |
| #3 D-4 — the 105 `wide-line` warnings | **Leave advisory.** Do not sweep them |
| #4 D-2 — skill name | `branch-workflow` |
| #4 D-3 — record layout | **Keep `__completed__/`**, add a `BACKLOG.md` for the 4 empty dirs |
| #4 D-6 — digest ceremony | **Keep**, now that `branch_state.py` computes it |
| #5 D-1 — scope source | **The proposal**, never flags |
| #5 D-2 — out-of-scope tolerance | `--allow-path` + a required `--allow-reason` |
| #5 D-3 — assertion comparison | **Into `astcheck.py`** behind `--assertions` |
| #5 D-5 — `verify_scope.py` in CI | **No.** Local phase gate only |
| #6 D-1 — `CLAUDE.md` §1–4 | **Remove.** They duplicate an installed plugin |
| #6 D-3 — title | **Match the filename** |
| #7 D-1 — `code-simplification` | **Remove** |
| #7 D-2 — rename `agent-skills` → `skill-authoring` | **Yes, last**, after `check_infra.py` exists |
| #7 D-3 — stale `.local/` skill copies | **Delete**, except `old-skills/dev-workflow/` until #4 step 2 consumes it |
| #8 D-1 — memory tree | **`index.md` + `decisions/` only** |
| #8 D-2 — the 76-question bank | **Restore**, loaded for full reviews only |
| #8 D-3 — I-03 | **Name** CI's commands; do **not** execute them in a retrospective |
| #8 D-5 — who closes a finding | Agent on verified evidence; **Owner** on rejection |
| #8 D-6 — retrospective cadence | Per-branch, plus per-session only on failure, rework or a significant decision |
| #9 D-1 — split `docs.md` | **Yes**, as `rules/python/docs.md` + its sub-references |
| #9 D-2 — `read_rule.py` | **Not built.** Record the deferral and its re-entry condition |
| #11 D-1 — package as a plugin | **Wait.** Out of scope, §1 |

Every other §11 decision: take its stated recommendation.

**Two things you may not decide.** Merging to `main`, and anything a proposal
marks as Owner authority. Stop and report instead.

**One question the owner must still answer, and it blocks Phase 3:**
`branch-workflow-restoration` D-1 — was `dev-workflow` deleted deliberately, or
as collateral of the `.agents/` → `.claude/` move? The default is *collateral*,
and Phases 0–2 proceed on it. **Ask before starting Phase 3.** If the deletion
was deliberate, Phase 3 is void and you stop there.

---

## 3. Preconditions

Run these first. All three are blocking.

1. **Commit the in-flight reorganization.** `git status` shows ~47 staged
   deletions under `.agents/skills/`, 13 unstaged under
   `.claude/skills/dev-workflow/`, and staged additions for two skills. Every
   proposal assumes that is committed. Commit it as one change set, with
   `.claude/skills/dev-workflow/` deletion **staged but its content preserved**
   at `.local/claude/old-skills/dev-workflow/` — Phase 3 needs it.
2. **`git add .claude/CLAUDE.md`.** It has never been committed (`audit.md`
   §3.10a). Nothing else in Phase 0 is safe until it is tracked.
3. **Branch.** `git switch -c agent-infrastructure`. Do not work on
   `code-standardization`, and do not merge to `main` — that is the owner's.

---

## 4. Execution rules

**Verification before assertion.** Report a check as passing only if you ran it
and saw the output. Every phase gate in `roadmap.md` is a command, not a
judgment. Paste the result.

**One phase, one change set.** Each phase lands as its own commit or short series.
A phase that fails its gate does not get a commit.

**Changes to `.claude/` may not take effect until the next session.** You are
editing the infrastructure you are running on. A rule you just wrote to
`.claude/rules/` is not necessarily loaded; a skill you just edited may be the
version you read at session start. Never verify a `.claude/` change by observing
your own behaviour — verify it with a script, a file read, or a fresh subagent.
This is the single most likely way to fool yourself in this task.

**Scripts over prose.** Several proposals add checkers. Each ships a
`test_`-prefixed self-check beside it asserting the rule fires on a fixture that
breaks it and stays quiet on one that does not. That is `agent-skills` §5 and it
is not optional.

**Record as you go.** Keep `.local/claude/branches/agent-infrastructure/progress.md`:
phase, status, gate command, gate result, commit SHA, deviations, blockers. One
file, written by you only. It is how the next session resumes.

**Stop conditions.** Stop and report to the owner on: a failed gate twice, an
assumption proved false, a file outside every Components table needing a change,
a destructive or hard-to-undo action, or any Owner-authority decision.

---

## 5. Delegation

Follow `.claude/skills/agent-orchestration/` — load it before your first
dispatch. Its rules bind here, in particular: delegate only when you can name the
reason, give one named deliverable and one runnable check, and **never write the
code you dispatched**. Your job is briefing, verifying and integrating.

**Do not delegate Phase 0.** Seven edits of a few lines each; the brief would
cost more than the work.

**Delegate every proposal implementation.** Each is the reading-cost case: a
subagent reads one proposal (and only that one) and returns a diff. That keeps
eleven proposals out of your context and keeps each implementer's context clean.

**Brief shape** — one deliverable, one check, no inherited history:

```
Implement <proposal-name> at .local/claude/proposals/<dir>/proposal.md.

Read: that proposal.md, its notes.md, and ONLY the repository files its §3
Components table names. Do not read the other proposals. Do not read
audit.md or architecture.md — anything you need from them is quoted in
your proposal.

Owner decisions: apply the recommended default from §11 for every D-item,
EXCEPT: <any overrides from §2 of PROMPT.md that apply to this proposal>.

Deliverable: the changes its §3 Components table describes, and nothing
outside that table.

Check, which you must run and paste the output of:
  <the proposal's own §9 criteria, as commands>

Constraints:
- Do not touch any file outside the Components table. If you believe you
  must, stop and return `blocked` with the reason.
- Do not modify .github/workflows/ci.yml or .claude/settings.json unless
  your proposal's Components table names it; if it does, APPEND to the
  existing content, never rewrite the file.
- Any script you add ships a test_ self-check beside it.
- Do not commit. Leave the working tree dirty and report the diff.

Return: files changed, each check's command and verbatim output, anything
you could not verify, and any deviation from the proposal with its reason.
```

**Tier** (from `agent-orchestration`): mechanical relocations and wiring →
**sonnet**. Proposals whose §5 is mostly Agent judgment — #4, #8, #10 — →
**opus**. Nothing here is a **haiku** task; every item involves reading a
specification and exercising judgment about an existing tree.

**Parallel, safe:** Phase 1 #2 ∥ #3. Phase 4 #6 ∥ #7 ∥ #8. Each writes disjoint
files; integrate one at a time and re-run the gate on the combined result.

**Sequential, no exceptions:** all of Phase 2 and Phase 3.

**Review at every phase gate.** One fresh subagent, no inherited context, after
the gate passes and before the commit:

```
Independently verify <phase> against .local/claude/proposals/roadmap.md's
gate for it, and against the §9 acceptance criteria of <the proposals it
covers>. You did not do this work and must not assume it is correct.

Re-run every gate command yourself. Do not trust a recorded result.
Inspect the diff against each criterion.

Return: per criterion, CONFIRMED or REFUTED with the command and its
output; anything claimed but not demonstrated; anything changed outside
the proposals' Components tables. Do not fix anything.
```

That review is the one delegation that costs more than doing it yourself and is
still right — it is the only check on your own assumptions.

---

## 6. Phases

Work `roadmap.md` in order. Its gates are authoritative; the notes below are only
what a fresh session would otherwise get wrong.

**Phase 0 — quick wins.** Inline, no subagents. Seven fixes, each with a
one-command check. Two were pulled forward and matter: `git add .claude/CLAUDE.md`
(§3), and removing `code-simplification`, without which Phase 1's gate is
unreachable. After this phase `check_skill.py --strict` is clean across every
skill — confirm that before moving on, because it is the baseline every later
warning is read against.

**Phase 1 — foundations.** #1 first and alone; it creates the `settings.json`
the other two append hooks to. **Verify #1's premise before relying on it**: that
a project `deny` rule actually overrides the user-level `defaultMode: auto`. Test
each deny rule by attempting the operation — and test a neighbouring *allowed*
operation too (`pytest tests/unit`, `git status`), because an over-broad matcher
that blocks real work is the failure mode. Do not test the deny rule on
`scrydex.db` by reading 1.7 GB; use a path-matching probe.

**Phase 2 — rules.** #10. The largest judgment in the whole task is which lines
are standard and which are workflow. Three constraints its implementer must not
miss, all in its §3: only the five routing parents move; the ten sub-references
stay in the skill because `.claude/rules/` has no on-demand tier; and three
references carry normative project facts that get extracted into `rules/project/`
rather than travelling. Its step 1 — confirming rule loading on the installed CLI
build — runs before anything moves.

**Phase 3 — the workflow. Ask the owner D-1 first (§2).** Then #4 steps 1–4, then
#5 in full, then #4 steps 5–9. They interleave; they do not stack. The dry run at
#4 step 8 is the only end-to-end proof and must run on real work —
`code-standardization`'s open `final` phase is the intended subject.

**Phase 4 — context and the loop.** #6 ∥ #7 ∥ #8. #6's `CLAUDE.md` must end
under 55 lines with no five-line block shared with any installed plugin, and must
name only skills that exist by then. #8 closes the loop; its `index.md` is what
makes a finding visible to the next session, and `check_memory.py` is what keeps
that index honest.

**Phase 5 — the `docs.md` split.** #9's remainder only. Its criterion 2 is the
one that matters: outside the parent's new routing table the split is lossless,
or a standard changed silently.

---

## 7. Done

The task is complete when:

- Every phase gate in `roadmap.md` has passed, with its output recorded in
  `progress.md`.
- `check_infra.py --strict` exits 0.
- `check_skill.py --strict` exits 0 for every skill.
- The `Standards` and `Infrastructure` CI steps both pass, and a deliberately
  introduced violation of each turns CI red and reverting turns it green.
- `pytest tests/unit` still passes at or above the 97% floor, and
  `.github/workflows/ci.yml`'s credential guarantee is unchanged
  (`git diff` on its header is empty).
- Every independent review's findings are resolved or recorded as accepted, with
  reasons.
- `.claude/memory/decisions/agent-infrastructure.md` records all 12 architectural
  decisions **including A-1's reversal and why** — a decision that was overturned
  is the most useful kind to keep.
- `.claude/memory/index.md` lists every finding still open, including anything
  this work deferred.

Then run `agent-retrospective` on the branch and stop. **Do not merge.** Report
to the owner: what landed, what each gate returned, what was deferred and why,
what the reviews found, and the decisions still waiting on them.

---

## 8. Known risks

- **You are editing your own infrastructure.** §4, paragraph 3. Verify with
  scripts and fresh subagents, never by observing yourself.
- **`paths:` glob semantics are undocumented.** Brace expansion, `**` behaviour,
  and what a glob matching nothing does. Use only plain `**/*.py` and
  `src/scrydex/**` forms. A rule whose glob silently matches nothing is a rule
  that never loads and never complains — the hardest failure here to detect.
- **`check_imports.py` reports 14 findings**, all deliberate exceptions the
  `code-standardization` branch retained after tracing a real import cycle, and
  the checker has **no suppression syntax**. It cannot be made to exit 0 without
  either a code change to the checker or a pinned expected output. Until #3 step 2
  settles which, it runs reporting-only. Do not "fix" those 14.
- **Two reviews of these proposals found ~20 factual errors between them**,
  mostly miscounts that propagated into plans. Treat every number in a proposal
  as checkable and check the ones your work depends on. Report any you find wrong
  rather than quietly working around it.
- **`.local/` is gitignored.** Branch records and this file are not versioned.
  Anything that must survive goes in `.claude/`.
