Write a proposal for how the scrydex codebase should be organised: where each kind of code lives, and where the line between grouping by kind and grouping by feature should fall. This is a **read-only design task**. Don't move, rename or edit any code. Your only output is the proposal document.

## Starting point
Read `.local/branches/code-placement/code-placement.md` first. It was written **without** access to the code, and it states the current thinking:
- Shared code is grouped by kind (`models/`, `lib/`, `config/`, `query/`, `errors.py`).
- Code used by one feature lives in that feature's folder (domains: `pokemon/`, `lorcana/`, `mtg/`, `gundam/`, `one_piece/`, `riftbound/`), sorted by kind inside.
- Three tests decide placement: who uses it, whether the parts change together, which way the imports point.
- The size rule: a feature is a single module until it needs several.

Treat it as a **hypothesis to test against the real code, not a rule to apply**. Where the code shows a rule is wrong, unclear or missing a case, say so and propose a better rule. A proposal that only confirms the document has failed.

Also read `docs/architecture.md` & `CLAUDE.md`

## Step 1: Survey (use subagents)
Start one read-only Explore subagent per top-level folder or module under `src/scrydex/`, in parallel. Each one reports, for its own area only:
- Every module, with a one-line description of what it contains (what kind of thing, and what it's for).
- Anything that looks misplaced, duplicated, orphaned (imported by nothing) or stale.
- Anything it couldn't tell, as a question. No guessing.

Keep their reports short: you need their conclusions, not file dumps.

## Step 2: Evidence (scripts, not judgement)
Do these yourself, with scripts, and keep the scripts in `.local/branches/code-placement/scripts/` so I can rerun them:
1. **Import graph.** Parse every module with `ast` and record which modules import which. From it, work out for every module: who imports it (test 1), and every place where a kind folder imports a feature folder, one domain imports another, or the imports form a cycle (test 3).
2. **Co-change.** Run `git log --name-only` over the history and count which files change in the same commits (test 2). Note: a large restructure is mixed into recent history, so say how much usable history there is and how far the co-change data can be trusted. Don't treat thin data as evidence.
3. **Duplication.** List classes, enums and functions with the same or near-identical names in more than one place, especially enums that look the same across domains (e.g. `Supertype`).

### Scripts must be reusable
The scripts in `.local/branches/code-placement/` will later become a skill's scripts, used on other codebases. Write them project-agnostic:
- Take the root package, feature folders and shared folders as command-line arguments (e.g. `--root scrydex --features pokemon lorcana ... --shared models lib config query`). Hard-code nothing scrydex-specific.
- Use only the standard library.
- Support `--json` output, and exit with 1 when the script finds a rule violation.
- Put a usage example at the top of each script.

## Step 3: Write the proposal
Write `.local/branches/code-placement/upgrade-proposal.md` with these sections:
1. **Summary.** Up to five sentences: what's wrong today, what you propose, and how big the change is.
2. **Current state.** The real tree, each top-level entry marked kind or feature, with a short note on each.
3. **Findings.** Every violation of the three tests and the size rule, each citing evidence: a file, an import edge or a co-change count. Group them by severity: breaks a rule (e.g. a kind folder imports a feature) / inconsistent (the same kind of thing in two places) / cosmetic.
4. **Rules.** The placement rules you recommend, as a revised version of `code-placement.md`'s tests. Mark what's kept, changed and new, with the reason for each change.
5. **Proposed layout.** The target tree.
6. **Move list.** A table: current path → new path → which rule requires it → how risky it is (how many importers have to change). Include files to delete (orphans, stale duplicates), with proof that nothing imports them.
7. **Shared vs per-domain.** For each item that looks duplicated across domains: say whether it should become shared (in `lib/` or `models/`) or is a real per-domain difference, and why. When it's unclear, list it as an open question rather than deciding.
8. **Migration plan.** Phases in an order where the package imports and `pytest tests/unit` passes after each one, with a check per phase. Moves that update many importers should come with a deterministic script, not hand edits.
9. **Rejected options.** Including any alternative layout you seriously considered, such as grouping shared concepts by feature (`prices/`, `images/`), and why it lost.
10. **Open questions.** Everything that needs my decision.

## Rules
- Read only. The proposal file and the scripts in `.local/branches/code-placement/` are the only things you create. If you're tempted to fix something, put it in the proposal instead.
- Never run the full test suite or anything that uses the network or spends API credits. You don't need to run tests at all for this task.
- Every claim in Findings needs evidence. "This feels misplaced" isn't a finding.
- Follow the existing conventions where they apply: the import convention (import-organizing skill), domains never importing each other, and no leading underscores on modules.
- Be honest about uncertainty. If the evidence doesn't decide between two layouts, present both and say what would decide it.

## Review (one subagent, after the proposal is written)
Start a fresh subagent with only this:
> Review `<path>/proposal.md` against the codebase. Check: every Finding's evidence is real (spot-check at least ten); the move list leaves no kind folder importing a feature folder and no domain importing another; every deleted file really has no importers; each migration phase would leave the package importable; and the rules section is consistent with the proposed layout (no move breaks the proposal's own rules). Report problems with file and line. Don't edit the proposal.

Then fix what the reviewer found, and put its report at the end of the proposal under **Review**, with a note on how each point was handled.

## Report back
The proposal's path, its Summary section, the number of moves and deletions, and the open questions.