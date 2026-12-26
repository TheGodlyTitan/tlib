# Better Suite - Improvements

**2026-12-19.** This historical memo describes earlier drafts and may include issues the current designs have resolved.

This document outlines potential improvements to the outlined skill docs

## Skill Improvements

### Better Memory

Compares the current `better-memory` doc with the original, longer design. The suggestions were later rechecked against `MAP.md` and the current doc, and narrowed where the map already covers part of a point. The original was not available for the recheck.

#### High priority

- **Add a scoped `list` command.** `search` needs a query and `get` needs an ID, so an agent cannot find every entry for a task at task close, or review forgotten provisional entries. Suggest filters for state and age, under the same scope rules as `search`.
- **Define a default database path.** The caller currently selects any path, so agents can split knowledge across stores without noticing. Suggest one configurable, user-level default, with separate stores still used for different access audiences.
- **Warn when a project ID is unknown.** A search under an ID the store has never seen returns nothing, exactly like a search with no matches. Suggest a distinct notice such as `project_unknown` in the `search` result, without listing other projects. How the ID is chosen is covered under Suite-Wide Improvements.

#### Medium priority

- **Add an optional `verified_at` field.** An updated timestamp shows when an entry was edited, not when its claim was last checked against evidence. The knowledge entry format in `MAP.md` has only `created_at` and `updated_at`, so the field must be added there too. Only an evidence check should change it.
- **Add optional, searchable tags.** Search covers only statement and applicability, so different wording for the same concept is easily missed. Tags should stay free-form, with no required taxonomy. This also changes the knowledge entry format in `MAP.md`.
- **Define term matching for `search`.** The doc does not say whether `job` matches `jobs` or `job,`. Specify punctuation handling and whether matching is whole-word, prefix, or substring, then test it.

#### Low priority

- **Define what `set` does when an edit creates an exact duplicate.** `add` checks for duplicates, but `set` does not mention them. Suggest rejecting the edit and returning the existing ID.
- **Clarify `get` for provisional entries.** It uses the same filters as `search`, but the doc does not say whether it accepts `--include-provisional`.

#### Keep as is

- SQLite storage, a single script, revision checks, and defined exit codes.
- Provisional entries in place of the original's inbox.
- The statement that scope filters are not authorization.
- No embeddings, native memory, or host-specific hooks in the first build.
- Do not bring back the original's YAML entry files, separate index, or five-script layout. SQLite already covers what they were for.

### Better Agents

Compares the current `better-agents` doc with the original, longer design in the suite's root folder. The suggestions were later rechecked against `MAP.md`, the current doc, and the existing `agent-orchestration` skill, and narrowed where one of them already covers part of a point.

#### High priority

- **Expand the assignment states in `check_dispatch.py`.** The states are `pending`, `active`, `accepted`, and `blocked`. There is no state for work that is returned but not yet reviewed, rejected, cancelled, failed, or unknown. Suggest adding `submitted`, `rejected`, `cancelled`, `failed`, and `unknown`, or defining how each case maps to the current four.
- **Keep write scopes reserved until they are safe to release.** The checker compares only active and proposed writers. A blocked worker's paths therefore count as free, even if it left partial edits or is still running. Suggest reserving the scope until the worker is confirmed stopped and its edits are accepted, preserved, or discarded.
- **Add a rule for replacing workers.** The doc says a spawn request does not prove a worker started, but does not say the same about stopping. Suggest: a cancellation request is not proof that a worker stopped, and no replacement may write to the same resources until the original's status is resolved.
- **Check that a dependent worker has its prerequisite's output.** The checker requires prerequisites to be `accepted`, and step 2 refreshes the brief when an upstream output changes. Neither confirms that the accepted work is in the dependent worker's baseline, and acceptance comes before Git integrates it. Suggest confirming this before dispatch, as an agent check because the script cannot see it.

#### Medium priority

- **Carry over the correction limit.** The doc allows a "bounded correction" but sets no limit. `agent-orchestration` already has one: a single retry, a stop after two failures, and no reset on resume. `MAP.md` absorbs that skill without mentioning the rule. Suggest copying it into `references/coordination.md`.
- **List what a replacement parent needs.** `MAP.md` lets a Recovery checkpoint hold references to task artifacts, but has no Agents / Recovery row, and this doc does not say what to hand over. Suggest listing the minimum: briefs, observed worker IDs and states, workspaces, and artifact references. Add the missing row to the map. The checkpoint field itself is covered under Better Recovery.
- **Add exclusions and inherited limits to the brief.** The success criteria expect a worker to identify its exclusions, but the brief's field list omits them. The existing `agent-orchestration` template has a "Must not touch" line to carry over. Also state that a worker inherits the parent's constraints and cannot widen its own authority or grant approvals. `MAP.md` says this only about skills, not workers.
- **Have workers report what they did not check.** The return covers evidence, deviations, and blockers, but not untested areas or known limitations.
- **Widen when the checker runs.** It is described for "a group of writing workers," which could skip a single worker dispatched while the parent or another worker is editing. Suggest running it before any dispatch that would overlap with an active or proposed writer.

