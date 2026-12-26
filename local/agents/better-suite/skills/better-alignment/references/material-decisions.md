# Material decisions

## Questions worth asking

| Situation | Weak | Focused |
|---|---|---|
| Public contract | "Should I remove the field?" | "The SKU field is in the CSV export and the public JSON response. Removing it from JSON breaks API callers. Remove it from CSV only (recommended), or both?" |
| Authorization | "Is it OK to proceed?" | "The migration needs write access to staging, which this task does not mention. Run it there, or stop at a dry run?" |
| Hard to reverse | "Delete the old data?" | "Nothing reads these 40,000 rows, and there is no backup. Export them first (recommended), or delete them now?" |

Each focused version names what was found, what each answer causes, and a
recommendation. Look up the facts in the first half yourself before asking.

## Conflicting instructions

1. Quote both and name their sources.
2. Decide which source governs. Project policy governs project policy. The
   owner's newest explicit instruction governs the task, within that policy.
3. If neither clearly governs, or following one breaks a commitment, ask.
4. Record which one was followed and why.

## A change midway

1. Compare the new instruction with the recorded outcome and criteria.
2. List the affected work in three groups: pending, in progress, completed.
3. Retire each criterion whose meaning changed and add a new ID for the new
   meaning. Link both to the decision that caused it. Verdicts given under the
   old ID stay as they were.
4. If completed work no longer fits, ask whether to keep, revise or revert it.
   Do not quietly revert it.
5. Continue with whatever the change does not touch.
