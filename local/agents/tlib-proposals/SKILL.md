---
name: tlib-proposals
description: >
  Research a code system and write a proposal document arguing for
  an upgrade, redesign, or refactor: what the system does today, how it
  measures up, the design that replaces it, and the path from one to the
  other. Use when asked to propose or design a change to a system, to write
  or finish a proposal document, or to review, check, or correct one. A
  proposal about a standard, a convention, or agent tooling is a different
  surface, answered in chat rather than in a proposal document.
---

# Proposals

A proposal is research-driven. The author investigates the system, forms a
view, and writes up only what the evidence justifies. This skill fixes the
process and the skeleton. The content is the author's call.

## Scope

- **Owns:** every file under `local/<project>/tasks/`, including `completed/`. When
  a proposal is warranted, the research behind it, the skeleton, how claims
  are cited, and what each section is judged on.
- **Does not own:** the code. A proposal reads source and never edits it.
- **Does not own:** proposals about standards, conventions, or agent tooling.
  Those are chat output on another surface and do not use this skeleton.
- **Does not own:** the sentences. Punctuation, vocabulary, and register are
  governed on the prose surface; this skill governs structure and evidence.
- A proposal document is not a shipped change and earns no changelog entry.

## Precedence

Where rules pull against each other: evidence completeness first, then
coverage of what the reader must know, then brevity. Brevity governs
wording, never which claims or sections exist. A proposal runs as long as
its evidence requires, and no section is trimmed to hit a length.

## Workflow

1. **Research.** Read the system until you can explain it to someone who has
   never seen it. Follow it past the named starting point and set the scope
   from what you find. Study how it behaves, not how it was meant to.
2. **Read what the repo already says about it:** the package README, the
   configuration that drives it, and the tests that pin its behaviour. A
   proposal that contradicts a documented decision says so, and why.
3. **Form a view.** Decide the problems and the opportunities from the
   evidence. Where the system is already sound, say so and leave it alone.
4. **Design** what the evidence justifies, and state what you are
   deliberately leaving out.
5. **Plan the path** as phases that each ship on their own.
6. **Write** to `local/<project>/tasks/NNN-<proposal-name>.md` using the skeleton
   below. Writing the file needs no approval.
7. **Check.** Run the script, then reread every claim against the code and
   drop any that cannot be backed up.

**Stop rule.** If the system cannot be read, because the code is absent or
its behaviour cannot be determined from it, say what is missing and stop. A
plausible proposal for code nobody read is worse than no proposal.

## Skeleton

These top-level headings, exactly, in this order. Subsections under them are
the author's judgement.

```md
---
number: <NNN>
name: <proposal-name>
status: <draft | reviewed | approved | rejected | implemented>
summary: <one paragraph summary of the proposal>
---
# <Proposal Name>

## Overview
## §1 - Current State Summary
## §2 - Principle Evaluations
## §3 - Proposed Upgrade
## §4 - Upgrade Roadmap
## §5 - Risks and Open Questions
## Remarks
```

| Section      | Holds
|--------------|------
| **Overview** | The problem, what the proposal changes, and the payoff. A reader decides from this alone whether to keep reading.
| **§1**       | The system as it really is, including the inconsistencies and failure modes the research turned up.
| **§2**       | One verdict per criterion, for the current system and for the proposed one.
| **§3**       | The design, the alternatives rejected, and what is excluded on purpose.
| **§4**       | The phases that get from the current system to the proposed one.
| **§5**       | Risks with their mitigations, and open questions with a recommended default.
| **Remarks**  | Anything that does not fit above, such as unrelated problems found along the way.

## Evidence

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

The one thing the owner is asked for is an answer to an open question in §5.
Every other decision the proposal makes for itself. An open question states
the decision, why only the owner can make it, and a recommended default.

## References

| Task                       | Read
|----------------------------|-----
| Writing or reviewing §2    | `references/evaluating.md`
| Writing or reviewing §3    | `references/designing.md`
| Writing or reviewing §4    | `references/roadmap.md`

## Scripts

`check_proposal.py` answers one question: does this file follow the
skeleton? It checks the title, the top-level headings, their order,
duplicates among them, and that no required section is empty or
placeholder-only. Subsections are ignored. It reads the file and writes
nothing.

Run from the repo root:

```
python .claude/skills/development-proposals/scripts/check_proposal.py docs/proposals/<name>-proposals.md
python .claude/skills/development-proposals/scripts/check_proposal.py --strict <path>
```

Problems are listed on stdout. Without `--strict` the exit code is `0`
whether or not problems were found. Exit codes: `0` clean, or problems found
without `--strict`; `1` problems found with `--strict`; `2` bad usage or an
unreadable file.

The skeleton is stated both here and in the script, so changing it edits
both.

## Validation

Judgment items only. The script covers the skeleton.

- [ ] Every claim about the current system traces to code read this
      session, and anything inferred carries `(assumption)`.
- [ ] Each element of §3 answers a problem named in §1.
- [ ] §2 judges the proposed system as strictly as the current one.
- [ ] Each §4 phase leaves the project working on its own.
- [ ] Areas found to be sound are named as sound, not quietly reworked.
- [ ] Nothing is proposed for code that was not read.
- [ ] Every open question carries a recommended default, and nothing else
      waits on the owner.
- [ ] No section was trimmed for length at the cost of a claim the reader
      needs.