#### Low priority

- **Consider an optional `reads` field.** Read and write conflicts are left to the agent, such as a reviewer reading files that another worker is changing. A warning may be enough, since some overlap is harmless.

#### Keep as is

- One script and two references, with no separate assignment database or usage ledger.
- Conservative path checks, including parent edits and shared resources.
- Parent-owned acceptance, with worker reports treated as claims.
- Separate verification of integrated work.
- No nested delegation by default, and a serial path when isolation is unavailable.
- Do not bring back the original's six scripts, seven references, or detailed budget accounting. Most hosts may not expose enough data to justify the accounting.

### Better Skills

Reviews the current `better-skills` doc on its own, with no original to compare. The suggestions were later rechecked against `MAP.md`, the current doc, and the existing `agent-skills` skill, and narrowed where one of them already covers part of a point.

#### High priority

- **Test triggers with the whole suite installed.** Fixtures cover prompts that must and must not load the skill, plus a standalone run. None requires sibling skills to be present, which is where one skill can capture another's prompts. The loading table in `MAP.md` already names the expected lead for each kind of request. Suggest turning its rows into a shared prompt set, including prompts where no skill should load.
- **Define how trigger tests pass.** Skill loading can vary between runs, so one pass proves little. The existing skill's `references/testing.md` already asks for repeated runs and criteria set in advance, but gives no number of runs or pass threshold, and this doc carries over neither rule. Suggest keeping both, fixing the numbers before the change, and using fresh sessions without the author's context.
- **Treat any `description` edit as a trigger change.** `MAP.md` sends trigger changes to Skills and "wording-only work, including skill prose" to Writing. Rewording a description fits both, although it affects when the skill loads. Suggest stating that the description always counts as the trigger, so any edit to it needs trigger tests.

#### Medium priority

- **Define a "declared" resource path.** The checker covers declared paths and Markdown links, but the doc does not say how a path is declared. A script named only in backticks, such as `scripts/memory.py`, could be missing without being reported. The existing `check_skill.py` already reports any inline `scripts/`, `references/`, or `assets/` path in `SKILL.md` that does not exist. Suggest carrying over that rule and its tests, and applying it to reference files too.
- **Tell the checker which packages belong to the suite.** It requires `better-<word>` names for suite packages, but `check_package.py PACKAGE` has no way to identify one. Suggest a `--suite` flag.
- **Resolve the unavailable-host case.** Step 3 allows behavior on a missing host to be recorded as uncovered, while the parity recommendation requires both hosts. These conflict when one host cannot be tested. When to retire a skill is the owner's decision, so suggest only that the doc state which rule applies once the owner sets the parity standard.
- **Add a rollback step to migration.** The incumbent stays active until cutover, but nothing covers a failure afterward. Suggest keeping it disabled but restorable, with conditions for switching back. How long is the owner's decision.
- **Tie test results to a package version.** The existing skill keeps a version in `metadata.version`, but this doc does not carry it over, and neither links it to test results. Suggest recording the version or a content hash with each result, and confirming the installed copy matches the tested one.
- **Carry over the portability check.** The doc keeps project policy and secrets out of packages but has no step to confirm it. The existing skill's review checklist covers hardcoded paths, usernames, and secrets. Suggest carrying that item over and adding project names and repository-specific commands.
- **Detect stale contract excerpts.** `MAP.md` now requires each copied excerpt to record its owner, section, and "suite revision or release". No doc defines that revision, and nothing compares a copy with its source, so drift goes unnoticed. Suggest defining the suite revision in one place and comparing excerpts with the canonical text when packages are built.

#### Low priority

- **Scale testing to the change.** Say which checks a typo fix, reference edit, trigger change, and migration each need, so small fixes do not require a full evaluation.
- **Keep the unreferenced-file warning.** The existing `check_skill.py` reports bundled files that `SKILL.md` never mentions. The new checker's description does not include this. Suggest keeping it as a warning, and following links through references so a nested file is not flagged.

#### Keep as is

- Structural checks kept separate from behavioral results.
- Near-miss prompts, standalone runs, and before/after comparisons.
- Reproducing a reported failure before changing instructions.
- Owner approval for material changes and cutover.
- A checker that never executes or installs package content.
- Runtime instructions that point only to packaged resources.

### Better Alignment

Reviews the current `better-alignment` doc on its own, with no original to compare. The suggestions were later rechecked against `MAP.md`, the current doc, and the project's `.claude/CLAUDE.md`, and narrowed where one of them already covers part of a point.

#### High priority

- **Define what happens without a clear answer.** Step 4 labels affected work pending while approval is outstanding. The doc does not say how to treat silence, a partial answer, or "whatever you think." Suggest that silence never counts as approval. If the owner delegates the choice, record that and take the safest option within the delegated scope. Still confirm irreversible effects.

#### Medium priority

