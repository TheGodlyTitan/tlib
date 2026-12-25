# Retrospective: Endpoint hunt 002 and its fixes

Covers 24-25 December 2026: the hunt, two verification passes, the first fix run,
the registry migration, a recovery run in Codex, and the final fix run that closed
the last 50 issues. Times are UTC-5.

**Sources.** Git history, `HUNT-002.md`, issue reports at their last commit, session
logs, and the agents' final reports. *(inferred)* marks my reading of the evidence.
Token and time costs were not measured. Skill paths are relative to `.agents/skills/`.

## 1. Summary

All 50 selected issues are fixed, independently checked and merged on
`ep17/integration` (`013b380`). Those changes are in your workspace as an uncommitted
merge. All 50 were rated low. Nine failed their first check, and there were 17 failed
checks in total. Two issues, BUG-0135 and BUG-0168, caused 8 of the 17.

1. **We repaired designs that should have been replaced.** Both of those issues ended
   with a simpler rule that you chose in one message, after five earlier failed checks.
2. **Independent comparison of old and new code found the faults; the test suite did
   not.** The baseline was clean at every one of the 17 failed checks.
3. **The process around the fixes was rebuilt during the work.** The tracker, skills
   and tool all changed while fixes were unfinished, and the final run needed
   helper scripts the skills do not ship.

## 2. What worked

Keep these as they are.

- **A checker who did not write the fix.** Checkers found silent data loss, a process
  crash (BUG-0135, `109878d`) and refused modules that used to convert (BUG-0168).
- **Undoing the source to prove each regression test.** Checkers did this on
  behavior fixes and reported the number of tests that failed.
- **One worktree per batch, merged one at a time, with a full baseline after each.**
  None of the 13 merges broke the combined baseline.
- **Holding one issue and merging the rest of its batch.** Eight fixes from batches 1
  and 3 landed while BUG-0135 and BUG-0168 waited.
- **Verifying the suggested fix as well as the bug.** In the hunt, the first 10
  findings were all real, but verification corrected four of their fixes.
- **Testing on the oldest dependencies.** BUG-0174 could only fail there.
- **Reports and handoff in Git.** The work survived two changes of tool and a
  compacted session.
- **Your correction on declined findings.** You rejected "the fix costs more than the
  harm" as a reason. Nothing below proposes bringing it back.

## 3. Findings

### What went wrong

**F1. The same design was repaired again and again.**
- *What happened:* BUG-0135 needed six candidates and BUG-0168 four. BUG-0135's
  design placed hooks inside a copied Pydantic schema. BUG-0168's worked out which
  scope owned each name, and took `twin.py` from 408 to 629 lines (`62334aa`).
- *Cost:* 8 failed checks, 8 repairs, and both issues finishing last.
- *Root cause:* `bug-fix/references/project-fix.md:33` says to return a failure once,
  and `fixing.md:41` stops a fixer after two attempts. Neither separates a slip from
  an approach that keeps missing cases, and a new repair agent restarts the count.
  I also allowed more repairs than the "once" rule.
- *Prevention:* R1.

**F2. We made BUG-0168 harder than your answer required.**
- *What happened:* the report recommended leaving the behavior alone. You answered:
  "Fix it: refuse every use of the builtin the rewrite leaves, dotted or as a value".
  Agents read "of the builtin" as "only when it really is the builtin" and built
  scope analysis. My repair brief steered towards Python's own scope analysis.
- *Cost:* two of the three failed checks. The rule you later approved is close to a
  plain reading of your first answer.
- *Root cause:* your answer was a new option whose side effects nobody had described,
  and nobody confirmed the reading with you. BUG-0135's question had a similar gap: it
  did not say what happens to aliases in untyped fields.
- *Prevention:* R1 and R2.

**F3. Fixers missed regressions that checkers found.**
- *What happened:* all nine first failures came from inputs outside the new tests.
  For example, CONTRACT-0069 ran a component's `__class_getitem__` twice, and
  BUG-0135 at `bd7ecc0` left `date | str` as text.
- *Cost:* at least one extra repair and recheck for each.
- *Root cause:* `fixing.md:23` already asks for an old/new comparison, but the reply
  format does not ask what was compared. A thin comparison looks like a thorough one.
- *Prevention:* R3.

**F4. I held batch 7 for no good reason.**
- *What happened:* I said it had to wait for BUG-0168. BUG-0179 did not depend on it,
  and for BUG-0169 the order was only a preference.
- *Cost:* the batch was held from 00:23 to about 02:05. How much this delayed the
  run was not measured, because other batches were using the agent slots.
- *Root cause:* I treated `after` like `depends`. `project-fix.md` does not say what
  to do when an `after` issue is held. `HUNT-002.md` still carries the wrong claim.
- *Prevention:* R7.

**F5. The migration imported finished work as unfinished.**
- *What happened:* 40 reports were left to verify. Of these, 27 were already fixed,
  3 were rejected and only 10 were real and open.
- *Cost:* a separate verification pass over all 40.
- *Root cause:* the importer left uncertain fixes unverified unless it was given
  recorded test runs (`registry.md`, under `import`). *(inferred)* It was run without
  enough of that evidence.
