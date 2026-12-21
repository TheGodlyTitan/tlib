# Code Standardization

Branch: `code-standardization`

## My ideas

### Overview
The codebase does not follow the rules and standards in our `.agents/skills/`.

### What we can do
Subagents go through the codebase area by area and use the skills to reorganize the code to follow their standards.

### How
The standards and scripts carry the rules, so each agent needs little context. Several agents work in tandem, each owning a part of `src/scrydex`. Tests are part of the sweep.

### Getting the most from it
- Validate the skill scripts: while fixing what they report, check the reports are true and nothing is missed.
- Discover standards the skills do not state yet, and scripts that would find those issues.

### Decisions
- Tests are in scope.
- Standards win over readability. The standards are meant to favour readability over efficiency, so record every place where following one does not.

## Additions and open questions
*Suggestions. The proposal should test these, not assume them.*

### Goals, in order
1. Code follows the current standards, with no change in behaviour.
2. Each script is shown to be accurate, or its gaps are recorded.
3. New standards are captured for my approval.

### Done when
- Every applicable skill script passes on `src/scrydex` and the tests, or each exception is listed with a reason.
- Tests, type checks, lint and CI pass at the same or better coverage.
- Test changes remove no test cases and weaken no assertions.
- Every place a standard hurts readability is recorded.
- Public exports (`__all__`) and signatures are unchanged.
- Every script false positive and miss found has a test fixture.

### Not in this branch
- Features, bug fixes and redesigns. Record them for later.
- Applying a newly discovered standard before I approve it.

### Order of work
1. **Baseline:** run tests and every script. Save the counts by area and rule. No code changes.
2. **Settle the rules:** find skills or scripts that contradict each other, or ruff and mypy, before any agent edits.
3. **Pilot:** one small area, start to finish. Fix the scripts and prompts from what it shows.
4. **Cross-cutting changes, one at a time:** renames, moved files, imports and shared code such as `scrydex.lib`.
5. **Parallel sweep:** areas that share no files. Domains are good candidates. Each area's tests go with it; shared fixtures and `conftest.py` are cross-cutting.
6. **Final check:** fresh review of the whole diff, then rerun everything and compare with the baseline.

### Rules for sweep agents
- Skills and scripts are frozen during a wave. Agents report problems; one agent fixes them between waves, then affected areas are rechecked.
- Never edit code only to satisfy a wrong result, and never weaken a script to pass.
- No renames or signature changes outside the assigned area.
- Commit mechanical fixes (formatting, layout) apart from changes that need judgment.

### Testing the scripts
A clean run only shows what a script can see. For each area, an agent also reviews the code against the skill text without using the script, then compares:

| Found by | Meaning |
|---|---|
| Script and reviewer | Confirmed |
| Script only | Possible false positive |
| Reviewer only | Missed by the script, or a judgment rule |

Add known good and bad samples for each rule, so a script fix cannot quietly break another check.

### Findings log
Each agent returns entries for one shared log, written by the orchestrator:

`area | rule | type (violation, false positive, miss, unclear rule, new standard, readability) | location | proposed action`
