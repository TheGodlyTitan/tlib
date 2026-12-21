# Roadmap

Answers: what makes a phase acceptable? How are phases ordered, and how
large may one be?

Use unique `### Phase <id> — <goal>` headings in execution order. Number
new plans sequentially. Preserve existing IDs on resume. Put baseline
and rule decisions in §1. Fold pilot work into the first real change.

Write repeated steps once under `### Shared procedure` and repeated checks
and return fields under `### Shared gates` in §4. Use both headings or
neither. The selector returns procedure, selected entry and gates in order.
Reserve `### Phase final — <goal>` for a self-contained independent review.
It receives neither shared block. Keep mechanical and judgment requirements
distinct. State which applies in each entry.

Aim for 15 lines per entry. Keep all phase-specific inputs, commands and
exceptions needed to run the assembled brief in a fresh shell.
Name the relevant standard sections. Reserve package-wide checks that
cannot be scoped for the final review.

## Each phase

Each phase is independently shippable: the project works correctly after it
lands, even if no later phase ever does. It states:

| Field          | Content
|----------------|--------
| **Goal**       | One sentence on what is different afterwards.
| **Touches**    | Directories for wholly owned areas. Give exact paths or exclusions for shared areas. Pin derived lists to the approved tree.
| **Steps**      | Ordered actions, essential inputs by path or section, boundaries, invariants and stop conditions.
| **Commands**   | Exact commands from the checkout root, including environment setup and scoped paths. Use summary output.
| **Depends on** | Phase numbers, or None.
| **Run**        | Sequential, or parallel with named phases.
| **Tier**       | Lowest sufficient tier with a one-line reason.
| **Estimate**   | Expected fresh input plus output, basis and uncertainty before approval.
| **Gate**       | Expected results and permitted exceptions for each check.
| **Return**     | Status, commit or pending diff, command results with environment, deviations, findings, blockers and effects on later work.
| **Breaks**     | What changes for existing callers and how they move over. Only when something breaks.

End with one fresh reviewer. Include the approved outcomes, §1 gates,
tests, lint, CI matrix, expected differences and report procedure from
`references/final-review.md`. Do not schedule a separate full audit.

## Model selection

Pick the lowest sufficient tier for each phase with a one-line reason,
using the tier table and definitions in the `agent-orchestration` skill.
Split mechanical work out when practical. If tiers are uniform, verify the
reasons. Never require artificial variety. Record unavailable capacity as a
blocker. Only a failed gate permits raising the tier.

## Parallel phases

Mark phases parallel only when they meet every criterion for writing agents
in `references/parallel.md` of the `agent-orchestration` skill. When in
doubt, run them in order.

## Ordering

- Earlier phases carry the least risk and unblock the later ones.
- A breaking change is isolated in its own phase and names its migration
  path.
- Removal of the old system comes last, once nothing depends on it.

## Size

- A phase is small enough to review in one sitting.
- Estimate input plus output per phase from comparable runs where available.
  Separate cached input and flag phases likely to require repeated reads.
- Prefer more small phases over fewer large ones when the work splits
  cleanly.
- Do not plan a phase for work the proposal excluded. A roadmap that
  delivers more than the design proposed is the design growing in secret.