- **Say how to handle several material questions.** The doc asks for one focused question but not what to do when three choices are open. Suggest asking first about the one that settles or blocks the most, and grouping independent questions only when that saves a round trip.
- **Set a bar for "plausible."** The materiality test covers scope, public behavior, permissions, cost, and more, so a loose reading could turn routine work into questions. Suggest requiring that the request or inspected evidence support each interpretation.
- **Define a checkable criterion.** Producing acceptance criteria is a main output, but the doc does not say what makes one good. Suggest one observable result per criterion, with its conditions and a way to tell pass from fail.
- **Resolve conflicts between the owner and project rules.** Project instructions govern policy, and later instructions supersede criteria, but the doc does not say what happens when the two conflict. This project's `CLAUDE.md` says to raise a conflict once and then follow the owner, but a portable skill cannot rely on that. Suggest naming the conflict and asking whether the owner intends an exception, if they have authority to grant one.
- **Handle finished work when the scope changes.** Better Planning reopens affected items, and Better Agents pauses affected workers. This doc updates only criteria and pending work, so used alone it leaves completed edits unaddressed. Suggest naming the finished work that the change invalidates, and asking the owner whether to keep, revise, or revert it when the choice is material.

#### Low priority

- **Include consequences and a recommendation in questions.** The doc already asks for options grounded in the available facts. Suggest adding the consequence of each option, and a recommendation when the evidence supports one.

#### Keep as is

- The materiality test, with reversible choices proceeding under a stated assumption.
- Read-only and interpretation-neutral work while waiting.
- New IDs when a criterion's meaning changes, so old verdicts cannot carry over.
- No script, no separate store, and a single reference.
- No completion verdicts from Alignment.
- The CSV and JSON example, which shows the full path from question to criteria.

### Better Verification

Reviews the current `better-verification` doc against `MAP.md` (shared formats, gate rules, relationships, scenarios) and the existing `agent-orchestration` skill, whose evidence rules it partly absorbs. There is no original to compare.

#### High priority

- **Re-observe the target before returning the verdict.** Step 1 resolves the target and step 2 reruns checks "when the target … change[s]", but no step looks at the target again after the checks finish. Another writer, or a check that rewrites files such as a formatter or snapshot update, can change it partway through. The rows then describe two states under one label, and `check_report.py` still exits `0` because it compares declared strings. Suggest comparing live state with the request's `target` at the start of step 3, and marking affected rows `unverified` if it moved.
- **Say how to score conflicting observations.** `pass` means evidence supports the criterion and `fail` means evidence contradicts it. A flaky check that fails and then passes on the same target meets both definitions, so an agent can rerun until green and report only the pass. Suggest that a criterion with unexplained conflicting results on one target cannot be `pass`, and that the row's evidence includes the failing run.

#### Medium priority

- **Report requirements left out of the request.** `check_report.py` compares the result only with the request, so a request that omits an owner requirement can still return a valid `pass`. Suggest having step 1 compare the criteria with the authoritative source and name any requirement that falls outside `scope`.
- **Define the checker's `verdict` output.** The script emits `verdict` and `findings`, but the doc does not say whether `verdict` is the declared or computed value, or what it holds on exit `1` or `2`. A caller that reads `verdict` from an invalid report could accept a false `pass`. Suggest emitting the computed verdict only on exit `0` and `null` otherwise, with the same JSON shape for all three codes.
- **List every contract rule the checker enforces.** The contract requires at least one required criterion, and requires each `prior_evidence.criterion_id` to exist in the request. Neither rule appears in the script's behavior or the fixture list. Suggest adding both, plus a rule for unknown field names so that a misspelled `equivalence_reason` is reported by name.

#### Low priority

- **Prefer seeing a regression check fail first.** Step 2 asks for a check "capable of distinguishing the original failure from the fix" but not for evidence that it does. Suggest running it against the pre-fix state when that is cheap, and otherwise noting that this was not done.

#### Keep as is

- One request and result contract, with a prose form for small checks.
- Four criterion statuses, and an overall verdict computed only from required criteria.
- `equivalence_reason`, with the evidence's original target preserved.
- Recording an owner's decision to proceed separately, without changing the verdict.
- A checker that validates declarations, makes no writes, and exits `0` for any valid verdict.

### Better Recovery

Reviews the current `better-recovery` doc against `MAP.md` (saved state, relationships, scenario 2) and the original, longer design in the suite's root folder.

#### High priority

- **Add a field for work in progress.** `MAP.md` says a checkpoint holds "references to current task artifacts", and the doc names "open the wrong checkout and miss partial edits" as a failure it prevents. The checkpoint has no field for a workspace, base revision, preserved snapshot, or worker output. Only requirements, the plan, verification results, and operations can be recorded, so a successor has to guess where the partial edits are. Suggest an optional `artifact_refs` array that can cite a Git handoff, a preservation reference, or a worker's artifact.
- **Save a new intent before retrying an unapplied action.** Step 3 lets a confirmed `unapplied` action proceed, but does not say to save anything first. If the retry is interrupted, the checkpoint still says `unapplied` with evidence, and the next successor is entitled to run it again. Suggest recording each attempt as a new operation with status `unknown`, saved before the action is issued.

#### Medium priority

