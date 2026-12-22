# Proposals

A proposal is research-driven. The author investigates the system, forms a
view, and writes up only what the evidence justifies. This skill fixes the
process and the skeleton. The content is the author's call.

## Scope

- **Owns:** the active proposal at `.local/branches/<branch>/proposal.md`
  (using the branch folder mapping in `SKILL.md`), and every file under
  `docs/proposals/`, including `completed/`. When a proposal is warranted,
  the research behind it, the skeleton, how claims are cited, and what each
  section is judged on.
- **Does not own:** the code. A proposal reads source and never edits it.
- **Does not own:** proposals about standards, conventions, or agent tooling.
  Those are chat output on another surface and do not use this skeleton.
- **Does not own:** the sentences. Punctuation, vocabulary, and register are
  governed on the prose surface; this skill governs structure and evidence.
- A proposal document is not a shipped change and earns no changelog entry.

## Precedence

Keep the evidence complete. Make the proposal sufficient for an informed
decision on its own. Keep conclusions, material evidence, known failures,
scope, trade-offs, cost estimates, acceptance gates and decisions visible.
Move lengthy support to an appendix when it helps. Never omit a material
fact to meet a length target. Prefer short sentences with one claim each.

## Workflow

1. **Read the request.** If the branch has a `notes.md`, read it first. The
   owner's ideas are the request. Additions made while fleshing them out are
   suggestions, to be tested like any other.
2. **Research.** Read the system until you can explain it to someone who has
   never seen it. Follow it past the named starting point and set the scope
   from what you find. Study how it behaves, not how it was meant to.
3. **Read what the repo already says about it:** the package README, the
   configuration that drives it, and the tests that pin its behaviour. A
   proposal that contradicts a documented decision says so, and why.
4. **Form a view.** Decide the problems and the opportunities from the
   evidence. Where the system is already sound, say so and leave it alone.
   Where your view departs from what the owner asked for, say so openly and
   never swap in your own goal.
5. **Design** what the evidence justifies, and state what you are
   deliberately leaving out.
6. **Plan the path** using `references/roadmap.md`. Include the
   required checks and environments from project CI for owner approval.
7. **Write** the proposal using the skeleton below. Writing the file needs
   no approval.
8. **Check.** Run the script with `--strict`, then reread every claim against
   the code and drop any that cannot be backed up.
9. **Stop for approval.** Give the owner the path, the alignment block, and
   the open questions with defaults or explicit decisions required. Nothing
   is built or generated from a proposal until the owner approves it.

**Stop rule.** If the system cannot be read, because the code is absent or
its behaviour cannot be determined from it, say what is missing and stop. A
plausible proposal for code nobody read is worse than no proposal.

## Skeleton

These top-level headings, exactly, in this order. The Overview ends with the
alignment block. Other subsections are the author's judgement.

```md
# <Name> Proposals

## Overview

### Alignment
**Goal:** <what the owner is really after>
**Done when:** <checks that show it worked>
**Assumptions:** <gaps the author filled, or None>

## §1 - Current State Summary
## §2 - Principle Evaluations
## §3 - Proposed Upgrade
## §4 - Upgrade Roadmap
## §5 - Risks and Open Questions
## Remarks
```

| Section      | Holds
|--------------|------
| **Overview** | A short account of the problem, the change and the payoff, then the alignment block. A reader decides from this alone whether to keep reading.
| **§1**       | Summarize the measured baseline, commit, environment, failures, rule decisions and gates with expected outcomes. Keep counts by area and rule, commands and citations here or in linked evidence.
| **§2**       | One verdict per criterion, for the current system and for the proposed one.
| **§3**       | The design, the alternatives rejected, and what is excluded on purpose.
| **§4**       | Executable phase briefs followed by one independent verification and review phase.
| **§5**       | Risks with their mitigations, and open questions with a default where safe.
| **Remarks**  | Anything that does not fit above, such as unrelated problems found along the way.

Exclusions live in §3 and open questions in §5. The alignment block does not
repeat them.

## Evidence

The proposal author may put detailed tables, methods and citations in
`evidence.md` beside the proposal. Link it as `[Supporting evidence](evidence.md)`
in §1. Include the following line with the actual digest.

```
Evidence SHA-256: `<64 lowercase hex digits>`
```

The checker verifies the linked file and digest. Before approval, compare
its counts, sources and assumptions against the proposal and check the
gates follow from them. Freeze both at approval. Keep subsequent run
results in progress. Give workers only the relevant excerpts.

- Cite code as `path:line`, or `path:start-end` for a range, pathed from the
  repo root. Cite where a claim would otherwise be taken on trust. Not every
  sentence needs a citation.
- A quantity comes from a search that was actually run, and the proposal
  says what was searched.
- A claim about the current system is verified only if the code behind it
  was read. Anything taken from a name, a structure, or a partial read is
  marked `(assumption)` where it appears.
- Behaviour is verified against the code that runs, not the comment or
  docstring describing it. Where the two disagree, report the disagreement.
- Date any count or usage figure, or leave it out. The document is a
  snapshot and reads as one.
- Do not propose changes to code that was not read.
- The codebase is not the standard. Judge it against the project guidelines
  and the §2 criteria, never against itself.

## Owner input

The owner is asked for two things: answers to the open questions in §5, and
approval of the proposal. Every other decision the proposal makes for itself.
An open question states the decision, why only the owner can make it, and a
recommended default where safe. Approval without an answer accepts that
default. Mark unsafe choices, including destructive actions, as requiring
an explicit decision. Never infer consent for them.

## References

| Task                       | Read
|----------------------------|-----
| Writing or reviewing §2    | `references/evaluating.md`
| Writing or reviewing §3    | `references/designing.md`
| Writing or reviewing §4    | `references/roadmap.md`

## Scripts

By default `check_proposal.py` checks the title, top-level headings, order,
duplicates among them, that no required section is empty or
placeholder-only, and that the alignment block is filled in. Other
checks cover linked evidence and shared roadmap blocks. It writes nothing.

Run from the repo root:

```
python "<skill>/scripts/check_proposal.py" --strict "<path>"
```

Problems are listed on stdout. Without `--strict` the exit code is `0`
whether or not problems were found. Exit codes: `0` clean, or problems found
without `--strict`; `1` problems found with `--strict`; `2` bad usage or an
unreadable file.

For dispatch, `--phase <id>` replaces skeleton validation. It prints only
the selected §4 entry with applicable shared instructions. Missing,
empty or ambiguous selections fail with exit 1. Use `--strict` separately during proposal review.

The skeleton is stated both here and in the script, so changing it edits
both.

## Validation

Review the substance separately from structural checks.

- [ ] The goal matches what the owner asked for, and any departure is stated.
- [ ] Each "Done when" item can be checked.
- [ ] Every claim about the current system traces to code read this
      session, and anything inferred carries `(assumption)`.
- [ ] Each element of §3 answers a problem named in §1.
- [ ] §2 judges the proposed system as strictly as the current one.
- [ ] Each §4 phase leaves the project working on its own.
- [ ] Phases marked parallel share no files, interfaces, or test resources.
- [ ] Areas found to be sound are named as sound, not quietly reworked.
- [ ] Nothing is proposed for code that was not read.
- [ ] The proposal includes per-phase estimates and any evidence link resolves.
- [ ] Every open question shows a default or requires an explicit decision.
- [ ] No section was trimmed for length at the cost of a claim the reader
      needs.