- *Prevention:* the migration is over, so I propose no new rule. Remove its code (R8).

**F6. The tracker changed while fixes were in flight.**
- *What happened:* the first fix run stopped at 19:22 with 53 of its findings fixed.
  The registry migration then landed on `main` between 20:04 and 20:55. Seventeen
  unfinished fixes had to be found again and recovered.
- *Cost:* the recovery run landed 3 of the 17. The other 14 needed fresh checks here,
  and 4 of those failed. The merge also conflicted in `index.md`.
- *Root cause:* no step says to finish or close a run before changing its record
  format.
- *Prevention:* Q4. This is a scheduling choice, not a missing rule.

**F7. The hunt began as the wrong kind of run.**
- *What happened:* you asked for a hunt "with `remaining.md` as known work". The skill
  treated that as things to avoid while searching for new bugs. You wanted those
  entries settled.
- *Cost:* four running agents were redirected two minutes after they started.
- *Root cause:* the request was ambiguous, the skill only knew full sweeps, and I
  started agents without showing you the scope.
- *Prevention:* already covered by the approval step you added to the hunt.

**F8. Smaller mistakes of mine.**
- Two changelog lines were wrong and corrected in `ffbe683`.
- I wrote a follow-up for DOCS-0007 (`a591f89`) while merging it. It was merged
  before anyone checked it; batch 7's checker reviewed it later.
- Two test helper classes I added reused existing names and broke two tests. I
  renamed them before committing `4cc864a`.

### How each role could be more efficient

**F9. Coordinator: too much hand-work.** I wrote a 57-line shared brief and scripts
for the baseline runner, changelog, batch closing and pruning. `close.py` updates the
`HUNT-002.md` table by regular expression, which is fragile. Those tools exist only in
a Temp folder. See R4 and R5.

**F10. Hunters: no major waste in the final process.** Four were redirected (F7).
Later agents settled known leads. The full hunt workflow, with new bugs and a
combined run, was not tested here.

**F11. Verifiers: worth their cost on fixes, but weak on size.** Verifiers tried
suggested fixes, yet seven of the nine issues that failed had a fix marked as tried.
Their questions compared behavior, not how much code each choice needed. See R2.

**F12. Fixers: model choice.** Numbers are small, and batches were not equally hard,
so treat this as a hint.

| First check of fixes written in this run | Passed | Failed |
|---|---:|---:|
| Opus (batches 4, 6, 8) | 16 | 1 |
| Sonnet (batches 5, 7, 9, 10, 11) | 15 | 4 |

Three of the Sonnet failures were in batch 9, which covered HTTP/2 errors and numeric
limits. Sonnet did well on codecs, wording and small single-file fixes. Using Opus for
repairs did not help when the design was wrong: 8 of 17 repair candidates failed.

**F13. Checkers: valuable, but rechecks were too broad.** There were 25 checker agents,
all Opus. Even one-line corrections got a full baseline from the checker, then another
from me after merging. The folder holds logs of 65 full test
runs on Python 3.12 from this run. One shows a failure, in batch 11's check: loopback
connection errors, while another checker had opened about 19,000 connections by mistake.
The rerun was clean. See R6.

### How the workflow should change

| Stage | Change |
|---|---|
| Selection | Keep. A fixed list of 50 prevented scope growth. |
| Planning | Show the expected design, not only the model, for issues with an owner answer (R2). |
| Batching | Let `after` order work without blocking it (R7). |
| Fixing | Require a visible comparison (R3). Stop on a design failure (R1). |
| Checking | Keep the first check full. Narrow the recheck (R6). |
| Merging | Keep serial merges. Automate closing (R4). |
| Resuming | Keep the handoff, but replace outdated notes instead of adding to them (R4). |

**F14. Every run creates more low-severity work.** This one closed 50 low issues and
filed 24 new low reports. Nine of those carry a question for you. Of the 42 selected
reports that say who meets the problem, 13 begin with "nobody". `standards.md:49` says
to file every proved issue, so this is the process working as written. Whether to
continue is your decision (Q1).

### Where there was friction

- **F15. You could not see the work.** You asked why the changes were not in your IDE.
  They were in a worktree under Temp, and the skill says never to merge into your
  branch without saying how you should view the result. The current uncommitted merge
  has a side effect: `issues.py endpoint check` fails in the workspace until you
  commit it. See R9.
- **F16. Questions waited overnight.** From 02:48 to 07:49 only BUG-0135 and BUG-0168
  were left, and both needed you. Stopping at the first design failure would have
  raised both questions sooner, though perhaps still while you were away. See R1.
- **F17. The registry rejected valid drafts.** Two lacked a line number in `where`, and
  one lacked "Recommended:". The blank template mentions neither. The error "illegal
  transition or missing check" also covers two different mistakes. See R10.
- **F18. A permission rule matches words, not actions.** It blocks commands containing
  `pytest`, `-m` and `integration`. The integration worktree's name triggered it once
  for me and once for a checker, though neither was running integration tests. See R5.