- **Say what counts as proof that the old run stopped.** Step 2 requires the successor to confirm this before changing state, but the checkpoint does not record when or by which run it was saved. Suggest adding `saved_at` and an optional run or session reference, and stating which signals are enough: the owner says so, or the host reports the run ended. Time elapsed alone should not count.
- **Have the helper check the closing rule.** A closed checkpoint is shown only by a null `resume_note`. The doc requires every operation to have evidence or a disposition before closing, but does not list that among the helper's checks. Suggest rejecting a null `resume_note` while any `unknown` operation lacks `disposition_ref`.

#### Keep as is

- One checkpoint file and one helper, with atomic replacement and a read after an ambiguous save.
- Unknown outcomes stay blocked unless there is a proven idempotency guarantee for the exact action and key.
- Plan item statuses are referenced, never copied.
- The assumption of one stopped run and one successor.
- Do not bring back the original's leases, immutable snapshot history, handoff files, or five-script layout.

### Better Planning

Reviews the current `better-planning` doc against the active plan format, saved-state rules, and scenarios in `MAP.md`. There is no original to compare. Where plans live and how long they are kept are owner decisions and are not covered here.

#### High priority

- **Recheck a passed gate before relying on it.** Step 4 matches the target when a result arrives, and step 3 reopens gates when "requirements or dependencies change". Neither covers an edit to the gated target after the gate passed, although `MAP.md` says a target change also reopens gates. A later item can then start on a gate whose target no longer exists, and `check_plan.py` cannot see it because it reads declared state only. Suggest comparing the live target with the gate's `target` before starting any item that requires it, and reopening the gate if they differ and the old evidence does not still apply.

#### Medium priority

- **Let the plan record closed and dropped work.** The doc and `MAP.md` both say to close the plan, but the format has no closed state. Items have only `pending`, `active`, `blocked`, and `done`, so one the owner cancels can only be deleted or falsely marked done. Step 4 also mentions "required items", but items have no such flag. Suggest an optional `closed` marker on the plan and a `dropped` item state that requires a decision reference. State that a dropped item does not satisfy a `requires`, so its dependents must be revised.
- **Say how an owner's waiver is recorded.** A `passed` gate needs a result in which every criterion passed, so a gate the owner waives cannot be marked passed. Step 4 says only to "record the source decision and revise the plan". Suggest one method: replace the gate with an approval item that cites the decision, and keep the old result reference.
- **Cover active items when a gate reopens.** Step 3 resets dependent completed items to `pending` but does not mention active ones, which the checker would then reject for unmet prerequisites. A worker may still be running on one. Suggest pausing the work and marking the item `blocked` with a note.
- **Have the checker list ready items.** The trigger "what can proceed while staging is blocked?" and the success criterion about unrelated ready items both depend on finding runnable work. `MAP.md` defines that mechanically, but `check_plan.py` returns only `findings`. Suggest adding a `ready` array to its output.
- **Let the checker compare a gate with its result.** Accepting a valid worker result at an integration gate is the failure in scenario 5, and the agent is the only thing that catches it. The gate and result share `scope`, `target`, and criterion IDs. Suggest that when `result_ref` is a readable local JSON result, `check_plan.py` confirms those match and that every gate criterion passed. Other references stay an agent check.

#### Keep as is

- One plan, even when a native tracker displays it.
- Approvals recorded as items with a decision reference, separate from evidence gates.
- The acting agent applies gates, and a result never advances the plan on its own.
- Requiring every gate criterion to pass, even one that was advisory in a broader result.
- No plan or checker for a one-step request.

### Better Git

Reviews the current `better-git` doc against the change target format and scenarios in `MAP.md`, its `CATALOG.md` entry, and the repository rules in the existing `agent-orchestration` skill that it plans to absorb. There is no original to compare.

#### High priority

- **Check for an unfinished Git operation first.** Step 1 inspects the revision, branch, worktrees, and staged, unstaged, and untracked files. It does not look for a merge, rebase, cherry-pick, or bisect in progress, or for a detached `HEAD` or stashes. A run that stops mid-rebase leaves `HEAD` on an intermediate commit, so a successor could report the wrong revision, or abort the operation and lose resolved conflicts. Suggest adding these to step 1, and treating an unfinished operation as partial work to preserve before anything else.
- **Add a commit step.** Commits are in the trigger list, the `MAP.md` loading table, and the catalog's "commit conventions", but the workflow has no step for making one. The main risk is sweeping the owner's unrelated edits into an agent's commit. Suggest: stage only in-scope paths, inspect the staged diff, follow the project's message convention, and observe the target again afterwards because hooks can rewrite files or reject the commit. Also say who commits a worker's accepted but uncommitted edits before integration.

#### Medium priority

