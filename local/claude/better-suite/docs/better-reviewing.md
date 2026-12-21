# Better Reviewing

Better Reviewing judges the quality of an artifact and reports defects a recipient can act on. Use it to find problems in a candidate and decide which matter most. It preserves a distinction between discovering a defect and establishing whether a named claim meets its criteria.

## Case, scope, and trigger

A worker’s parser patch can pass the expected examples while still throwing on valid null input. A review that says “looks good” because the supplied tests passed misses the behavior the reviewer was asked to find. Reviewing owns inspection, judgments about quality and impact, severity, and findings. Verification owns evidence applicability and claim verdicts. The implementing agent owns fixes. Writing owns general prose standards and Python owns language standards. Use this skill for “review this patch,” “audit these instructions,” or “find the design’s weak points.” Use Verification for “prove this fix handles null input” once the claim and criterion are settled. Skip this skill for routine edits where a separate review would add little.

`agent-skills` already reviews skill packages against skill-specific criteria, and `python-standards` covers language-specific checks. Retain those rules with their owners. Build one review workflow and two short artifact references. Maintain false-positive and missed-defect fixtures. Host review behavior may already produce high-quality findings. A standalone implementation earns its place if it improves coverage, priority, or actionability across artifact types.

## Workflow and components

1. **Agent** identifies the exact candidate or integrated target, intended behavior, scope, baseline, and standards. Record any role the reviewer had in making the artifact, so a caller can apply its independence requirement.
2. **Agent** inspects relevant behavior and consumers. Use a minimal reproduction in authorized scratch space or an isolated copy if checks write. Protect the reviewed target and identify any changed scratch candidate separately. Record unconfirmed suspicions as open questions with missing evidence.
3. **Agent** returns the target, inspected scope and limits, involvement, open questions, and [findings](../MAP.md#review-finding), explicitly empty when none were found. A confirmed failure of a required criterion in scope is blocking. Keep the original finding unchanged. The caller records by ID a fix with verification reference, a reasoned rejection, or owner-approved deferral. Use a separate verification request on the repaired target for proof.

The future `SKILL.md` carries the core and finding rules. Read `references/code-review.md` for API changes, boundary inputs, integration effects, or regression risk. Read `references/prose-and-instructions.md` for reader-facing artifacts and skill instructions. Use supplied project prose standards or the reference's checks for fidelity, reader clarity, and actionable instructions. Use artifact requirements for substance. No script or durable store is needed. Code and project tooling can produce observations, but choosing a defect and assessing its impact require judgment. Use the [map](../MAP.md#relationships) for optional exchanges. On either host, standalone review needs the candidate and available project context. If the baseline or tests are unavailable, state the inspection limits.

## End-to-end example

A parent asks for independent review of a null-safe parser change. The reviewer records that it did not write the candidate, examines the callers, and reports a blocking finding for required null handling with a small failing case. After repair the parent links a separate verification result to the original finding ID.

## Success criteria

- A fixture with a consequential missed boundary case produces one evidence-backed finding with an actionable location and impact.
- A clean review is distinguishable from an incomplete inspection. Self-review, open questions, and restricted coverage are visible. Compare actionable findings, false positives, and time with ordinary review.
- A finding on a worker artifact stays scoped to that target. An explicit verification request on a repaired candidate produces a separate result rather than rewriting the original finding.

## Owner decision

**When is independent review worth requiring?** Recommend it for changes with substantial behavior or compatibility risk. Use local judgment or project checks for smaller work unless policy requires review.
