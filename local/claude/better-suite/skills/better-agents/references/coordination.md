# Coordination

## Knowing a worker's state

A request to start is not a start. A request to cancel is not a stop. Use what
the host reports, and keep the assignment `active` until a stop is confirmed.

## When something upstream changes

Identify the assignments whose brief relied on it. Pause those, update their
brief or baseline, and resume. Leave the others alone.

## Reviewing a return

1. Compare the artifact with the write scope. Look at the actual diff.
2. Run the acceptance check yourself for anything that wrote. Reuse a recorded
   result only when scope, target, command and conditions match and no project
   rule demands a rerun.
3. Decide:

| Decision | Then |
|---|---|
| Accept | Record the exact artifact. Release the reservation once the edits are disposed of. |
| Correct | Follow the next section. |
| Reject | Record why, and what happened to the edits. |
| Blocked | Record what would clear it. |

## Corrections and replacements

The write reservation belongs to the assignment, not to the worker.

1. Confirm that the original worker stopped.
2. Preserve its diff. Record whether its edits are accepted, preserved, or
   discarded with authority.
3. Record the attempt and its failure evidence.
4. Return the same assignment to `pending` with its reservation still held.
5. Run the dispatch check again.
6. Give the next worker the starting state, the diff and the failure output.

Run retries one after another, since each needs the previous failure. When the
correction limit is reached, stop and record the block. Other assignments that
need those paths wait until the reservation is released.

## Combining results

Shared generated outputs and files that cross assignments are the parent's work,
done after the inputs are accepted. Record an integrated target for each step.
Check the combination once, because separate passes do not cover it.

Do not parallelize the final review. It runs on the finished result.

## Handing over mid-flight

Record for each assignment the brief, worker ID and last observed state, attempt
count, workspace, artifacts, and reservations. The successor does not take over a
worker that may still be running.
