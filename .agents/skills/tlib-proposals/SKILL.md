---
name: tlib-proposals
description: >
  Researched proposals for one tlib project, kept at
  local/<project>/tasks/NNN-name.md. Use when asked to propose or design an
  upgrade, fix, redesign or refactor, or to write, review, approve, reject or
  implement a numbered proposal. Do not use to just make a change the owner
  asked for directly, to answer a question about code, or to create or edit
  skills and agent instructions (skill-management owns those).
metadata:
  version: "1.0.0"
---

# tlib proposals

A proposal is a researched description of work to do on one project, complete
enough that an agent with no other context can review or build it. Writing one
never edits code.

A change that spans projects goes under the project that owns most of the work
and names the others. If the project is not clear from the request, ask.

## Status

`status` in the metadata is the only record of where a proposal stands. Files
are never moved, renamed or deleted when it changes.

| Status | Set by | Needs in the file |
|---|---|---|
| `draft` | Author | |
| `reviewed` | Reviewer, not the author | `## Review`, no open finding |
| `approved` | Owner only | `## Decision` |
| `rejected` | Owner only | `## Decision` with the reason |
| `complete` | Implementer | `## Result`, every "Done when" check passed |

**Never approve or reject a proposal yourself, and never implement one that is
not `approved`.** When the owner states a decision, record it.

To review, record a decision or implement, read `references/lifecycle.md`.

## Writing

1. **Read the request.** Read any notes on the subject under
   `local/<project>/` first. The owner's ideas are the request; additions made
   while fleshing them out are suggestions, to be tested like any other. Cite
   notes you use and leave them where they are, numbered or not. The Overview
   records the request: quote it, or cite the note it came from.
2. **Research.** Read the system until you can explain it to someone who has
   never seen it, past the named starting point, and set the scope from what
   you find. Read its docs, configuration and the tests that pin it. A proposal
   that contradicts a documented decision says so, and why.
3. **Form a view.** Name what is already sound and leave it alone. Where your
   view departs from what the owner asked for, say so openly and never swap in
   your own goal.
4. **Pick the form.** Use the short form only if all of these hold: it ships as
   one step; callers' existing code keeps working unchanged (adding a name is
   fine, removing or changing one is not); it adds or removes no dependency; it
   changes no stored data or file format. A fix that only
   brings behaviour in line with its documented contract counts as unchanged.
   Otherwise use the full form and read `references/full-form.md`.
5. **Create the file**, which takes the next number:

   ```
   python .agents/skills/tlib-proposals/scripts/check_proposal.py --new <project> "<Name>" [--short]
   ```

6. **Fill it in**, replacing every `<placeholder>`. Writing needs no approval.
   `commit` records the `HEAD` you read the code at; if a file you cite had
   uncommitted edits, say so under Assumptions.
   `## Remarks` is optional, for unrelated problems found along the way.
7. **Check.** Run the script on the file until it is clean, then reread every
   claim against the code and drop any you cannot back up.
8. **Get it reviewed.** Start a fresh agent with only the file path and
   "review this with the tlib-proposals skill". If you cannot, ask the owner to
   review it or to open a new session for it.
9. **Stop.** Give the owner the path, status, alignment block and open
   questions.

**Stop rule.** If the system cannot be read, because the code is absent or its
behaviour cannot be determined from it, say what is missing and stop. A
plausible proposal for code nobody read is worse than none.

## Evidence

Both forms. Length follows the evidence: never drop a claim the reader needs.

- Cite code in backticks as `path:line` or `path:start-end`, from the
  repository root. Cite where a claim would otherwise be taken on trust.
- A quantity about the code comes from a search you ran; say what was searched, and date it.
- A claim is verified only if you read the code behind it. Anything taken from
  a name, a structure or a partial read is marked `(assumption)`.
- Verify behaviour against the code that runs, not its comment or docstring,
  and report where they disagree. Say a bug is reproduced only if you ran it
  and confirmed the run used this copy of the code.
- Propose nothing for code you did not read.
- The codebase is not the standard: judge it against `AGENTS.md` and the
  project's skills, never against itself.

## Owner input

Ask the owner only for open questions and approval (and which project, if
unclear); decide everything else. A doubt only the owner can settle is an open
question, not a reason to stop.
Each open question states the decision, why only the owner can make it, and a
recommended default. Approval without an answer accepts the default.

## Script

The layout, `§` numbers included, is `assets/full.md` and `assets/short.md`, which the script
reads; change it there only.

`scripts/check_proposal.py <file>` checks location, filename, metadata, status,
number uniqueness, title, priority, leftover placeholders, required sections for the form the
file uses (not whether that form was the right one) and for the status, the
alignment block and, while `draft` or `reviewed`, that citations point at real lines. It
exits `0` clean, `1` with problems listed, `2` on bad usage. `--new` and
`--changed` (see lifecycle) are its other modes. It cannot tell whether a
claim is true.