- **Define the state after a failed integration.** Step 3 preserves both inputs and escalates a semantic conflict, but does not say what happens to the destination, or to artifacts already combined when the second of three fails. Suggest aborting only the merge this run started, and returning the last good combined target along with what was and was not integrated.
- **Say when worktrees and branches are cleaned up.** The doc creates them but never says who removes them or when, although the catalog assigns "repository hygiene" to this skill. Removing one can destroy untracked or ignored files. Suggest returning a list of what was created, and removing only those items, with authorization, once their work is in the destination or preserved and the workspace has been checked for leftover files.
- **Observe worktrees the host creates.** Some hosts create a worktree when they spawn a worker, and its starting revision may not be the agreed baseline. Step 2 covers only worktrees the agent provisions. Suggest checking the actual revision of any host-created workspace against the baseline before the worker edits.
- **State who owns pushing and pull requests.** The doc says creating a candidate gives no permission to publish it, but no doc says which skill performs a fetch, push, or pull request once authorized. Suggest adding them to this skill's scope with explicit authorization each time, or marking them as outside the suite.

#### Keep as is

- No wrapper script and no separate record of repository state.
- Full revisions in handoffs, with a branch name alone rejected.
- A fresh target after every combination, and gates applied by the acting agent.
- Reporting a stopped run's partial edits without moving them.

### Better Writing

Reviews the current `better-writing` doc against `MAP.md`, its `CATALOG.md` entry, and the original, longer design in the suite's root folder.

#### High priority

- **Cover facts when there is no source text.** The skill loads for drafting, but step 3 checks fidelity by comparing "the edit with the source", and a new draft has no source text. Nothing in the workflow then catches an invented version, date, or behavior. The instruction to flag an unresolved claim appears only in the standalone note. Suggest adding to step 3: for a draft, trace each factual claim to supplied material or an inspected source, and mark or omit any that cannot be traced.

#### Medium priority

- **Test that the prose gets better.** The success criteria check that meaning survives and that edits stay accurate. Returning the original text unchanged would pass all of them. The doc sets "no measurable gain" as the reason to drop the skill, so it needs a way to measure one. Suggest a blind comparison of skill and no-skill versions on a few real edits, judged on whether the reader finds the main point and needs fewer follow-up edits.
- **Limit the "drafting" trigger.** Nearly every task drafts something: commit messages, review findings, plan notes, status replies. The trigger as written could load the skill for all of them, against the rule that small tasks stay cheap. Suggest loading only when prose is the requested deliverable or the owner asks for a prose pass, and naming commit messages and routine status replies as near misses.

#### Low priority

- **Align the catalog entry.** `CATALOG.md` promises "vocabulary checks", but this design has none and argues against a script. Suggest removing the phrase from the catalog, or adding a short list of habits to avoid to the core if the owner still wants one.
- **Compare literals in long edits.** An inline read works for one sentence but can miss a changed number in a long rewrite. Suggest listing numbers, versions, and commands before and after with ordinary search tools. No new script is needed.

#### Keep as is

- Identifying protected meaning before editing.
- One read and one rewrite for a small edit, using the core alone.
- Two profile references with at most one loaded by default, no script, and no saved state.
- The option to fold the skill into shared guidance if it shows no gain.
- Do not bring back the original's eight profiles, banned-vocabulary file, or three checkers.

### Better Reviewing

Reviews the current `better-reviewing` doc against the review finding format and scenario 4 in `MAP.md`, and the review rules in the existing `agent-skills` skill. There is no original to compare. Which changes need independent review is an owner decision and is not covered here.

#### High priority

- **Define what a review returns besides findings.** The only format is the individual finding. A clean review therefore returns nothing, which looks the same as a review that stopped early or could not open half the files. Step 2 also records unconfirmed suspicions as questions, but a finding requires a severity and evidence, so questions have nowhere to go. Suggest a short review header, in prose for small reviews: the exact target, what was inspected, what was not, open questions, and the findings list, which may be empty.

#### Medium priority

- **Say how a finding is closed or disputed.** `MAP.md` has Verification return a result "if the reviewer needs to close that finding", but a finding has no state, and the doc says a later check must not rewrite it. There is also no outcome for a finding the author shows to be wrong. Suggest that findings stay unchanged, and the caller records a disposition by finding ID: fixed with a result reference, rejected with a reason, or deferred by the owner.
- **Correct the severity in the example.** The example rates a null input that breaks a null-safe parser as "major". `MAP.md` defines blocking as a finding that "makes a required outcome impossible", and null handling is the required outcome here (`PARSE-1` in scenario 4). An implementer copying the example would under-rate failures of required criteria. Suggest changing it to blocking, and stating that a confirmed failure of a required criterion is blocking.
- **Disclose when the reviewer wrote the artifact.** `MAP.md` assigns "independent inspection" to this skill, but the doc never says what makes a review independent, or what to do when the same agent wrote the change. Suggest having the review header state whether the reviewer had a part in the work, so a caller that requires independence can reject a self-review.

#### Low priority

- **Clarify "read-only checks".** Test runners and reproductions write caches and temporary files, so a strict reading forbids the failing case that the example calls for. Suggest allowing writes outside the reviewed target, such as a scratch directory, and none inside it.

#### Keep as is

- Reviewing finds defects, Verification proves claims, and the implementing agent fixes.
- Suspicions kept separate from proven findings.
- Stating inspection limits even when nothing is found.
- No script and no store, with language and package rules left to their owners.

### Better Retrospection

Reviews the current `better-retrospection` doc against `MAP.md`, the existing `agent-retrospective` skill it plans to replace, and that skill's one saved report in `.claude/memory/retrospectives/`. There is no original to compare.

