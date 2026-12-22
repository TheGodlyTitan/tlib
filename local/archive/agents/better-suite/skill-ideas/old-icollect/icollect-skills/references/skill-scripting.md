# Scripts

Answers: When is a script warranted? What must it satisfy? How is it
changed?

A script is part of a skill and moves through the same Propose, Create,
Update process. It automates a rule; it never creates one.

## Reasons to Propose

At least one must hold, and the task must be deterministic.

| Reason                | Condition
|-----------------------|-----------
| **Check at scale**    | A rule is checkable but tedious to verify by eye, such as counting em dashes across a document.
| **Lookup**            | The task needs context that is slow to gather by hand, such as where a name is defined and what uses it.
| **Repeated procedure**| The same mechanical edit has been done by hand about three times.
| **Costly mistakes**   | A manual step writes to a tracked file where errors are easy and expensive, such as appending to a changelog.

Do not propose a script when the task needs judgment, happened once, or
would be shorter to do by hand than to document.

A script proposal adds to the normal proposal output: what the script
reads, what it writes (if anything), which rule it serves, and where it
would live.

## Standards

| Standard            | Details
|---------------------|--------
| **One question**    | Each script answers one precise question. A check asks "does this meet the standard?". A lookup asks "where is Y and what uses it?".
| **Serves a rule**   | It enforces or applies a rule already in the skill.
| **Interchangeable** | Paths and options arrive as arguments. Nothing depends on this project's layout, packages, or directory names.
| **Location**        | Only the skill uses it: `.claude/skills/<skill>/scripts/`. Developers or CI also run it: the project scripts directory, with the skill pointing to it.
| **Read-only**       | A checker or lookup reports and exits. It changes nothing.
| **Guarded writers** | A script that writes to a tracked file supports a dry run that shows the change first, is safe to run twice, and touches only the file it was given.
| **Exit codes**      | A checker warns by default and fails (non-zero exit) only with an explicit flag such as `--strict`. The codes are documented.
| **Traceable**       | Output names the failed rule and the reference that explains it. The script never restates the standard.
| **Self-contained**  | Standard library only unless the owner approves a dependency. No network access.
| **Fails loudly**    | If the input no longer matches the format the script expects, it stops with a clear error instead of guessing.
| **Documented**      | `SKILL.md` states when to run the script, its arguments, its defaults, and what it changes, so the agent never has to read the source to use it.
| **Tested safely**   | Test against sample text or a temporary copy, never the real tracked file.
| **Thresholds**      | A numeric limit is a rule. Evidence it against the repo, and list it as an owner decision until approved.

## Updating

A script is updated for the same reasons as its skill, plus one: **the
rule it serves changed.** Rule and script change together in one update.
A script whose rule was removed is retired with it.