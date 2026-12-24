---
name: bug-hunt
description: >
  Hunt for bugs across a package or folder with parallel agents, prove each
  one, and track them in a findings.md that bug-fix works from. Use when asked
  to bug hunt, audit or sweep a package or module for bugs, or to continue or
  resume a hunt under local/<project>/hunts. Changes no source or tests. Not
  for reviewing a diff or pull request, debugging one known failure, or fixing
  findings (bug-fix does that).
metadata:
  version: "1.1.0"
---

# Bug hunt

Find problems, prove them, and track them in one document:

```
local/<project>/hunts/NNN/
├── findings.md          # Index and tracker. What the owner reads.
└── modules/<module>.md  # Evidence and fix for each finding. For agents only.
```

One agent covers an **area** of several modules and writes one report per
module. A report is frozen once verified. From then on `findings.md` alone holds
a finding's severity, status, dependencies, question and answer.

**Command:** `bug-hunt <path> [--focus <topic>] [--agents <n>]`. At most `n`
agents run at once, 4 by default.
**Resume:** the same command. See **Resume**.

You are the main agent. You split the work, start agents, combine and report.
Only you write `findings.md`. Never change source code or tests.

`findings.py` below is `python .agents/skills/bug-hunt/scripts/findings.py`,
run from the repository root.

## 1. Prepare

1. Run `findings.py new local/<project>/hunts <path>`. It records the commit
   and refuses uncommitted changes in the path. If it refuses, ask the owner to
   commit them. Do not commit or stash them yourself.
2. Make a snapshot outside the repository, for every agent to read:
   `git worktree add --detach <dir> <commit>`.
3. Run the tests, type checks and linters on a copy of it. Then **break the
   copy on purpose and confirm the tests fail**: an editable install or a
   configured path can silently test the original. Start no agent until they do
   fail. Record the working commands under **Baseline**.
4. Fill in **Areas**. Every file belongs to one area, the unit one agent hunts:
   - Group related files, usually a folder, up to about 1,000 lines. Never one
     agent per small module.
   - Give a file over 200 lines its own area if it is deep.
   - **Depth:** `light` for constants, simple types and re-exports; `deep` for
     code that is complex, widely used, or handles credentials, stored data,
     input and output or concurrency; `standard` for the rest.
   - Add a row `skipped` for files nobody will read, such as an `__init__.py`
     that only re-exports, and tell the owner why.
   - For more than one area, add a row `cross`: the import map, public names,
     and behavior that spans modules. It writes one report, `cross.md`.

   Then run `findings.py split <run-dir>`. It creates the empty reports and
   prints each area's size and reports.
5. Search earlier `findings.md` files, issue lists and proposals for the paths
   in each area. This is that area's known work.
6. Tell the owner the areas and how many agents you will start, then go on.

## 2. Hunt and verify

Areas are independent, so run them as a pipeline. Do not wait for all the
hunting to end: when an area is hunted, start its verifier in the next free
slot. Start deep areas first.

| Agent | Reads | Model tier |
|---|---|---|
| Hunter, one per area | `references/standards.md`, `references/hunting.md`, `assets/report.md` | High for deep, low for light, otherwise middle |
| Verifier, never the author | `references/standards.md`, `references/verifying.md` | Middle, or high for deep areas |

Give each agent the absolute paths of those files, the snapshot, the run
folder, the area with its files, reports and depth, the **Baseline** commands, its known
work and any focus. Also give it the `findings.py` command with the script's
absolute path, to be run from the repository root. Pass paths, not contents.

- One verifier can take several small areas, up to about ten findings.
- A module with no findings needs a verifier only if its area is deep. For
  others, set `Stage: verified` yourself.
- After each verifier, run `findings.py combine <run-dir>`. A stopped run then
  still has usable results.
- If a verifier rejects over a quarter of an area's findings, tell the hunters
  you start next what went wrong.

## 3. Document

1. Read `findings.md`. Every title must make sense to the owner without opening
   the report. Mark findings that share one cause:
   `findings.py set <file> <ID> --status duplicate --note "Repeats <ID>"`.
2. Set `--depends` where one fix must come before another across areas.
3. If an open proposal covers a finding, set `--question` to ask which one wins.
4. Run `findings.py finish <run-dir>`. It fails until every file is in an area
   and every report is verified and combined.
5. Remove the snapshot.

Report: findings by severity, how many were rejected, the worst problems in
plain words, files skipped, and each question with its recommended answer. The
owner can answer in `findings.md` or in chat; record chat answers with
`--answer`. "Accept the
recommendations" answers them all. **Never answer for the owner.**

Then stop. Fixing starts only when the owner asks for `bug-fix`.

## Resume

Run `findings.py check <run-dir>`. Trust the files over memory.

| Module is | Do |
|---|---|
| `todo` | Hunt it, keeping findings already in the report |
| `hunted` | Verify it. Findings that are not `unverified` are done |
| `verified` | Combine it |

Recreate the snapshot from **Commit** if it is gone.

## Scripts

`scripts/findings.py` is the only command. `scripts/finding.py` holds the
report format, `scripts/tracker.py` the tracker, `scripts/checks.py` the format
checks and `scripts/lanes.py` the split into parallel fixes. All are covered by
`scripts/test_findings.py`. The scripts fill in `assets/findings.md` and
`assets/report.md`.

| Command | Does |
|---|---|
| `new <hunts-dir> <path>` | Create the next run |
| `split <run-dir>` | Create the missing module reports from **Areas** |
| `check <run-dir or reports>` | List format problems and unfinished modules |
| `combine <run-dir>` | Add verified reports; never changes a row already there |
| `finish <run-dir>` | Combine, check, mark the hunt finished |
| `show <findings.md> <ID>...` | Print the baseline, and the state and report of only those findings |
| `set <findings.md> <ID>... --<field> <text>` | Change tracked fields. `--commit` takes several hashes and refuses one that is not on the branch checked out where the file is |
| `unproven <findings.md> <text>...` | Add numbered `U-` entries to **Unproven** |
| `plan <findings.md> [--only <severities or IDs>]` | Print parallel lanes for `bug-fix` |

Exit `0` is clean, `1` lists problems and writes nothing, `2` is bad usage. No
command judges whether a finding is true.

## Done when

- `findings.py finish` exits 0.
- The source and tests are unchanged.
- The report names every skipped file and every open question.
