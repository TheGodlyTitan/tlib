# Notes — progressive rule retrieval

## Source idea

`agent-rules.md`, the single largest proposal in the supplied documents. It asks
for, in order:

1. Three loading tiers (always / path-scoped / on-demand).
2. Markdown headers as addressable sections.
3. A `read_rule.py` script: `--list`, section-by-heading-path, multi-section
   retrieval, mandatory-dependency inclusion, path-based discovery, invalid
   reference detection.
4. A generated index: identifier, path, heading hierarchy, applicable paths,
   applicable topics, required dependencies.
5. `rules/` + `standards/` as separate directory trees.
6. Skills declaring the rule sections they require.

It also contains its own best guidance:

> Start with simple heading-based retrieval before introducing complex
> indexing, dependency graphs or semantic search.

## Why most of it is already solved

`python-standards` implements tiers 1–3 and 6 without a script:

| `agent-rules.md` asks for | `python-standards` already has |
|---|---|
| Three loading tiers | `SKILL.md` (on trigger) → 5 references (on routing) → 8 sub-references (on parent's instruction) |
| Addressable sections | A 10-row routing table: "Doing X → Load Y" |
| Skills declaring required sections | The same table, plus "Each parent says when to read each one" |
| Mandatory dependency inclusion | "**Do not load a sub-reference until its parent sends you there** — the parent is what makes it legible" |
| Invalid reference detection | `check_skill.py` (within a skill); `check_infra.py` would extend it |
| Path scoping | `Touches` fields in branch proposals; the checkers take paths |
| Conflict resolution | §Boundaries that catch people, and §Precedence |

The 10-row routing table *is* the index, maintained by hand, 20 rows, and read for free
because it is already in `SKILL.md`.

## The one real sub-problem

File sizes under `python-standards/references/`:

```
486  docs.md          ← the problem
325  layout.md
282  imports.md
270  naming/examples.md
201  naming/visibility.md
197  typing.md
185  naming.md
163  docs/examples.md
138  docs/audit.md
132  naming/attributes.md
117  imports/edge-cases.md
 81  naming/checks.md
 79  docs/special-cases.md
 76  imports/packages.md
 67  imports/tooling.md
```

`SKILL.md` itself flags it:

> Load only the references the task needs. `references/docs.md` is the longest
> by some way; it has no business in context for a task that only sorts an
> import block.

So the skill already knows `docs.md` is oversized, and its answer is "don't load
it unless you need it" — which is right, but binary. A task that only needs
"what goes in a one-line docstring" loads all 486 lines.

Only `docs.md` is clearly over the threshold. `layout.md` (325), `imports.md` (282),
`naming/examples.md` (270) and `naming/visibility.md` (201) are borderline; the
remaining ten are under 200.

## Why `read_rule.py` is the wrong answer to that sub-problem

1. **The Read tool already does sub-file reads.** `Read` takes `offset` and
   `limit`. An agent that knows it needs lines 120–180 reads 60 lines. The
   missing piece is not a retrieval mechanism — it is knowing *which* lines.
2. **A section index is what tells you which lines**, and that index is a table
   of contents. `docs.md` does not currently have one.
3. **A script adds a round trip.** `python read_rule.py docs --section "..."`
   costs a tool call, its output, and the script's existence — against a
   `Read` with an offset, which costs one tool call and no new file.
4. **The generated-index machinery is speculative.** "Applicable topics",
   "required dependencies" and "path-based rule discovery" describe
   relationships that no current document declares. The index would have to be
   authored, which makes it a second authority over the same routing the tables
   already express.

## What the cheap version looks like

Split `docs.md` the way `naming.md` and `imports.md` are already split — a
parent that routes, and sub-references that hold the volume. `naming.md` is 185
lines with four sub-references; `docs.md` is 486 with three. The asymmetry is the
finding. The fix is the pattern the skill already uses, applied once more.

That is editing one file, not building a retrieval system.

## Measurement needed before any of this

Nobody has measured how often `docs.md` is loaded, or how much of it gets used.
`session-retrospection.md` asks exactly the right question — "What context did I
load but never use?" — and there is no instrumentation to answer it. One
retrospective exists; it reports no token metrics.

Building a retrieval system to solve an unmeasured context problem is the
overengineering the brief warns against. The honest position: **defer, and let
a retrospective supply the evidence.**
