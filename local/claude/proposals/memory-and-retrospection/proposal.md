# Memory and Retrospection

## 1. Overview

**Fix** the three competing authorities for the retrospective's output path,
leaving `collect_evidence.py` as the only one. **Fix** the broken template
reference that makes `check_skill.py --strict` fail. **Restore** the question
bank from `session-retrospection.md` as an on-demand reference. **Add**
`.claude/memory/index.md` — the mechanism that makes an open finding visible to
the next session — and `decisions/agent-infrastructure.md`. **Add**
`check_memory.py` to keep the index true.

**Problem solved.** The improvement loop writes but does not read. Three
findings (I-01, I-02, I-03) have been open since the only retrospective was
written; two were re-confirmed open during this audit by re-running the same
checker. Nothing surfaces them, so nothing closes them.

**Why necessary.** Every other proposal here improves the infrastructure once.
This is the one that makes it keep improving. Without a read path, a
retrospective is a diary.

## 2. Current state

```
$ find .claude/memory -type f
.claude/memory/retrospectives/.gitkeep
.claude/memory/retrospectives/code-standardization.md
```

One document. No index, no decision record, no lessons, no improvement backlog.

### Three authorities for one path

`agent-retrospective/SKILL.md` step 5 says to write to "the relevant
implementation directory" as `retrospective.md`, or failing that to
`.agent/retrospectives/<UTC-date>-<unique-session-id>.md`. `collect_evidence.py`
computes `.claude/memory/retrospectives/<branch>.md`. The one existing file sits
at the third path — the script's. `.agent/` does not exist.

### A committed `[FAIL]`

```
$ python check_skill.py .claude/skills/agent-retrospective/ --strict
[FAIL] SKILL.md references missing file: 'references/retrospective-template.md'
```

The template is at `assets/retrospective-template.md`. The retrospective that
rewrote this skill shipped the failure.

### Findings that nobody reads