#### High priority

- **Give it a way to see earlier reports.** Recurrence is a main trigger and the catalog's reason to build the skill, but reports stay on "the task's existing surface", and no step looks for previous ones. An agent in the second session has no way to learn that the failure happened before. The existing skill handles this with a fixed report path and a "Carried-forward findings" section. Suggest keeping one project-level location for reports, defaulting to the existing directory where there is one, and adding a step 1 search for the same failure there and in Memory if available.
- **Give proposals an ID, a status, and a home.** Step 3 returns "the later measured outcome against the original proposal", often in a later session and after another skill has made the change. The doc gives a proposal no ID, no status, and no place to record the outcome. The existing skill tracks all three. Suggest an `id`, the owner of the target, the evidence, the behavior to change, the before/after measure, and a status of `proposed`, `approved`, `rejected`, `implemented`, or `verified`, stored in the report.

#### Low priority

- **Judge the skill by its outcomes.** The success criteria check the report's quality, not whether any proposal reduced a failure. Suggest tracking whether adopted proposals show a before/after improvement, and treating the skill as unproven until at least one does.

#### Keep as is

- Observation kept separate from hypothesis, with alternatives considered and uncertainty stated.
- Proposals only, with the owner of each rule or skill making the change.
- Reproducing the failure before changing instructions.
- Skipping routine successful sessions.
- No raw logs or transcripts in reports.

### Better Python

Reviews the current `better-python` doc against `MAP.md`, its `CATALOG.md` entry, and the existing `python-standards` skill it plans to absorb, along with the CI workflow and hooks that call that skill's scripts. The skill's `SKILL.md` was read in full. Its reference files and scripts were only listed and searched.

#### High priority

- **Decide where the project rules go when the old skill retires.** The doc and `MAP.md` say to keep repository-specific conventions and checkers "at their project source", but that source is `python-standards` itself. It holds the layout, naming, import, and docstring rules and their checkers, with no other copy. `.github/workflows/ci.yml` and a hook in `.claude/settings.json` run those scripts by path, so retiring the directory would lose the rules and break CI. Suggest keeping `python-standards` as the project's rule source, moving only the portable guidance, and listing every path that must change if it ever moves.
- **Prevent both skills from loading on the same edit.** The `python-standards` description claims any Python written, edited, or reviewed in this repository, and Better Python loads "when editing Python". With the project skill kept, every Python edit matches both. Suggest one entry point per project: where a project has its own Python skill, that skill leads and Better Python stays out unless it is asked for or the project rules leave a question open.

#### Medium priority

- **Separate new findings from old ones.** Step 3 runs checks on the touched files but does not say what to do with violations that were already there. An agent may fix them all, breaking the rule against sweeping unrelated code, or report its own change as failing. Suggest comparing with the same check on the baseline and reporting only new findings as caused by the change.
- **Record which interpreter ran the check.** The case for the skill is code that uses syntax newer than the project supports, but a check run on a newer local Python can pass anyway. Step 3 returns tool, target, command, outcome, and limits, with no runtime. Suggest adding the interpreter version, and reporting compatibility as unproven when the oldest supported version was not tested.

#### Low priority

- **Align the catalog entry.** `CATALOG.md` lists "error handling" and "maintainability", which this doc does not cover beyond preserving existing error behavior. Suggest removing them from the catalog unless the baseline fixtures show a need.

#### Keep as is

- Project rules and configured tools take precedence over the skill's defaults.
- Checks limited to the touched scope, using the project's own tools and no new script.
- Missing tools reported, never assumed to pass.
- A clean lint or type check proves only its own criterion.

### Better Refactoring

Reviews the current `better-refactoring` doc against `MAP.md` and scenario 3. There is no original to compare, and no existing workspace skill owns this method.

#### High priority

- **Add a restore point for each move.** The skill claims ownership of keeping each step "reversible", and step 3 says to isolate the last move when results diverge. No step saves the state before a move. With several uncommitted moves, or the owner's own edits in the same files, undoing one can discard the others. Suggest recording a restore point before each move, as a commit where authorized or a saved diff otherwise, and undoing only this run's move. If the work stops early, return the last state that passed its checks and list the moves not made.

#### Medium priority

- **Define what happens when the baseline already fails.** Step 2 establishes a baseline but does not cover a failing or flaky test on the original code. The agent could blame its own move, or dismiss a real regression as an old failure. Suggest recording existing failures before the first move, comparing against that list, and not treating a flaky check as proof of preserved behavior.
- **Exempt simple moves in the trigger.** The doc says ordinary checks are enough for "simple renames or extractions", but the trigger is "a behavior-preserving restructuring", which includes them. It also gives no sample requests or near misses, which `SCHEMA.md` asks for. Suggest skipping the skill for a rename or extraction that existing checks cover, and adding both kinds of example.

#### Keep as is

- One structural move at a time, with deliberate behavior changes kept separate.
- Characterization cases only for high-risk behavior that lacks coverage.
- Missing coverage reported as a limit.
- No refactoring script and no saved state.

