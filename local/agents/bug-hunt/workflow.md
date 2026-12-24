# Bug hunt workflow

Finds and proves problems in a package or part of one. It never changes source
code or tests. Fixing is a separate skill, `bug-fix`, that starts from this
one's output.

**Command:** `bug-hunt <path> [--focus <topic>] [--trial]`
**Resume:** run the same command again

## Runs and areas

A run covers the path in the command, which can be a whole package or one
folder. It has one numbered folder.

Areas are only how the main agent orders the work. It splits the path into
parts, such as folders, and takes the most depended-on first:

```
area 1:  hunt → verify → combine
area 2:  hunt → verify → combine
...
then:    one light pass for problems between areas, and a final combine
```

- Finish one area before starting the next, so a stopped run still leaves
  usable results. Add each finished area to `findings.md`.
- Areas never create folders, and every report goes in `modules/`.
- Do not fix anything until the run ends. To fix sooner, hunt a smaller path.
- Add earlier runs' findings to the known-work list, fixed or not.
- A finding may name a module outside the run's path in `Fix in`.

## Files

Run folder: `local/<project>/hunts/NNN/`, numbered in order

| File | Holds | Written by |
|---|---|---|
| `progress.md` | Next action, phases, rules, baseline, log | Main agent |
| `modules.json` | Modules, line counts, users, area, depth, assignment | Script, then main agent |
| `modules/<module>.md` | What one module's review found | Its reviewer, then its verifier |
| `status.md` | Counts, problems, findings grouped by `Fix in` | Script |
| `bench/` | Tested copy, mutate and probe setup | Main agent |
| `patches/<ID>.patch` | Each proposed fix | Reviewer, then verifier |
| `findings.md` | Final merged list, ready for `bug-fix` | Main agent |

## Skill files

| File | Read by |
|---|---|
| `SKILL.md` | Main agent |
| `references/hunting.md` | Reviewers |
| `references/verifying.md` | Verifiers |
| `assets/report.md`, `assets/progress.md` | Whoever writes that file |
| `scripts/` | Run, not read |

## 1. Prepare (main agent)
1. If `progress.md` exists, resume from it.
2. Read the project instructions and any known, planned or rejected work.
3. Record the commit, and give every agent a copy of that snapshot.
4. Run the tests, type checks and linters. Save the commands and results. Stop
   if they can't run.
5. Build the test bench: a way to copy the package, break it, run the tests
   and probe it with fake servers or clients. Break a copy on purpose and
   confirm the tests fail. Start no agent until they do.
6. List the modules with the inventory script.
7. Split the modules in the run into areas, and give each a depth:
   - **Light:** no real logic, such as constants, simple types and re-exports
   - **Standard:** everything else
   - **Deep:** complex, used by many modules, or handling security, money,
     stored data or concurrency
8. Group modules in the same folder into assignments of up to about 1,000
   lines. A module over 200 lines, or one handling credentials or input and
   output, gets its own agent.
9. State how many agents are planned.

With `--trial`, take only one small, one central and one complex module. After
verification, report the results, the rejection rate, the cost if known and
suggested changes, then wait.

Repeat steps 2 to 4 for each area.

## 2. Hunt (one fresh agent per assignment)
- Run in parallel, up to the limit set for the run.
- Give each agent `hunting.md`, its modules and depths, the snapshot, run
  folder, commit, report template, test bench and any focus.
- Give each agent only the known work and callers that touch its modules. Add
  the project standards only if the run covers style or naming.

## 3. Verify (fresh agents, never the author)
- Batch related reports, about ten with findings. Hunting can still be running.
- Check that each verifier has saved its first report before leaving it to run.
- Before each batch, regenerate `status.md`, and give likely duplicates to the
  same verifier.
- Give each agent `verifying.md`, its reports and the same context as a
  reviewer.
- For reports with no findings, run only the format check. Also send every
  deep one and one in ten of the rest to a verifier.
- If a batch rejects more than a quarter of its findings, or reports a repeated
  mistake, correct the hunting instructions before starting more agents.

## 4. Combine (main agent)
1. List proposals added since the run started, and collect every **Unproven**
   and **Minor** entry.
2. Apply all the patches together in a scratch copy and run every baseline
   check. Resolve conflicts before going on.
3. Regenerate `status.md` and clear every problem it lists.
4. Merge remaining duplicates and findings with one cause. Keep every ID.
5. Resolve fixes that overlap an open proposal.
6. List owner decisions separately. Ask only about real choices. Record the
   obvious ones as defaults the owner can override.
7. Group the rest into phases that each leave the tests passing: bugs first,
   then contracts and boundaries, then simplification and naming.
8. For each phase, give the finding IDs, files, dependencies, checks and the
   lowest model tier that can do it.
9. Check that every open finding is in a phase, the decisions list, or deferred
   with a reason.
10. Write `findings.md` with these sections: **Index**, **Decisions**,
    **Phases**, **Closed**, **Not verified**, **Deferred**, and **Minor and
    unproven**. The index lists every finding once, sorted by severity:

    | ID | Bug | Severity | Fix in | Phase or status | Report |
    |---|---|---|---|---|---|

After the last area, do one pass over the import map and public names for
boundary and naming problems, along with problems between areas. Verify its
findings like any others.

## 5. Report
- Modules checked, and any skipped
- Findings by severity, and how many were rejected
- The most important problems, in plain words
- New problems verifiers noticed but did not verify
- Decisions for the owner
- Anything unproven

Stop here. Do not start fixing.

## Models

| Work | Tier |
|---|---|
| Inventory, status, format checks | Script, no model |
| Light modules | Low |
| Standard modules, most verification | Middle |
| Deep modules, medium or high findings, combining | High |

## Saving progress
- The run can stop at any time. Save each report when it is finished, and
  update `progress.md` when a batch starts or ends.
- On resume, trust the report files over `progress.md`.
- If credits are limited, do deep modules first.