The one retrospective's Improvement backlog lists I-01 (shebangs on four
`python-standards` scripts), I-02 (`code-simplification`'s `examples/`), and
I-03 (`collect_evidence.py` captures no verification results). I-01 and I-02
were re-confirmed open during this audit. They are visible only inside that one
file, and nothing gives a new session a reason to open it.

The skill's own step 1 instructs reading prior reports and carrying unresolved
findings forward — which works only if the reader knows which file to open and
there is one. With 12 completed branches ahead, "read the prior retrospectives"
becomes an unbounded read.

### The question bank, discarded

`session-retrospection.md` holds **76 questions in 10 categories**. `SKILL.md`
step 3 compresses all of it into one sentence naming 12 nouns. The nouns are the
categories; the questions are what produce findings. Several earn their place
alone — "What did I do that did not actually require intelligence?", "At what
earliest point could [the mistake] have been detected?", "What knowledge did I
rediscover that should already have been recorded?" That last is the loop's
entire purpose and is absent.

### Evidence collection is thin, and honestly so

`collect_evidence.py` captures git state and an explicit `limitations` list. It
captures no test results, checker results, token usage, retries or elapsed time.
The skill says to mark unavailable evidence explicitly, and the one
retrospective duly reports "Execution metrics: Unknown — no instrumentation."
I-03 proposes fixing this and names the obstacle: no project-wide verification
command is recorded anywhere the script can read.

Evidence: `audit.md` §3.4, §3.10; `notes.md`.

## 3. Proposed solution

### Single-source the path

Delete both alternative paths from `SKILL.md` step 5. The script computes the
path; the skill reads it from the script's JSON. One sentence replaces three.

### Fix the template reference

`references/retrospective-template.md` → `assets/retrospective-template.md`.
One character class. Closes the `[FAIL]`.

### `references/question-bank.md` — the restored bank

The 10 categories and 76 questions, as a reference loaded **only for a full
review** (step 2 of the skill already distinguishes lightweight from full). A
lightweight review stays a lightweight review.

This is progressive disclosure done exactly as `python-standards` does it:
`SKILL.md` routes, the reference carries the volume. It costs nothing on a
routine session and supplies the actual analytical content on a substantial one.

Each category is also annotated with its routing target from
`improvement-criteria.md`, so a finding arrives pre-routed:

| Category | Findings usually route to |
|---|---|
| Deterministic execution and scripts | a script |
| Skills | an existing or new skill |
| Rules and standards | a reference, a checker, or CI |
| Context engineering | `CLAUDE.md` or a routing table |
| Owner interaction | `CLAUDE.md`, or a `settings.json` boundary |
| Verification and reliability | a test, a gate, or a hook |
| Memory and knowledge retention | `memory/index.md` or a decision record |

### `.claude/memory/index.md` — the read path

~20 lines, the only memory file a session ever needs to open unprompted:

```markdown
# Memory Index

## Open findings
| ID | Finding | Scope | Priority | Target | Since |
|----|---------|-------|----------|--------|-------|
| I-01 | Shebangs missing on 4 python-standards scripts | language | P3 | rules/python/ | 2026-12-19 |
| I-03 | collect_evidence.py captures no verification results | agent | P2 | agent-retrospective/scripts/ | 2026-12-19 |

## Decisions
- Agent infrastructure → decisions/agent-infrastructure.md

## Retrospectives
- 2026-12-19 code-standardization → retrospectives/code-standardization.md
```

**The `Scope` column is the portable/project axis** that
`project-agnostic-infrastructure.md` asks memory to carry, and it is a column
rather than a directory for the same reason load tier is frontmatter: one fact,
one place, queried by field. Three values:

| Scope | Means | Promotes to | Leaves this repo? |
|---|---|---|---|
| `project` | True of this application only — a cache schema, an import cycle | `rules/project/` | Never |
| `language` | True of Python anywhere | `rules/python/` or a skill | At stage 2 |
| `agent` | True of how agents operate anywhere | `rules/agents/` or a skill | At stage 2 |

An `agent`-scoped finding that recurs is the strongest candidate for the
portable rule set: it has been observed in more than one context, which is the
only real evidence that a lesson generalizes. This also answers what
`memory-management.md`'s `lessons/` directory was for — it was never a
directory.

Three rules, stated in the file itself:

1. A finding is listed here or it does not exist.
2. A finding is closed here explicitly — verified, rejected, or superseded —
   never left to lapse (`improvement-criteria.md` already requires this).
3. The index holds pointers and open items only. Never content.

### `decisions/agent-infrastructure.md`

This overhaul alone generates 55 owner decisions and 12 architectural ones
(`architecture.md` §7). Recording "we chose not to build `.claude/rules/`, and
why" prevents the next agent re-reading `agent-rules.md` and proposing it again.
One file, append-only, dated entries.

### `check_memory.py`

```
python .claude/skills/agent-retrospective/scripts/check_memory.py
```

- Every retrospective under `retrospectives/` is linked from `index.md`.
- Every open finding in `index.md` resolves to a retrospective that raised it.
- Every finding ID in a retrospective's backlog is either in `index.md` or
  marked closed there.
- Every path in `index.md` exists.
- No finding carried forward three or more sessions lacks P1 (the rule
  `improvement-criteria.md` already states, unenforced).

Runs in the `Infrastructure` CI step that `infrastructure-integrity-checks`
adds. The index stops being a file someone maintains.

### Deliberately not built

`memory-management.md`'s `lessons/{codebase,workflow,tooling,context}.md` and
`improvements/{backlog.md,in-progress/,complete/}`. A retrospective's findings
*are* the lessons; `index.md` *is* the backlog. Eleven directories for a store
holding one document is a taxonomy without data. Revisit when the index exceeds
roughly 30 open findings or 15 retrospectives — a condition, not a date.

### Components

| Component | Change |
|---|---|
| `agent-retrospective/SKILL.md` | **Modified** — template path; one path authority; question-bank routing |
| `agent-retrospective/references/question-bank.md` | **New** — restored from the source document |
| `agent-retrospective/scripts/check_memory.py` + test | **New** |
| `.claude/memory/index.md` | **New** |
| `.claude/memory/decisions/agent-infrastructure.md` | **New** |
| `collect_evidence.py` | **Modified** — I-03, conditional on D-3 |
| `improvement-criteria.md` | **Unchanged** — already correct; now enforced |
| `assets/retrospective-template.md` | **Modified** — a backlog row format `check_memory.py` can parse |

## 4. Expected improvements

**Measurable:**

- 3 path authorities → 1.
- 1 `[FAIL]` → 0.
- 76 questions available on demand, up from 12 category nouns.
- Open findings visible from one ~20-line file instead of 12 retrospectives.
- `check_memory.py` fails CI on an unlinked retrospective or a stale finding.
- I-01 closed directly (one line in four files).

**Anticipated:**

- *Continuous improvement:* the loop closes. This is the proposal's whole point
  and it is not directly measurable — the evidence will be whether findings
  start getting closed. The current rate is 0 of 3.
- *Agent output quality:* a full review with 76 questions produces sharper
  findings than one with 12 nouns. Unmeasured, and genuinely uncertain — more
  prompts can also produce more noise. Step 2's lightweight/full split is the
  guard.
- *Token consumption:* the question bank is loaded only for full reviews, so
  routine sessions pay nothing. `index.md` is ~20 lines against reading 12
  retrospectives.
- *Owner intervention:* a decision recorded once stops being re-litigated. The
  `.claude/rules/` question would otherwise recur every time someone reads
  `agent-rules.md`.

**Explicitly not claimed:** no evidence that more questions yield better
retrospectives. One retrospective exists; there is no baseline. The honest claim
is that the source material was discarded without a stated reason and is cheap
to make available again.

## 5. Executor mapping

| Step | Executor | Note |
|---|---|---|
| Collect repository state | **Code** — `collect_evidence.py` | Already code |
| Compute the output path | **Code** | Already code; now the *only* authority |
| Decide review depth | **Agent** | Judgment about session significance |
| Analyze execution against the questions | **Agent** | Irreducibly probabilistic |
| Route a finding to script / skill / rule / test | **Agent**, guided by `improvement-criteria.md` | Judgment within a stated taxonomy |
| Validate report structure | **Code** — `validate_retrospective.py` | Already code |
| Check index consistency | **Code** — `check_memory.py` | New; was nothing |
| Flag a finding carried 3+ sessions as P1 | **Code** | Was a prose rule nothing evaluated |
| Approve a proposed improvement | **Owner** | Preserved |
| Implement an approved improvement | **Agent** | In a separate change set |
| Verify the improvement worked | **Code** | Compare against baseline where one exists |

**Converted to deterministic:** path resolution, index consistency, the
3-sessions-to-P1 escalation, and the existence check on every claimed finding
target. All four were prose.

**Must stay probabilistic:** the analysis itself. Reconstructing what happened
and why, identifying a root cause, and judging whether a finding is worth acting
on — none is computable, and `collect_evidence.py` is deliberately limited to
repository state for exactly that reason.

**Must stay with the Owner:** approving improvements, and anything touching
shared infrastructure. The skill's rule — "Do not change global instructions,
skills, scripts or product code without owner approval" — is preserved.

## 6. Implementation plan

**Additions:** `question-bank.md`, `check_memory.py` + test, `index.md`,
`decisions/agent-infrastructure.md`.

**Modifications:** `SKILL.md` (three edits), `assets/retrospective-template.md`
(parseable backlog rows), `collect_evidence.py` (D-3).

**Removals:** the two alternative paths in `SKILL.md` step 5.

**Steps:**

| # | Deliverable | Verify |
|---|---|---|
| 1 | Fix the template reference | `check_skill.py agent-retrospective --strict` → `[OK]` |
| 2 | Single-source the path in step 5 | `grep '\.agent/\|relevant implementation directory'` returns nothing |
| 3 | Close I-01: shebangs on four scripts | `check_skill.py python-standards --strict` → `[OK]` |
| 4 | `references/question-bank.md`; route it from step 2/3 | All 10 categories present; `check_skill.py` resolves the reference |
| 5 | `index.md` seeded with I-01 (closed by step 3), I-02, I-03 | Every link resolves |
| 6 | `decisions/agent-infrastructure.md` seeded from `architecture.md` §7 | 8 architectural decisions recorded |
| 7 | `check_memory.py` + `test_check_memory.py` | Detects an unlinked retrospective and a stale finding on fixtures |
| 8 | Wire into the `Infrastructure` CI step | Deleting an `index.md` row turns CI red |
| 9 | *(D-3)* `collect_evidence.py` records verification results | Captured from CI's run lines, not prose |

Steps 1–3 are **minutes each** and worth doing regardless of the rest. Steps 1
and 3 close a live `[FAIL]` and a deferred item.

**Migration.** The one existing retrospective needs its backlog rows reformatted
to whatever `check_memory.py` parses — three rows. Nothing else to migrate.

**Testing.** `test_check_memory.py` is mandatory per `agent-skills` §5: each
rule asserted on a fixture that breaks it and one that does not. Step 8 is the
integration proof.

**Documentation.** `index.md` states its own three rules. `question-bank.md`
states when it is loaded. No other document changes.

## 7. Dependencies

- **Depends on** `infrastructure-integrity-checks` for the CI step
  `check_memory.py` joins (step 8 only). Steps 1–7 are independent.
- **Feeds** `branch-workflow-restoration`: stage 6 of that lifecycle is the
  retrospective, and the restored skill is what triggers it. Either order works.
- **Step 3 overlaps** `infrastructure-integrity-checks` step 2 — both close
  I-01. Whichever lands first does it; the other verifies.
- **I-03 depends on** `project-context-rewrite` or `ci.yml` as the source of the
  verification commands. **Recommended: read CI's run lines, not `CLAUDE.md`
  prose** — a script parsing prose is a script that breaks on an edit.
- **Records decisions from** every other proposal. `decisions/agent-infrastructure.md`
  is where the ~25 owner decisions land once answered.
- **Conflicts:** none.
- **Platform:** none. Stdlib Python, markdown files.

## 8. Alternatives and trade-offs

| Alternative | Why not |
|---|---|
| Build `memory-management.md`'s full 11-directory tree | A taxonomy for one document. `lessons/` would be four empty files; the branch directories already demonstrate what empty directories become |
| No index; instruct the agent to read all retrospectives | Unbounded and growing. Step 1 of the skill already says to read prior reports, and three findings still went unread |
| Put open findings in `CLAUDE.md` | Always-loaded context for items that are mostly irrelevant to a given session. `project-context-rewrite` is cutting that file, not growing it |
| Track findings in git issues | The repository has issue templates but the records are deliberately local and gitignored. Splitting findings across both is two authorities |
| Keep the 12-noun summary; skip the question bank | Defensible — the nouns are cheaper. But the source material was discarded with no stated reason, and an on-demand reference costs nothing until loaded |
| Leave the three path authorities | The script already wins in practice. The cost is an agent reading `SKILL.md` and writing to `.agent/`, which does not exist |

**Costs and risks:**

- **Index rot.** An index nobody updates is worse than none — it asserts
  completeness falsely. `check_memory.py` plus the CI step is the entire
  mitigation, and step 8 is therefore not optional.
- **Question-bank bloat.** 76 questions can produce 80 shallow findings. The
  skill's existing rule — "Never manufacture a recommendation to fill the
  report" — is the guard and must be restated alongside the reference.
- **Decision-record drift.** A decision record that contradicts the
  infrastructure is a new authority to reconcile. Mitigated by recording
  *decisions and their reasoning*, never mechanisms — those live in skills.
- **I-03 fragility.** Running verification commands inside a retrospective has
  side effects, as the finding itself notes. D-3 addresses it.

**Improving existing infrastructure instead?** Almost entirely: three of the
nine steps are one-line fixes to existing files, the question bank is restored
from an existing document, and `improvement-criteria.md` is unchanged — it was
already right and merely unenforced. Only `index.md` and `check_memory.py` are
genuinely new.

## 9. Acceptance criteria

1. `check_skill.py .claude/skills/agent-retrospective/ --strict` exits 0.
2. `SKILL.md` names exactly one retrospective output path, and it is the one
   `collect_evidence.py` computes.
3. `check_skill.py .claude/skills/python-standards/ --strict` exits 0 (I-01
   closed).
4. `references/question-bank.md` contains all 10 categories, and `SKILL.md`
   routes to it for full reviews only.
5. `.claude/memory/index.md` lists every open finding with ID, priority, target
   and date, and every link in it resolves.
6. `decisions/agent-infrastructure.md` records the 12 architectural decisions in
   `architecture.md` §7 with their reasoning, **including A-1's reversal and
   why** — a decision that was overturned is the most valuable kind to record.
7. `check_memory.py` exits 0 on the repository, and non-zero on a fixture with
   an unlinked retrospective, a dangling finding target, and a finding carried
   3+ sessions without P1.
8. `test_check_memory.py` passes with a firing and a quiet fixture per rule.
9. Removing a row from `index.md` for a still-open finding turns CI red.
10. A retrospective written after this lands records its findings in `index.md`
    as part of the workflow, not as a separate instruction.

1–9 are deterministic. Criterion 10 is the one that shows the loop closed, and
is only observable on the next session.

## 10. Priority and effort

| Dimension | Assessment |
|---|---|
| Impact | **High, and compounding.** Every other proposal improves the system once; this is the one that makes it keep improving. The current finding-closure rate is 0 of 3 |
| Complexity | **Low.** Three one-line fixes, one restored document, one ~20-line index, one focused checker |
| Effort | Steps 1–3: minutes. Steps 4–6: a few hours. Steps 7–8: half a day. Step 9: an hour |
| Maintenance | **Low**, and the point of `check_memory.py` is that it does not depend on discipline |
| Risk | **Low.** A false index is the failure mode, and it is exactly what the checker prevents |
| Priority | **P1**, with steps 1–3 as **P0 quick wins** — a committed `[FAIL]`, a three-way path contradiction, and a deferred item, all fixable in minutes |

## 11. Owner decisions

| # | Decision | Type | Recommendation |
|---|---|---|---|
| D-1 | Build only `index.md` + `decisions/`, or the full tree from `memory-management.md`? | Architectural | **Only the two.** Eleven directories for one document is a taxonomy without data. Revisit at ~30 open findings or ~15 retrospectives — a condition, not a date |
| D-2 | Restore the 76-question bank as an on-demand reference? | Workflow preference | **Yes.** It is the most substantive source document in the set, it was discarded without a stated reason, and an on-demand reference costs nothing until loaded |
| D-3 | Should `collect_evidence.py` run verification commands (I-03)? | Architectural | **Read CI's recorded run lines and report them as "not executed this session"; do not execute.** The finding itself names the risk ("running tests during a retrospective has side effects"). Naming the commands closes most of the gap at none of the cost |
| D-4 | Should retrospectives be committed, or stay local? | Workflow preference | **Committed**, as they are now — `.claude/` is tracked and `memory/retrospectives/` already holds a tracked file. They contain no secrets and the loop depends on the next session seeing them |
| D-5 | Who closes a finding — Owner or Agent? | Authority | **Agent may close on verified evidence** (a checker that now exits 0); **Owner closes a rejection.** Otherwise a finding nobody wants to act on gets closed as "rejected" by an agent |
| D-6 | Should there be a per-session retrospective as well as per-branch? | Workflow preference | **Per-branch, plus per-session only when a session had failures, rework, or a significant owner decision.** `branch-workflow.md` asks for both; one retrospective per session on a 38-phase branch would be 38 documents |

D-1 and D-2 shape the scope. D-3 settles a carried-forward finding. D-6 is worth
answering before `branch-workflow-restoration` wires stage 6.


## 12. References

**Source documents**

- `.local/claude/session-retrospection.md` — the 76 questions in 10 categories,
  restored by this proposal
- `.local/claude/memory-management.md` — the rules (adopted) and the
  four-subtree directory proposal (deferred, with a condition)
- `.local/claude/branch-workflow.md` §6 — "Retrospection should occur after
  every work session, with a final branch-level retrospective"
- `.local/claude/agent-rules.md`, `agent-vs-skills.md`, `skills-vs-rules.md` —
  the three "Continuous Improvement" sections; ~35 detection targets, now
  covered by the question bank's categories

**Codebase**

- `.claude/skills/agent-retrospective/SKILL.md` step 5 — the three path
  authorities and the broken template reference
- `.claude/skills/agent-retrospective/scripts/collect_evidence.py:10,27` —
  `RETRO_DIR` and `retrospective_path`, the authority that wins
- `.claude/skills/agent-retrospective/references/improvement-criteria.md` —
  routing and priority, unchanged and now enforced
- `.claude/memory/retrospectives/code-standardization.md` — I-01, I-02, I-03,
  all open; R-01 ("Write-only retrospectives") which this proposal finishes
- `.claude/skills/python-standards/SKILL.md` — the routing-table pattern the
  question bank follows

**Related proposals**

- `infrastructure-integrity-checks` — the CI step; also closes I-01
- `skill-inventory-cleanup` — closes I-02
- `branch-workflow-restoration` — triggers the retrospective at stage 6
- `project-context-rewrite` — a candidate source for I-03's commands (CI is
  the better one)

**Supporting evidence** — `audit.md` §3.4, §3.10, §5; `notes.md`.
