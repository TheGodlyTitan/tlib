# Progressive Rule Retrieval

> **Status: largely superseded by `rules-domain-extraction`.**
>
> This proposal evaluated `agent-rules.md` and recommended deferring its
> retrieval mechanism. That recommendation stands and is now better supported:
> the harness's native `paths:` frontmatter supplies the path-scoped loading
> `agent-rules.md` wanted built, so `read_rule.py` is unnecessary rather than
> merely premature.
>
> **What it got wrong:** §2 argued the mechanism was unnecessary because the
> routing table already covered it — while simultaneously accepting A-1's claim
> that `.claude/rules/` was inert. Both cannot be true, and the second was false.
> `rules-domain-extraction` corrects it.
>
> **What remains of this proposal:** the `docs.md` split, which is still worth
> doing and now targets `rules/python/docs.md`. Everything else here is retained
> as the record of why the retrieval mechanism is not being built.

## 1. Overview

**Evaluated:** a `read_rule.py` section-retrieval script, a generated rule
index with stable section identifiers and dependency graphs, path-based rule
discovery, and `.claude/rules/` + `.claude/standards/` directory trees.

**Recommended instead:** split `references/docs.md` (486 lines) into a routing
parent plus sub-references, matching the pattern `naming.md` (185 lines, 4
sub-references) and `imports.md` (282, 3) already use. Add a table of contents
to any reference over ~250 lines.

**Problem the source document identifies:** "An agent should not need to read an
entire document when only a specific section is relevant to its current task."
That is real and correctly stated.

**Why the mechanism is not necessary:** `python-standards` already implements
three-tier progressive loading, section routing, skill-declared requirements,
mandatory-dependency ordering, and conflict resolution — using routing tables
that cost nothing because they are already in `SKILL.md`. The residual problem
is one oversized file, not a missing retrieval system.

## 2. Current state

`agent-rules.md` (260 lines) asks for six things. Five already exist:

| Asked for | Already present in `python-standards` |
|---|---|
| Three loading tiers (always / path-scoped / on-demand) | `SKILL.md` on trigger → 5 references on routing → 8 sub-references on the parent's instruction |
| Markdown sections as addressable units | A 10-row routing table: "Doing X → Load Y" |
| Skills declaring required rule sections | The same table, plus "Each parent says when to read each one" |
| Mandatory dependencies between sections | "**Do not load a sub-reference until its parent sends you there** — the parent is what makes it legible, and most tasks need none of them" |
| Conflict resolution between rules | §Boundaries that catch people (6 named collisions and which reference wins) and §Precedence (4 ranked levels) |
| Invalid reference detection | `check_skill.py` within a skill; `check_infra.py` extends it across skills |

The sixth — path-based automatic rule discovery — is partially present: the
checkers take paths, and branch proposals carry `Touches` fields.

**The routing table is the index** `agent-rules.md` proposes generating. It is
maintained by hand, 10 rows, and read for free because it is already in context
once the skill triggers.

### The one real sub-problem

```
486  references/docs.md          ← 1.5x the next largest; 2.6x naming.md
325  references/layout.md
282  references/imports.md
270  references/naming/examples.md
201  references/naming/visibility.md
197  references/typing.md
185  references/naming.md
163  references/docs/examples.md
138  references/docs/audit.md
132  references/naming/attributes.md
117  references/imports/edge-cases.md
 81  references/naming/checks.md
 79  references/docs/special-cases.md
 76  references/imports/packages.md
 67  references/imports/tooling.md
```

`SKILL.md` itself flags it:

> `references/docs.md` is the longest by some way; it has no business in context
> for a task that only sorts an import block.

The skill's answer is "do not load it unless you need it" — correct, but binary.
A task needing only "what goes in a one-line docstring" loads all 486 lines.

The asymmetry is the finding: `naming.md` is a 185-line parent with four
sub-references; `docs.md` is a 486-line parent with three. The same split was
applied to one and not the other.

### What has not been measured