### Better Performance

Reviews the current `better-performance` doc against `MAP.md` and scenario 3. There is no original to compare, and no existing workspace skill covers this work. Workloads, metrics, and thresholds are owner decisions and are not covered here.

#### Medium priority

- **Say what happens when the target is missed.** The workflow ends with submitting measurements. It does not cover a change that gives 12% of a 20% target, gives nothing, or breaks a functional constraint. An agent could leave failed experiments in the code or keep trying without limit. Suggest undoing changes that do not help, reporting the best verified result against the target, and asking the owner before accepting a partial gain or widening the scope.
- **Fix the number of runs in advance and report discarded ones.** Step 3 prefers repeat runs but does not say how many, or that the number is set before measuring. An agent could keep sampling, or discard slow runs as noise, until the median passes. `compare_samples.py` sees only the pairs it is given. Suggest agreeing the pair count and the rules for discarding a run before the first comparison, and listing any discarded runs with reasons.
- **Keep the baseline runnable beside the candidate.** Interleaved trials need both versions available at once, but the doc does not say how, and `MAP.md` has no Git / Performance row. An agent switching one checkout back and forth can change build output and caches between trials, or disturb uncommitted work. Suggest a separate workspace or build for each version, with an optional Git row added to the map.
- **Account for the cost and side effects of repeated runs.** Repeating a workload that calls a paid, rate-limited, or state-changing service multiplies the effect. The doc lists conditions to agree on but not this. Suggest using a local stand-in where it is representative, and otherwise agreeing a run budget with the owner first.

#### Low priority

- **Reconsider `compare_samples.py`.** It computes a minimum, median, and maximum of percentage changes, which a few lines using Python's `statistics` module can do. Suggest putting the formula and sign convention in `references/measurement.md`, and adding the script only if evaluations show agents getting it wrong. If it stays, include baseline and candidate target labels in its input and output so a summary cannot be attached to the wrong candidate.

#### Keep as is

- Profiling before changing code, with the smallest change that addresses the bottleneck.
- Benchmark evidence kept separate from functional evidence.
- Diagnostic requests that end with a finding and no performance pass claim.
- No threshold verdict from the helper, and existing project tools used first.

## Suite-Wide Improvements

Covers problems that affect several skills, including those found by walking the five scenarios in `MAP.md` through all 14 docs. Scenario 1 works as written. Scenarios 2 to 5 each stop or need a guess at one of the handoffs below. Where plans and checkpoints live and how long they are kept are owner decisions, so the fixes here do not assume an answer.

### High priority

- **Make saved references outlive the session.** Durable records point to things that may exist only in a conversation. In scenario 2, the plan gate and the checkpoint both cite the `JSON-1` result, but Better Verification keeps no state and returns results "inline or in the task's existing handoff artifact". Better Alignment keeps criteria in the conversation by default, and Better Planning allows the conversation to be the plan. After the dropped connection, the successor has references it cannot open. `MAP.md` solves this only for `requirements_ref`, by putting supplied criteria in the task record. Suggest extending that rule to everything: before a plan gate or checkpoint cites a criterion, plan, or result, its content must be somewhere a new session can open. Better Recovery should check this when it saves.
- **Define one target label for dirty state.** Verification compares `target` as an exact string, and Git, Agents, Reviewing, Recovery, and Planning all pass it along. The change target format in `MAP.md` requires "a specific inspectable snapshot" for dirty content, but no doc says how to make or name one. Better Verification's own example uses `checkout B + local edits`, which breaks that rule: two different sets of edits get the same label, and a stale result then matches with no `equivalence_reason`. Suggest that Better Git define one method that gives each content state a unique ID and includes relevant untracked files without changing the owner's index or files, such as writing a Git tree from a temporary index and keeping it reachable so Git does not prune it. Use a content hash for non-Git files, and correct the Verification example.
- **Keep a short history in the plan.** Scenario 5 starts by comparing "plan history and verification results", and the Planning / Retrospection row promises "observed milestone history". The plan format holds only the current revision, and each item and gate has one `result_ref`. Once a wrongly passed gate is corrected, the evidence of the mistake is gone. Better Planning also says to keep earlier results "as history" when work reopens, with no field for them. Suggest an append-only `history` array in the plan, with one line per item or gate change: revision, ID, old and new state, target, and result reference. Clear `result_ref` on reopening so an old result cannot look current.
- **Give mid-task skills a cue the agent can notice.** The loading table in `MAP.md` and most trigger lists describe things a user would ask for. Several skills matter most when nobody asks, and the agent that needs one may not realize it. An agent about to submit the import in scenario 2 has no cue to save a checkpoint, and without one the rest of the scenario cannot work. Suggest adding observable cues to each `description` and to the loading table, then testing them in sessions where the user never names the need:
  - Recovery: about to issue an external action that is unsafe to repeat and whose response could be lost.
  - Verification: about to report several criteria as met, accept a worker's success claim, or rely on a check made before a rebase, merge, or edit.
  - Alignment: inspection reveals a second plausible target, caller, or contract before a consequential edit.
  - Memory: a discovery took real effort to find, is not in any project doc, and will matter in a later session.
  - Retrospection: the owner corrects the same thing twice, a correction limit is reached, accepted work is reverted, or a gate is found to have passed on the wrong evidence.
  - Refactoring: a feature or fix starts to merge or move existing code.

