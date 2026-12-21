# Replanning

## A gate's evidence no longer applies

The target changed, a prerequisite failed, or a criterion changed.

1. Raise the plan revision.
2. Add a `history` entry holding the old state and bindings. Skip this when the
   tracker already keeps revision history.
3. Set the gate to `blocked` with a note, and remove its current `target` and
   `result_ref`.
4. Stop active work that depends on it, directly or through other items, and
   tell whoever is doing that work.
5. Reassess completed dependents. Reopen those whose result relied on the old
   evidence.
6. Request a result for the new target. Old observations count only with a stated
   reason that they still apply.

```json
{
  "revision": 4,
  "id": "json-gate",
  "from": "passed",
  "to": "blocked",
  "prior_target": "repo:catalog@<old-revision>:clean",
  "prior_result_ref": "results/json-1.json"
}
```

## The owner waives a gate

1. Add an item for the approval, with `decision_ref` naming the waiver.
2. Replace the gate with that item in every `requires` list.
3. Remove the gate and record it in `history` with `to` set to `null` and its
   prior bindings.

## Scope changes

Return a material change to the owner before replanning around it. Then update
the affected items, keep completed outputs that still apply, and drop the rest
with the decision reference. Do not reuse an ID for a different job.

## A resumed run disagrees with the plan

Observe the live state and correct the plan to match it. Neither the old plan
nor a checkpoint outranks a current observation.

## What can continue

An item can continue if no blocked item or gate is among its prerequisites at
any depth, and its output would survive the pending decision. Otherwise it
waits, even if it looks unrelated.
