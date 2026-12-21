# Packaging

## Layout

```text
<skill-name>/
├── SKILL.md       front matter, common workflow, boundaries
├── references/    read on demand
├── scripts/       executed, each with a test_ sibling
└── assets/        copied into the user's work
```

State each fact in one place. A package must work with no sibling skill
installed, so runtime steps link only to its own files.

## Front matter

- `name`: lowercase words joined by single hyphens, up to 64 characters, matching
  the directory.
- `description`: up to 1,024 characters. Say what it does, then when to use it, in
  words a real request would contain. Add a "not for" clause only where a neighbor
  competes.
- Keep a version in `metadata.version`, never in a filename.

Start the body with the standard it enforces, then the steps with an actor for
each, the boundaries, and what to report. Add a "when to skip" if the trigger can
catch small tasks.

## Choosing the description

1. Collect real requests that should load it, and neighbors that should not.
2. Read the descriptions of every other installed skill. For each overlap, decide
   who leads and say it in both if needed.
3. Describe the situation, not the internal steps. An agent that reads a summary
   of the workflow may skip the body.

## Scripts

- Declare the runtime and dependencies. Prefer the standard library.
- Report failures through exit codes and a message that names the problem.
- Say what the script does not prove.
- Give a manual fallback for hosts that cannot run it.

## Hosts

Check how each intended host finds skills, which front matter it accepts, and how
it resolves paths. Confirm discovery in a fresh session on that host. Label any
step that depends on one host, and give the portable alternative.

## Replacing a skill

1. Inventory what the old skill does: rules, scripts, templates and triggers. Mark
   each as kept, moved, or dropped with a reason.
2. Find everything that uses its name or paths: CI, hooks, settings, other skills,
   project docs and scheduled jobs.
3. Agree on the parity criteria and the trial period with the owner.
4. Evaluate the replacement against the old skill's known failures.
5. At cutover, in one change: disable the old skill, enable the new one, and
   update the users found in step 2.
6. If a material regression appears, disable the new skill before restoring the
   old one.
7. Delete the old package only after the trial ends and the owner approves.

A script that CI or a hook calls can stay at its path after its skill is retired.
Moving it is separate work.