How often `docs.md` is loaded, and how much of it is used.
`session-retrospection.md` asks exactly this ("What context did I load but never
use?") and there is no instrumentation to answer it. One retrospective exists
and reports no token metrics.

Evidence: `audit.md` §6; `notes.md`.

## 3. Proposed solution

### Recommended: the file split (~30 minutes)

Restructure `references/docs.md` into a routing parent of roughly 120 lines plus
sub-references, exactly as `naming.md` is structured:

```text
references/
├── docs.md                    ~120 lines: what gets a docstring, routing table,
│                              the comment/docstring boundary, Validation checklist
└── docs/
    ├── examples.md            (163) unchanged
    ├── special-cases.md       (79)  unchanged
    ├── audit.md               (138) unchanged
    ├── functions.md           NEW — parameters, returns, raises
    ├── classes.md             NEW — classes, Pydantic models, field descriptions
    └── comments.md            NEW — inline comments, section banners, markers
```

The three new files are extracted from the existing 486 lines, not written. No
rule changes. The parent's routing table gains three rows.

Add a table of contents to `layout.md` (325) and `imports.md` (282) — a
heading list at the top, so an agent can `Read` with an offset instead of
loading the whole file. Roughly 10 lines each.

**Why this and not a script:** the `Read` tool already accepts `offset` and
`limit`. The missing capability was never retrieval — it was *knowing which
lines*. A table of contents supplies that at zero runtime cost and no new file.

### Deferred: `read_rule.py` and the generated index

Not recommended now, for four reasons:

1. **`Read` already does sub-file reads.** A script adds a tool call and its
   output where `Read offset=120 limit=60` costs one call and no new file.
2. **The index would be a second authority.** "Applicable topics", "required
   dependencies" and path-based discovery describe relationships no current
   document declares. They would have to be *authored*, producing a second
   source of truth over the same routing the tables already express — the
   failure `skills-vs-rules.md` exists to prevent.
3. **The source document says to wait.** "Start with simple heading-based
   retrieval before introducing complex indexing, dependency graphs or semantic
   search." The file split *is* simple heading-based retrieval.
4. **The problem is unmeasured.** Building retrieval machinery for an
   unquantified context cost is the overengineering the brief warns against.

### Superseded: the `.claude/rules/` question

An earlier version of this section declined `.claude/rules/` outright as A-1,
on the grounds that `python-standards/references/` already was the standards
library. **That was wrong** — `.claude/rules/` is documented harness behaviour
and `rules-domain-extraction` now implements it (A-9).

What remains declined is only a *parallel* `.claude/standards/` tree beside it:
load tier is `paths:` frontmatter rather than a directory (A-10), so a second
tree would mean deciding twice where each file goes.

### Re-entry condition

Reconsider `read_rule.py` when **all three** hold:

1. A retrospective records a specific instance of loading a reference and using
   a small fraction of it, with the token cost stated.
2. The reference library exceeds roughly 25 files or 4,000 lines (currently 15
   and ~2,500).
3. A second skill needs the same retrieval, so the mechanism is shared rather
   than single-use.

### Components

| Component | Change |
|---|---|
| `python-standards/references/docs.md` | **Modified** — split into a routing parent |
| `python-standards/references/docs/{functions,classes,comments}.md` | **New** — extracted, not written |
| `python-standards/references/{layout,imports}.md` | **Modified** — table of contents added |
| `python-standards/SKILL.md` | **Modified** — three routing rows; sub-reference list updated |
| `read_rule.py`, a generated index, `rules/`, `standards/` | **Not built** |

## 4. Expected improvements

**Measurable:**

- The docstring-rule entry point drops from 486 lines to ~120. A task needing
  only "does this get a docstring?" loads roughly a quarter of what it does now.
- `python-standards` reference files over 400 lines: 1 → 0.
- Two more references gain a navigable heading list.

**Anticipated:**

- *Context consumption:* lower for docstring tasks. Magnitude depends on how
  often `docs.md` is loaded, **which is unmeasured** — that is the honest limit
  on this claim.
- *Maintainability:* `docs.md` becomes consistent with its two siblings.
- *Agent output quality:* no change expected. The rules are identical.

**Explicitly not claimed:** no token measurement, no execution-time change, no
reliability improvement. This is a file reorganization.

## 5. Executor mapping

| Step | Executor | Note |
|---|---|---|
| Decide where the section boundaries fall | **Agent** | Judgment about what belongs together |
| Extract sections into files | **Code** (mechanically), verified by **Agent** | The text moves unchanged |
| Verify no rule was lost or altered in the split | **Code** | Diff the concatenation against the original |
| Update the routing tables | **Agent** | Judgment about when each is needed |
| Verify every reference resolves | **Code** — `check_skill.py`, `check_infra.py` | Path resolution |
| Generate a table of contents | **Code** | Heading extraction |

**Converted to deterministic:** the loss check (concatenate the split files,
diff against the original — the split is lossless or it is wrong) and the table
of contents.

**Must stay probabilistic:** where the boundaries fall, and which routing row
sends a task where. This is the same judgment `SKILL.md` §Boundaries already
encodes, and it is exactly what a generated index could not supply — which is
part of why the index is deferred.

**Must stay with the Owner:** whether to pursue the full mechanism later.
`agent-rules.md` is the owner's own design document and declining most of it is
their call.

## 6. Implementation plan

**Additions:** three extracted sub-references.

**Modifications:** `docs.md`, `layout.md`, `imports.md`, `SKILL.md`.

**Removals:** none.

**Steps:**

| # | Deliverable | Verify |
|---|---|---|
| 1 | Identify section boundaries in `docs.md`; present the split to the owner | D-1 answered |
| 2 | Extract the three sub-references | Concatenating the new files with the parent's retained body, excluding its new routing table, diffs clean against the original `docs.md` |
| 3 | Write the parent's routing table | Every sub-reference has a row saying when to read it |
| 4 | Update `SKILL.md`'s sub-reference list and routing rows | `check_skill.py python-standards --strict` → `[OK]` |
| 5 | Add a table of contents to `layout.md` and `imports.md` | Headings match the file |
| 6 | Verify no rule changed | `lint_docs.py src` still reports 0 errors; `check_style.py` unchanged |

Step 2's verification is the one that matters: outside the parent's new routing
table the split is lossless, or it has silently changed a standard.

**Migration:** none. No file outside the skill cites a `docs.md` section.

**Testing:** step 2's diff and step 6's checker runs. There is no behavioural
test for a reference split short of a baseline/ablation run, which is not
warranted — the rules are byte-identical.

**Documentation:** the routing tables are the documentation.

## 7. Dependencies

- **Depends on** nothing. Implementable alone.
- **Benefits from** `infrastructure-integrity-checks`: step 4's verification is
  that checker, and it is what would catch a routing row pointing at a file the
  split renamed.
- **Related to** `memory-and-retrospection`: the re-entry condition's first
  clause requires a retrospective to record a measured context cost. That
  proposal makes such a finding recordable and visible.
- **Conflicts:** none. It touches only `python-standards` references.
- **Platform:** the `Read` tool's `offset`/`limit` support is the premise for
  deferring the script. It is documented and available.

## 8. Alternatives and trade-offs

| Alternative | Why not |
|---|---|
| Build `read_rule.py` as specified | Adds a tool call and a file to solve what `Read offset=` already does, for an unmeasured problem, against the source document's own advice to start simple |
| Build the generated index | Requires authoring relationships ("applicable topics", "required dependencies") that no document declares, producing a second authority over existing routing |
| Build a parallel `.claude/standards/` tree | Load tier is `paths:` frontmatter, so a second tree means deciding twice where a file goes. `.claude/rules/` itself is being built — see `rules-domain-extraction` |
| Leave `docs.md` at 486 lines | The skill itself names it as a problem. The fix is the pattern two sibling references already use |
| Split every reference over 200 lines | `layout.md` (325), `imports.md` (282) and the two 200+ `naming/` sub-references are coherent single subjects; splitting them would fragment a standard across files for no gain. A table of contents is the proportionate answer |
| Measure first, then decide | Reasonable, and partly adopted — the *mechanism* waits for measurement. The file split does not need measurement: 486 vs 185 for sibling references is the finding |

**Costs and risks:**

- **A lossy split.** The real risk: a rule dropped or altered while moving text.
  Step 2's concatenate-and-diff is the mitigation and must not be skipped.
- **Over-fragmentation.** `docs/` would hold six files. `naming/` holds four and
  works. Six is the upper bound; a seventh means the parent is routing too
  finely.
- **Deferring something the owner wants.** `agent-rules.md` is a considered
  260-line design document and this proposal declines most of it. The re-entry
  condition is the good-faith path back, and D-2 puts the decision where it
  belongs.
- **Wrong boundaries.** A split along the wrong seams makes two files that are
  always loaded together. Mitigated by following `naming.md`'s precedent, where
  the seams are already proven.

**Improving existing infrastructure instead?** That is the entire
recommendation: apply a pattern the skill already uses to the one file it was
not applied to.

## 9. Acceptance criteria

1. `references/docs.md` is under 150 lines and contains a routing row for every
   sub-reference.
2. Concatenating the three new sub-references with the parent's retained body
   diffs clean against the original `docs.md`, **excluding the parent's new
   routing table**, which is the only permitted addition. No rule text is added,
   removed or altered anywhere else; the routing table is reviewed by hand
   against the three new files.
3. `references/` contains no file over 400 lines.
4. `layout.md` and `imports.md` each open with a heading list matching their
   contents.
5. `check_skill.py python-standards --strict` exits 0, and `check_infra.py`
   pass 2 resolves every routing reference.
6. `lint_docs.py src` and `check_style.py src tests` return the same results as
   before the split (0 errors each).
7. `SKILL.md`'s sub-reference inventory lists the three new files.
8. No `read_rule.py` and no generated rule index exists, and the deferral is
   recorded in `.claude/memory/decisions/agent-infrastructure.md` with its
   re-entry condition. (**Revised:** this criterion originally also required
   that no `.claude/rules/` exist. `rules-domain-extraction` creates it in an
   earlier phase and that proposal is correct — see this document's status
   banner.)

All eight are deterministic. Criterion 2 is the one that proves the split is
safe; criterion 8 is what makes the deferral a decision rather than an omission.

## 10. Priority and effort

| Dimension | Assessment |
|---|---|
| Impact | **Low-moderate.** A real but unquantified context saving on docstring tasks, and consistency across three sibling references |
| Complexity | **Very low** for the split; **high** for the deferred mechanism, which is why it is deferred |
| Effort | Under an hour for the split and the two tables of contents |
| Maintenance | **Neutral.** Three more files, one fewer oversized one |
| Risk | **Low**, concentrated entirely in a lossy split, which criterion 2 catches |
| Priority | **P3.** Last in the roadmap. Nothing depends on it and nothing is broken without it. The deferred mechanism is **not scheduled** |

## 11. Owner decisions

| # | Decision | Type | Recommendation |
|---|---|---|---|
| D-1 | Split `docs.md` into a routing parent plus three sub-references? | Architectural | **Yes.** It is 1.5x the next largest file and 2.6x `naming.md`, the comparable routing parent; the skill flags it as a problem; and the pattern is already proven on `naming.md` and `imports.md` |
| D-2 | Build `read_rule.py` and the generated index? | Architectural | **Defer, with a stated re-entry condition.** Five of the six capabilities `agent-rules.md` asks for already exist; `Read offset=` covers the sixth; the problem is unmeasured; and the document itself says to start simple. This contradicts a considered design document, so it is the owner's call to overrule |
| D-3 | Build a parallel `.claude/standards/` tree beside `.claude/rules/`? | Architectural | **No.** `.claude/rules/` itself is now being built (`rules-domain-extraction`, A-9); a *second* tree beside it remains declined, because load tier is `paths:` frontmatter rather than a directory (A-10) |
| D-4 | Should skills formally *declare* their required rule sections in frontmatter? | Architectural | **No.** `check_skill.py` restricts frontmatter keys, and the routing table already does this in prose a human can read. A machine-readable declaration would need a consumer, and there is none |
| D-5 | Add a table of contents to every reference over 250 lines, or only the two named? | Implementation | **Only `layout.md` and `imports.md`.** They are the only ones over 250 after the split. A blanket rule invites adding one to a 260-line file where it helps nobody |

D-2 is the substantive decision: this proposal recommends overruling the largest
idea in the supplied documents, and the owner should see the reasoning (§2, §8)
before accepting it.

## 12. References

**Source documents**

- `.local/claude/agent-rules.md` — the full proposal under evaluation,
  including its own "Start with simple heading-based retrieval before
  introducing complex indexing" guidance and its ten open questions
- `.local/claude/skills-vs-rules.md` §Directory Structure — the `rules/` tree
  declined as A-1
- `.local/claude/session-retrospection.md` §Context engineering — "What context
  did I load but never use?", the measurement this proposal lacks

**Codebase**

- `.claude/skills/python-standards/SKILL.md` §Routing — the 10-row table that
  already is the index; and its own note that `docs.md` "has no business in
  context for a task that only sorts an import block"
- `.claude/skills/python-standards/references/` — the 15 files and their line
  counts; `naming.md` (185 + 4 sub-references) as the pattern to copy
- `.claude/skills/python-standards/SKILL.md` §Boundaries, §Precedence — the
  conflict resolution `agent-rules.md` asks for

**Related proposals**

- `infrastructure-integrity-checks` — verifies the routing references after the
  split
- `memory-and-retrospection` — where the re-entry condition's evidence would be
  recorded, and where D-2's decision is filed

**Supporting evidence** — `audit.md` §6, §2; `notes.md`;
`architecture.md` §2, §7 (A-1).
