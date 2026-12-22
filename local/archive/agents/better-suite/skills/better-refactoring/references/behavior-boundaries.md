# Behavior boundaries

## What to pin down

| Boundary | Characterize | Easy to miss |
|---|---|---|
| Errors | Exception type, message where callers read it, and what state remains | Merging two handlers that raise different types |
| Ordering | Output order, tie order, order of side effects | A set or grouping that replaces a list |
| Evaluation | When and how often something runs | A lazy value made eager, or a repeated call that was cached |
| State | Mutation of arguments, globals and caches | Returning a shared object where a copy was returned |
| Input | Empty, null, duplicate and one-shot iterators | Iterating twice over a generator |
| Interface | Names, defaults, types, import paths | Code that looks the name up from a string |
| External calls | Count, order and payload | A refactor that doubles paid requests while results stay correct |
| Checks | What each test asserts, also under optimized modes | An expression moved out of, or into, an assertion |

Record actual behavior, even when it looks wrong. A caller may rely on it.

## Merging different implementations

1. Put both through the same inputs, including the boundary cases above, and list
   every difference.
2. Decide for each whether it is accidental or relied on. Check the callers. If
   the evidence does not settle it, treat it as relied on.
3. Extract only the part that is truly the same. Keep thin wrappers for the
   differences.
4. Move one caller at a time, checking each.

If the shared function needs flags to reproduce each caller, the code was not
duplicated. Leave it separate.

## Order of moves

1. Add the characterization check.
2. Introduce the new structure beside the old.
3. Move callers one by one.
4. Remove the old structure once nothing uses it.

For a public name, keep the old path working until its removal is authorized.

## Stopping

Stop and report when a check cannot tell old behavior from new, when the boundary
turns out to include an unknown consumer, or when the next step requires a
behavior change.
