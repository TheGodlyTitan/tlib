# Run Phases

The orchestrator owns progress, checks results and integrates
work. It writes no feature code. After each group or blocker, tell the owner
the outcome, evidence, next step and any decision needed.

## Dispatch and resume

1. On resume, compare the approved digests, exact branch and base in progress
   with the proposal, linked evidence and Git. Pause on drift. Inspect logs,
   diffs, staged and untracked work in every active worktree. Reconcile pending edits and already committed
   or integrated work before dispatch. Verify missing evidence and record
   an existing successful commit without repeating it. Preserve attempts,
   review rounds and open questions. Continue an interrupted attempt from
   its known state without charging another retry. Ask about unexplained
   changes.
2. Any check-back condition pauses the whole run for the owner. Otherwise
   select only unfinished phases with passed dependencies, no unresolved
   block and attempts remaining. An exhausted gate blocks its dependents
   only. When none are eligible, proceed to final review even if unfinished.
   Give a partial or blocked handoff for outstanding work.
3. Record start SHA, worktree, temporary branch, attempt and model using
   the approved tier in `references/roadmap.md`. By default dispatch a fresh subagent
   with no inherited history. Supply accessible proposal path, phase ID
   and progress path. Give it this command with resolved paths and ID.

   ```
   python "<skill>/scripts/check_proposal.py" --phase <id> "<proposal>"
   ```

   Read only the assembled output and matching progress row, attempt and needed
   evidence. Never load the rest of the proposal. If selection fails, return
   the error to the orchestrator. Pass the shared stop rules directly.
   Skip workflow references in workers. Read applicable standard sections
   once and follow callers only for specific questions. Reuse recorded rule
   probes when tools and inputs match. Investigate new discrepancies. Confirm checkout and
   SHA, run scoped commands with summaries and failure excerpts, commit
   only owned changes after passing and return concise evidence. Only the
   orchestrator records findings. If delegation is unavailable, report the
   blocker and retain state for automatic resume.
4. Inspect the returned diff, commit and results against the entry. Trust
   recorded gates for that command, scope, commit and environment. Bind a
   pre-commit result to a SHA only after confirming identical tested content
   and inputs. Preserve failures and rerun only missing or invalidated checks.
   Record short summaries and evidence paths once. When usage is available,
   compare fresh input plus output against the estimate after each group.
   Use the cause of any overrun to narrow later reads within approved scope.
   The final reviewer alone repeats all gates independently.

## Two related phases in one worker

Default to a fresh worker. For two adjacent small sequential phases of the
same tier with substantial shared context, the orchestrator may reuse the
first worker. Stop after the first return. Verify and record it before
selecting the second phase. Recheck eligibility, checkout, scope and SHA.
Keep separate attempts, gates, commits and results. Compare combined usage
with separate estimates. End the batch on a failure, interruption, owner
decision or context pressure. Never batch parallel work, retries or final
review. Resume from progress even if the worker is gone.

## Failure

Allow one retry after a failed gate. Record the failure and any tier
increase with its reason in progress before dispatching
a fresh agent with the starting commit, relevant diff and failure output.
Distinguish pending edits from a committed change that failed integration.
Preserve unexplained edits. After two failures record the block and what
would clear it. Never reset attempts on resume.

## Parallel phases

Run phases together only if the roadmap marks them parallel and every
criterion in `references/parallel.md` of the `agent-orchestration` skill
still holds at dispatch. If unsure, run them in order.

Give each agent its own worktree and temporary branch. Supply ignored
inputs explicitly. Merge passing phases one at a time, record integrated
commits and run affected gates once on the combined result after the
group merges. Reuse identical results for unchanged SHAs. On conflict,
preserve the work, abort only the orchestrator's own merge when safe and
continue from its saved diff sequentially.
