# Integration

## Before starting

- Confirm which inputs were accepted, their exact targets and their order.
- Prefer an isolated candidate worktree when the destination holds other work.
  Use a shared destination only when it is the intended target and its state and
  permissions are confirmed.
- Observe each input and the destination again. If one moved since it was
  accepted, stop and report it.
- An accepted but uncommitted input needs an authorized committer and scope
  first.

## Combining

Take one input at a time. After each, record the full resulting revision and
which inputs it contains. Defer shared generated files and lockfiles to a single
regeneration after the inputs that affect them, if the plan allows it.

## Conflicts

1. Preserve both inputs and any resolution work already done.
2. Resolve from the intent of each change, not by taking one side wholesale. If
   the two intents disagree, that decision belongs to the owner.
3. After resolving, read the diff against both parents for dropped changes.
4. Abort only an operation this run started, and only when that loses nothing.

## When an input fails

Keep the last good combination. Return:

- the last good combined target
- the inputs integrated and the inputs remaining
- the destination's actual state, or the conflict and where its work is saved

Do not ask anyone to redo work that already exists as a diff.

## Finishing

Name the new combined target and hand it over for checks. Results from before
the last integration belong to older targets.
