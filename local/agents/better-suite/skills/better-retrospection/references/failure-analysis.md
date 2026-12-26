# Failure analysis

## Build the timeline

List events in order with their evidence: instruction given, decision, action,
result and target, handoff. Mark gaps. Find the first event that differs from the
plan or instruction. Later errors are often consequences of it.

For work that crossed agents, check both sides of each handoff: what was sent,
what was available to the receiver, and what the receiver used.

## Compare causes

For each plausible cause, write what you would expect to see if it were true, and
whether you did.

| Candidate cause | Would predict |
|---|---|
| The instruction was missing | Nothing the agent loaded states the rule |
| The instruction was present but not loaded | It exists in a file the trace never opened |
| The instruction was loaded and not followed | It was read before the failure |
| The instruction was ambiguous | A reasonable reading permits the action |
| The input was wrong or stale | The agent acted correctly on bad information |
| A capability was unavailable | An attempt, or a report from that time, shows it |

Keep a cause that the evidence cannot rule out, and mark it unresolved. One check
having run does not prove that a different check could have run. A missing log
proves nothing by itself.

## Match the change to the cause

A missing rule needs a rule in the right place. An unloaded rule needs a better
trigger. An ignored rule may need a deterministic check more than louder wording.
An ambiguous rule needs one meaning and an example that separates the two.

## Measure it

1. Choose a measure the failure would move, such as wrong gate advances, repeated
   corrections, retries, or time lost.
2. Reproduce the original failure under the current instructions, if you can. If
   you cannot, say the proposal rests on the record alone.
3. Use at least two cases: one that must now be prevented, and a similar valid one
   that must still succeed.
4. Compare sessions of similar size and kind. Record the overhead the change adds.
5. State beforehand which result would show that it did not help.

## Priority

Rank by evidence, recurrence, impact, effort and risk. Correctness, security and
data loss come first. A finding carried through three or more sessions is high
priority by recurrence alone.
