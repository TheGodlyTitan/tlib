# Updating

Answers: When should a skill change? How is one audited? How are
approved findings applied, and when is a skill retired?

A skill is updated for a reason, never on a whim.

## Reasons to Update

| Reason             | Condition
|--------------------|-----------
| **Contradiction**  | Deliberate repo practice consistently contradicts a rule.
| **Staleness**      | Architecture, package layout, tooling, or a related standard changed, or a named path, tool, or command no longer exists.
| **Conflict**       | The skill contradicts another skill or `CLAUDE.md`.
| **Gap**            | A decision inside the skill's scope keeps coming up and the skill does not answer it.
| **Friction**       | A rule blocks real work, forces churn, or cannot be applied consistently.
| **Standards drift**| The skill holds counts, file lists, history, or other project state, or content that belongs in a reference.
| **Owner request**  | The owner asks for a review or a challenge of the skill.

## Audit

Before proposing any change:

1. Read the skill. Test each rule against current code, the other
   skills, and `CLAUDE.md`.
2. Check the skill against **Anatomy** and **Principles** in `SKILL.md`.
3. Check that every named path, tool, and command still exists.
4. Take the position of a developer who must follow each rule. Test it
   against real files, likely future work, and edge cases.

Look for: rules contradicted by deliberate practice; in-scope decisions
left unanswered; rules that cannot be applied consistently; conflicts
with other standards; a boundary stated as another skill's name instead
of a topic or surface; content belonging in another scope; undefined
subjective terms; redundancy; dependence on temporary implementation
detail.

## Findings

Per finding: the rule, the situation, why it fails, the proposed fix,
and whether it is a **direct fix** or an **owner decision**. Do not edit
the skill yet.

## Applying Approved Findings

**Entry condition:** the owner approved specific findings.

1. Apply only the approved findings.
2. Preserve every previously approved decision and every intentional
   exception.
3. Cut redundancy; never cut a rule just to save space.
4. Leave unresolved conflicts out entirely.
5. If a finding changes the skill's scope, update the description to
   match.

**Exit output:** the complete revised skill, plus findings applied,
findings skipped, and why.

## Retiring

If an update shows a skill's scope is fully owned elsewhere, propose
retiring it. Remove it only after owner approval, and only once nothing
references it by name. List any references found; do not edit other
skills to remove them.