### Medium priority

- **Separate adopted criteria from the agent's own.** `MAP.md` allows only "already adopted" criterion IDs in a gate, but no doc defines when a criterion becomes adopted. Alignment attaches a source, and Verification's request makes `source` optional. An agent can therefore write its own acceptance bar, pass it, and advance a gate. Suggest marking each criterion as owner-stated, derived from a named project source, or proposed by the agent. Make `source` required in structured requests, and require owner confirmation before a proposed criterion can satisfy a gate.
- **Agree on project, task, and criterion identity.** Better Recovery calls the project ID `project_key`, while Better Memory and the `MAP.md` formats call it `project_id`. No doc says how either is chosen, only that it is stable. An agent that uses the folder name gets a different ID in each worktree, so the Memory lookup in scenario 2 returns nothing. `CSV-1` can also mean different things in two tasks, because verification requests carry no task ID. Suggest using `project_id` everywhere with one rule for choosing it, such as a value recorded in the project's instructions, and adding the task ID to any criterion or finding ID that leaves its task.
- **Say who closes a task and in what order.** Planning closes the plan, Recovery closes the checkpoint, Memory archives task entries, and Git may have worktrees to remove. Each waits for the task to end, and no doc says who decides that or tells the others. Suggest that the acting agent close the task when the owner accepts it or the plan's required gates pass, then work through one short list in `MAP.md`: promote or archive memories, close the checkpoint, clean up workspaces, close the plan. A skill used alone should take the signal from the owner or the task system, never infer it.
- **List what each migration keeps, moves, and drops.** `MAP.md` gives each of the four existing skills a one-line disposition, and the new docs leave out behavior without saying so. From `agent-orchestration`: model tiers, the cap of three concurrent writers, merging one artifact at a time while recording each commit, and supplying files a new worktree lacks. From `agent-retrospective`: the end-of-session trigger, evidence collector, report validator, carried-forward findings, and routing table. "Parity" cannot be tested while these are unlisted. Suggest a short table per skill in `MAP.md`, with an owner for each item that moves.
- **Compare each skill with working without it.** Every doc gives a reason the skill might not be worth building, but the success criteria in Agents, Git, Memory, Performance, Planning, Python, Recovery, Refactoring, and Reviewing mostly show that the workflow or tool runs. Suggest running each doc's own failure fixtures without the skill first, building only for cases that fail, and recording one result measure plus time and cost. Examples: duplicate actions and lost edits for Recovery, premature steps for Planning, rework for Agents, and reuse of retrieved notes for Memory.
- **Settle requests that match two skills.** The loading table resolves several overlaps, but it is a design document and is not shipped with any skill. Only the descriptions decide what loads. Three overlaps remain:
  - "Review this against the requirements" fits Reviewing, which the catalog says reviews "against requirements", and Verification, whose sample request is "verify this against the requirements". Suggest that Reviewing lead when asked for problems and Verification when asked for a yes or no.
  - "Continue the interrupted work" fits Recovery and Git, whose opening mentions "safe continuation around existing changes". Suggest removing that phrase from Git's trigger and letting Recovery call on Git.
  - "Explain why this failed" fits Retrospection, which loads "to explain failure", even when the failure is in the code. Suggest limiting it to failures in how an agent carried out the work.
- **Use one set of exit codes and one JSON shape.** Exit `2` means unreadable input in the Verification, Planning, Agents, and Performance scripts, unusable storage in Recovery, a missing dependency or bad invocation in Skills, and a retryable conflict in Memory. Scripts also return `findings` in some cases and `status` with `error` in others, and the `status` values are never listed. Suggest `0` for success, `1` for invalid content, `2` for could not run, and `3` for conflict, with Memory's `2` and `3` swapped. Every script should return `status`, `findings`, and `error`, plus its own data.

### Low priority

- **Track integration as a plan item.** In scenario 4 the plan has two work items and a gate. The merge between them is not recorded, so an interruption partway through leaves no trace in the plan. The Planning / Git row also supplies an "integration order", which the plan format has no place for when items are independent. Suggest making integration an item that requires both accepted results and is required by the gate, with the order in its objective or left to Git.
- **Link assignments to plan items, and rename the worker's `done`.** Agents returns assignment outcomes to Planning, but the brief does not list a plan item ID. A worker also reports `done` before acceptance, while the plan uses `done` for finished work, so copying one to the other skips acceptance. Suggest adding an optional plan item ID to the brief and using `submitted` for the worker's status.

### Keep as is

- One owner for each format, with other skills citing it.
- Every relationship is optional, and no skill grants another permission.
- The acting agent applies gates, so no skill advances work on its own verdict.
- Live evidence outranks saved plans, checkpoints, and memories.
- Scenarios that deliberately test different handoffs, including a one-sentence edit that uses a single skill.
- The build order, which settles the verification contract before the skills that use it.