- **F19. Terms and names were unclear.** You asked what lanes and areas were, whether
  to merge them, and what "ep17" meant. You also had to
  correct how fixer models were chosen before it became "propose, then you approve". That rule now works.
- **F20. Some of your instructions pulled in two directions.** "Keep working until
  every selected issue is closed" encouraged repairs where a question was better.
  Accepting all recommendations at once was quick, but it hid that some answers were
  design choices. The prompt that started this run was otherwise the best brief of the
  set: it fixed the selection, models, limits and finish line.

## 4. Recommended changes

Ordered by expected impact.

| # | Change | Addresses | Where | Effort | How we'd know it worked |
|---|---|---|---|---|---|
| R1 | Replace line 33 with: "Return a failed check for one repair, counted per issue across all agents. If the approach itself misses cases, or the repair fails, stop. Return `question` with the simplest alternative, what it breaks and both source line counts. Merge the rest of the batch." In `fixing.md:41`, replace "two failed attempts" with "one failed repair, counting earlier agents". | F1, F2, F16, F20 | `bug-fix/references/project-fix.md:33`, `fixing.md:41` | Small | No issue has more than two failed checks before you are asked |
| R2 | Add to step 6: "Include the simplest rule that could work, what it wrongly refuses or changes, and the source lines each tried choice adds." Add to step 1 of the fix run: "If an answer is not one of the offered choices, restate it as a rule with one accepted and one refused example, and confirm it before dispatch." | F2, F11 | `bug-hunt/references/verifying.md:20`, `bug-fix/SKILL.md` step 1 | Small | No repair changes how an owner's answer was read |
| R3 | Add a line to the fixer's reply: `compared \| <inputs, count, environments> \| <every difference>`. Tell checkers to start with inputs missing from that line. | F3 | `bug-fix/references/fixing.md:47-51`, `checking.md:17` | Small | Fewer than 9 of 50 issues fail their first check |
| R4 | Add `issues.py PROJECT close SPEC.json`. It checks commits, marks issues fixed, updates their lane rows, replaces the batch's handoff note, regenerates lists and runs `check`. Base it on `close.py`, but parse the table properly. Keep the two commits as they are. | F4, F9 | `bug-hunt/scripts/issues.py`, `bug-fix/SKILL.md` step 4 | Medium | The next run writes no closing script |
| R5 | Move the reusable parts of `BRIEF.md` into the skill: full copies, isolation, speed and connection limits. Ship `base.py`, reading its commands from the hunt's Baseline section. Name the coordinator's worktree `merge`, not `integration`. | F9, F13, F18 | New `bug-fix/references/shared-brief.md` and `bug-fix/scripts/baseline.py`; `bug-fix/SKILL.md` steps 1 and 3 | Medium | Briefs contain only paths, IDs and batch notes; no false permission denials |
| R6 | Add: "On a recheck, cover the correction, its callers, the earlier failures and the related tests. Do not run the full baseline; the coordinator runs it after merging." Keep the full baseline on a batch's first check. | F13 | `bug-fix/references/checking.md:23` | Small | One full baseline per correction after merging, still with no broken merge |
| R7 | Add to step 2: "`depends` blocks. `after` only sets the order: if that issue is held, start the later one from the current integration branch." | F4 | `bug-fix/references/project-fix.md:20` | Small | No batch is held for an `after` issue |
| R8 | Delete the migration code: `legacy.py`, `leads.py`, their tests and the `import` command. This removes 850 lines before tests. Keep `findings.py` if you still want to read archived trackers. | F5 | `bug-hunt/scripts/`, `issues.py:365-373`, `bug-hunt/references/registry.md:79-88` | Small | The remaining script tests pass; no `import` command |
| R9 | Add to step 5: "Give the branch, its folder and one command to view the diff. If the owner asks to see it in their workspace, merge with `--no-commit` and say that `issues.py check` fails until they commit." | F15 | `bug-fix/SKILL.md:44-46` | Small | You do not need to ask where the changes are |
| R10 | In the template, add a comment that `where` needs `path:line` and that a question needs "Recommended:". Split the combined error into "illegal transition" and "supply --check-result". | F17 | `bug-hunt/assets/report.md:7,13`, `bug-hunt/scripts/issues.py:250-251` | Small | No draft is rejected for either reason |

## 5. Open questions

1. **What should happen to the 24 new low reports?** I suggest verifying them in one
   batch, then fixing only those with a realistic caller or a silent wrong result, and
   leaving the rest open without a run. That sets priority; it does not decline them.
2. **Should hunts keep looking for converter cases nobody writes?** Seven of the 24 new
   reports concern the converter (BUG-0183, 0186 and 0194 to 0198). I suggest filing them when found, but not searching for more.
3. **Should some batches use Sonnet checkers?** All 25 checkers were Opus, so there is
   nothing to compare. I suggest a trial on wording-only and test-only batches.
4. **Should skill or tracker changes wait until a fix run is closed?** I suggest yes,
   except for a fault that blocks the run.
5. **May the coordinator write small corrections?** I did so for four issues, each
   checked by a new agent. It avoids briefing another fixer, but fills the
   coordinator's context. I suggest allowing it only when a checker has already tried
   the exact change.
