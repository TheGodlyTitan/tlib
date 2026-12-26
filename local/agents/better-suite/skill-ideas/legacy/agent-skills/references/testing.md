# Baseline and ablation testing

Run this when a skill's value over the model's default behavior is unproven, or
when deciding whether an instruction can be cut. Skip it for a skill that only
encodes a mandatory policy or wraps a deterministic script -- test the script
directly instead, and say so in the report.

## Procedure

1. **Baseline.** Execute representative tasks without the skill, preserving equivalent project context and any independently applicable policies.
2. **Skill-assisted.** Execute the same tasks with the skill enabled, in an isolated equivalent environment.
3. **Compare.** Judge both outputs against the same predefined acceptance criteria: workflow compliance, implementation preferences, correctness, verification requirements, and execution cost where measurable.
4. **Ablate.** Remove a candidate instruction or instruction group and repeat. For deterministic automation, verify the script's behavior directly rather than inferring it from model output.
5. **Refine.** Cut instructions with no measurable behavioral value, unless they encode a mandatory policy or approval boundary. When a requirement moves, preserve exactly one authoritative source and its enforcement.

## Conditions

Use equivalent model configuration, tool access, project context and task
fixtures across arms. Repeat runs where probabilistic behavior makes a single
comparison inconclusive. Use isolated fixtures for anything that could modify
production state or bypass an approval boundary.

## Reporting

Record the model and version, fixtures, acceptance criteria, observed results,
instruction changes and limitations. Compare instruction token counts where
measurable. Do not claim equivalence or improvement from insufficient evidence.

A skill passes when it demonstrates improved compliance, reliability,
consistency or execution efficiency against the baseline, or when it enforces
an explicit mandatory policy that must remain in place regardless.
