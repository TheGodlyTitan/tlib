# Parallel Execution

Answers: which tasks may run at the same time, and what keeps them from
corrupting each other?

## Read-only fan-out

Searching, auditing, reviewing and answering questions write nothing and
cannot conflict. Run them together freely; the only limits are how many
returns you can read and whether their findings overlap enough that one
agent should have done the whole sweep.

Split a read-only sweep by area, not by question. Two agents asking
different questions about the same files both pay the read.

## Writing agents

Run two writing agents together only if all of these hold:

- Neither depends on the other's output.
- They touch no common file, including lockfiles, config, and shared
  exports or indexes.
- Neither changes an interface, schema, or data format the other uses.
- Their checks can run at the same time: no shared database, port, cache,
  or fixture directory.
- Neither needs a decision from the other mid-work.

If unsure, run them in order. Run at most 3 at once.

## Isolation

Give each writing agent its own worktree and temporary branch. Inputs the
worktree does not carry — ignored files, local config, credential paths —
are supplied explicitly in the brief, or the agent starts broken.

## Merging

Merge one at a time. Record each integrated commit as it lands. Run the
checks affected by the combination once, after the group is merged;
per-agent checks prove each change alone, not the result of putting them
together. Reuse identical results only for unchanged commits.

On conflict, preserve the agent's work. Abort only your own merge, and only
when that is safe, then continue from the saved diff sequentially. Never
ask an agent to redo work that already exists as a diff.

## What not to parallelize

- Retries. A retry needs the failure output of the attempt before it.
- Final or independent review. It runs once, on the finished result.
- Anything whose safety you are arguing yourself into. The argument is the
  answer.

## Relation to `dispatching-parallel-agents`

The superpowers skill of that name owns the dispatch mechanic: grouping by
independent domain, issuing every dispatch in one response so they run
concurrently, and a worked example. Take that from it; take the criteria
above, isolation, merge ordering and verification from here.

Where the two differ on writing agents, this file wins. It gives each
writer its own worktree so a collision cannot happen, instead of checking
for one after the returns land.
