# What earns a place in a skill

Read this while drafting or trimming instructions. It decides, line by line,
what stays.

## Three kinds of knowledge

| Kind | What it is | Treatment |
|---|---|---|
| **Model** | General programming knowledge, reasoning, established practice. | Omit. Include only against evidence of a reliability gap. |
| **Skill** | Decisions, constraints, preferences, required sequences, acceptance criteria. | Encode here, or in a script. |
| **Project** | Repository facts: architecture, layout, configuration, what already exists. | Cite the authoritative source. Never copy it. |

A project *rule* ("models go under `src/<pkg>/models/`") is skill knowledge and
belongs in a project-scoped skill. A project *fact* ("there are nine model
modules") is retrievable, and goes stale the moment it is copied.

## Admission criteria

An instruction stays only if it does at least one of these:

- Resolves ambiguity between two approaches that are both defensible.
- States an owner or project preference the model cannot infer.
- Sets a constraint, prohibition, or required standard.
- Fixes an order where the wrong order breaks something.
- Marks an approval boundary or escalation condition.
- Defines measurable acceptance criteria.
- Counters an observed, reproducible model failure.

Being true is not an admission criterion. Being good practice is not an
admission criterion.

## Removal test

For each instruction, in order. The first "yes" at 1, 4 or 5 removes it.

1. Would the model do this anyway, without being told?
2. Would it reliably make the *intended* decision, not just a defensible one?
3. Does removing it change the output?
4. Is the fact already available from an authoritative project source?
5. Can a script enforce it instead of prose?

Two instructions survive a "yes" at step 1: a mandatory policy and an approval
boundary. The model knowing a concept is not evidence it will comply with a
requirement about it.

Prefer the deterministic form. "Keep lines under the configured limit" in prose
is a check that never runs; the same rule in `scripts/` runs every time.

## Prescribe, do not teach

| Avoid | Prefer |
|---|---|
| Explaining why dependency injection helps. | Inject dependencies through the constructor; never instantiate them inside business logic. |
| Explaining why backward compatibility matters. | Do not change a public signature without owner approval. |
| "Write clear validation." | Validate requests with `<the project's library>`; do not hand-roll it. |

Include rationale only where it settles an ambiguous case or marks an
exception. A paragraph defending a rule is not a rule.

## One authority per requirement

Each requirement has exactly one home. When a rule moves between a skill, the
project docs and a linter, delete it from the old home in the same change. Two
homes means the agent obeys whichever it read last.
